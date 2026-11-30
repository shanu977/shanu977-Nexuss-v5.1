"""Shared Google Workspace OAuth callback and Google Drive connection routes.

The callback path is shared by Drive and Sheets because both plugins use the
same authorized redirect URI and CSRF cookie. The signed state identifies which
provider completes the exchange. These routes never receive, log, or return
tokens; credential exchange and storage happen server-side.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas.integration import (
    ConnectionOut,
    GoogleDriveStatusOut,
    OAuthStartOut,
)
from ..services import gmail, google_drive, google_sheets
from ..services.audit_service import client_ip, record_integration_action
from ..services.google_drive import GoogleDriveError, PROVIDER
from ..services.integration_tokens import disconnect as disconnect_connection
from .deps import get_current_user

router = APIRouter(prefix="/integrations/google-drive", tags=["integrations"])


def _as_error(exc: GoogleDriveError) -> HTTPException:
    return HTTPException(
        status_code=exc.status,
        detail={"code": exc.code, "message": "Google Drive request failed"},
    )


@router.get("/oauth/start", response_model=OAuthStartOut)
def start_oauth(
    request: Request,
    response: Response,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> OAuthStartOut:
    """Create a signed state, set the CSRF cookie, and return the Google URL."""
    try:
        state, nonce = google_drive.create_state(user.id, workspace_id)
        url = google_drive.authorization_url(state)
    except GoogleDriveError as exc:
        raise _as_error(exc)

    response.set_cookie(
        google_drive.STATE_COOKIE_NAME,
        nonce,
        max_age=google_drive.STATE_MAX_AGE,
        path=google_drive.STATE_COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
    )
    record_integration_action(
        db,
        user,
        "integration.oauth_started",
        target_type="integration_connection",
        details={"provider": PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    return OAuthStartOut(
        authorization_url=url,
        state_expires_in=google_drive.STATE_TTL_SECONDS,
    )


@router.get("/oauth/callback")
def oauth_callback(
    request: Request,
    state: str | None = Query(default=None, max_length=2000),
    code: str | None = Query(default=None, max_length=1000),
    error: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Complete OAuth using the signed state and cookie nonce only.

    This endpoint is reached by a browser redirect from Google, so it does not
    require the application Bearer header. Identity comes from the HMAC-signed
    state, which is bound to the SameSite cookie and expires after 10 minutes.
    """
    nonce = request.cookies.get(google_drive.STATE_COOKIE_NAME)
    provider = google_drive.PROVIDER
    target = google_drive.frontend_redirect()
    try:
        if error:
            raise GoogleDriveError("OAUTH_DENIED", 400)
        state_data = google_drive.verify_state(
            state, nonce, expected_provider=None
        )
        provider = state_data["provider"]
        target = google_drive.frontend_redirect(provider=provider)
        user = db.scalar(select(User).where(User.id == state_data["user_id"]))
        if user is None:
            raise GoogleDriveError("OAUTH_USER_NOT_FOUND", 404)
        if provider == google_drive.PROVIDER:
            google_drive.complete_oauth(
                db, user, state_data["workspace_id"], code or "", state_data
            )
        elif provider == google_sheets.PROVIDER:
            google_sheets.complete_oauth(
                db, user, state_data["workspace_id"], code or "", state_data
            )
        elif provider == gmail.PROVIDER:
            gmail.complete_oauth(
                db, user, state_data["workspace_id"], code or "", state_data
            )
        else:
            raise GoogleDriveError("OAUTH_INVALID_STATE", 400)
    except (
        GoogleDriveError,
        google_sheets.GoogleSheetsError,
        gmail.GmailError,
    ) as exc:
        target = google_drive.frontend_redirect(exc.code, provider=provider)
    finally:
        response = RedirectResponse(url=target, status_code=302)
        response.delete_cookie(
            google_drive.STATE_COOKIE_NAME, path=google_drive.STATE_COOKIE_PATH
        )
    return response


@router.get("/status", response_model=GoogleDriveStatusOut)
def drive_status(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GoogleDriveStatusOut:
    try:
        payload = google_drive.status_payload(db, user.id, workspace_id)
    except GoogleDriveError as exc:
        raise _as_error(exc)
    return GoogleDriveStatusOut(**payload)


@router.delete("/connection", response_model=ConnectionOut)
def disconnect_drive(
    request: Request,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionOut:
    connection = google_drive.get_connection_for_user(
        db, user_id=user.id, workspace_id=workspace_id
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Google Drive connection not found")
    disconnect_connection(db, connection)
    record_integration_action(
        db,
        user,
        "integration.connection_disconnected",
        target_type="integration_connection",
        target_id=connection.id,
        details={"provider": PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    db.refresh(connection)
    return ConnectionOut.model_validate(connection)
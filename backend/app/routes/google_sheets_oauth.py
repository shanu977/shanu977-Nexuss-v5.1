"""Google Sheets OAuth/connection routes.

These routes are thin adapters over the shared Google Workspace OAuth client,
encrypted token store, and connection infrastructure. They use the same
authorized redirect URI and CSRF cookie as Google Drive; the signed state
identifies the provider, so no second OAuth client or callback is introduced.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas.integration import (
    ConnectionOut,
    GoogleSheetsStatusOut,
    OAuthStartOut,
)
from ..services import google_drive, google_sheets
from ..services.audit_service import client_ip, record_integration_action
from ..services.integration_tokens import disconnect as disconnect_connection
from .deps import get_current_user

router = APIRouter(prefix="/integrations/google-sheets", tags=["integrations"])


def _as_error(exc: google_sheets.GoogleSheetsError) -> HTTPException:
    return HTTPException(
        status_code=exc.status,
        detail={"code": exc.code, "message": "Google Sheets request failed"},
    )


@router.get("/oauth/start", response_model=OAuthStartOut)
def start_oauth(
    request: Request,
    response: Response,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> OAuthStartOut:
    """Create provider-bound state and reuse the shared Google CSRF cookie."""
    try:
        state, nonce = google_drive.create_state(
            user.id, workspace_id, provider=google_sheets.PROVIDER
        )
        url = google_sheets.authorization_url(state)
    except (google_sheets.GoogleSheetsError, google_drive.GoogleDriveError) as exc:
        code = exc.code if isinstance(exc, google_sheets.GoogleSheetsError) else exc.code
        raise _as_error(google_sheets.GoogleSheetsError(code, getattr(exc, "status", 502)))

    response.set_cookie(
        google_sheets.STATE_COOKIE_NAME,
        nonce,
        max_age=google_sheets.STATE_MAX_AGE,
        path=google_sheets.STATE_COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
    )
    record_integration_action(
        db,
        user,
        "integration.oauth_started",
        target_type="integration_connection",
        details={"provider": google_sheets.PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    return OAuthStartOut(
        authorization_url=url,
        state_expires_in=google_drive.STATE_TTL_SECONDS,
    )


@router.get("/status", response_model=GoogleSheetsStatusOut)
def sheets_status(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GoogleSheetsStatusOut:
    try:
        payload = google_sheets.status_payload(db, user.id, workspace_id)
    except google_sheets.GoogleSheetsError as exc:
        raise _as_error(exc)
    return GoogleSheetsStatusOut(**payload)


@router.delete("/connection", response_model=ConnectionOut)
def disconnect_sheets(
    request: Request,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionOut:
    connection = google_sheets.get_connection_for_user(
        db, user_id=user.id, workspace_id=workspace_id
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Google Sheets connection not found")
    disconnect_connection(db, connection)
    record_integration_action(
        db,
        user,
        "integration.connection_disconnected",
        target_type="integration_connection",
        target_id=connection.id,
        details={"provider": google_sheets.PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    db.refresh(connection)
    return ConnectionOut.model_validate(connection)

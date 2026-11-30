"""Microsoft Outlook OAuth/connection routes.

Outlook uses a Microsoft Entra OAuth client that is separate from every Google
client. The callback is Outlook-specific, uses a provider-bound signed state,
and stores credentials under the Outlook provider key. Connections, approvals
and execution history remain in the shared integration foundation.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas.integration import ConnectionOut, OAuthStartOut, OutlookStatusOut
from ..services import google_drive, outlook
from ..services.audit_service import client_ip, record_integration_action
from ..services.integration_tokens import disconnect as disconnect_connection
from .deps import get_current_user

router = APIRouter(prefix="/integrations/outlook", tags=["integrations"])


def _as_error(exc: outlook.OutlookError) -> HTTPException:
    return HTTPException(
        status_code=exc.status,
        detail={"code": exc.code, "message": "Outlook request failed"},
    )


@router.get("/oauth/start", response_model=OAuthStartOut)
def start_oauth(
    request: Request,
    response: Response,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> OAuthStartOut:
    """Start explicit Microsoft consent with a signed, provider-bound state."""
    try:
        state, nonce = google_drive.create_state(
            user.id, workspace_id, provider=outlook.PROVIDER
        )
        url = outlook.authorization_url(state, nonce=nonce)
    except (outlook.OutlookError, google_drive.GoogleDriveError) as exc:
        raise _as_error(outlook.OutlookError(exc.code, getattr(exc, "status", 502)))

    response.set_cookie(
        outlook.STATE_COOKIE_NAME,
        nonce,
        max_age=outlook.STATE_MAX_AGE,
        path=outlook.STATE_COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
    )
    record_integration_action(
        db,
        user,
        "integration.oauth_started",
        target_type="integration_connection",
        details={"provider": outlook.PROVIDER, "workspace_id": workspace_id},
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
    """Complete Microsoft OAuth without trusting browser-supplied identity.

    The callback is reached by a browser redirect, so identity comes only from
    the HMAC-signed state bound to the SameSite cookie. No token or code is
    ever placed in the redirect URL.
    """
    nonce = request.cookies.get(outlook.STATE_COOKIE_NAME)
    target = outlook.frontend_redirect()
    try:
        if error:
            raise outlook.OutlookError("OAUTH_DENIED", 400)
        state_data = google_drive.verify_state(
            state, nonce, expected_provider=outlook.PROVIDER
        )
        user = db.scalar(select(User).where(User.id == state_data["user_id"]))
        if user is None:
            raise outlook.OutlookError("OAUTH_USER_NOT_FOUND", 404)
        outlook.complete_oauth(
            db, user, state_data["workspace_id"], code or "", state_data
        )
    except (outlook.OutlookError, google_drive.GoogleDriveError) as exc:
        target = outlook.frontend_redirect(exc.code)
    finally:
        response = RedirectResponse(url=target, status_code=302)
        response.delete_cookie(
            outlook.STATE_COOKIE_NAME, path=outlook.STATE_COOKIE_PATH
        )
    return response


@router.get("/status", response_model=OutlookStatusOut)
def outlook_status(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> OutlookStatusOut:
    try:
        payload = outlook.status_payload(db, user.id, workspace_id)
    except outlook.OutlookError as exc:
        raise _as_error(exc)
    return OutlookStatusOut(**payload)


@router.delete("/connection", response_model=ConnectionOut)
def disconnect_outlook(
    request: Request,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionOut:
    connection = outlook.get_connection_for_user(
        db, user_id=user.id, workspace_id=workspace_id
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Outlook connection not found")
    disconnect_connection(db, connection)
    record_integration_action(
        db,
        user,
        "integration.connection_disconnected",
        target_type="integration_connection",
        target_id=connection.id,
        details={"provider": outlook.PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    db.refresh(connection)
    return ConnectionOut.model_validate(connection)

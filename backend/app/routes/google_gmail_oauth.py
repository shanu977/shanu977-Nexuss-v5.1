"""Gmail OAuth/connection routes.

Gmail uses the same Google OAuth client, redirect URI and CSRF cookie as Drive
and Sheets. The signed state identifies Gmail explicitly, and credentials are
stored under the Gmail provider key so existing Drive/Sheets connections stay
untouched.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas.integration import (
    ConnectionOut,
    GmailStatusOut,
    OAuthStartOut,
)
from ..services import gmail, google_drive
from ..services.audit_service import client_ip, record_integration_action
from ..services.integration_tokens import disconnect as disconnect_connection
from .deps import get_current_user

router = APIRouter(prefix="/integrations/gmail", tags=["integrations"])


def _as_error(exc: gmail.GmailError) -> HTTPException:
    return HTTPException(
        status_code=exc.status,
        detail={"code": exc.code, "message": "Gmail request failed"},
    )


@router.get("/oauth/start", response_model=OAuthStartOut)
def start_oauth(
    request: Request,
    response: Response,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> OAuthStartOut:
    """Start explicit Gmail consent using the shared Google OAuth client."""
    try:
        state, nonce = google_drive.create_state(
            user.id, workspace_id, provider=gmail.PROVIDER
        )
        url = gmail.authorization_url(state)
    except (gmail.GmailError, google_drive.GoogleDriveError) as exc:
        raise _as_error(gmail.GmailError(exc.code, getattr(exc, "status", 502)))

    response.set_cookie(
        gmail.STATE_COOKIE_NAME,
        nonce,
        max_age=gmail.STATE_MAX_AGE,
        path=gmail.STATE_COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
    )
    record_integration_action(
        db,
        user,
        "integration.oauth_started",
        target_type="integration_connection",
        details={"provider": gmail.PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    return OAuthStartOut(
        authorization_url=url,
        state_expires_in=google_drive.STATE_TTL_SECONDS,
    )


@router.get("/status", response_model=GmailStatusOut)
def gmail_status(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GmailStatusOut:
    try:
        payload = gmail.status_payload(db, user.id, workspace_id)
    except gmail.GmailError as exc:
        raise _as_error(exc)
    return GmailStatusOut(**payload)


@router.delete("/connection", response_model=ConnectionOut)
def disconnect_gmail(
    request: Request,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionOut:
    connection = gmail.get_connection_for_user(
        db, user_id=user.id, workspace_id=workspace_id
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Gmail connection not found")
    disconnect_connection(db, connection)
    record_integration_action(
        db,
        user,
        "integration.connection_disconnected",
        target_type="integration_connection",
        target_id=connection.id,
        details={"provider": gmail.PROVIDER, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    db.refresh(connection)
    return ConnectionOut.model_validate(connection)

"""Encrypted credential storage for Nexuss Lab connections.

Native API Plugin OAuth flows call these helpers through the shared connection
layer. Raw tokens are decrypted in memory only and are never returned by an API
response, log, or audit record.
"""

from __future__ import annotations

import json
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import IntegrationConnection
from ..models.models import utc_now_ms
from .key_crypto import decrypt_api_key, encrypt_api_key


def _scope_json(scopes: Iterable[str] | None) -> str | None:
    if scopes is None:
        return None
    return json.dumps(sorted(set(scopes)))


def get_connection(
    db: Session,
    *,
    user_id: str,
    workspace_id: str,
    provider: str,
) -> IntegrationConnection | None:
    return db.scalar(
        select(IntegrationConnection).where(
            IntegrationConnection.user_id == user_id,
            IntegrationConnection.workspace_id == workspace_id,
            IntegrationConnection.provider == provider,
        )
    )


def ensure_connection(
    db: Session,
    *,
    user_id: str,
    workspace_id: str,
    provider: str,
    method: str = "native_api",
) -> IntegrationConnection:
    """Create a disconnected connection row if one does not already exist."""
    connection = get_connection(
        db, user_id=user_id, workspace_id=workspace_id, provider=provider
    )
    if connection is not None:
        return connection

    connection = IntegrationConnection(
        user_id=user_id,
        workspace_id=workspace_id,
        provider=provider,
        method=method,
        status="disconnected",
    )
    db.add(connection)
    db.commit()
    db.refresh(connection)
    return connection


def store_tokens(
    db: Session,
    connection: IntegrationConnection,
    *,
    access_token: str | None = None,
    refresh_token: str | None = None,
    token_expires_at: int | None = None,
    scopes: Iterable[str] | None = None,
    account_identifier: str | None = None,
) -> None:
    """Encrypt and persist tokens. Caller passes raw tokens only in memory."""
    if access_token is not None:
        connection.encrypted_access_token = encrypt_api_key(access_token)
    if refresh_token is not None:
        connection.encrypted_refresh_token = encrypt_api_key(refresh_token)
    if token_expires_at is not None:
        connection.token_expires_at = token_expires_at
    if scopes is not None:
        connection.scopes = _scope_json(scopes)
    if account_identifier is not None:
        connection.account_identifier = account_identifier
    connection.status = "active"
    connection.updated_at = utc_now_ms()
    db.commit()
    db.refresh(connection)


def read_tokens(connection: IntegrationConnection) -> dict:
    """Server-only token lookup. Never expose this dict to a response."""
    return {
        "access_token": (
            decrypt_api_key(connection.encrypted_access_token)
            if connection.encrypted_access_token
            else None
        ),
        "refresh_token": (
            decrypt_api_key(connection.encrypted_refresh_token)
            if connection.encrypted_refresh_token
            else None
        ),
        "expires_at": connection.token_expires_at,
        "scopes": json.loads(connection.scopes) if connection.scopes else [],
    }


def mark_needs_reauth(db: Session, connection: IntegrationConnection) -> None:
    connection.status = "needs_reauth"
    connection.updated_at = utc_now_ms()
    db.commit()


def disconnect(db: Session, connection: IntegrationConnection) -> None:
    """Clear stored credentials. Audit history is written by the route."""
    connection.encrypted_access_token = None
    connection.encrypted_refresh_token = None
    connection.token_expires_at = None
    connection.scopes = None
    connection.account_identifier = None
    connection.status = "disconnected"
    connection.updated_at = utc_now_ms()
    db.commit()

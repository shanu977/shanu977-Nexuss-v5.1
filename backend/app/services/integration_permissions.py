"""Shared Permission and Approval guard for Nexuss Lab tools.

Every tool execution must pass through :func:`check_tool_access`. There is no
provider-specific permission path. Ownership is always ``user_id`` +
``workspace_id``; a caller never supplies another user's identity.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import IntegrationConnection, IntegrationExecution, User
from .tool_registry import PermissionLevel, ToolDefinition

_WORKSPACE_RE = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


class IntegrationPermissionError(Exception):
    """Permission/validation failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str, status_code: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def validate_workspace(workspace_id: str | None) -> str:
    if not workspace_id or not _WORKSPACE_RE.match(workspace_id):
        raise IntegrationPermissionError(
            "INVALID_WORKSPACE", "Invalid workspace context", 400
        )
    return workspace_id


def check_tool_access(
    db: Session,
    user: User,
    workspace_id: str,
    tool: ToolDefinition,
    *,
    require_connection: bool = False,
) -> IntegrationConnection | None:
    """Validate workspace, tool state, role and optional connection ownership."""
    validate_workspace(workspace_id)

    if not tool.enabled:
        raise IntegrationPermissionError("TOOL_DISABLED", "Tool is disabled", 404)

    if tool.permission_level == PermissionLevel.RESTRICTED and user.role != "admin":
        raise IntegrationPermissionError(
            "ADMIN_REQUIRED", "This tool requires an administrator", 403
        )

    connection = db.scalar(
        select(IntegrationConnection).where(
            IntegrationConnection.user_id == user.id,
            IntegrationConnection.workspace_id == workspace_id,
            IntegrationConnection.provider == tool.provider,
        )
    )

    if require_connection:
        if connection is None or connection.status != "active":
            raise IntegrationPermissionError(
                "CONNECTION_REQUIRED",
                "No active connection for this provider and workspace",
                409,
            )
        if tool.method != connection.method:
            raise IntegrationPermissionError(
                "METHOD_MISMATCH",
                "Tool method does not match the connection method",
                409,
            )

    return connection


def ensure_execution_owner(
    execution: IntegrationExecution | None,
    user: User,
    workspace_id: str,
) -> IntegrationExecution:
    """Prevent one user/workspace from acting on another's execution."""
    validate_workspace(workspace_id)
    if execution is None:
        raise IntegrationPermissionError(
            "EXECUTION_NOT_FOUND", "Execution not found", 404
        )
    if execution.user_id != user.id or execution.workspace_id != workspace_id:
        raise IntegrationPermissionError(
            "NOT_OWNER", "Execution does not belong to this workspace", 404
        )
    return execution


def ensure_approval_allowed(user: User, tool: ToolDefinition) -> None:
    """Approval may be granted only by an authorized user for the tool level."""
    if tool.permission_level in (
        PermissionLevel.CONSEQUENTIAL,
        PermissionLevel.RESTRICTED,
    ) and user.role != "admin":
        raise IntegrationPermissionError(
            "APPROVAL_ADMIN_REQUIRED",
            "This approval requires an administrator",
            403,
        )

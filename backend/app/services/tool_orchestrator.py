"""Shared Tool Orchestrator for Nexuss Lab.

Single flow for both Native API Plugins and MCP-discovered tools:

registry lookup -> workspace/user validation -> input validation -> permission
check -> approval lifecycle -> shared Execution Engine -> safe audit/history.

Provider-specific adapters are registered as handlers; they never bypass this
module.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import IntegrationExecution, User
from ..models.models import utc_now_ms
from .audit_service import add_integration_action
from .execution_engine import ExecutionContext, execute_tool
from .integration_permissions import (
    IntegrationPermissionError,
    check_tool_access,
    ensure_approval_allowed,
    ensure_execution_owner,
    validate_workspace,
)
from .key_crypto import decrypt_api_key, encrypt_api_key
from .tool_registry import ToolDefinition, ToolRegistryError, registry


def _registered_tool(tool_id: str) -> ToolDefinition:
    try:
        return registry.require(tool_id)
    except ToolRegistryError as exc:
        raise IntegrationPermissionError("TOOL_NOT_FOUND", str(exc), 404)


def _validate_input(tool: ToolDefinition, raw_input: Any) -> dict[str, Any]:
    schema = tool.input_schema
    if raw_input is None:
        raw_input = {}
    if isinstance(schema, dict):
        if not isinstance(raw_input, dict):
            raise IntegrationPermissionError("INVALID_INPUT", "Input must be an object", 400)
        return dict(raw_input)
    if isinstance(schema, type) and issubclass(schema, BaseModel):
        try:
            return schema.model_validate(raw_input).model_dump()
        except ValidationError:
            raise IntegrationPermissionError("INVALID_INPUT", "Invalid tool input", 400)
    raise IntegrationPermissionError("TOOL_SCHEMA_INVALID", "Tool schema is invalid", 500)


def _safe_input_metadata(tool_id: str, validated: dict[str, Any]) -> tuple[str, dict]:
    canonical = json.dumps(validated, sort_keys=True, default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    metadata = {
        "tool_id": tool_id,
        "keys": sorted(str(k) for k in validated.keys()),
        "value_types": {str(k): type(v).__name__ for k, v in validated.items()},
        "input_hash": digest,
    }
    return f"{tool_id}:{digest}", metadata


def _dispatch(
    db: Session,
    execution: IntegrationExecution,
    user: User,
    ip_address: str | None,
) -> IntegrationExecution:
    tool = _registered_tool(execution.tool_id)
    execution.status = "running"
    execution.updated_at = utc_now_ms()
    db.commit()

    try:
        validated = json.loads(decrypt_api_key(execution.encrypted_input or ""))
    except (ValueError, TypeError):
        execution.status = "failed"
        execution.error_code = "DECRYPT_FAILED"
        execution.error_detail = None
        execution.updated_at = utc_now_ms()
        add_integration_action(
            db,
            user,
            "integration.execution_failed",
            target_type="integration_execution",
            target_id=execution.id,
            details={"tool_id": execution.tool_id, "error_code": "DECRYPT_FAILED"},
            ip_address=ip_address,
        )
        db.commit()
        return execution

    ctx = ExecutionContext(
        db=db,
        user_id=execution.user_id or user.id,
        workspace_id=execution.workspace_id,
        tool=tool,
        execution_id=execution.id,
    )
    ok, output_metadata, error_code, error_detail = execute_tool(ctx, validated)

    execution.status = "succeeded" if ok else "failed"
    execution.output_metadata = json.dumps(output_metadata) if output_metadata else None
    execution.error_code = error_code
    execution.error_detail = error_detail
    execution.updated_at = utc_now_ms()

    add_integration_action(
        db,
        user,
        "integration.execution_succeeded" if ok else "integration.execution_failed",
        target_type="integration_execution",
        target_id=execution.id,
        details={
            "tool_id": execution.tool_id,
            "provider": execution.provider,
            "status": execution.status,
            "error_code": error_code,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(execution)
    return execution


def request_execution(
    db: Session,
    user: User,
    workspace_id: str,
    tool_id: str,
    raw_input: Any,
    *,
    idempotency_key: str | None = None,
    ip_address: str | None = None,
) -> IntegrationExecution:
    """Resolve, validate, authorize and create/execute a tool call."""
    validate_workspace(workspace_id)
    tool = _registered_tool(tool_id)

    check_tool_access(
        db, user, workspace_id, tool, require_connection=tool.requires_connection
    )
    validated = _validate_input(tool, raw_input)
    derived_key, metadata = _safe_input_metadata(tool_id, validated)
    final_key = idempotency_key or derived_key
    if len(final_key) > 200:
        raise IntegrationPermissionError("INVALID_IDEMPOTENCY_KEY", "Key too long", 400)

    existing = db.scalar(
        select(IntegrationExecution).where(
            IntegrationExecution.user_id == user.id,
            IntegrationExecution.workspace_id == workspace_id,
            IntegrationExecution.idempotency_key == final_key,
        )
    )
    if existing is not None:
        return existing

    needs_approval = tool.approval_required
    execution = IntegrationExecution(
        user_id=user.id,
        workspace_id=workspace_id,
        provider=tool.provider,
        tool_id=tool.tool_id,
        method=tool.method.value,
        status="pending_approval" if needs_approval else "pending",
        approval_status="pending" if needs_approval else "not_required",
        idempotency_key=final_key,
        input_metadata=json.dumps(metadata),
        encrypted_input=encrypt_api_key(json.dumps(validated, default=str)),
    )
    db.add(execution)
    add_integration_action(
        db,
        user,
        "integration.execution_requested",
        target_type="integration_execution",
        target_id=execution.id,
        details={
            "tool_id": tool.tool_id,
            "provider": tool.provider,
            "method": tool.method.value,
            "approval_required": needs_approval,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(execution)

    if not needs_approval:
        return _dispatch(db, execution, user, ip_address)
    return execution


def approve_execution(
    db: Session,
    user: User,
    workspace_id: str,
    execution_id: str,
    *,
    ip_address: str | None = None,
) -> IntegrationExecution:
    execution = ensure_execution_owner(
        db.scalar(
            select(IntegrationExecution).where(IntegrationExecution.id == execution_id)
        ),
        user,
        workspace_id,
    )
    tool = _registered_tool(execution.tool_id)
    check_tool_access(db, user, workspace_id, tool)
    ensure_approval_allowed(user, tool)

    if execution.approval_status == "rejected":
        raise IntegrationPermissionError("ALREADY_REJECTED", "Execution was rejected", 409)
    if execution.status in ("running", "succeeded", "failed"):
        return execution

    execution.approval_status = "approved"
    execution.approved_by = user.id
    execution.approved_at = utc_now_ms()
    execution.status = "pending"
    execution.updated_at = utc_now_ms()
    add_integration_action(
        db,
        user,
        "integration.execution_approved",
        target_type="integration_execution",
        target_id=execution.id,
        details={"tool_id": execution.tool_id, "decision": "approved"},
        ip_address=ip_address,
    )
    db.commit()
    return _dispatch(db, execution, user, ip_address)


def reject_execution(
    db: Session,
    user: User,
    workspace_id: str,
    execution_id: str,
    *,
    ip_address: str | None = None,
) -> IntegrationExecution:
    execution = ensure_execution_owner(
        db.scalar(
            select(IntegrationExecution).where(IntegrationExecution.id == execution_id)
        ),
        user,
        workspace_id,
    )
    tool = _registered_tool(execution.tool_id)
    check_tool_access(db, user, workspace_id, tool)

    if execution.status in ("running", "succeeded", "failed"):
        raise IntegrationPermissionError("ALREADY_EXECUTED", "Execution already ran", 409)

    execution.approval_status = "rejected"
    execution.status = "rejected"
    execution.updated_at = utc_now_ms()
    add_integration_action(
        db,
        user,
        "integration.execution_rejected",
        target_type="integration_execution",
        target_id=execution.id,
        details={"tool_id": execution.tool_id, "decision": "rejected"},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(execution)
    return execution


def get_execution(
    db: Session, user: User, workspace_id: str, execution_id: str
) -> IntegrationExecution:
    execution = db.scalar(
        select(IntegrationExecution).where(IntegrationExecution.id == execution_id)
    )
    return ensure_execution_owner(execution, user, workspace_id)


def list_executions(
    db: Session, user: User, workspace_id: str, page: int, page_size: int
) -> tuple[list[IntegrationExecution], int]:
    validate_workspace(workspace_id)
    conditions = (
        IntegrationExecution.user_id == user.id,
        IntegrationExecution.workspace_id == workspace_id,
    )
    total = db.scalar(
        select(func.count()).select_from(IntegrationExecution).where(*conditions)
    ) or 0
    rows = list(
        db.scalars(
            select(IntegrationExecution)
            .where(*conditions)
            .order_by(IntegrationExecution.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return rows, total

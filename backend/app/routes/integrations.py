"""Shared Nexuss Lab integration endpoints (Phase A).

These routes expose only the shared foundation: tool discovery, execution,
approval decisions, execution history and connection status. No provider tools
or provider OAuth flows are registered here.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import IntegrationConnection, User
from ..schemas.integration import (
    ConnectionListOut,
    ConnectionOut,
    DecisionOut,
    DecisionRequest,
    ExecutionListOut,
    ExecutionOut,
    ExecutionRequest,
    ToolListOut,
    ToolOut,
)
from ..services.audit_service import client_ip, record_integration_action
from ..services.integration_permissions import IntegrationPermissionError
from ..services.integration_tokens import disconnect as disconnect_connection
from ..services.tool_orchestrator import (
    approve_execution,
    get_execution,
    list_executions,
    reject_execution,
    request_execution,
)
from ..services.tool_registry import registry
from .deps import get_current_user

router = APIRouter(prefix="/integrations", tags=["integrations"])


def _as_error(exc: IntegrationPermissionError) -> HTTPException:
    return HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message},
    )


@router.get("/tools", response_model=ToolListOut)
def list_tools(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    user: User = Depends(get_current_user),
) -> ToolListOut:
    """Discover tools available to this user/workspace from the one registry."""
    try:
        tools = registry.list(enabled_only=True)
        return ToolListOut(tools=[ToolOut(**tool.to_dict()) for tool in tools])
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.post("/executions", response_model=ExecutionOut)
def create_execution(
    payload: ExecutionRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExecutionOut:
    """Request a tool execution. Consequential tools wait for approval."""
    try:
        execution = request_execution(
            db,
            user,
            payload.workspace_id,
            payload.tool_id,
            payload.input,
            idempotency_key=payload.idempotency_key,
            ip_address=client_ip(request),
        )
        return ExecutionOut.model_validate(execution)
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.get("/executions", response_model=ExecutionListOut)
def list_tool_executions(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExecutionListOut:
    try:
        rows, total = list_executions(db, user, workspace_id, page, page_size)
        return ExecutionListOut(
            items=[ExecutionOut.model_validate(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.get("/executions/{execution_id}", response_model=ExecutionOut)
def read_execution(
    execution_id: str,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExecutionOut:
    try:
        return ExecutionOut.model_validate(
            get_execution(db, user, workspace_id, execution_id)
        )
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.post("/executions/{execution_id}/approve", response_model=DecisionOut)
def approve(
    execution_id: str,
    payload: DecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DecisionOut:
    try:
        execution = approve_execution(
            db,
            user,
            payload.workspace_id,
            execution_id,
            ip_address=client_ip(request),
        )
        return DecisionOut(
            decision="approved", execution=ExecutionOut.model_validate(execution)
        )
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.post("/executions/{execution_id}/reject", response_model=DecisionOut)
def reject(
    execution_id: str,
    payload: DecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DecisionOut:
    try:
        execution = reject_execution(
            db,
            user,
            payload.workspace_id,
            execution_id,
            ip_address=client_ip(request),
        )
        return DecisionOut(
            decision="rejected", execution=ExecutionOut.model_validate(execution)
        )
    except IntegrationPermissionError as exc:
        raise _as_error(exc)


@router.get("/connections", response_model=ConnectionListOut)
def list_connections(
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionListOut:
    """List connection metadata only. Tokens are never serialized."""
    rows = list(
        db.scalars(
            select(IntegrationConnection).where(
                IntegrationConnection.user_id == user.id,
                IntegrationConnection.workspace_id == workspace_id,
            )
        )
    )
    return ConnectionListOut(
        connections=[ConnectionOut.model_validate(row) for row in rows]
    )


@router.delete("/connections/{provider}", response_model=ConnectionOut)
def disconnect(
    provider: str,
    request: Request,
    workspace_id: str = Query("default", min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ConnectionOut:
    connection = db.scalar(
        select(IntegrationConnection).where(
            IntegrationConnection.user_id == user.id,
            IntegrationConnection.workspace_id == workspace_id,
            IntegrationConnection.provider == provider,
        )
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    disconnect_connection(db, connection)
    record_integration_action(
        db,
        user,
        "integration.connection_disconnected",
        target_type="integration_connection",
        target_id=connection.id,
        details={"provider": provider, "workspace_id": workspace_id},
        ip_address=client_ip(request),
    )
    db.refresh(connection)
    return ConnectionOut.model_validate(connection)

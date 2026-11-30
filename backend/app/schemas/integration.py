"""API schemas for the shared Nexuss Lab integration foundation.

No schema exposes encrypted credentials, decrypted tokens, or raw tool
input/output content.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ToolOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tool_id: str
    provider: str
    name: str
    description: str
    input_schema: dict[str, Any]
    output_contract: dict[str, Any]
    permission_level: str
    read_write: str
    approval_required: bool
    enabled: bool
    owner: str
    method: str
    scopes: list[str]
    requires_connection: bool


class ToolListOut(BaseModel):
    tools: list[ToolOut]


class ExecutionRequest(BaseModel):
    tool_id: str = Field(min_length=3, max_length=120)
    workspace_id: str = Field(default="default", min_length=1, max_length=100)
    input: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=200)


class DecisionRequest(BaseModel):
    workspace_id: str = Field(default="default", min_length=1, max_length=100)


class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    provider: str
    tool_id: str
    method: str
    status: str
    approval_status: str
    idempotency_key: str | None
    input_metadata: str | None
    output_metadata: str | None
    error_code: str | None
    error_detail: str | None
    approved_by: str | None
    approved_at: int | None
    created_at: int
    updated_at: int


class ExecutionListOut(BaseModel):
    items: list[ExecutionOut]
    total: int
    page: int
    page_size: int


class ConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider: str
    method: str
    status: str
    workspace_id: str
    account_identifier: str | None
    token_expires_at: int | None
    scopes: str | None
    created_at: int
    updated_at: int


class ConnectionListOut(BaseModel):
    connections: list[ConnectionOut]


class DecisionOut(BaseModel):
    decision: Literal["approved", "rejected"]
    execution: ExecutionOut


class OAuthStartOut(BaseModel):
    """Safe response for the OAuth start endpoint. No state/token is returned."""

    authorization_url: str
    state_expires_in: int


class GoogleDriveConnectionStatus(BaseModel):
    status: str
    account_identifier: str | None
    token_expires_at: int | None
    scopes: list[str]
    method: str


class GoogleDriveStatusOut(BaseModel):
    provider: str
    method: str
    native_rest_allowed: bool
    mcp_required_from: str
    billing_enforcement_from: str
    required_access_after_enforcement: str
    deferred_features: list[str]
    configured: bool
    configuration_error: str | None
    scopes: list[str]
    connection: GoogleDriveConnectionStatus | None


class GoogleSheetsStatusOut(GoogleDriveStatusOut):
    """Same safe policy/connection shape with a Sheets provider value."""


class GmailStatusOut(GoogleDriveStatusOut):
    """Same safe policy/connection shape with a Gmail provider value."""


class OutlookStatusOut(GoogleDriveStatusOut):
    """Microsoft Graph policy/connection shape for the Outlook provider."""

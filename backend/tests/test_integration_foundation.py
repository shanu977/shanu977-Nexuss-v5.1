"""Phase A tests for the shared Nexuss Lab integration foundation.

These tests use only registered in-process test handlers. No provider tools,
OAuth flows, credentials or live external API calls are involved.
"""

import json
from collections import defaultdict

import pytest
from pydantic import BaseModel, Field

from app.models import AuditLog, IntegrationConnection, IntegrationExecution, User
from app.services.integration_tokens import (
    ensure_connection,
    read_tokens,
    store_tokens,
)
from app.services.tool_registry import (
    IntegrationMethod,
    PermissionLevel,
    ReadWrite,
    ToolDefinition,
    registry,
)
from tests.admin_helpers import get_user_id, make_admin
from tests.conftest import auth_headers
from tests.conftest_helpers import TestingSessionLocal


class EchoInput(BaseModel):
    value: str = Field(min_length=1, max_length=40)


_calls = defaultdict(int)


def _echo(ctx, value: str):
    _calls["echo"] += 1
    return {"echo": value}


def _write(ctx, value: str):
    _calls["write"] += 1
    return {"written": value}


def _fail(ctx, value: str):
    _calls["fail"] += 1
    raise RuntimeError("boom")


@pytest.fixture(autouse=True)
def register_test_tools():
    _calls.clear()
    registry.clear()
    tools = [
        ToolDefinition(
            tool_id="foundation_read_echo",
            provider="lab_test",
            name="Read echo",
            description="Test read tool",
            input_schema=EchoInput,
            output_contract={"echo": "string"},
            permission_level=PermissionLevel.READ,
            read_write=ReadWrite.READ,
            approval_required=False,
            handler=_echo,
        ),
        ToolDefinition(
            tool_id="foundation_write_echo",
            provider="lab_test",
            name="Write echo",
            description="Test approval-required write tool",
            input_schema=EchoInput,
            output_contract={"written": "string"},
            permission_level=PermissionLevel.WRITE,
            read_write=ReadWrite.WRITE,
            approval_required=True,
            handler=_write,
        ),
        ToolDefinition(
            tool_id="foundation_fail_echo",
            provider="lab_test",
            name="Failing echo",
            description="Test error handling",
            input_schema=EchoInput,
            output_contract={"error": "string"},
            permission_level=PermissionLevel.READ,
            read_write=ReadWrite.READ,
            approval_required=False,
            handler=_fail,
        ),
        ToolDefinition(
            tool_id="foundation_mcp_echo",
            provider="lab_test",
            name="MCP echo",
            description="Test MCP-discovered tool using the shared engine",
            input_schema=EchoInput,
            output_contract={"echo": "string"},
            permission_level=PermissionLevel.READ,
            read_write=ReadWrite.READ,
            approval_required=False,
            handler=_echo,
            method=IntegrationMethod.MCP,
        ),
        ToolDefinition(
            tool_id="foundation_restricted_echo",
            provider="lab_test",
            name="Restricted echo",
            description="Test restricted role enforcement",
            input_schema=EchoInput,
            output_contract={"echo": "string"},
            permission_level=PermissionLevel.RESTRICTED,
            read_write=ReadWrite.READ,
            approval_required=False,
            handler=_echo,
        ),
    ]
    for tool in tools:
        registry.register(tool)
    yield
    registry.clear()


def _audit_rows(action=None):
    db = TestingSessionLocal()
    try:
        q = db.query(AuditLog).order_by(AuditLog.created_at)
        if action is not None:
            q = q.filter(AuditLog.action == action)
        return q.all()
    finally:
        db.close()


def test_tool_discovery_and_shared_mcp_flow(client):
    headers = auth_headers(client)
    res = client.get("/integrations/tools", headers=headers)
    assert res.status_code == 200, res.text
    tools = {t["tool_id"]: t for t in res.json()["tools"]}
    assert "foundation_read_echo" in tools
    assert "foundation_mcp_echo" in tools
    assert tools["foundation_mcp_echo"]["method"] == "mcp"
    assert "value" in tools["foundation_mcp_echo"]["input_schema"]["properties"]
    assert tools["foundation_read_echo"]["approval_required"] is False
    assert tools["foundation_write_echo"]["approval_required"] is True

    execute = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_mcp_echo",
            "workspace_id": "default",
            "input": {"value": "mcp-value"},
        },
    )
    assert execute.status_code == 200, execute.text
    body = execute.json()
    assert body["status"] == "succeeded"
    assert body["approval_status"] == "not_required"
    assert json.loads(body["output_metadata"])["keys"] == ["echo"]
    assert _calls["echo"] == 1


def test_input_schema_validation_and_execution_status(client):
    headers = auth_headers(client)
    invalid = client.post(
        "/integrations/executions",
        headers=headers,
        json={"tool_id": "foundation_read_echo", "input": {}},
    )
    assert invalid.status_code == 400
    assert invalid.json()["detail"]["code"] == "INVALID_INPUT"

    valid = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_read_echo",
            "input": {"value": "hello"},
            "idempotency_key": "validation-test",
        },
    )
    assert valid.status_code == 200, valid.text
    execution_id = valid.json()["id"]
    assert valid.json()["status"] == "succeeded"

    detail = client.get(
        f"/integrations/executions/{execution_id}", headers=headers
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == execution_id

    listing = client.get("/integrations/executions", headers=headers)
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["status"] == "succeeded"


def test_duplicate_execution_is_prevented(client):
    headers = auth_headers(client)
    payload = {
        "tool_id": "foundation_read_echo",
        "input": {"value": "same"},
        "idempotency_key": "duplicate-key",
    }
    first = client.post("/integrations/executions", headers=headers, json=payload)
    second = client.post("/integrations/executions", headers=headers, json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert _calls["echo"] == 1
    listing = client.get("/integrations/executions", headers=headers)
    assert listing.json()["total"] == 1


def test_approval_required_execution_and_safe_audit(client):
    headers = auth_headers(client)
    created = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_write_echo",
            "input": {"value": "sensitive-write-value"},
            "idempotency_key": "approval-test",
        },
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "pending_approval"
    assert body["approval_status"] == "pending"
    assert _calls["write"] == 0

    approved = client.post(
        f"/integrations/executions/{body['id']}/approve",
        headers=headers,
        json={"workspace_id": "default"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["execution"]["status"] == "succeeded"
    assert approved.json()["execution"]["approval_status"] == "approved"
    assert _calls["write"] == 1

    audit_rows = _audit_rows()
    actions = [r.action for r in audit_rows]
    details_payload = json.dumps([r.details for r in audit_rows])
    assert "integration.execution_requested" in actions
    assert "integration.execution_approved" in actions
    assert "integration.execution_succeeded" in actions
    assert "sensitive-write-value" not in details_payload


def test_rejection_prevents_execution(client):
    headers = auth_headers(client)
    created = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_write_echo",
            "input": {"value": "reject-me"},
            "idempotency_key": "reject-test",
        },
    )
    assert created.status_code == 200, created.text
    execution_id = created.json()["id"]

    rejected = client.post(
        f"/integrations/executions/{execution_id}/reject",
        headers=headers,
        json={"workspace_id": "default"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["execution"]["status"] == "rejected"
    assert rejected.json()["execution"]["approval_status"] == "rejected"
    assert _calls["write"] == 0

    approved_after_reject = client.post(
        f"/integrations/executions/{execution_id}/approve",
        headers=headers,
        json={"workspace_id": "default"},
    )
    assert approved_after_reject.status_code == 409
    assert _calls["write"] == 0


def test_restricted_tool_requires_admin(client):
    headers = auth_headers(client)
    forbidden = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_restricted_echo",
            "input": {"value": "restricted"},
            "idempotency_key": "restricted-user",
        },
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"]["code"] == "ADMIN_REQUIRED"
    assert _calls["echo"] == 0

    make_admin(client, headers)
    allowed = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_restricted_echo",
            "input": {"value": "restricted"},
            "idempotency_key": "restricted-admin",
        },
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["status"] == "succeeded"


def test_workspace_isolation_and_unauthorized_execution(client):
    headers_a = auth_headers(client)
    headers_b = {"Authorization": "Bearer test-mock-token-userb"}

    created = client.post(
        "/integrations/executions",
        headers=headers_a,
        json={
            "tool_id": "foundation_read_echo",
            "workspace_id": "alpha",
            "input": {"value": "a-only"},
            "idempotency_key": "alpha-key",
        },
    )
    assert created.status_code == 200, created.text
    execution_id = created.json()["id"]

    owner_read = client.get(
        f"/integrations/executions/{execution_id}?workspace_id=alpha",
        headers=headers_a,
    )
    assert owner_read.status_code == 200, owner_read.text

    other_read = client.get(
        f"/integrations/executions/{execution_id}?workspace_id=alpha",
        headers=headers_b,
    )
    assert other_read.status_code == 404

    other_list = client.get(
        "/integrations/executions?workspace_id=alpha", headers=headers_b
    )
    assert other_list.status_code == 200
    assert other_list.json()["total"] == 0

    unknown = client.post(
        "/integrations/executions",
        headers=headers_a,
        json={"tool_id": "does_not_exist", "input": {"value": "x"}},
    )
    assert unknown.status_code == 404
    assert unknown.json()["detail"]["code"] == "TOOL_NOT_FOUND"

    registry.set_enabled("foundation_read_echo", False)
    disabled = client.post(
        "/integrations/executions",
        headers=headers_a,
        json={"tool_id": "foundation_read_echo", "input": {"value": "x"}},
    )
    assert disabled.status_code == 404
    assert disabled.json()["detail"]["code"] == "TOOL_DISABLED"


def test_error_handling_is_sanitized_and_audited(client):
    headers = auth_headers(client)
    failed = client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": "foundation_fail_echo",
            "input": {"value": "boom-value"},
            "idempotency_key": "fail-test",
        },
    )
    assert failed.status_code == 200, failed.text
    body = failed.json()
    assert body["status"] == "failed"
    assert body["error_code"] == "RuntimeError"
    assert body["error_detail"] is None
    assert "boom" not in json.dumps(body)
    assert len(_audit_rows("integration.execution_failed")) == 1


def test_credentials_are_encrypted_and_never_exposed(client):
    headers = auth_headers(client)
    assert client.get("/integrations/tools", headers=headers).status_code == 200
    user_id = get_user_id("test@example.com")

    db = TestingSessionLocal()
    try:
        connection = ensure_connection(
            db,
            user_id=user_id,
            workspace_id="default",
            provider="lab_test",
        )
        store_tokens(
            db,
            connection,
            access_token="super-secret-access-token",
            refresh_token="super-secret-refresh-token",
            scopes=["read_test"],
            account_identifier="lab-test-account",
        )
        db.refresh(connection)
        assert connection.encrypted_access_token != "super-secret-access-token"
        assert "super-secret-access-token" not in (connection.encrypted_access_token or "")
        assert "super-secret-refresh-token" not in (connection.encrypted_refresh_token or "")
        assert read_tokens(connection)["access_token"] == "super-secret-access-token"
    finally:
        db.close()

    listed = client.get("/integrations/connections", headers=headers)
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    assert "encrypted_access_token" not in payload["connections"][0]
    assert "super-secret" not in listed.text
    assert payload["connections"][0]["status"] == "active"


def test_disconnect_clears_credentials_and_is_audited(client):
    headers = auth_headers(client)
    assert client.get("/integrations/tools", headers=headers).status_code == 200
    user_id = get_user_id("test@example.com")

    db = TestingSessionLocal()
    try:
        connection = ensure_connection(
            db, user_id=user_id, workspace_id="default", provider="lab_test"
        )
        store_tokens(
            db, connection, access_token="token-to-clear", scopes=["read_test"]
        )
        connection_id = connection.id
    finally:
        db.close()

    removed = client.delete("/integrations/connections/lab_test", headers=headers)
    assert removed.status_code == 200, removed.text
    assert removed.json()["status"] == "disconnected"

    db = TestingSessionLocal()
    try:
        connection = db.query(IntegrationConnection).filter_by(id=connection_id).one()
        assert connection.encrypted_access_token is None
        assert connection.encrypted_refresh_token is None
        assert connection.scopes is None
    finally:
        db.close()

    assert len(_audit_rows("integration.connection_disconnected")) == 1


def test_shared_execution_history_uses_one_table(client):
    headers = auth_headers(client)
    for tool_id, key in (
        ("foundation_read_echo", "native-history"),
        ("foundation_mcp_echo", "mcp-history"),
    ):
        res = client.post(
            "/integrations/executions",
            headers=headers,
            json={
                "tool_id": tool_id,
                "input": {"value": "shared"},
                "idempotency_key": key,
            },
        )
        assert res.status_code == 200, res.text

    db = TestingSessionLocal()
    try:
        rows = db.query(IntegrationExecution).order_by(IntegrationExecution.created_at).all()
        assert len(rows) == 2
        assert {row.method for row in rows} == {"native_api", "mcp"}
        assert {row.provider for row in rows} == {"lab_test"}
    finally:
        db.close()

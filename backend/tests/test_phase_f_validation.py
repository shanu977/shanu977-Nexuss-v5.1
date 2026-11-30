"""Phase F cross-provider validation for the Education integration stack.

This suite verifies architecture invariants that span all four approved
providers: startup registration, one shared registry/engine path, provider and
workspace isolation, and shared approval/history handling. It is test-only and
never contacts Google or Microsoft: write tools are intentionally left pending
approval and any accidental network call is turned into a hard failure.
"""

from __future__ import annotations

import asyncio
import json

import pytest
from pydantic import BaseModel

from app import main
from app.models import AuditLog, IntegrationConnection, IntegrationExecution
from app.services import gmail, google_drive, google_sheets, outlook
from app.services.integration_tokens import ensure_connection, read_tokens, store_tokens
from app.services.tool_registry import PermissionLevel, registry
from app.models.models import utc_now_ms
from tests.admin_helpers import get_user_id, make_admin
from tests.conftest import auth_headers
from tests.conftest_helpers import TestingSessionLocal

PROVIDERS = (
    google_drive.PROVIDER,
    google_sheets.PROVIDER,
    gmail.PROVIDER,
    outlook.PROVIDER,
)

STATUS_PATHS = {
    google_drive.PROVIDER: "/integrations/google-drive",
    google_sheets.PROVIDER: "/integrations/google-sheets",
    gmail.PROVIDER: "/integrations/gmail",
    outlook.PROVIDER: "/integrations/outlook",
}

WRITE_INPUTS = {
    "google_drive.create_file": {"name": "phase-f-check.txt"},
    "google_sheets.append_rows": {
        "spreadsheet_id": "phase-f-sheet",
        "range": "Sheet1!A1:B2",
        "values": [["SENSITIVE_PHASE_F_CELL", 1]],
    },
    "gmail.create_draft": {
        "to": ["student@example.com"],
        "subject": "SENSITIVE_PHASE_F_SUBJECT",
        "body_text": "SENSITIVE_PHASE_F_BODY",
    },
    "outlook.create_draft": {
        "to": ["student@example.com"],
        "subject": "SENSITIVE_PHASE_F_SUBJECT",
        "body_text": "SENSITIVE_PHASE_F_BODY",
    },
}

_FORBIDDEN_TOOL_WORDS = ("delete", "trash", "share", "calendar", "contact")


@pytest.fixture(autouse=True)
def fresh_shared_registry():
    registry.clear()
    yield
    registry.clear()


def _run_startup_registration() -> None:
    """Run the real application lifespan without live DB background work.

    ``PYTEST_CURRENT_TEST`` is set by pytest, so ``main.lifespan`` skips DB
    health checks and background loops but still runs the deterministic tool
    registration block under validation.
    """

    async def _once() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(_once())


def _expected_tool_ids() -> set[str]:
    return {
        tool.tool_id
        for definitions in (
            google_drive.drive_tool_definitions(),
            google_sheets.sheets_tool_definitions(),
            gmail.gmail_tool_definitions(),
            outlook.outlook_tool_definitions(),
        )
        for tool in definitions
    }


def _connect(user_id: str, workspace_id: str, provider: str) -> None:
    scopes = {
        google_drive.PROVIDER: google_drive.DEFAULT_SCOPES,
        google_sheets.PROVIDER: google_sheets.DEFAULT_SCOPES,
        gmail.PROVIDER: gmail.DEFAULT_SCOPES,
        outlook.PROVIDER: outlook.DEFAULT_SCOPES,
    }[provider]
    db = TestingSessionLocal()
    try:
        connection = ensure_connection(
            db,
            user_id=user_id,
            workspace_id=workspace_id,
            provider=provider,
            method="native_api",
        )
        store_tokens(
            db,
            connection,
            access_token=f"{provider}-phase-f-access",
            refresh_token=f"{provider}-phase-f-refresh",
            token_expires_at=utc_now_ms() + 3_600_000,
            scopes=scopes,
            account_identifier=f"{provider}@example.com",
        )
    finally:
        db.close()


def test_startup_registers_all_four_providers_deterministically():
    _run_startup_registration()
    first = [tool.tool_id for tool in registry.list()]

    _run_startup_registration()
    second = [tool.tool_id for tool in registry.list()]

    expected = _expected_tool_ids()
    assert first == second
    assert len(first) == len(set(first))
    assert set(first) == expected


def test_all_provider_tools_use_one_shared_registry_with_safe_metadata():
    _run_startup_registration()
    tools = registry.list()

    assert {tool.provider for tool in tools} == set(PROVIDERS)
    assert len(tools) == len(_expected_tool_ids())
    for tool in tools:
        assert tool.tool_id.startswith(f"{tool.provider}.")
        assert tool.method.value == "native_api"
        assert tool.owner.startswith("phase_")
        assert tool.enabled is True
        assert tool.requires_connection is True
        assert tool.scopes
        assert tool.permission_level in {
            PermissionLevel.READ,
            PermissionLevel.WRITE,
            PermissionLevel.CONSEQUENTIAL,
        }
        assert tool.approval_required == (tool.permission_level != PermissionLevel.READ)
        assert isinstance(tool.input_schema, type)
        assert issubclass(tool.input_schema, BaseModel)
        assert not any(word in tool.tool_id for word in _FORBIDDEN_TOOL_WORDS)


def test_connections_are_isolated_by_provider_user_and_workspace(client):
    headers = auth_headers(client)
    make_admin(client, headers)
    user_id = get_user_id("test@example.com")
    for provider in PROVIDERS:
        _connect(user_id, "default", provider)
        _connect("other-user", "team-a", provider)

    listed = client.get(
        "/integrations/connections?workspace_id=default", headers=headers
    )
    assert listed.status_code == 200, listed.text
    assert {row["provider"] for row in listed.json()["connections"]} == set(PROVIDERS)

    for provider, prefix in STATUS_PATHS.items():
        own = client.get(
            f"{prefix}/status?workspace_id=default", headers=headers
        )
        assert own.status_code == 200, own.text
        assert own.json()["connection"]["status"] == "active"

        other_workspace = client.get(
            f"{prefix}/status?workspace_id=team-a", headers=headers
        )
        assert other_workspace.status_code == 200, other_workspace.text
        assert other_workspace.json()["connection"] is None

    disconnected = client.delete(
        "/integrations/connections/gmail?workspace_id=default", headers=headers
    )
    assert disconnected.status_code == 200, disconnected.text
    assert disconnected.json()["provider"] == gmail.PROVIDER
    assert disconnected.json()["status"] == "disconnected"

    db = TestingSessionLocal()
    try:
        rows = {
            row.provider: row
            for row in db.query(IntegrationConnection).where(
                IntegrationConnection.user_id == user_id,
                IntegrationConnection.workspace_id == "default",
            )
        }
        assert set(rows) == set(PROVIDERS)
        assert read_tokens(rows[gmail.PROVIDER])["access_token"] is None
        for provider in PROVIDERS:
            if provider != gmail.PROVIDER:
                assert rows[provider].status == "active"
                assert (
                    read_tokens(rows[provider])["access_token"]
                    == f"{provider}-phase-f-access"
                )
    finally:
        db.close()


def test_cross_provider_writes_share_approval_rejection_and_history(
    client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    user_id = get_user_id("test@example.com")
    for provider in PROVIDERS:
        _connect(user_id, "default", provider)

    def _no_network(*args, **kwargs):
        raise AssertionError("Unexpected provider network call before approval")

    # Google plugins dispatch through the shared Drive transport; Outlook has
    # its own. Both must stay untouched until an approval has been granted.
    monkeypatch.setattr(google_drive, "_http_client", _no_network)
    monkeypatch.setattr(outlook, "_http_client", _no_network)

    created_ids: dict[str, str] = {}
    for tool_id, tool_input in WRITE_INPUTS.items():
        response = client.post(
            "/integrations/executions",
            headers=headers,
            json={
                "tool_id": tool_id,
                "workspace_id": "default",
                "input": tool_input,
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "pending_approval"
        assert body["approval_status"] == "pending"
        assert body["method"] == "native_api"
        assert body["tool_id"] == tool_id
        created_ids[tool_id] = body["id"]

    history = client.get(
        "/integrations/executions?workspace_id=default&page_size=100",
        headers=headers,
    )
    assert history.status_code == 200, history.text
    history_rows = {
        row["tool_id"]: row
        for row in history.json()["items"]
        if row["tool_id"] in WRITE_INPUTS
    }
    assert set(history_rows) == set(WRITE_INPUTS)
    assert "SENSITIVE_PHASE_F_SUBJECT" not in history.text
    assert "SENSITIVE_PHASE_F_BODY" not in history.text
    assert "SENSITIVE_PHASE_F_CELL" not in history.text

    for tool_id, execution_id in created_ids.items():
        rejected = client.post(
            f"/integrations/executions/{execution_id}/reject",
            headers=headers,
            json={"workspace_id": "default"},
        )
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["decision"] == "rejected"
        assert rejected.json()["execution"]["status"] == "rejected"

    db = TestingSessionLocal()
    try:
        executions = (
            db.query(IntegrationExecution)
            .where(IntegrationExecution.user_id == user_id)
            .all()
        )
        assert len(executions) == len(WRITE_INPUTS)
        assert all(row.status == "rejected" for row in executions)
        assert {row.provider for row in executions} == set(PROVIDERS)
        metadata_text = json.dumps(
            [row.input_metadata or "" for row in executions]
        )
        for secret in (
            "SENSITIVE_PHASE_F_SUBJECT",
            "SENSITIVE_PHASE_F_BODY",
            "SENSITIVE_PHASE_F_CELL",
        ):
            assert secret not in metadata_text
        decisions = (
            db.query(AuditLog)
            .filter(AuditLog.action == "integration.execution_rejected")
            .count()
        )
        assert decisions == len(WRITE_INPUTS)
    finally:
        db.close()

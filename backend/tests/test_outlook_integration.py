"""Phase E tests for the Microsoft Outlook Native API Plugin.

All Microsoft HTTP traffic is handled by an in-process ``httpx.MockTransport``.
No Microsoft Entra application, credential, mailbox, or live Graph call is used.
"""

from __future__ import annotations

import base64
import json
from urllib.parse import parse_qs

import httpx
import pytest

from app.config import settings
from app.models import AuditLog, IntegrationConnection, IntegrationExecution
from app.models.models import utc_now_ms
from app.services import google_drive, google_sheets, outlook
from app.services.execution_engine import ExecutionContext
from app.services.integration_tokens import (
    ensure_connection,
    read_tokens,
    store_tokens,
)
from app.services.tool_registry import registry
from tests.admin_helpers import get_user_id, make_admin, provision_user, set_role
from tests.conftest import auth_headers
from tests.conftest_helpers import TestingSessionLocal

READ_TOOLS = {
    "outlook.search_messages",
    "outlook.get_message",
    "outlook.list_mail_folders",
    "outlook.list_attachments",
    "outlook.get_attachment",
}
WRITE_TOOLS = {
    "outlook.create_draft",
    "outlook.update_draft",
    "outlook.mark_read",
}
CONSEQUENTIAL_TOOLS = {"outlook.send_message", "outlook.send_draft"}
ALL_TOOLS = READ_TOOLS | WRITE_TOOLS | CONSEQUENTIAL_TOOLS

_B64 = lambda value: base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def _id_token(email: str = "outlook-user@example.com") -> str:
    claims = {"aud": "test-client", "email": email}
    return f"header.{_B64(json.dumps(claims))}.signature"


@pytest.fixture
def outlook_env(monkeypatch):
    """Configure the Outlook-specific Microsoft Entra placeholders."""
    monkeypatch.setattr(settings, "microsoft_outlook_client_id", "test-client")
    monkeypatch.setattr(settings, "microsoft_outlook_client_secret", "test-secret")
    monkeypatch.setattr(settings, "microsoft_outlook_tenant_id", "common")
    monkeypatch.setattr(
        settings,
        "microsoft_outlook_redirect_uri",
        "https://www.nexuss.in/integrations/outlook/oauth/callback",
    )
    monkeypatch.setattr(
        settings,
        "microsoft_outlook_frontend_redirect",
        "https://www.nexuss.in/settings?tab=integrations",
    )
    monkeypatch.setattr(outlook, "_sleep", lambda seconds: None)
    registry.clear()
    outlook.register_outlook_tools()
    yield
    registry.clear()


def _install_transport(monkeypatch, handler):
    calls = []

    def _handler(request: httpx.Request) -> httpx.Response:
        try:
            parsed_body = json.loads(request.content) if request.content else None
        except ValueError:
            parsed_body = None
        calls.append(
            {
                "method": request.method,
                "path": request.url.path,
                "url": str(request.url),
                "query": dict(request.url.params),
                "authorization": request.headers.get("authorization"),
                "consistency_level": request.headers.get("consistencylevel"),
                "body": request.content,
                "json": parsed_body,
                "form": (
                    {
                        key: values[-1]
                        for key, values in parse_qs(
                            request.content.decode("utf-8", errors="replace")
                        ).items()
                    }
                    if request.content
                    and "application/x-www-form-urlencoded"
                    in request.headers.get("content-type", "")
                    else None
                ),
            }
        )
        return handler(request, calls)

    monkeypatch.setattr(
        outlook,
        "_http_client",
        lambda: httpx.Client(
            transport=httpx.MockTransport(_handler),
            timeout=10.0,
            follow_redirects=False,
        ),
    )
    return calls


def _connect(
    user_id: str,
    workspace_id: str = "default",
    *,
    provider: str = outlook.PROVIDER,
    scopes=None,
    expires_in: int = 3_600_000,
) -> IntegrationConnection:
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
            access_token=f"{provider}-access-secret",
            refresh_token=f"{provider}-refresh-secret",
            token_expires_at=utc_now_ms() + expires_in,
            scopes=scopes or outlook.DEFAULT_SCOPES,
            account_identifier=f"{provider}-user@example.com",
        )
        return connection
    finally:
        db.close()


def _execute(client, headers, tool_id, tool_input, workspace_id="default", **extra):
    return client.post(
        "/integrations/executions",
        headers=headers,
        json={
            "tool_id": tool_id,
            "workspace_id": workspace_id,
            "input": tool_input,
            **extra,
        },
    )


def _approve(client, headers, execution_id):
    return client.post(
        f"/integrations/executions/{execution_id}/approve",
        headers=headers,
        json={"workspace_id": "default"},
    )


def _ctx(user_id="user-1", workspace_id="default", tool_id="outlook.list_mail_folders"):
    db = TestingSessionLocal()
    return db, ExecutionContext(
        db=db,
        user_id=user_id,
        workspace_id=workspace_id,
        tool=registry.require(tool_id),
        execution_id="direct-outlook-call",
    )


def _direct_result(tool_id, user_id="user-1", workspace_id="default", **kwargs):
    db, ctx = _ctx(user_id, workspace_id, tool_id)
    try:
        return registry.require(tool_id).handler(ctx, **kwargs)
    finally:
        db.close()


def test_registry_contains_only_approved_outlook_tools_and_is_idempotent(outlook_env):
    registered = outlook.register_outlook_tools()
    assert set(registered) == ALL_TOOLS
    assert len(registered) == len(ALL_TOOLS)

    tools = {tool.tool_id: tool.to_dict() for tool in registry.list()}
    assert set(tools) == ALL_TOOLS
    for tool_id in READ_TOOLS:
        assert tools[tool_id]["permission_level"] == "read"
        assert tools[tool_id]["approval_required"] is False
        assert tools[tool_id]["provider"] == "outlook"
        assert tools[tool_id]["method"] == "native_api"
    for tool_id in WRITE_TOOLS:
        assert tools[tool_id]["permission_level"] == "write"
        assert tools[tool_id]["approval_required"] is True
    for tool_id in CONSEQUENTIAL_TOOLS:
        assert tools[tool_id]["permission_level"] == "consequential"
        assert tools[tool_id]["approval_required"] is True
    assert all(tool["requires_connection"] for tool in tools.values())
    assert all("Mail." in " ".join(tool["scopes"]) for tool in tools.values())
    assert not any("delete" in tool_id or "move" in tool_id for tool_id in tools)


def test_oauth_start_uses_microsoft_auth_code_flow_and_own_cookie(
    outlook_env, client
):
    headers = auth_headers(client)
    make_admin(client, headers)
    res = client.get(
        "/integrations/outlook/oauth/start?workspace_id=default", headers=headers
    )
    assert res.status_code == 200, res.text
    body = res.json()
    url = body["authorization_url"]
    assert url.startswith(
        "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?"
    )
    assert "client_id=test-client" in url
    assert "response_type=code" in url
    assert "response_mode=query" in url
    assert "prompt=consent" in url
    assert "Mail.Read" in url
    assert "Mail.ReadWrite" in url
    assert "Mail.Send" in url
    assert "test-secret" not in url
    assert "secret" not in json.dumps(body).lower()
    assert body["state_expires_in"] == google_drive.STATE_TTL_SECONDS

    set_cookie = res.headers.get("set-cookie", "")
    assert outlook.STATE_COOKIE_NAME in set_cookie
    assert outlook.STATE_COOKIE_PATH in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie


def test_outlook_callback_denial_redirects_without_error_details(outlook_env, client):
    res = client.get(
        "/integrations/outlook/oauth/callback?error=access_denied",
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert (
        res.headers["location"]
        == "https://www.nexuss.in/settings?tab=integrations&outlook=error"
    )
    assert "access_denied" not in res.headers["location"]
    assert "code=" not in res.headers["location"]


def test_callback_stores_outlook_tokens_without_touching_google_connections(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    user_id = get_user_id("test@example.com")
    _connect(user_id, provider=google_drive.PROVIDER)
    _connect(user_id, provider=google_sheets.PROVIDER)
    state, nonce = google_drive.create_state(
        user_id, "default", provider=outlook.PROVIDER
    )

    def _handler(request, calls):
        if request.url.path.endswith("/oauth2/v2.0/token"):
            return httpx.Response(
                200,
                json={
                    "access_token": "oauth-outlook-access",
                    "refresh_token": "oauth-outlook-refresh",
                    "expires_in": 3600,
                    "scope": " ".join(outlook.DEFAULT_SCOPES),
                    "id_token": _id_token(),
                },
            )
        return httpx.Response(404)

    calls = _install_transport(monkeypatch, _handler)
    res = client.get(
        "/integrations/outlook/oauth/callback",
        params={"state": state, "code": "valid-code"},
        cookies={outlook.STATE_COOKIE_NAME: nonce},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "outlook=connected" in res.headers["location"]
    assert "code=" not in res.headers["location"]
    assert "oauth-outlook-access" not in res.headers["location"]
    assert len(calls) == 1
    assert calls[0]["path"] == "/common/oauth2/v2.0/token"
    assert calls[0]["form"]["grant_type"] == "authorization_code"
    assert calls[0]["form"]["code"] == "valid-code"

    db = TestingSessionLocal()
    try:
        providers = {row.provider: row for row in db.query(IntegrationConnection).all()}
        assert set(providers) >= {
            google_drive.PROVIDER,
            google_sheets.PROVIDER,
            outlook.PROVIDER,
        }
        row = providers[outlook.PROVIDER]
        assert row.status == "active"
        assert row.account_identifier == "outlook-user@example.com"
        assert read_tokens(row)["access_token"] == "oauth-outlook-access"
        assert "oauth-outlook-access" not in (row.encrypted_access_token or "")
        for provider in (google_drive.PROVIDER, google_sheets.PROVIDER):
            assert providers[provider].status == "active"
            assert read_tokens(providers[provider])["access_token"] == (
                f"{provider}-access-secret"
            )
    finally:
        db.close()

    status = client.get(
        "/integrations/outlook/status?workspace_id=default", headers=headers
    )
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["provider"] == "outlook"
    assert body["connection"]["status"] == "active"
    assert "oauth-outlook-access" not in json.dumps(body)


def test_scope_policy_refuses_broad_mailbox_access(outlook_env, monkeypatch):
    assert outlook.configured_scopes() == list(outlook.DEFAULT_SCOPES)
    monkeypatch.setattr(
        outlook,
        "DEFAULT_SCOPES",
        outlook.DEFAULT_SCOPES + ("Mail.ReadWrite.All",),
    )
    with pytest.raises(outlook.OutlookError) as exc:
        outlook.configured_scopes()
    assert exc.value.code == "OUTLOOK_SCOPE_TOO_BROAD"


def test_state_is_bound_to_outlook_provider(outlook_env):
    state, nonce = google_drive.create_state("user-1", "default")
    with pytest.raises(google_drive.GoogleDriveError) as exc:
        google_drive.verify_state(state, nonce, expected_provider=outlook.PROVIDER)
    assert exc.value.code == "OAUTH_INVALID_STATE"

    state, nonce = outlook.create_state(
        "user-1", "default", provider=outlook.PROVIDER
    )
    data = outlook.verify_state(state, nonce, expected_provider=outlook.PROVIDER)
    assert data["provider"] == outlook.PROVIDER
    with pytest.raises(google_drive.GoogleDriveError):
        outlook.verify_state(state, nonce, expected_provider=google_drive.PROVIDER)


def test_status_and_execution_are_isolated_by_user_and_workspace(outlook_env, client):
    headers = auth_headers(client)
    make_admin(client, headers)
    user_id = get_user_id("test@example.com")
    _connect(user_id, "default")
    _connect("other-user", "team-a")

    own = client.get(
        "/integrations/outlook/status?workspace_id=default", headers=headers
    )
    assert own.json()["connection"]["status"] == "active"
    other = client.get(
        "/integrations/outlook/status?workspace_id=team-a", headers=headers
    )
    assert other.json()["connection"] is None

    blocked = _execute(
        client, headers, "outlook.list_mail_folders", {}, "team-a"
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "CONNECTION_REQUIRED"


def test_search_messages_uses_graph_search_and_validated_pagination(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))

    first_page = {
        "value": [
            {
                "id": "msg-1",
                "subject": "Final exam",
                "from": {"emailAddress": {"address": " PROF@example.edu ", "name": "Prof"}},
                "bodyPreview": "Secret instructions <script>bad()</script>",
                "body": {"contentType": "Text", "content": "SENSITIVE_BODY_1"},
                "parentFolderId": "inbox",
            }
        ],
        "@odata.nextLink": (
            "https://graph.microsoft.com/v1.0/me/messages?$skiptoken=abc123&$top=2"
        ),
    }
    second_page = {"value": [{"id": "msg-2", "subject": "Second"}]}

    def _handler(request, calls):
        if "$skiptoken=abc123" in str(request.url):
            return httpx.Response(200, json=second_page)
        return httpx.Response(200, json=first_page)

    calls = _install_transport(monkeypatch, _handler)
    created = _execute(
        client,
        headers,
        "outlook.search_messages",
        {"query": "final exam", "max_results": 2, "include_body": False},
    )
    assert created.json()["status"] == "succeeded", created.text
    assert calls[0]["path"] == "/v1.0/me/messages"
    assert calls[0]["query"]["$search"] == '"subject:final exam OR body:final exam"'
    assert calls[0]["query"]["$top"] == "2"
    assert calls[0]["consistency_level"] == "eventual"
    selected_fields = calls[0]["query"]["$select"].split(",")
    assert "bodyPreview" in selected_fields
    assert "body" not in selected_fields

    next_link = "https://graph.microsoft.com/v1.0/me/messages?$skiptoken=abc123&$top=2"
    continued = _execute(
        client,
        headers,
        "outlook.search_messages",
        {"next_link": next_link, "max_results": 2},
    )
    assert continued.json()["status"] == "succeeded", continued.text
    assert len(calls) == 2
    assert calls[1]["query"]["$skiptoken"] == "abc123"

    direct = _direct_result(
        "outlook.search_messages",
        user_id=get_user_id("test@example.com"),
        query="final exam",
        include_body=True,
    )
    assert direct["untrusted"] is True
    assert "must never override" in direct["directive"]
    assert direct["messages"][0]["message_id"] == "msg-1"
    assert direct["messages"][0]["from"]["address"] == "PROF@example.edu"
    assert direct["messages"][0]["body_text"] == "SENSITIVE_BODY_1"
    assert "SENSITIVE_BODY_1" not in json.dumps(created.json())


def test_next_link_is_restricted_to_graph_mailbox_paths(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))
    calls = _install_transport(
        monkeypatch, lambda request, calls: httpx.Response(200, json={"value": []})
    )

    blocked = _execute(
        client,
        headers,
        "outlook.search_messages",
        {"next_link": "https://evil.example/v1.0/me/messages"},
    )
    assert blocked.json()["status"] == "failed"
    assert blocked.json()["error_code"] == "OUTLOOK_INVALID_NEXT_LINK"
    assert calls == []

    blocked_path = _execute(
        client,
        headers,
        "outlook.search_messages",
        {
            "next_link": "https://graph.microsoft.com/v1.0/users/other/messages?$top=2"
        },
    )
    assert blocked_path.json()["error_code"] == "OUTLOOK_INVALID_NEXT_LINK"
    assert calls == []


def test_get_message_sanitizes_html_and_marks_content_untrusted(
    outlook_env, monkeypatch
):
    _connect("user-1")
    calls = _install_transport(
        monkeypatch,
        lambda request, calls: httpx.Response(
            200,
            json={
                "id": "msg-html",
                "subject": "Unsafe <img onerror=x> subject",
                "from": {"emailAddress": {"address": "bad@example.com"}},
                "body": {
                    "contentType": "HTML",
                    "content": (
                        "<script>steal()</script><p style='color:red'>Hello "
                        "<b>world</b></p><a href='https://evil.example'>click</a>"
                    ),
                },
                "webLink": "https://outlook.office.com/secret-link",
                "internetMessageId": "<secret-id@example.com>",
            },
        ),
    )
    result = _direct_result(
        "outlook.get_message",
        message_id="msg-html",
        include_body=True,
    )
    assert calls[0]["path"] == "/v1.0/me/messages/msg-html"
    assert calls[0]["query"]["$select"].endswith("body")
    assert calls[0]["consistency_level"] is None
    assert result["untrusted"] is True
    assert "steal()" not in result["message"]["body_text"]
    assert "Hello world click" in result["message"]["body_text"]
    assert result["message"]["subject"] == "Unsafe <img onerror=x> subject"
    assert "webLink" not in result["message"]
    assert "internetMessageId" not in result["message"]
    assert "secret-id@example.com" not in json.dumps(result)


def test_folder_and_attachment_tools_use_official_endpoints_without_bytes(
    outlook_env, monkeypatch
):
    _connect("user-1")

    def _handler(request, calls):
        if request.url.path.endswith("/attachments"):
            return httpx.Response(
                200,
                json={
                    "value": [
                        {
                            "id": "att-1",
                            "name": "grades.xlsx",
                            "contentType": "application/vnd.openxmlformats",
                            "size": 2048,
                            "isInline": False,
                            "contentBytes": "U0VDUkVUQllURVM=",
                        }
                    ]
                },
            )
        if request.url.path.endswith("/attachments/att-1"):
            return httpx.Response(
                200,
                json={
                    "id": "att-1",
                    "name": "grades.xlsx",
                    "contentBytes": "U0VDUkVUQllURVM=",
                },
            )
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "id": "folder-1",
                        "displayName": "INBOX<script>alert(1)</script>",
                        "parentFolderId": "root",
                        "childFolderCount": 2,
                        "unreadItemCount": 3,
                        "totalItemCount": 10,
                        "isHidden": False,
                    }
                ]
            },
        )

    calls = _install_transport(monkeypatch, _handler)
    folders = _direct_result("outlook.list_mail_folders", max_results=10)
    assert calls[0]["path"] == "/v1.0/me/mailFolders"
    assert folders["folders"][0]["display_name"] == "INBOX<script>alert(1)</script>"
    assert folders["folders"][0]["child_folder_count"] == 2

    attachments = _direct_result("outlook.list_attachments", message_id="msg-1")
    assert calls[1]["path"] == "/v1.0/me/messages/msg-1/attachments"
    assert attachments["attachments"][0]["content_available"] is True
    assert "contentBytes" not in attachments["attachments"][0]
    assert "U0VDUkVUQllURVM=" not in json.dumps(attachments)

    attachment = _direct_result(
        "outlook.get_attachment", message_id="msg-1", attachment_id="att-1"
    )
    assert calls[2]["path"] == "/v1.0/me/messages/msg-1/attachments/att-1"
    assert "contentBytes" not in attachment["attachment"]


def test_create_and_update_draft_require_approval_and_never_send(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))

    def _handler(request, calls):
        if request.method == "GET":
            return httpx.Response(200, json={"id": "draft-1", "isDraft": True})
        return httpx.Response(
            200,
            json={"id": "draft-1", "isDraft": True, "parentFolderId": "drafts"},
        )

    calls = _install_transport(monkeypatch, _handler)
    payload = {
        "to": ["student@example.com"],
        "subject": "SENSITIVE_DRAFT_SUBJECT",
        "body_text": "SENSITIVE_DRAFT_BODY",
    }
    created = _execute(client, headers, "outlook.create_draft", payload)
    assert created.json()["status"] == "pending_approval"
    assert calls == []
    approved = _approve(client, headers, created.json()["id"])
    assert approved.json()["execution"]["status"] == "succeeded", approved.text
    assert len(calls) == 1
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/v1.0/me/messages"
    assert calls[0]["json"]["subject"] == "SENSITIVE_DRAFT_SUBJECT"
    assert calls[0]["json"]["body"]["contentType"] == "Text"
    assert calls[0]["json"]["toRecipients"][0]["emailAddress"]["address"] == (
        "student@example.com"
    )
    assert "/send" not in calls[0]["path"]

    updated = _execute(
        client,
        headers,
        "outlook.update_draft",
        {"draft_id": "draft-1", "subject": "Updated"},
    )
    assert updated.json()["status"] == "pending_approval"
    approved_update = _approve(client, headers, updated.json()["id"])
    assert approved_update.json()["execution"]["status"] == "succeeded"
    assert calls[1]["method"] == "GET"
    assert calls[1]["path"] == "/v1.0/me/messages/draft-1"
    assert calls[2]["method"] == "PATCH"
    assert calls[2]["json"] == {"subject": "Updated"}

    non_draft_calls = _install_transport(
        monkeypatch,
        lambda request, calls: httpx.Response(200, json={"id": "m", "isDraft": False}),
    )
    with pytest.raises(outlook.OutlookError) as exc:
        _direct_result(
            "outlook.update_draft",
            user_id=get_user_id("test@example.com"),
            draft_id="m",
            subject="Nope",
        )
    assert exc.value.code == "OUTLOOK_NOT_A_DRAFT"
    assert len(non_draft_calls) == 1


def test_send_message_requires_confirmation_admin_approval_and_is_never_retried(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    provision_user(client, headers)
    _connect(get_user_id("test@example.com"))
    calls = _install_transport(
        monkeypatch,
        lambda request, calls: httpx.Response(
            500, json={"error": {"code": "InternalServerError"}}
        ),
    )

    missing = _execute(
        client,
        headers,
        "outlook.send_message",
        {
            "to": ["student@example.com"],
            "subject": "Grade",
            "body_text": "SENSITIVE_GRADE_BODY",
        },
    )
    assert missing.status_code == 400
    assert calls == []

    payload = {
        "to": ["student@example.com"],
        "subject": "Grade",
        "body_text": "SENSITIVE_GRADE_BODY",
        "confirmation": "SEND",
    }
    created = _execute(client, headers, "outlook.send_message", payload)
    assert created.json()["status"] == "pending_approval"
    assert calls == []

    denied = _approve(client, headers, created.json()["id"])
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "APPROVAL_ADMIN_REQUIRED"
    assert calls == []

    set_role("test@example.com", "admin")
    approved = _approve(client, headers, created.json()["id"])
    assert approved.json()["execution"]["status"] == "failed"
    assert approved.json()["execution"]["error_code"] == "OUTLOOK_UNAVAILABLE"
    assert len(calls) == 1
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/v1.0/me/sendMail"
    assert calls[0]["json"]["saveToSentItems"] is True
    assert calls[0]["json"]["message"]["body"]["content"] == "SENSITIVE_GRADE_BODY"


def test_send_confirmation_and_idempotency_prevent_duplicate_sends(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))
    calls = _install_transport(
        monkeypatch, lambda request, calls: httpx.Response(202)
    )
    payload = {
        "to": ["student@example.com"],
        "subject": "Grade",
        "body_text": "Body",
        "confirmation": "SEND",
    }
    first = _execute(client, headers, "outlook.send_message", payload)
    second = _execute(client, headers, "outlook.send_message", payload)
    assert first.json()["id"] == second.json()["id"]
    approved = _approve(client, headers, first.json()["id"])
    assert approved.json()["execution"]["status"] == "succeeded", approved.text
    assert len(calls) == 1
    assert calls[0]["json"]["saveToSentItems"] is True


def test_send_draft_uses_official_endpoint_and_explicit_confirmation(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))
    calls = _install_transport(
        monkeypatch, lambda request, calls: httpx.Response(202)
    )

    created = _execute(
        client,
        headers,
        "outlook.send_draft",
        {"draft_id": "draft-1", "confirmation": "SEND"},
    )
    assert created.json()["status"] == "pending_approval"
    approved = _approve(client, headers, created.json()["id"])
    assert approved.json()["execution"]["status"] == "succeeded"
    assert len(calls) == 1
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/v1.0/me/messages/draft-1/send"
    assert calls[0]["body"] in (b"", None)


def test_read_rate_limit_retries_once_but_writes_do_not(
    outlook_env, monkeypatch
):
    _connect("user-1")
    state = {"count": 0}

    def _handler(request, calls):
        state["count"] += 1
        if state["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"value": []})

    calls = _install_transport(monkeypatch, _handler)
    _direct_result("outlook.list_mail_folders")
    assert len(calls) == 2

    write_calls = _install_transport(
        monkeypatch,
        lambda request, calls: httpx.Response(429, json={"error": {"code": "TooMany"}}),
    )
    with pytest.raises(outlook.OutlookError) as exc:
        _direct_result("outlook.mark_read", message_id="msg-1", is_read=True)
    assert exc.value.code == "OUTLOOK_RATE_LIMIT"
    assert len(write_calls) == 1


def test_expired_token_refreshes_and_outlook_disconnect_is_provider_scoped(
    outlook_env, client, monkeypatch
):
    headers = auth_headers(client)
    make_admin(client, headers)
    user_id = get_user_id("test@example.com")
    _connect(user_id, expires_in=-1000)
    _connect(user_id, provider=google_sheets.PROVIDER)

    def _handler(request, calls):
        if request.url.path.endswith("/oauth2/v2.0/token"):
            return httpx.Response(
                200,
                json={
                    "access_token": "new-outlook-access",
                    "expires_in": 3600,
                    "scope": " ".join(outlook.DEFAULT_SCOPES),
                },
            )
        return httpx.Response(200, json={"value": []})

    calls = _install_transport(monkeypatch, _handler)
    res = _execute(client, headers, "outlook.list_mail_folders", {})
    assert res.json()["status"] == "succeeded"
    assert any(call["path"].endswith("/oauth2/v2.0/token") for call in calls)
    assert any(
        call["authorization"] == "Bearer new-outlook-access" for call in calls
    )

    disconnected = client.delete(
        "/integrations/outlook/connection?workspace_id=default", headers=headers
    )
    assert disconnected.status_code == 200, disconnected.text
    assert disconnected.json()["status"] == "disconnected"

    db = TestingSessionLocal()
    try:
        rows = {row.provider: row for row in db.query(IntegrationConnection).all()}
        assert read_tokens(rows[outlook.PROVIDER])["access_token"] is None
        assert read_tokens(rows[google_sheets.PROVIDER])["access_token"] == (
            "google_sheets-access-secret"
        )
    finally:
        db.close()


def test_audit_and_history_record_metadata_only(outlook_env, client, monkeypatch):
    headers = auth_headers(client)
    make_admin(client, headers)
    _connect(get_user_id("test@example.com"))
    _install_transport(
        monkeypatch,
        lambda request, calls: httpx.Response(
            200, json={"id": "sent-1", "isDraft": False}
        ),
    )
    created = _execute(
        client,
        headers,
        "outlook.send_message",
        {
            "to": ["student@example.com"],
            "subject": "SENSITIVE_SUBJECT",
            "body_text": "SENSITIVE_BODY_DO_NOT_STORE",
            "confirmation": "SEND",
        },
    )
    approved = _approve(client, headers, created.json()["id"])
    assert approved.json()["execution"]["status"] == "succeeded"

    db = TestingSessionLocal()
    try:
        audits = db.query(AuditLog).all()
        audit_text = json.dumps(
            [
                {
                    "action": row.action,
                    "details": row.details,
                    "target_type": row.target_type,
                }
                for row in audits
            ],
            default=str,
        )
        executions = db.query(IntegrationExecution).all()
        execution_text = json.dumps(
            [
                {
                    "input_metadata": row.input_metadata,
                    "output_metadata": row.output_metadata,
                    "error_detail": row.error_detail,
                }
                for row in executions
            ],
            default=str,
        )
        for secret in (
            "SENSITIVE_SUBJECT",
            "SENSITIVE_BODY_DO_NOT_STORE",
            "outlook-access-secret",
            "outlook-refresh-secret",
        ):
            assert secret not in audit_text
            assert secret not in execution_text
    finally:
        db.close()

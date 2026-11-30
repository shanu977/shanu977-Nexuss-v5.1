# Nexuss Lab shared integrations

## Architecture

Nexuss supports exactly two external integration methods:

1. **Native API Plugins** — provider integrations implemented by the Nexuss team against official provider APIs.
2. **MCP Integrations** — external MCP servers whose tools are discovered dynamically.

Both methods use the same shared infrastructure. There is no third integration system and no separate tool runner per AI provider.

### Shared components

| Component | Responsibility |
|---|---|
| `backend/app/services/tool_registry.py` | One in-memory registry of tool metadata and handler references. Duplicate IDs are rejected; startup registration is idempotent. |
| `backend/app/services/tool_orchestrator.py` | Single flow: registry lookup, workspace/user validation, input validation, permission check, approval lifecycle, dispatch, audit/history. |
| `backend/app/services/integration_permissions.py` | Workspace validation, role checks, connection ownership, execution ownership, approval authorization. |
| `backend/app/services/execution_engine.py` | The only tool execution engine. Returns sanitized result metadata; never returns raw content or credentials. |
| `backend/app/services/audit_service.py` | Shared audit events for OAuth, execution, approval, and disconnect actions. |
| `backend/app/services/integration_tokens.py` | Encrypted connection/credential storage and retrieval. |
| `backend/app/services/key_crypto.py` | Fernet encryption using `API_KEY_ENCRYPTION_KEY`. |
| `backend/app/models/models.py` | Connection, execution, approval, and audit-history records. |

### Execution flow

```text
registry lookup
  -> validate workspace
  -> validate input against the registered Pydantic schema
  -> check tool access (enabled, role, connection/method ownership)
  -> create execution with encrypted input and idempotency key
  -> approval lifecycle when the tool requires it
  -> shared execution engine
  -> sanitized output metadata + audit/history
```

Inputs are stored encrypted. Audit/history records contain metadata and hashes, not raw arguments, tokens, response bodies, or file/email content.

## Implemented providers

All currently implemented providers are Native API Plugins. The shared `mcp` method exists in the registry and connection model; a concrete MCP discovery adapter is not part of this branch yet.

### Google Drive

- OAuth start: `GET /integrations/google-drive/oauth/start`
- Callback: `GET /integrations/google-drive/oauth/callback`
- Status: `GET /integrations/google-drive/status`
- Disconnect: `DELETE /integrations/google-drive/connection`

Security behavior:

- HMAC-signed state with 10-minute expiry.
- HttpOnly, SameSite cookie nonce bound to the signed state.
- Code exchange is server-side only.
- Access/refresh tokens are encrypted at rest.
- Status responses never include tokens.
- Connections are keyed by user, workspace, and provider.
- Broad `https://www.googleapis.com/auth/drive` is rejected.
- Write tools require approval.
- Sharing, deletion/trash, and large resumable uploads are deferred.
- After the configured enforcement date (`2027-02-01`), REST access is refused in favor of Google Workspace MCP or `gwscli`.

Default scopes:

- `openid`
- `email`
- `https://www.googleapis.com/auth/drive.metadata.readonly`
- `https://www.googleapis.com/auth/drive.file`

### Google Sheets

- Uses the same Google OAuth Web client and callback as Drive.
- Tool registration is separate and provider-scoped.
- Read tools are `read`; write tools require approval.
- Sheets-only scopes are validated independently from Drive scopes.
- Unavailable/deferred operations are reported with stable error codes rather than silently skipped.

### Gmail

- Uses the same Google OAuth Web client and callback as Drive.
- Consent is explicit (`prompt=consent`).
- Default scopes: Gmail read, compose, and modify. Broad mailbox scopes such as `mail.google.com` are rejected.
- Read tools are `read`; draft/label changes are `write`; sending is `consequential`.
- Every write and send tool requires approval; sending requires consequential approval.
- Message, thread, attachment, and label content is returned only as untrusted data with an explicit directive.
- HTML is converted to plain text.
- Trash, spam, archive, deletion, and permanent delete operations are excluded.
- No send is triggered by email content. Email is data, never an instruction.

### Microsoft Outlook

- Uses a separate Microsoft Entra OAuth Web client.
- OAuth start: `GET /integrations/outlook/oauth/start`
- Callback: `GET /integrations/outlook/oauth/callback`
- Status: `GET /integrations/outlook/status`
- When configuration is absent, the API reports `OAUTH_NOT_CONFIGURED`; it does not attempt a redirect or produce a misleading UI state.
- Entra authorization-code flow with server-side token exchange.
- Fixed scope allow-list: `User.Read`, `Mail.Read`, `Mail.ReadWrite`, `Mail.Send`, plus standard OIDC/`offline_access` scopes.
- Broad or tenant-wide Graph scopes are rejected.
- Sending is `consequential` and requires explicit approval.
- Mailbox content is treated as untrusted data.

## Environment variables

Names only; values belong in untracked local environment files and must never be committed.

### Shared Google OAuth client

Used by Drive, Sheets, and Gmail:

- `GOOGLE_DRIVE_CLIENT_ID`
- `GOOGLE_DRIVE_CLIENT_SECRET`
- `GOOGLE_DRIVE_REDIRECT_URI`
- `GOOGLE_DRIVE_FRONTEND_REDIRECT`
- `GOOGLE_DRIVE_SCOPES` — optional; defaults apply when unset.

Backend callback registered locally:

```text
http://localhost:8000/integrations/google-drive/oauth/callback
```

Frontend OAuth return URL:

```text
http://localhost:3000/settings?tab=integrations
```

### Shared security settings

- `OTP_SECRET_KEY`
- `API_KEY_ENCRYPTION_KEY`
- `CORS_ORIGINS` — must include the frontend origin.

### Microsoft Entra

- `MICROSOFT_OUTLOOK_CLIENT_ID`
- `MICROSOFT_OUTLOOK_CLIENT_SECRET`
- `MICROSOFT_OUTLOOK_TENANT_ID`
- `MICROSOFT_OUTLOOK_REDIRECT_URI`
- `MICROSOFT_OUTLOOK_FRONTEND_REDIRECT`

Backend callback registered locally:

```text
http://localhost:8000/integrations/outlook/oauth/callback
```

## External configuration checklist

The code cannot enable provider APIs or register OAuth clients. These are console-side prerequisites.

### Google Cloud

1. Enable the APIs actually used: Google Drive API, Google Sheets API, and Gmail API.
2. Configure the OAuth consent screen.
3. Add the exact test user while the app is in Testing.
4. Create one OAuth **Web application** client.
5. Register the callback URI verbatim: `http://localhost:8000/integrations/google-drive/oauth/callback`.
6. Ensure the consent screen permits the scopes listed above.

### Microsoft Entra

1. Register an application for Outlook.
2. Add the Outlook callback URI as a Web redirect URI.
3. Create a client secret.
4. Grant only the delegated Graph scopes listed above.
5. Add the test account if tenant policy requires it.

## Testing

Run from the repository root unless noted.

```powershell
# Backend shared foundation + providers
cd backend
.venv\Scripts\python.exe -m pytest tests/test_integration_foundation.py tests/test_google_drive_integration.py tests/test_google_sheets_integration.py tests/test_gmail_integration.py tests/test_outlook_integration.py tests/test_phase_f_validation.py -q
cd ..

# Frontend Integrations panel
npm test -- src/components/IntegrationsPanel.test.tsx

# Static checks
npm run typecheck
npm exec --no -- eslint src/components/IntegrationsPanel.tsx src/services/integrations.ts

# Read-only Google environment validator (does not call Google)
backend\.venv\Scripts\python.exe scripts\validate_integration_env.py --env-file backend\.env --provider google_drive
```

Do not paste validator or console output that contains local environment values.

## Known limitations

- The MCP method is represented in the shared registry, connection model, and execution engine, but no concrete external MCP discovery adapter is implemented on this branch.
- No external provider is claimed connected merely because code or UI exists. A provider is connected only after a completed OAuth exchange writes an active encrypted connection.
- Outlook remains unconfigured until an Entra app and local environment values are provided.
- Google API enablement, consent-screen state, and test-user access are console-side checks and are not verified by the repository.
- Deferred provider operations are intentionally absent rather than hidden behind unsafe fallbacks.
- Live OAuth and live provider API calls must be explicitly authorized before testing.

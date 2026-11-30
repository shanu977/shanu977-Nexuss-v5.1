import { request } from "./api";

export interface IntegrationTool {
  tool_id: string;
  provider: string;
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_contract: Record<string, unknown>;
  permission_level: string;
  read_write: string;
  approval_required: boolean;
  enabled: boolean;
  owner: string;
  method: "native_api" | "mcp";
  scopes: string[];
  requires_connection: boolean;
}

export interface IntegrationExecution {
  id: string;
  workspace_id: string;
  provider: string;
  tool_id: string;
  method: "native_api" | "mcp";
  status: string;
  approval_status: string;
  idempotency_key: string | null;
  input_metadata: string | null;
  output_metadata: string | null;
  error_code: string | null;
  error_detail: string | null;
  approved_by: string | null;
  approved_at: number | null;
  created_at: number;
  updated_at: number;
}

export interface IntegrationConnection {
  id: string;
  provider: string;
  method: "native_api" | "mcp";
  status: string;
  workspace_id: string;
  account_identifier: string | null;
  token_expires_at: number | null;
  scopes: string | null;
  created_at: number;
  updated_at: number;
}

interface ToolListResponse {
  tools: IntegrationTool[];
}

interface ExecutionListResponse {
  items: IntegrationExecution[];
  total: number;
  page: number;
  page_size: number;
}

interface ConnectionListResponse {
  connections: IntegrationConnection[];
}

interface DecisionResponse {
  decision: "approved" | "rejected";
  execution: IntegrationExecution;
}

export interface GoogleConnectionStatus {
  status: string;
  account_identifier: string | null;
  token_expires_at: number | null;
  scopes: string[];
  method: string;
}

export interface GoogleProviderStatus {
  provider: string;
  method: "native_api" | "mcp";
  native_rest_allowed: boolean;
  mcp_required_from: string;
  billing_enforcement_from: string;
  required_access_after_enforcement: string;
  deferred_features: string[];
  configured: boolean;
  configuration_error: string | null;
  scopes: string[];
  connection: GoogleConnectionStatus | null;
}

export type GoogleDriveStatus = GoogleProviderStatus;
export type GoogleSheetsStatus = GoogleProviderStatus;
export type GmailStatus = GoogleProviderStatus;
export type OutlookStatus = GoogleProviderStatus;

interface OAuthStartResponse {
  authorization_url: string;
  state_expires_in: number;
}

export const integrationService = {
  // Metadata only. No tokens or raw tool content is returned by these endpoints.
  listTools: () => request<ToolListResponse>("/integrations/tools"),

  listExecutions: (workspaceId = "default") =>
    request<ExecutionListResponse>(
      `/integrations/executions?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  listConnections: (workspaceId = "default") =>
    request<ConnectionListResponse>(
      `/integrations/connections?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  approve: (executionId: string, workspaceId = "default") =>
    request<DecisionResponse>(
      `/integrations/executions/${encodeURIComponent(executionId)}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ workspace_id: workspaceId })
      }
    ),

  reject: (executionId: string, workspaceId = "default") =>
    request<DecisionResponse>(
      `/integrations/executions/${encodeURIComponent(executionId)}/reject`,
      {
        method: "POST",
        body: JSON.stringify({ workspace_id: workspaceId })
      }
    ),

  disconnect: (provider: string, workspaceId = "default") =>
    request<IntegrationConnection>(
      `/integrations/connections/${encodeURIComponent(provider)}?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    ),

  // Phase B — Google Drive Native API Plugin. Only safe metadata/status is
  // returned; tokens and file content stay server-side.
  startGoogleDriveOAuth: (workspaceId = "default") =>
    request<OAuthStartResponse>(
      `/integrations/google-drive/oauth/start?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  getGoogleDriveStatus: (workspaceId = "default") =>
    request<GoogleDriveStatus>(
      `/integrations/google-drive/status?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  disconnectGoogleDrive: (workspaceId = "default") =>
    request<IntegrationConnection>(
      `/integrations/google-drive/connection?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    ),

  // Phase C — Google Sheets Native API Plugin. Values are returned only by
  // approved tool executions; these endpoints expose status and metadata.
  startGoogleSheetsOAuth: (workspaceId = "default") =>
    request<OAuthStartResponse>(
      `/integrations/google-sheets/oauth/start?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  getGoogleSheetsStatus: (workspaceId = "default") =>
    request<GoogleSheetsStatus>(
      `/integrations/google-sheets/status?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  disconnectGoogleSheets: (workspaceId = "default") =>
    request<IntegrationConnection>(
      `/integrations/google-sheets/connection?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    ),

  // Phase D — Gmail Native API Plugin. Message content and attachment bytes
  // are returned only by approved tool executions; these endpoints expose
  // connection metadata and the explicit consent URL only.
  startGmailOAuth: (workspaceId = "default") =>
    request<OAuthStartResponse>(
      `/integrations/gmail/oauth/start?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  getGmailStatus: (workspaceId = "default") =>
    request<GmailStatus>(
      `/integrations/gmail/status?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  disconnectGmail: (workspaceId = "default") =>
    request<IntegrationConnection>(
      `/integrations/gmail/connection?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    ),

  // Phase E — Microsoft Outlook Native API Plugin via Microsoft Graph. All
  // Graph traffic and tokens stay server-side; these endpoints expose only
  // connection metadata and the explicit consent URL.
  startOutlookOAuth: (workspaceId = "default") =>
    request<OAuthStartResponse>(
      `/integrations/outlook/oauth/start?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  getOutlookStatus: (workspaceId = "default") =>
    request<OutlookStatus>(
      `/integrations/outlook/status?workspace_id=${encodeURIComponent(workspaceId)}`
    ),

  disconnectOutlook: (workspaceId = "default") =>
    request<IntegrationConnection>(
      `/integrations/outlook/connection?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    )
};

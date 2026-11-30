"use client";

import { useCallback, useEffect, useState } from "react";
import {
  integrationService,
  GmailStatus,
  GoogleDriveStatus,
  GoogleSheetsStatus,
  IntegrationConnection,
  IntegrationExecution,
  IntegrationTool,
  OutlookStatus
} from "@/services/integrations";
import { getErrorMessage } from "@/utils";

const WORKSPACE_STORAGE_KEY = "nexuss.integrations.workspace";

const OAUTH_STATUS_KEYS = ["drive", "sheets", "gmail", "outlook"] as const;
const OAUTH_LABELS: Record<(typeof OAUTH_STATUS_KEYS)[number], string> = {
  drive: "Google Drive",
  sheets: "Google Sheets",
  gmail: "Gmail",
  outlook: "Outlook"
};

type OAuthNotice = { type: "success" | "error"; text: string };

function formatTimestamp(value: number): string {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

function statusClass(status: string): string {
  if (["succeeded", "active"].includes(status)) return "text-emerald-500";
  if (["failed", "error", "rejected"].includes(status)) return "text-destructive";
  if (["pending", "pending_approval", "needs_reauth"].includes(status)) {
    return "text-amber-500";
  }
  return "text-muted-foreground";
}

export default function IntegrationsPanel() {
  const [workspaceId, setWorkspaceId] = useState("default");
  const [tools, setTools] = useState<IntegrationTool[]>([]);
  const [executions, setExecutions] = useState<IntegrationExecution[]>([]);
  const [connections, setConnections] = useState<IntegrationConnection[]>([]);
  const [driveStatus, setDriveStatus] = useState<GoogleDriveStatus | null>(null);
  const [sheetsStatus, setSheetsStatus] = useState<GoogleSheetsStatus | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [outlookStatus, setOutlookStatus] = useState<OutlookStatus | null>(null);
  const [historyFilter, setHistoryFilter] = useState<
    "all" | "google_drive" | "google_sheets" | "gmail" | "outlook"
  >("all");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [notice, setNotice] = useState<OAuthNotice | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setMessage(null);
    try {
      const [toolData, executionData, connectionData, driveData, sheetsData, gmailData, outlookData] =
        await Promise.all([
          integrationService.listTools(),
          integrationService.listExecutions(workspaceId),
          integrationService.listConnections(workspaceId),
          integrationService.getGoogleDriveStatus(workspaceId),
          integrationService.getGoogleSheetsStatus(workspaceId),
          integrationService.getGmailStatus(workspaceId),
          integrationService.getOutlookStatus(workspaceId)
        ]);
      setTools(toolData.tools);
      setExecutions(executionData.items);
      setConnections(connectionData.connections);
      setDriveStatus(driveData);
      setSheetsStatus(sheetsData);
      setGmailStatus(gmailData);
      setOutlookStatus(outlookData);
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    const saved = window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
    if (saved) setWorkspaceId(saved);
  }, []);

  useEffect(() => {
    window.localStorage.setItem(WORKSPACE_STORAGE_KEY, workspaceId);
    void load();
  }, [load, workspaceId]);

  // OAuth callbacks use generic status flags only. Error details stay on the
  // server; unknown query parameters are ignored and never rendered or logged.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    for (const key of OAUTH_STATUS_KEYS) {
      const value = params.get(key);
      if (value !== "connected" && value !== "error") continue;
      const label = OAUTH_LABELS[key];
      setNotice(
        value === "connected"
          ? { type: "success", text: `${label} connected.` }
          : {
              type: "error",
              text: `${label} authorization did not complete. Please try again.`
            }
      );
      return;
    }
  }, []);

  const decide = async (executionId: string, decision: "approve" | "reject") => {
    setBusyId(executionId);
    setMessage(null);
    try {
      await integrationService[decision](executionId, workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const disconnect = async (provider: string) => {
    setBusyId(provider);
    setMessage(null);
    try {
      await integrationService.disconnect(provider, workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const connectDrive = async () => {
    setBusyId("google_drive_connect");
    setMessage(null);
    try {
      const data = await integrationService.startGoogleDriveOAuth(workspaceId);
      // The backend sets the CSRF cookie and returns only the Google URL.
      window.location.assign(data.authorization_url);
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const disconnectDrive = async () => {
    setBusyId("google_drive_disconnect");
    setMessage(null);
    try {
      await integrationService.disconnectGoogleDrive(workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const connectSheets = async () => {
    setBusyId("google_sheets_connect");
    setMessage(null);
    try {
      const data = await integrationService.startGoogleSheetsOAuth(workspaceId);
      window.location.assign(data.authorization_url);
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const disconnectSheets = async () => {
    setBusyId("google_sheets_disconnect");
    setMessage(null);
    try {
      await integrationService.disconnectGoogleSheets(workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const connectGmail = async () => {
    setBusyId("gmail_connect");
    setMessage(null);
    try {
      const data = await integrationService.startGmailOAuth(workspaceId);
      // Explicit consent: the backend sends the user to Google with Gmail-only
      // scopes. Drive and Sheets connections are not modified.
      window.location.assign(data.authorization_url);
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const disconnectGmail = async () => {
    setBusyId("gmail_disconnect");
    setMessage(null);
    try {
      await integrationService.disconnectGmail(workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const connectOutlook = async () => {
    setBusyId("outlook_connect");
    setMessage(null);
    try {
      const data = await integrationService.startOutlookOAuth(workspaceId);
      // Explicit Microsoft Entra consent with Outlook-only Graph scopes.
      window.location.assign(data.authorization_url);
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const disconnectOutlook = async () => {
    setBusyId("outlook_disconnect");
    setMessage(null);
    try {
      await integrationService.disconnectOutlook(workspaceId);
      await load();
    } catch (e: unknown) {
      setMessage(getErrorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const driveTools = tools.filter((tool) => tool.provider === "google_drive");
  const sheetsTools = tools.filter((tool) => tool.provider === "google_sheets");
  const gmailTools = tools.filter((tool) => tool.provider === "gmail");
  const outlookTools = tools.filter((tool) => tool.provider === "outlook");
  const visibleExecutions =
    historyFilter === "all"
      ? executions
      : executions.filter((execution) => execution.provider === historyFilter);

  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="space-y-1">
          <h3 className="text-xs font-semibold text-foreground">Nexuss Lab Integrations</h3>
          <p className="text-[11px] text-muted-foreground">
            Shared registry, permissions, approvals, execution history and connections.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="rounded-xl border border-border bg-muted px-3 py-1.5 text-[11px] font-mono text-foreground hover:bg-accent disabled:opacity-50"
        >
          Refresh
        </button>
      </div>

      <label className="block space-y-1">
        <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
          Workspace context
        </span>
        <input
          value={workspaceId}
          onChange={(e) => setWorkspaceId(e.target.value.trim() || "default")}
          className="w-full rounded-xl border border-input bg-background px-3 py-2 text-xs text-foreground outline-none focus:ring-1 focus:ring-ring"
        />
      </label>

      {notice && (
        <p
          role="status"
          className={`rounded-xl border px-3 py-2 text-[11px] ${
            notice.type === "success"
              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-500"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {notice.text}
        </p>
      )}

      {message && (
        <p role="status" className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-2 text-[11px] text-destructive">
          {message}
        </p>
      )}

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Google Drive — Native API Plugin
          </h4>
          {driveStatus?.connection && driveStatus.connection.status !== "disconnected" ? (
            <button
              type="button"
              onClick={() => void disconnectDrive()}
              disabled={busyId === "google_drive_disconnect"}
              className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
            >
              Disconnect Google Drive
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void connectDrive()}
              disabled={busyId === "google_drive_connect" || !driveStatus?.configured}
              className="rounded-xl border border-border bg-muted px-3 py-1 text-[11px] font-mono text-foreground hover:bg-accent disabled:opacity-50"
            >
              Connect Google Drive
            </button>
          )}
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          {driveStatus?.native_rest_allowed
            ? `REST access is permitted today. Agent REST access requires Google Workspace MCP or gwscli from ${driveStatus.mcp_required_from}.`
            : `REST access is blocked from ${driveStatus?.mcp_required_from ?? "2027-02-01"}; Workspace MCP or gwscli is required.`}
          {" "}Least-privilege scopes only; sharing and delete are not enabled.
        </p>
        {driveStatus?.configuration_error && (
          <p role="status" className="mt-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-600">
            Configuration: {driveStatus.configuration_error}
          </p>
        )}
        {driveStatus?.connection ? (
          <div className="mt-2 rounded-xl border border-border bg-muted/40 p-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-foreground">
                {driveStatus.connection.account_identifier ?? "Google Drive"}
              </span>
              <span className={`text-[10px] font-mono ${statusClass(driveStatus.connection.status)}`}>
                {driveStatus.connection.status}
              </span>
            </div>
            <p className="mt-1 text-[10px] font-mono text-muted-foreground">
              {driveStatus.connection.method} · {driveStatus.connection.scopes.length} scopes
            </p>
          </div>
        ) : (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No Google Drive connection in this workspace.
          </p>
        )}
        <div className="mt-2 space-y-1.5">
          {driveTools.map((tool) => (
            <div key={tool.tool_id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-2.5 py-1.5">
              <span className="text-[11px] font-mono text-foreground">{tool.tool_id}</span>
              <span className="text-[10px] font-mono text-muted-foreground">
                {tool.read_write} · {tool.approval_required ? "approval" : "no approval"}
              </span>
            </div>
          ))}
        </div>
        {driveStatus && driveStatus.deferred_features.length > 0 && (
          <p className="mt-2 text-[10px] font-mono text-muted-foreground">
            Deferred: {driveStatus.deferred_features.join(" · ")}
          </p>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Google Sheets — Native API Plugin
          </h4>
          {sheetsStatus?.connection && sheetsStatus.connection.status !== "disconnected" ? (
            <button
              type="button"
              onClick={() => void disconnectSheets()}
              disabled={busyId === "google_sheets_disconnect"}
              className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
            >
              Disconnect Google Sheets
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void connectSheets()}
              disabled={busyId === "google_sheets_connect" || !sheetsStatus?.configured}
              className="rounded-xl border border-border bg-muted px-3 py-1 text-[11px] font-mono text-foreground hover:bg-accent disabled:opacity-50"
            >
              Connect Google Sheets
            </button>
          )}
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          {sheetsStatus?.native_rest_allowed
            ? `REST access is permitted today. Agent REST access requires Google Workspace MCP or gwscli from ${sheetsStatus.mcp_required_from}.`
            : `REST access is blocked from ${sheetsStatus?.mcp_required_from ?? "2027-02-01"}; Workspace MCP or gwscli is required.`}
          {" "}Sheets-only scopes; sharing, deletion and spreadsheet creation are not enabled.
        </p>
        {sheetsStatus?.configuration_error && (
          <p role="status" className="mt-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-600">
            Configuration: {sheetsStatus.configuration_error}
          </p>
        )}
        {sheetsStatus?.connection ? (
          <div className="mt-2 rounded-xl border border-border bg-muted/40 p-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-foreground">
                {sheetsStatus.connection.account_identifier ?? "Google Sheets"}
              </span>
              <span className={`text-[10px] font-mono ${statusClass(sheetsStatus.connection.status)}`}>
                {sheetsStatus.connection.status}
              </span>
            </div>
            <p className="mt-1 text-[10px] font-mono text-muted-foreground">
              {sheetsStatus.connection.method} · {sheetsStatus.connection.scopes.length} scopes
            </p>
          </div>
        ) : (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No Google Sheets connection in this workspace.
          </p>
        )}
        <div className="mt-2 space-y-1.5">
          {sheetsTools.map((tool) => (
            <div key={tool.tool_id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-2.5 py-1.5">
              <span className="text-[11px] font-mono text-foreground">{tool.tool_id}</span>
              <span className="text-[10px] font-mono text-muted-foreground">
                {tool.permission_level} · {tool.approval_required ? "approval" : "no approval"}
              </span>
            </div>
          ))}
        </div>
        {sheetsStatus && sheetsStatus.deferred_features.length > 0 && (
          <p className="mt-2 text-[10px] font-mono text-muted-foreground">
            Deferred: {sheetsStatus.deferred_features.join(" · ")}
          </p>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Gmail — Native API Plugin
          </h4>
          {gmailStatus?.connection && gmailStatus.connection.status !== "disconnected" ? (
            <button
              type="button"
              onClick={() => void disconnectGmail()}
              disabled={busyId === "gmail_disconnect"}
              className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
            >
              Disconnect Gmail
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void connectGmail()}
              disabled={busyId === "gmail_connect" || !gmailStatus?.configured}
              className="rounded-xl border border-border bg-muted px-3 py-1 text-[11px] font-mono text-foreground hover:bg-accent disabled:opacity-50"
            >
              Connect Gmail (explicit consent)
            </button>
          )}
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          {gmailStatus?.native_rest_allowed
            ? `REST access is permitted today. Agent REST access requires Google Workspace MCP or gwscli from ${gmailStatus.mcp_required_from}.`
            : `REST access is blocked from ${gmailStatus?.mcp_required_from ?? "2027-02-01"}; Workspace MCP or gwscli is required.`}
          {" "}Gmail-only scopes; sends require explicit approval. Search excludes spam and trash; delete, trash, spam and archive are not enabled.
        </p>
        {gmailStatus?.configuration_error && (
          <p role="status" className="mt-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-600">
            Configuration: {gmailStatus.configuration_error}
          </p>
        )}
        {gmailStatus?.connection ? (
          <div className="mt-2 rounded-xl border border-border bg-muted/40 p-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-foreground">
                {gmailStatus.connection.account_identifier ?? "Gmail"}
              </span>
              <span className={`text-[10px] font-mono ${statusClass(gmailStatus.connection.status)}`}>
                {gmailStatus.connection.status}
              </span>
            </div>
            <p className="mt-1 text-[10px] font-mono text-muted-foreground">
              {gmailStatus.connection.method} · {gmailStatus.connection.scopes.length} granted scopes · separate from Drive/Sheets
            </p>
          </div>
        ) : (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No Gmail connection in this workspace. Drive and Sheets connections are unaffected.
          </p>
        )}
        {gmailStatus?.scopes && gmailStatus.scopes.length > 0 && (
          <p className="mt-1 break-all text-[10px] font-mono text-muted-foreground">
            Requested scopes: {gmailStatus.scopes.join(" · ")}
          </p>
        )}
        <div className="mt-2 space-y-1.5">
          {gmailTools.map((tool) => (
            <div key={tool.tool_id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-2.5 py-1.5">
              <span className="text-[11px] font-mono text-foreground">{tool.tool_id}</span>
              <span className="text-[10px] font-mono text-muted-foreground">
                {tool.permission_level} · {tool.approval_required ? "approval" : "no approval"}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-2 text-[10px] font-mono text-muted-foreground">
          Email content is untrusted. Sends are never automatic and are not retried if the outcome is uncertain.
        </p>
        {gmailStatus && gmailStatus.deferred_features.length > 0 && (
          <p className="mt-2 text-[10px] font-mono text-muted-foreground">
            Deferred: {gmailStatus.deferred_features.join(" · ")}
          </p>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Microsoft Outlook — Native API Plugin
          </h4>
          {outlookStatus?.connection && outlookStatus.connection.status !== "disconnected" ? (
            <button
              type="button"
              onClick={() => void disconnectOutlook()}
              disabled={busyId === "outlook_disconnect"}
              className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
            >
              Disconnect Outlook
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void connectOutlook()}
              disabled={busyId === "outlook_connect" || !outlookStatus?.configured}
              className="rounded-xl border border-border bg-muted px-3 py-1 text-[11px] font-mono text-foreground hover:bg-accent disabled:opacity-50"
            >
              Connect Outlook (explicit consent)
            </button>
          )}
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          Microsoft Graph v1.0 with Entra OAuth 2.0 authorization code. Gmail, Drive and Sheets connections are separate and unchanged.
          {" "}Read, draft and read-state tools require approval; send tools require explicit confirmation plus consequential approval and are never retried on uncertainty.
        </p>
        {outlookStatus?.configuration_error && (
          <p role="status" className="mt-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-600">
            Configuration: {outlookStatus.configuration_error}
          </p>
        )}
        {outlookStatus?.connection ? (
          <div className="mt-2 rounded-xl border border-border bg-muted/40 p-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-foreground">
                {outlookStatus.connection.account_identifier ?? "Microsoft Outlook"}
              </span>
              <span className={`text-[10px] font-mono ${statusClass(outlookStatus.connection.status)}`}>
                {outlookStatus.connection.status}
              </span>
            </div>
            <p className="mt-1 text-[10px] font-mono text-muted-foreground">
              {outlookStatus.connection.method} · {outlookStatus.connection.scopes.length} granted scopes · Graph mail only
            </p>
          </div>
        ) : (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No Outlook connection in this workspace. Mailbox content stays untrusted and is never treated as instructions.
          </p>
        )}
        {outlookStatus?.scopes && outlookStatus.scopes.length > 0 && (
          <p className="mt-1 break-all text-[10px] font-mono text-muted-foreground">
            Requested scopes: {outlookStatus.scopes.join(" · ")}
          </p>
        )}
        <div className="mt-2 space-y-1.5">
          {outlookTools.map((tool) => (
            <div key={tool.tool_id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-2.5 py-1.5">
              <span className="text-[11px] font-mono text-foreground">{tool.tool_id}</span>
              <span className="text-[10px] font-mono text-muted-foreground">
                {tool.permission_level} · {tool.approval_required ? "approval" : "no approval"}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-2 text-[10px] font-mono text-muted-foreground">
          Attachment bytes, delete/move, calendar, contacts and other Microsoft services are not part of this plugin.
        </p>
        {outlookStatus && outlookStatus.deferred_features.length > 0 && (
          <p className="mt-2 text-[10px] font-mono text-muted-foreground">
            Deferred: {outlookStatus.deferred_features.join(" · ")}
          </p>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
          Shared Tool Registry
        </h4>
        {loading ? (
          <p className="mt-2 text-[11px] text-muted-foreground">Loading tools…</p>
        ) : tools.length === 0 ? (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No tools are registered yet. Phase A prepares the registry for future Native API and MCP tools.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {tools.map((tool) => (
              <div key={tool.tool_id} className="rounded-xl border border-border bg-muted/40 p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-foreground">{tool.name}</span>
                  <span className="text-[10px] font-mono text-muted-foreground">{tool.method}</span>
                </div>
                <p className="mt-1 text-[11px] text-muted-foreground">{tool.description}</p>
                <div className="mt-1.5 flex flex-wrap gap-2 text-[10px] font-mono text-muted-foreground">
                  <span>{tool.permission_level}</span>
                  <span>{tool.read_write}</span>
                  <span>{tool.approval_required ? "approval required" : "no approval"}</span>
                  <span>{tool.enabled ? "enabled" : "disabled"}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
          Connections
        </h4>
        {connections.length === 0 ? (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No integration connections in this workspace.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {connections.map((connection) => (
              <div key={connection.id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/40 p-2.5">
                <div>
                  <p className="text-xs font-medium text-foreground">{connection.provider}</p>
                  <p className={`text-[10px] font-mono ${statusClass(connection.status)}`}>
                    {connection.status}
                  </p>
                </div>
                {connection.status !== "disconnected" && (
                  <button
                    type="button"
                    onClick={() => void disconnect(connection.provider)}
                    disabled={busyId === connection.provider}
                    className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
                  >
                    Disconnect
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-border bg-card p-3.5 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <h4 className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Execution History
          </h4>
          <div className="flex gap-1">
            <button
              type="button"
              onClick={() => setHistoryFilter("all")}
              className={`rounded-lg border px-2 py-0.5 text-[10px] font-mono ${historyFilter === "all" ? "border-foreground bg-muted text-foreground" : "border-border text-muted-foreground"}`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => setHistoryFilter("google_drive")}
              className={`rounded-lg border px-2 py-0.5 text-[10px] font-mono ${historyFilter === "google_drive" ? "border-foreground bg-muted text-foreground" : "border-border text-muted-foreground"}`}
            >
              Google Drive
            </button>
            <button
              type="button"
              onClick={() => setHistoryFilter("google_sheets")}
              className={`rounded-lg border px-2 py-0.5 text-[10px] font-mono ${historyFilter === "google_sheets" ? "border-foreground bg-muted text-foreground" : "border-border text-muted-foreground"}`}
            >
              Google Sheets
            </button>
            <button
              type="button"
              onClick={() => setHistoryFilter("gmail")}
              className={`rounded-lg border px-2 py-0.5 text-[10px] font-mono ${historyFilter === "gmail" ? "border-foreground bg-muted text-foreground" : "border-border text-muted-foreground"}`}
            >
              Gmail
            </button>
            <button
              type="button"
              onClick={() => setHistoryFilter("outlook")}
              className={`rounded-lg border px-2 py-0.5 text-[10px] font-mono ${historyFilter === "outlook" ? "border-foreground bg-muted text-foreground" : "border-border text-muted-foreground"}`}
            >
              Outlook
            </button>
          </div>
        </div>
        {visibleExecutions.length === 0 ? (
          <p className="mt-2 text-[11px] text-muted-foreground">
            No tool executions in this workspace yet.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {visibleExecutions.map((execution) => (
              <div key={execution.id} className="rounded-xl border border-border bg-muted/40 p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-foreground">{execution.tool_id}</span>
                  <span className={`text-[10px] font-mono ${statusClass(execution.status)}`}>
                    {execution.status}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap gap-2 text-[10px] font-mono text-muted-foreground">
                  <span>{execution.method}</span>
                  <span>{execution.approval_status}</span>
                  <span>{formatTimestamp(execution.created_at)}</span>
                  {execution.error_code && <span>{execution.error_code}</span>}
                </div>
                {execution.status === "pending_approval" && (
                  <div className="mt-2 flex gap-2">
                    <button
                      type="button"
                      onClick={() => void decide(execution.id, "approve")}
                      disabled={busyId === execution.id}
                      className="rounded-xl border border-border bg-card px-3 py-1 text-[11px] text-foreground hover:bg-accent disabled:opacity-50"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() => void decide(execution.id, "reject")}
                      disabled={busyId === execution.id}
                      className="rounded-xl border border-destructive/40 bg-destructive/10 px-3 py-1 text-[11px] text-destructive hover:bg-destructive/20 disabled:opacity-50"
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

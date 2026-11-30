import { beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import IntegrationsPanel from "@/components/IntegrationsPanel";

const mocks = vi.hoisted(() => ({
  listTools: vi.fn(),
  listExecutions: vi.fn(),
  listConnections: vi.fn(),
  approve: vi.fn(),
  reject: vi.fn(),
  disconnect: vi.fn(),
  startGoogleDriveOAuth: vi.fn(),
  getGoogleDriveStatus: vi.fn(),
  disconnectGoogleDrive: vi.fn(),
  startGoogleSheetsOAuth: vi.fn(),
  getGoogleSheetsStatus: vi.fn(),
  disconnectGoogleSheets: vi.fn(),
  startGmailOAuth: vi.fn(),
  getGmailStatus: vi.fn(),
  disconnectGmail: vi.fn(),
  startOutlookOAuth: vi.fn(),
  getOutlookStatus: vi.fn(),
  disconnectOutlook: vi.fn()
}));

vi.mock("@/services/integrations", () => ({
  integrationService: {
    listTools: mocks.listTools,
    listExecutions: mocks.listExecutions,
    listConnections: mocks.listConnections,
    approve: mocks.approve,
    reject: mocks.reject,
    disconnect: mocks.disconnect,
    startGoogleDriveOAuth: mocks.startGoogleDriveOAuth,
    getGoogleDriveStatus: mocks.getGoogleDriveStatus,
    disconnectGoogleDrive: mocks.disconnectGoogleDrive,
    startGoogleSheetsOAuth: mocks.startGoogleSheetsOAuth,
    getGoogleSheetsStatus: mocks.getGoogleSheetsStatus,
    disconnectGoogleSheets: mocks.disconnectGoogleSheets,
    startGmailOAuth: mocks.startGmailOAuth,
    getGmailStatus: mocks.getGmailStatus,
    disconnectGmail: mocks.disconnectGmail,
    startOutlookOAuth: mocks.startOutlookOAuth,
    getOutlookStatus: mocks.getOutlookStatus,
    disconnectOutlook: mocks.disconnectOutlook
  }
}));

describe("IntegrationsPanel", () => {
  beforeEach(() => {
    cleanup();
    vi.clearAllMocks();
    window.localStorage.clear();
    window.history.pushState({}, "", "/");
    mocks.listTools.mockResolvedValue({ tools: [] });
    mocks.listConnections.mockResolvedValue({ connections: [] });
    mocks.listExecutions.mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    mocks.approve.mockResolvedValue({ decision: "approved" });
    mocks.reject.mockResolvedValue({ decision: "rejected" });
    mocks.disconnect.mockResolvedValue({ status: "disconnected" });
    mocks.startGoogleDriveOAuth.mockResolvedValue({
      authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?state=abc",
      state_expires_in: 600
    });
    mocks.getGoogleDriveStatus.mockResolvedValue({
      provider: "google_drive",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: ["google_drive.share_file", "google_drive.delete_file"],
      configured: true,
      configuration_error: null,
      scopes: ["openid", "email"],
      connection: null
    });
    mocks.disconnectGoogleDrive.mockResolvedValue({ status: "disconnected" });
    mocks.startGoogleSheetsOAuth.mockResolvedValue({
      authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?state=sheets",
      state_expires_in: 600
    });
    mocks.getGoogleSheetsStatus.mockResolvedValue({
      provider: "google_sheets",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: ["spreadsheet deletion"],
      configured: true,
      configuration_error: null,
      scopes: ["openid", "email"],
      connection: null
    });
    mocks.disconnectGoogleSheets.mockResolvedValue({ status: "disconnected" });
    mocks.startGmailOAuth.mockResolvedValue({
      authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?state=gmail",
      state_expires_in: 600
    });
    mocks.getGmailStatus.mockResolvedValue({
      provider: "gmail",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: ["message deletion and permanent delete"],
      configured: true,
      configuration_error: null,
      scopes: [
        "openid",
        "email",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.modify"
      ],
      connection: null
    });
    mocks.disconnectGmail.mockResolvedValue({ status: "disconnected" });
    mocks.startOutlookOAuth.mockResolvedValue({
      authorization_url: "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?state=outlook",
      state_expires_in: 600
    });
    mocks.getOutlookStatus.mockResolvedValue({
      provider: "outlook",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "not_applicable",
      billing_enforcement_from: "not_applicable",
      required_access_after_enforcement: "microsoft_graph_native_api",
      deferred_features: ["attachment bytes", "calendar"],
      configured: true,
      configuration_error: null,
      scopes: ["Mail.Read", "Mail.ReadWrite", "Mail.Send"],
      connection: null
    });
    mocks.disconnectOutlook.mockResolvedValue({ status: "disconnected" });
  });

  it("shows Phase A empty states without provider-specific tools", async () => {
    render(<IntegrationsPanel />);
    expect(
      await screen.findByText(/No tools are registered yet/i)
    ).toBeTruthy();
    expect(screen.getByText(/No integration connections/i)).toBeTruthy();
    expect(screen.getByText(/No tool executions/i)).toBeTruthy();
    expect(mocks.listTools).toHaveBeenCalledTimes(1);
  });

  it("uses the shared approval endpoints for pending executions", async () => {
    mocks.listExecutions.mockResolvedValue({
      items: [
        {
          id: "execution-1",
          workspace_id: "default",
          provider: "lab_test",
          tool_id: "foundation_write_echo",
          method: "native_api",
          status: "pending_approval",
          approval_status: "pending",
          idempotency_key: "key-1",
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 1,
          updated_at: 1
        }
      ],
      total: 1,
      page: 1,
      page_size: 20
    });

    render(<IntegrationsPanel />);
    const approveButton = await screen.findByRole("button", { name: "Approve" });
    fireEvent.click(approveButton);

    await waitFor(() => {
      expect(mocks.approve).toHaveBeenCalledWith("execution-1", "default");
    });

    const rejectButton = screen.getByRole("button", { name: "Reject" });
    fireEvent.click(rejectButton);
    await waitFor(() => {
      expect(mocks.reject).toHaveBeenCalledWith("execution-1", "default");
    });
  });

  it("shows the Google Drive card with the policy notice and approved tools", async () => {
    mocks.listTools.mockResolvedValue({
      tools: [
        {
          tool_id: "google_drive.search_files",
          provider: "google_drive",
          name: "Search Drive files",
          description: "Search metadata",
          input_schema: {},
          output_contract: {},
          permission_level: "read",
          read_write: "read",
          approval_required: false,
          enabled: true,
          owner: "phase_b_google_drive",
          method: "native_api",
          scopes: [],
          requires_connection: true
        }
      ]
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText(/Google Drive — Native API Plugin/i)).toBeTruthy();
    expect(screen.getAllByText(/MCP or gwscli from 2027-02-01/).length).toBe(3);
    expect(screen.getByText("google_drive.search_files")).toBeTruthy();
    expect(screen.getByText(/sharing and delete are not enabled/i)).toBeTruthy();
    expect(mocks.getGoogleDriveStatus).toHaveBeenCalledWith("default");
  });

  it("starts Google Drive OAuth through the provider route", async () => {
    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: /Connect Google Drive/i });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.startGoogleDriveOAuth).toHaveBeenCalledWith("default");
    });
  });

  it("disconnects Google Drive through the provider route", async () => {
    mocks.getGoogleDriveStatus.mockResolvedValue({
      provider: "google_drive",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: [],
      configured: true,
      configuration_error: null,
      scopes: [],
      connection: {
        status: "active",
        account_identifier: "drive-user@example.com",
        token_expires_at: null,
        scopes: [],
        method: "native_api"
      }
    });

    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: "Disconnect Google Drive" });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.disconnectGoogleDrive).toHaveBeenCalledWith("default");
    });
  });

  it("filters execution history to Google Drive", async () => {
    mocks.listExecutions.mockResolvedValue({
      items: [
        {
          id: "execution-lab",
          workspace_id: "default",
          provider: "lab_test",
          tool_id: "foundation_read_echo",
          method: "native_api",
          status: "succeeded",
          approval_status: "not_required",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 1,
          updated_at: 1
        },
        {
          id: "execution-drive",
          workspace_id: "default",
          provider: "google_drive",
          tool_id: "google_drive.list_files",
          method: "native_api",
          status: "succeeded",
          approval_status: "not_required",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 2,
          updated_at: 2
        }
      ],
      total: 2,
      page: 1,
      page_size: 20
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText("foundation_read_echo")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Google Drive" }));
    expect(screen.getByText("google_drive.list_files")).toBeTruthy();
    expect(screen.queryByText("foundation_read_echo")).toBeNull();
  });

  it("shows the Google Sheets card with scopes and tool classifications", async () => {
    mocks.listTools.mockResolvedValue({
      tools: [
        {
          tool_id: "google_sheets.get_sheet_values",
          provider: "google_sheets",
          name: "Get sheet values",
          description: "Read values",
          input_schema: {},
          output_contract: {},
          permission_level: "read",
          read_write: "read",
          approval_required: false,
          enabled: true,
          owner: "phase_c_google_sheets",
          method: "native_api",
          scopes: [],
          requires_connection: true
        },
        {
          tool_id: "google_sheets.clear_values",
          provider: "google_sheets",
          name: "Clear spreadsheet values",
          description: "Clear values",
          input_schema: {},
          output_contract: {},
          permission_level: "consequential",
          read_write: "write",
          approval_required: true,
          enabled: true,
          owner: "phase_c_google_sheets",
          method: "native_api",
          scopes: [],
          requires_connection: true
        }
      ]
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText(/Google Sheets — Native API Plugin/i)).toBeTruthy();
    expect(screen.getAllByText(/MCP or gwscli from 2027-02-01/).length).toBe(3);
    expect(screen.getByText("google_sheets.get_sheet_values")).toBeTruthy();
    expect(screen.getByText("google_sheets.clear_values")).toBeTruthy();
    expect(screen.getByText(/consequential · approval/)).toBeTruthy();
    expect(screen.getByText(/sharing, deletion and spreadsheet creation are not enabled/i)).toBeTruthy();
    expect(mocks.getGoogleSheetsStatus).toHaveBeenCalledWith("default");
  });

  it("starts Google Sheets OAuth through the provider route", async () => {
    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: /Connect Google Sheets/i });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.startGoogleSheetsOAuth).toHaveBeenCalledWith("default");
    });
  });

  it("disconnects Google Sheets through the provider route", async () => {
    mocks.getGoogleSheetsStatus.mockResolvedValue({
      provider: "google_sheets",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: [],
      configured: true,
      configuration_error: null,
      scopes: ["https://www.googleapis.com/auth/spreadsheets"],
      connection: {
        status: "active",
        account_identifier: "sheets-user@example.com",
        token_expires_at: null,
        scopes: ["https://www.googleapis.com/auth/spreadsheets"],
        method: "native_api"
      }
    });

    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: "Disconnect Google Sheets" });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.disconnectGoogleSheets).toHaveBeenCalledWith("default");
    });
  });

  it("shows the Gmail card with explicit consent notice, scopes and approval classes", async () => {
    mocks.listTools.mockResolvedValue({
      tools: [
        {
          tool_id: "gmail.search_messages",
          provider: "gmail",
          name: "Search Gmail messages",
          description: "Search messages",
          input_schema: {},
          output_contract: {},
          permission_level: "read",
          read_write: "read",
          approval_required: false,
          enabled: true,
          owner: "phase_d_gmail",
          method: "native_api",
          scopes: [],
          requires_connection: true
        },
        {
          tool_id: "gmail.send_message",
          provider: "gmail",
          name: "Send Gmail message",
          description: "Send message",
          input_schema: {},
          output_contract: {},
          permission_level: "consequential",
          read_write: "write",
          approval_required: true,
          enabled: true,
          owner: "phase_d_gmail",
          method: "native_api",
          scopes: [],
          requires_connection: true
        }
      ]
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText(/Gmail — Native API Plugin/i)).toBeTruthy();
    expect(screen.getByText("gmail.search_messages")).toBeTruthy();
    expect(screen.getByText("gmail.send_message")).toBeTruthy();
    expect(screen.getByText(/consequential · approval/)).toBeTruthy();
    expect(screen.getByText(/gmail.readonly/)).toBeTruthy();
    expect(screen.getByText(/separate from Drive\/Sheets|Drive and Sheets connections are unaffected/i)).toBeTruthy();
    expect(screen.getByText(/Email content is untrusted/i)).toBeTruthy();
    expect(mocks.getGmailStatus).toHaveBeenCalledWith("default");
  });

  it("starts Gmail OAuth through the explicit consent provider route", async () => {
    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: /Connect Gmail \(explicit consent\)/i });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.startGmailOAuth).toHaveBeenCalledWith("default");
    });
  });

  it("disconnects Gmail through the provider route", async () => {
    mocks.getGmailStatus.mockResolvedValue({
      provider: "gmail",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "2027-02-01",
      billing_enforcement_from: "2027-04-01",
      required_access_after_enforcement: "Google Workspace MCP or gwscli",
      deferred_features: [],
      configured: true,
      configuration_error: null,
      scopes: ["https://www.googleapis.com/auth/gmail.readonly"],
      connection: {
        status: "active",
        account_identifier: "gmail-user@example.com",
        token_expires_at: null,
        scopes: ["https://www.googleapis.com/auth/gmail.readonly"],
        method: "native_api"
      }
    });

    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: "Disconnect Gmail" });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.disconnectGmail).toHaveBeenCalledWith("default");
    });
  });

  it("filters execution history to Gmail and exposes approval controls", async () => {
    mocks.listExecutions.mockResolvedValue({
      items: [
        {
          id: "execution-gmail",
          workspace_id: "default",
          provider: "gmail",
          tool_id: "gmail.send_draft",
          method: "native_api",
          status: "pending_approval",
          approval_status: "pending",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 2,
          updated_at: 2
        },
        {
          id: "execution-drive",
          workspace_id: "default",
          provider: "google_drive",
          tool_id: "google_drive.list_files",
          method: "native_api",
          status: "succeeded",
          approval_status: "not_required",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 1,
          updated_at: 1
        }
      ],
      total: 2,
      page: 1,
      page_size: 20
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText("google_drive.list_files")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Gmail" }));
    expect(screen.getByText("gmail.send_draft")).toBeTruthy();
    expect(screen.queryByText("google_drive.list_files")).toBeNull();
    expect(screen.getByRole("button", { name: "Approve" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reject" })).toBeTruthy();
  });

  it("filters execution history to Google Sheets", async () => {
    mocks.listExecutions.mockResolvedValue({
      items: [
        {
          id: "execution-sheets",
          workspace_id: "default",
          provider: "google_sheets",
          tool_id: "google_sheets.append_rows",
          method: "native_api",
          status: "pending_approval",
          approval_status: "pending",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 2,
          updated_at: 2
        },
        {
          id: "execution-drive",
          workspace_id: "default",
          provider: "google_drive",
          tool_id: "google_drive.list_files",
          method: "native_api",
          status: "succeeded",
          approval_status: "not_required",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 1,
          updated_at: 1
        }
      ],
      total: 2,
      page: 1,
      page_size: 20
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText("google_drive.list_files")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Google Sheets" }));
    expect(screen.getByText("google_sheets.append_rows")).toBeTruthy();
    expect(screen.queryByText("google_drive.list_files")).toBeNull();
  });

  it("shows the Outlook card with Graph scopes, approval classes and untrusted notice", async () => {
    mocks.listTools.mockResolvedValue({
      tools: [
        {
          tool_id: "outlook.search_messages",
          provider: "outlook",
          name: "Search Outlook messages",
          description: "Search messages",
          input_schema: {},
          output_contract: {},
          permission_level: "read",
          read_write: "read",
          approval_required: false,
          enabled: true,
          owner: "phase_e_outlook",
          method: "native_api",
          scopes: [],
          requires_connection: true
        },
        {
          tool_id: "outlook.send_message",
          provider: "outlook",
          name: "Send Outlook message",
          description: "Send message",
          input_schema: {},
          output_contract: {},
          permission_level: "consequential",
          read_write: "write",
          approval_required: true,
          enabled: true,
          owner: "phase_e_outlook",
          method: "native_api",
          scopes: [],
          requires_connection: true
        }
      ]
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText(/Microsoft Outlook — Native API Plugin/i)).toBeTruthy();
    expect(screen.getByText("outlook.search_messages")).toBeTruthy();
    expect(screen.getByText("outlook.send_message")).toBeTruthy();
    expect(screen.getByText(/consequential · approval/)).toBeTruthy();
    expect(screen.getByText(/Requested scopes: Mail.Read · Mail.ReadWrite · Mail.Send/)).toBeTruthy();
    expect(screen.getByText(/Gmail, Drive and Sheets connections are separate/i)).toBeTruthy();
    expect(screen.getAllByText(/never retried/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Attachment bytes, delete\/move, calendar/i)).toBeTruthy();
    expect(mocks.getOutlookStatus).toHaveBeenCalledWith("default");
  });

  it("starts Outlook OAuth through the explicit consent provider route", async () => {
    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: /Connect Outlook \(explicit consent\)/i });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.startOutlookOAuth).toHaveBeenCalledWith("default");
    });
  });

  it("disconnects Outlook through the provider route", async () => {
    mocks.getOutlookStatus.mockResolvedValue({
      provider: "outlook",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "not_applicable",
      billing_enforcement_from: "not_applicable",
      required_access_after_enforcement: "microsoft_graph_native_api",
      deferred_features: [],
      configured: true,
      configuration_error: null,
      scopes: ["Mail.Read"],
      connection: {
        status: "active",
        account_identifier: "outlook-user@example.com",
        token_expires_at: null,
        scopes: ["Mail.Read"],
        method: "native_api"
      }
    });

    render(<IntegrationsPanel />);
    const button = await screen.findByRole("button", { name: "Disconnect Outlook" });
    fireEvent.click(button);
    await waitFor(() => {
      expect(mocks.disconnectOutlook).toHaveBeenCalledWith("default");
    });
  });

  it("shows Outlook configuration errors safely", async () => {
    mocks.getOutlookStatus.mockResolvedValue({
      provider: "outlook",
      method: "native_api",
      native_rest_allowed: true,
      mcp_required_from: "not_applicable",
      billing_enforcement_from: "not_applicable",
      required_access_after_enforcement: "microsoft_graph_native_api",
      deferred_features: [],
      configured: false,
      configuration_error: "OAUTH_NOT_CONFIGURED",
      scopes: [],
      connection: null
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText(/Configuration: OAUTH_NOT_CONFIGURED/i)).toBeTruthy();
    const connect = await screen.findByRole("button", { name: /Connect Outlook/i });
    expect(connect).toHaveProperty("disabled", true);
  });

  it("filters execution history to Outlook and exposes approval controls", async () => {
    mocks.listExecutions.mockResolvedValue({
      items: [
        {
          id: "execution-outlook",
          workspace_id: "default",
          provider: "outlook",
          tool_id: "outlook.send_draft",
          method: "native_api",
          status: "pending_approval",
          approval_status: "pending",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 2,
          updated_at: 2
        },
        {
          id: "execution-drive",
          workspace_id: "default",
          provider: "google_drive",
          tool_id: "google_drive.list_files",
          method: "native_api",
          status: "succeeded",
          approval_status: "not_required",
          idempotency_key: null,
          input_metadata: null,
          output_metadata: null,
          error_code: null,
          error_detail: null,
          approved_by: null,
          approved_at: null,
          created_at: 1,
          updated_at: 1
        }
      ],
      total: 2,
      page: 1,
      page_size: 20
    });

    render(<IntegrationsPanel />);
    expect(await screen.findByText("google_drive.list_files")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Outlook" }));
    expect(screen.getByText("outlook.send_draft")).toBeTruthy();
    expect(screen.queryByText("google_drive.list_files")).toBeNull();
    expect(screen.getByRole("button", { name: "Approve" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reject" })).toBeTruthy();
  });

  it("shows a safe success notice from the OAuth callback flag", async () => {
    window.history.pushState({}, "", "/settings?tab=integrations&drive=connected");
    render(<IntegrationsPanel />);
    expect(await screen.findByText("Google Drive connected.")).toBeTruthy();
  });

  it("shows a generic error notice and ignores leaked query details", async () => {
    window.history.pushState(
      {},
      "",
      "/settings?tab=integrations&drive=error&code=SENSITIVE_VALUE&error=access_denied"
    );
    render(<IntegrationsPanel />);

    expect(
      await screen.findByText(/authorization did not complete/i)
    ).toBeTruthy();
    expect(screen.queryByText(/SENSITIVE_VALUE/)).toBeNull();
    expect(screen.queryByText(/access_denied/)).toBeNull();
  });
});

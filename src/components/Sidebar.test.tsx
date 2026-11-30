import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => {
  const current = {
    user: { uid: "user-a", email: "alice@nexuss.in" },
    signOut: vi.fn().mockResolvedValue(undefined)
  };
  const emptyStatus = (provider: string) => ({
    provider,
    method: "native_api",
    native_rest_allowed: true,
    mcp_required_from: "not_applicable",
    billing_enforcement_from: "not_applicable",
    required_access_after_enforcement: "native_api",
    deferred_features: [],
    configured: true,
    configuration_error: null,
    scopes: [],
    connection: null
  });
  return {
    authStoreMock: {
      state: current,
      // Callable hook (Sidebar uses `useAuthStore((s) => s.user)`) and the
      // getState/setState surface the chat store relies on.
      useAuthStore: Object.assign(
        (selector: (state: unknown) => unknown) =>
          selector(mocks.authStoreMock.state),
        { getState: () => mocks.authStoreMock.state, setState: () => {} }
      )
    },
    signOutMock: current.signOut,
    integration: {
      listTools: vi.fn().mockResolvedValue({ tools: [] }),
      listExecutions: vi.fn().mockResolvedValue({ items: [] }),
      listConnections: vi.fn().mockResolvedValue({ connections: [] }),
      approve: vi.fn().mockResolvedValue({}),
      reject: vi.fn().mockResolvedValue({}),
      disconnect: vi.fn().mockResolvedValue({}),
      startGoogleDriveOAuth: vi.fn().mockResolvedValue({
        authorization_url: "https://accounts.google.com/auth",
        state_expires_in: 600
      }),
      getGoogleDriveStatus: vi.fn(() => Promise.resolve(emptyStatus("google_drive"))),
      disconnectGoogleDrive: vi.fn().mockResolvedValue({}),
      startGoogleSheetsOAuth: vi.fn().mockResolvedValue({
        authorization_url: "https://accounts.google.com/auth",
        state_expires_in: 600
      }),
      getGoogleSheetsStatus: vi.fn(() => Promise.resolve(emptyStatus("google_sheets"))),
      disconnectGoogleSheets: vi.fn().mockResolvedValue({}),
      startGmailOAuth: vi.fn().mockResolvedValue({
        authorization_url: "https://accounts.google.com/auth",
        state_expires_in: 600
      }),
      getGmailStatus: vi.fn(() => Promise.resolve(emptyStatus("gmail"))),
      disconnectGmail: vi.fn().mockResolvedValue({}),
      startOutlookOAuth: vi.fn().mockResolvedValue({
        authorization_url: "https://login.microsoftonline.com/auth",
        state_expires_in: 600
      }),
      getOutlookStatus: vi.fn(() => Promise.resolve(emptyStatus("outlook"))),
      disconnectOutlook: vi.fn().mockResolvedValue({})
    }
  };
});

vi.mock("@/store/useAuthStore", () => ({
  useAuthStore: mocks.authStoreMock.useAuthStore
}));

vi.mock("@/services/chat", () => ({
  chatService: { sendStream: vi.fn() }
}));

vi.mock("@/services/settings", () => ({
  settingsService: { get: vi.fn(), update: vi.fn() }
}));

vi.mock("@/services/integrations", () => ({
  integrationService: mocks.integration
}));

import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import Sidebar from "@/components/Sidebar";
import { useChatStore } from "@/store";
import db from "@/lib/db/db";

beforeEach(async () => {
  window.localStorage.clear();
  window.history.pushState({}, "", "/");
  await db.transaction("rw", db.chats, db.messages, async () => {
    await db.chats.clear();
    await db.messages.clear();
  });
  useChatStore.setState({
    currentChat: null,
    chats: [],
    messages: [],
    provider: "groq",
    model: "llama-3.3-70b-versatile",
    loading: false,
    error: null,
    isStreaming: false,
    streamingMessageId: null,
    fallbackNotice: null,
    theme: "light"
  });
  mocks.signOutMock.mockClear();
});

afterEach(() => {
  cleanup();
  window.history.pushState({}, "", "/");
  vi.clearAllMocks();
});

function renderSidebar() {
  return render(<Sidebar isOpen onClose={() => {}} />);
}

describe("Sidebar footer actions", () => {
  it("shows Settings and Log out as permanent actions alongside the profile", () => {
    renderSidebar();
    expect(screen.getByText("Settings")).toBeInTheDocument();
    expect(screen.getByText("Log out")).toBeInTheDocument();
    expect(screen.getByText("alice@nexuss.in")).toBeInTheDocument();
  });

  it("calls the existing signOut flow when Log out is clicked", () => {
    renderSidebar();
    fireEvent.click(screen.getByText("Log out"));
    expect(mocks.signOutMock).toHaveBeenCalledTimes(1);
  });

  it("opens the existing Settings modal when Settings is clicked", () => {
    renderSidebar();
    expect(screen.queryByText("SETTINGS")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Settings"));
    expect(screen.getByText("SETTINGS")).toBeInTheDocument();
  });
});

describe("OAuth callback navigation", () => {
  it("opens Integrations from the OAuth callback destination", async () => {
    window.history.pushState(
      {},
      "",
      "/settings?tab=integrations&drive=connected"
    );
    renderSidebar();

    expect(screen.getByText("SETTINGS")).toBeInTheDocument();
    expect(
      await screen.findByText("Google Drive — Native API Plugin")
    ).toBeInTheDocument();
    expect(await screen.findByText("Google Drive connected.")).toBeInTheDocument();
  });

  it("reopens Integrations when the callback destination is refreshed", async () => {
    window.history.pushState({}, "", "/settings?tab=integrations");

    const first = renderSidebar();
    expect(await screen.findByText("Google Drive — Native API Plugin")).toBeTruthy();
    first.unmount();

    renderSidebar();
    expect(await screen.findByText("Google Drive — Native API Plugin")).toBeTruthy();
  });

  it("ignores unknown tab values and leaves Settings closed", () => {
    window.history.pushState({}, "", "/settings?tab=not-a-real-tab");
    renderSidebar();
    expect(screen.queryByText("SETTINGS")).not.toBeInTheDocument();
  });

  it("shows a safe error state without leaking error details", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    window.history.pushState(
      {},
      "",
      "/settings?tab=integrations&drive=error&code=SENSITIVE_CODE&error=access_denied"
    );
    renderSidebar();

    try {
      expect(
        await screen.findByText(/authorization did not complete/i)
      ).toBeInTheDocument();
      expect(screen.queryByText(/SENSITIVE_CODE/)).toBeNull();
      expect(screen.queryByText(/access_denied/)).toBeNull();
      expect(logSpy).not.toHaveBeenCalledWith(
        expect.stringContaining("SENSITIVE_CODE")
      );
    } finally {
      logSpy.mockRestore();
    }
  });

  it("keeps existing Settings tab navigation functional", async () => {
    renderSidebar();
    fireEvent.click(screen.getByText("Settings"));
    fireEvent.click(screen.getByRole("button", { name: "Integrations" }));
    expect(
      await screen.findByText("Google Drive — Native API Plugin")
    ).toBeInTheDocument();
  });
});
/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";

const active = {
  authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2",
  revocation_intents_enabled: true,
  session: {
    session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-26T00:00:00Z", last_seen_at: "2026-09-26T00:00:00Z",
    idle_expires_at: "2026-09-26T00:30:00Z", absolute_expires_at: "2026-09-26T04:00:00Z"
  }
};
const empty = { reports: [], active_count: 0, next_cursor: null, retention: {
  policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
} };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function mount(fetcher: typeof fetch) {
  vi.stubGlobal("fetch", withDisabledAccountExtensions(fetcher));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<AccountSessionProvider account={account}><App /></AccountSessionProvider>);
  return account;
}

describe("R5 absent-history first-use presentation", () => {
  it("uses the ordinary validated session, empty history and no automatic generation", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/session") return json(active);
      if (url === "/api/v1/research-products") return json({
        operation: "research_job_list", available: false, jobs: []
      });
      if (url === "/api/v1/reports") return json(empty);
      if (url === "/api/v1/reports?view=capacity") return json({ active_count: 0, retention: empty.retention });
      if (url === "/api/v1/sessions/revocation-intent") return json({ outcome: "empty", intent: null });
      throw new Error("Unexpected request " + url);
    });
    const account = mount(fetcher);
    const library = within(screen.getByRole("navigation", { name: "Product destinations" })).getByRole("link", { name: "Library" });
    expect(library).toBeVisible();
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(document.body).not.toHaveTextContent(/reset.*password|wrong password|last_password_reset/i);
    fireEvent.click(library);
    await act(async () => { await vi.dynamicImportSettled(); });
    await screen.findByRole("heading", { name: "Recent reports" });
    expect(fetcher.mock.calls.every(([url, init]) => {
      const method = init?.method ?? "GET";
      return url === "/api/v1/sessions/revocation-intent" ? method === "POST" : method === "GET" &&
        ["/api/v1/session", "/api/v1/reports", "/api/v1/reports?view=capacity",
          "/api/v1/research-products"].includes(String(url));
    })).toBe(true);
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/research-products")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/session")).toHaveLength(1);
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });
  it("keeps uncertain confirmation closed without disclosing history or replaying work", async () => {
    const fetcher = vi.fn(async () => new Response(JSON.stringify({
      data: null, warnings: [], errors: [{ code: "service_unavailable" }]
    }), { status: 503, headers: { "Content-Type": "application/json" } }));
    const account = mount(fetcher);
    await screen.findByRole("button", { name: "Check login status" });
    expect(account.snapshot().status).toBe("unavailable");
    expect(screen.queryByLabelText("Game name")).not.toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/wrong password|never.*reset|last_password_reset|account exists/i);
    await act(async () => { await Promise.resolve(); });
    expect(fetcher).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Check login status" }));
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    await screen.findByRole("button", { name: "Check login status" });
    expect(account.snapshot().status).toBe("unavailable");
    expect(screen.queryByLabelText("Game name")).not.toBeInTheDocument();
  });
});

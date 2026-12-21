/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";

const active = {
  authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session: { session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-25T00:00:00Z", last_seen_at: "2026-09-25T00:00:00Z",
    idle_expires_at: "2026-09-25T00:30:00Z", absolute_expires_at: "2026-09-25T04:00:00Z" }
};
const anonymous = { authenticated: false, csrf_token: null, session: null };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const failure = (status: number) => new Response(JSON.stringify({
  data: null, warnings: [], errors: [{ code: status === 401 ? "authentication_required"
    : status === 403 ? "forbidden" : status === 429 ? "rate_limited" : "service_unavailable" }]
}), { status, headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
function mount(fetcher: ReturnType<typeof vi.fn>) {
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<AccountSessionBoundary account={account}><p>Previous owner private report</p></AccountSessionBoundary>);
  return account;
}
afterEach(() => { accounts.forEach(account => account.dispose()); accounts.length = 0; });

describe("R5 account error controls through actual transport", () => {
  it.each([
    [200, "anonymous", "Sign in to continue.", "Sign in"],
    [401, "anonymous", "Your GameMarketLens login is no longer available.", "Sign in"],
    [403, "unavailable", "This action is not available.", "Check login status"],
    [429, "unavailable", "Too many requests.", "Check login status"],
    [503, "unavailable", "We couldn't confirm your login status. This doesn't mean your login has expired.", "Check login status"],
  ])("renders bootstrap %i with an explicit next step and no replay", async (status, expected, note, action) => {
    const fetcher = vi.fn(async (url: string) => url === "/api/v1/auth/capabilities"
      ? json({ public_sign_up_enabled: false })
      : status === 200 ? json(anonymous) : failure(Number(status)));
    const account = mount(fetcher);
    await waitFor(() => expect(account.snapshot().status).toBe(expected));
    expect(screen.queryByText("Previous owner private report")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(String(note));
    expect(screen.getByRole("button", { name: String(action) })).toBeEnabled();
    const before = fetcher.mock.calls.length;
    await act(async () => { await Promise.resolve(); });
    expect(fetcher).toHaveBeenCalledTimes(before);
    expect(fetcher.mock.calls.every(([url]) => ["/api/v1/session", "/api/v1/auth/capabilities"].includes(url))).toBe(true);
  });

  it.each([401, 403])("clears on protected 401 or a failed independent check after %i without replay", async status => {
    let sessions = 0;
    const fetcher = vi.fn(async (url: string) => url === "/api/v1/session" && ++sessions === 1 ? json(active) : failure(status));
    const account = mount(fetcher);
    await screen.findByText("Previous owner private report");
    const old = account.lease(), cleanup = vi.fn();
    account.cleanupOnInvalidation(cleanup);
    await act(async () => { await account.inventory().catch(() => undefined); });
    expect(cleanup).toHaveBeenCalledTimes(1);
    expect(old.current()).toBe(false);
    expect(account.snapshot().status).toBe(status === 401 ? "anonymous" : "unavailable");
    expect(screen.queryByText("Previous owner private report")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(status === 401 ? "Sign in again" : "We couldn't confirm your login status.");
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/session")).toHaveLength(status === 401 ? 1 : 2);
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/sessions")).toHaveLength(1);
  });

  it("rejects callback HTML as JSON and never exposes injected provider text", async () => {
    const fetcher = vi.fn(async () => new Response("<script>PRIVATE-PROVIDER</script>", {
      status: 503, headers: { "Content-Type": "text/html" }
    }));
    const account = mount(fetcher);
    await waitFor(() => expect(account.snapshot().status).toBe("unavailable"));
    expect(document.body).not.toHaveTextContent("PRIVATE-PROVIDER");
    expect(document.querySelector("script")).toBeNull();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Check login status" })).toBeEnabled();
  });

  it("an explicit Retry checks session after an uncertain logout without repeating it", async () => {
    let reads = 0;
    const fetcher = vi.fn(async (url: string) => {
      if (url === "/api/v1/session") return json(++reads === 1 ? active : anonymous);
      if (url === "/api/v1/auth/capabilities") return json({ public_sign_up_enabled: false });
      throw new TypeError("PRIVATE-LOST-RESPONSE");
    });
    const account = mount(fetcher);
    await screen.findByText("Previous owner private report");
    await act(async () => { await account.mutate("logout"); });
    expect(screen.getByRole("status")).toHaveTextContent("uncertain");
    expect(document.body).not.toHaveTextContent("PRIVATE-LOST-RESPONSE");
    fireEvent.click(screen.getByRole("button", { name: "Check login status" }));
    await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/auth/logout")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/session")).toHaveLength(2);
    expect(screen.queryByText("Previous owner private report")).not.toBeInTheDocument();
  });
});

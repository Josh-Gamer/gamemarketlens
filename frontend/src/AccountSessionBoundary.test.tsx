/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";

const summary = { session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" };
const active = { authenticated: true, session: summary, csrf_token: "c1.test." + "a".repeat(43) };
const anonymous = { authenticated: false, session: null, csrf_token: null };
const response = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
function create() {
  vi.stubGlobal("fetch", withDisabledAccountExtensions(globalThis.fetch));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); return account;
}
afterEach(() => { accounts.forEach((account) => account.dispose()); accounts.length = 0; });
function openSecurity(advanced = false) {
  fireEvent.click(screen.getByRole("button", { name: "Account & security" }));
  if (advanced) fireEvent.click(screen.getByText("Technical details"));
}

describe("account boundary with actual session transport", () => {
  it("coalesces StrictMode bootstrap and exposes private children only after authenticated validation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockReturnValue(pending.promise); vi.stubGlobal("fetch", fetcher);
    const account = create();
    render(<StrictMode><AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary></StrictMode>);
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Checking login status");
    expect(fetcher).toHaveBeenCalledTimes(1);
    await act(async () => { pending.resolve(response(active)); });
    expect(await screen.findByText("Private report")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(active.csrf_token);
    expect(document.body).not.toHaveTextContent("s1.");
    expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
  });
  it.each([anonymous, { ...active, csrf_token: "invalid" }])("keeps anonymous and malformed session results closed %#", async (data) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(data)));
    const account = create(); render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await waitFor(() => expect(account.snapshot().status).not.toBe("checking"));
    expect(account.snapshot().status).toBe(data === anonymous ? "anonymous" : "unavailable");
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
  });
  it("cancels confirmation without a mutation and locks private work before one same-row rotation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(response(active)).mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = create();
    render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await screen.findByText("Private report");
    openSecurity(true);
    expect(screen.queryByRole("button", { name: "Replace login credentials", hidden: true })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));
    expect(fetcher).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    // Rotation remains a guarded transport capability without a routine account-page action.
    act(() => { void account.mutate("rotate"); void account.mutate("rotate"); });
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(2);
    await act(async () => { pending.resolve(response({ ...active, csrf_token: "c1.next." + "b".repeat(43) })); });
    expect(await screen.findByText("Private report")).toBeInTheDocument();
    expect(account.snapshot().session?.session_id).toBe(summary.session_id);
    expect(fetcher.mock.calls[1][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
  });
  it("discards an old inventory and its finally callback after rotation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(response(active)).mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce(response({ ...active, csrf_token: "c1.next." + "b".repeat(43) }));
    vi.stubGlobal("fetch", fetcher); const account = create();
    render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await screen.findByText("Private report");
    openSecurity();
    fireEvent.click(screen.getByText("Other login management"));
    fireEvent.click(screen.getByRole("button", { name: "Show or refresh logins" }));
    await act(async () => { await account.mutate("rotate"); });
    await act(async () => { pending.resolve(response({ sessions: [{ ...summary, is_current: true, browser_family: "chrome", operating_system_family: "windows" }] })); });
    expect(screen.queryByText("chrome / windows")).not.toBeInTheDocument();
    openSecurity();
    fireEvent.click(screen.getByText("Other login management"));
    expect(screen.getByRole("button", { name: "Show or refresh logins" })).toBeEnabled();
  });
  it("suspends private work on pagehide and performs a fresh bootstrap on bfcache restore", async () => {
    const pending = deferred<Response>();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(response(active)).mockReturnValueOnce(pending.promise));
    const account = create(); render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await screen.findByText("Private report");
    act(() => { window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true })); });
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
    act(() => { window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })); });
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
    await act(async () => { pending.resolve(response(anonymous)); });
    expect(account.snapshot().status).toBe("anonymous");
  });
  it("receives only a minimal peer signal, clears first and does not broadcast a loop", async () => {
    const posted: unknown[] = [];
    let channel: { onmessage: ((event: MessageEvent<unknown>) => void) | null } | undefined;
    class Channel {
      onmessage: ((event: MessageEvent<unknown>) => void) | null = null;
      constructor(readonly name: string) { channel = this; }
      postMessage(value: unknown) { posted.push(value); }
      close() {}
    }
    vi.stubGlobal("BroadcastChannel", Channel);
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(response(active)).mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = create();
    render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await screen.findByText("Private report");
    act(() => { channel?.onmessage?.(new MessageEvent("message", { data: { owner: "untrusted" } })); });
    expect(fetcher).toHaveBeenCalledTimes(1);
    act(() => { channel?.onmessage?.(new MessageEvent("message", { data: "invalidate" })); });
    expect(screen.queryByText("Private report")).not.toBeInTheDocument();
    expect(posted).toEqual([]);
    await act(async () => { pending.resolve(response(anonymous)); });
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
      "/api/v1/session", "/api/v1/session", "/api/v1/auth/capabilities"
    ]);
    expect(posted).toEqual([]);
    expect(account.snapshot().status).toBe("anonymous");
  });
  it("returns cancel focus to its opener but discards old confirmation and exit focus after a new epoch", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(response(active)).mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = create();
    render(<AccountSessionBoundary account={account}><p>Private report</p></AccountSessionBoundary>);
    await screen.findByText("Private report");
    openSecurity(true);
    const opener = screen.getByRole("button", { name: "Sign out" });
    fireEvent.click(opener);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(opener).toHaveFocus();
    fireEvent.click(opener);
    const confirm = within(screen.getByRole("dialog")).getByRole("button", { name: "Sign out of GameMarketLens" });
    const mutate = vi.spyOn(account, "mutate");
    const oldFocus = vi.spyOn(opener, "focus");
    await act(async () => {
      const checking = account.revalidate("Synthetic peer changed session.");
      fireEvent.click(confirm);
      pending.resolve(response({ ...active, csrf_token: "c1.next." + "b".repeat(43) }));
      await checking;
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(mutate).not.toHaveBeenCalled();
    expect(oldFocus).not.toHaveBeenCalled();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});

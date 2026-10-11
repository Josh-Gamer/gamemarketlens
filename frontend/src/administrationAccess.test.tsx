/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { administrationRequest } from "./administrationRequests";
import {
  administrationAccessEnvelope, administrationSummaryEnvelope, isAdministrationAccess
} from "./administrationWire";
import { useAdministrationAccess } from "./useAdministrationAccess";

const active = {
  authenticated: true,
  session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-10-11T00:00:00Z",
    last_seen_at: "2026-10-11T01:00:00Z", idle_expires_at: "2026-10-11T02:00:00Z",
    absolute_expires_at: "2026-10-11T04:00:00Z" },
  csrf_token: "c1.test." + "a".repeat(43)
};
const access = { capabilities: ["observe"], reauthenticated: true };
const summary = { observed_at: "2026-10-11T01:00:00Z", has_unread: true };
const json = (data: unknown, status = 200, code?: string) => new Response(
  JSON.stringify({ data, warnings: [], errors: code ? [{ code }] : [] }),
  { status, headers: { "Content-Type": "application/json" } }
);
const accounts: AccountSession[] = [];
async function create() {
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
  accounts.push(account); await account.check(); return account;
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { resolve, promise };
}
afterEach(() => {
  cleanup(); accounts.splice(0).forEach(account => account.dispose());
  vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks();
});

describe("server-confirmed administration entry", () => {
  it.each([
    { capabilities: [], reauthenticated: true },
    { capabilities: ["manual_recovery"], reauthenticated: true },
    { capabilities: ["observe", "observe"], reauthenticated: true },
    { capabilities: ["observe", "adjust_allowance"], reauthenticated: true },
    { capabilities: ["observe"], reauthenticated: true, email: "administrator@example.invalid" },
    { capabilities: ["observe"], reauthenticated: "true" }
  ])("refuses malformed or email-bearing capability projection %#", value => {
    expect(isAdministrationAccess(value)).toBe(false);
  });

  it("shows entry only after server confirmation and reads the independent unread summary", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce(json(summary));
    vi.stubGlobal("fetch", fetcher);
    const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    expect(result.current.entry.status).toBe("checking");
    await act(async () => pending.resolve(json(access)));
    await waitFor(() => expect(result.current.entry).toEqual({
      status: "ready", access, unread: true, summaryFailure: null
    }));
    expect(fetcher.mock.calls.map(call => call[0])).toEqual([
      "/api/v1/session", "/api/v1/administration/access", "/api/v1/administration/incidents/summary"
    ]);
    expect(fetcher.mock.calls[2][1]).toMatchObject({
      method: "POST", body: "{}", cache: "no-store", credentials: "same-origin", redirect: "error"
    });
    expect(fetcher.mock.calls[2][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
  });

  it("keeps the confirmed entry before management reauthentication without requesting protected summary data", async () => {
    const pendingAccess = { ...access, reauthenticated: false };
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(pendingAccess));
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry).toEqual({
      status: "ready", access: pendingAccess, unread: null, summaryFailure: null
    }));
    act(() => result.current.refreshSummary());
    expect(fetcher.mock.calls.map(call => call[0])).toEqual([
      "/api/v1/session", "/api/v1/administration/access"
    ]);
    fetcher.mockResolvedValueOnce(json(access)).mockResolvedValueOnce(json(summary));
    act(() => result.current.retry());
    await waitFor(() => expect(result.current.entry).toMatchObject({ status: "ready", unread: true }));
    expect(fetcher.mock.calls.filter(call => call[0].endsWith("/summary"))).toHaveLength(1);
  });

  it("discards a late unread response when the renewed access requires management confirmation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(access))
      .mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3));
    fetcher.mockResolvedValueOnce(json({ ...access, reauthenticated: false }));
    act(() => result.current.retry());
    await waitFor(() => expect(result.current.entry).toMatchObject({
      status: "ready", access: { reauthenticated: false }, unread: null
    }));
    await act(async () => pending.resolve(json(summary)));
    expect(result.current.entry).toMatchObject({ status: "ready", unread: null, summaryFailure: null });
    expect(fetcher).toHaveBeenCalledTimes(4);
  });

  it("keeps an ordinary user's 403 local and never requests incident data", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(json(null, 403, "access_denied"));
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry.status).toBe("denied"));
    expect(account.snapshot().status).toBe("authenticated");
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("clears previously confirmed administration when the summary observes revoked access", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(access))
      .mockResolvedValueOnce(json(null, 403, "access_denied"));
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry.status).toBe("denied"));
    expect(result.current.entry).not.toHaveProperty("access");
    expect(account.snapshot().status).toBe("authenticated");
  });

  it("treats disabled management as absent without altering login", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(json(null, 404, "not_found")));
    const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry.status).toBe("disabled"));
    expect(account.snapshot().status).toBe("authenticated");
  });

  it("retains confirmed entry but exposes a summary read failure as unknown, never zero unread", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(access))
      .mockResolvedValueOnce(json(null, 503, "service_unavailable"));
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry).toMatchObject({
      status: "ready", unread: null, summaryFailure: { code: "service_unavailable", outcomeUncertain: false }
    }));
    expect(fetcher).toHaveBeenCalledTimes(3);
    fetcher.mockResolvedValueOnce(json(access)).mockResolvedValueOnce(json({ ...summary, has_unread: false }));
    act(() => result.current.retry());
    await waitFor(() => expect(result.current.entry).toMatchObject({ status: "ready", unread: false, summaryFailure: null }));
    expect(fetcher).toHaveBeenCalledTimes(5);
  });

  it("clears synchronously across a hard account boundary and discards a late unread result", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(access))
      .mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const { result } = renderHook(() => useAdministrationAccess(account));
    await waitFor(() => expect(result.current.entry.status).toBe("ready"));
    act(() => account.invalidate());
    expect(result.current.entry.status).toBe("hidden");
    await act(async () => pending.resolve(json(summary)));
    expect(result.current.entry.status).toBe("hidden");
    expect(result.current.entry).not.toHaveProperty("access");
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it("retains the real session invalidation for a 401", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(json(null, 401, "authentication_required")));
    const account = await create(); const denied = vi.fn();
    await expect(administrationRequest(account, "administrationAccess", administrationAccessEnvelope,
      { signal: new AbortController().signal, forbidden: denied })).rejects.toHaveProperty("name", "AbortError");
    expect(account.snapshot().status).not.toBe("authenticated"); expect(denied).not.toHaveBeenCalled();
  });

  it("cannot let an old 403 invalidate a refreshed observation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce(json(active));
    vi.stubGlobal("fetch", fetcher); const account = await create(); const denied = vi.fn();
    const request = administrationRequest(account, "administrationAccess", administrationAccessEnvelope,
      { signal: new AbortController().signal, forbidden: denied });
    const rejection = expect(request).rejects.toHaveProperty("name", "AbortError");
    await account.check();
    pending.resolve(json(null, 403, "access_denied")); await rejection;
    expect(denied).not.toHaveBeenCalled(); expect(account.snapshot().status).toBe("authenticated");
  });

  it("bounds a passive query at 30 seconds with no recovery, renewal or automatic retry", async () => {
    vi.useFakeTimers();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockImplementationOnce(() => new Promise(() => undefined));
    vi.stubGlobal("fetch", fetcher); const account = await create();
    const request = administrationRequest(account, "administrationSummary", administrationSummaryEnvelope,
      { signal: new AbortController().signal, forbidden: vi.fn() });
    await vi.advanceTimersByTimeAsync(30_000);
    expect(await request).toMatchObject({ ok: false, failure: {
      code: "response_timeout", outcomeUncertain: false
    } });
    expect(fetcher).toHaveBeenCalledTimes(2); expect(account.snapshot().status).toBe("authenticated");
  });
});

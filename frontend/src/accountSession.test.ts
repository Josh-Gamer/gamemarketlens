/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";

const session = { session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" };
const active = { authenticated: true, session, csrf_token: "c1.test." + "a".repeat(43) };
const anonymous = { authenticated: false, session: null, csrf_token: null };
const json = (data: unknown, status = 200) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { status, headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
function create() { const account = new AccountSession(new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" })); accounts.push(account); return account; }
afterEach(() => { accounts.forEach((account) => account.dispose()); accounts.length = 0; });

describe("tab-local session epochs with real bounded transport", () => {
  it("coalesces StrictMode-style concurrent bootstrap and keeps c1 out of public state", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn(() => pending.promise); vi.stubGlobal("fetch", fetcher);
    const account = create();
    const first = account.check(); const second = account.check();
    expect(first).toBe(second); expect(fetcher).toHaveBeenCalledTimes(1);
    expect(() => account.lease()).toThrow();
    pending.resolve(json(active)); await first;
    expect(account.snapshot().status).toBe("authenticated");
    expect(JSON.stringify(account.snapshot())).not.toContain(active.csrf_token);
    expect(account.lease().csrf).toBe(active.csrf_token);
  });
  it("cancels old bootstrap and coalesces a burst of invalidations into one replacement", async () => {
    const old = deferred<Response>(); const fresh = deferred<Response>();
    const fetcher = vi.fn().mockReturnValueOnce(old.promise).mockReturnValueOnce(fresh.promise); vi.stubGlobal("fetch", fetcher);
    const account = create(); const first = account.check();
    for (let i = 0; i < 8; i++) void account.revalidate("Peer session changed.");
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    expect(fetcher.mock.calls[0][1].signal.aborted).toBe(true);
    fresh.resolve(json(anonymous)); await first;
    old.resolve(json(active)); await Promise.resolve(); await Promise.resolve();
    expect(account.snapshot().status).toBe("anonymous");
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("invalidates existing leases and cleanup before same-row rotation, then adopts only the new c1", async () => {
    const rotating = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(rotating.promise); vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check();
    const lease = account.lease(); const before = account.snapshot(); const cleanup = vi.fn(); account.cleanupOnInvalidation(cleanup);
    const operation = account.mutate("rotate");
    expect(account.snapshot().epoch).toBeGreaterThan(before.epoch);
    expect(account.snapshot().busy).toBe(true); expect(lease.current()).toBe(false); expect(cleanup).toHaveBeenCalledTimes(1);
    await account.mutate("logout"); expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls[1][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
    const replacement = { ...active, csrf_token: "c1.next." + "b".repeat(43) };
    rotating.resolve(json(replacement)); await operation;
    expect(account.snapshot().session?.session_id).toBe(session.session_id);
    expect(account.snapshot().observation).toBeGreaterThan(before.observation);
    expect(account.lease().csrf).toBe(replacement.csrf_token); expect(lease.current()).toBe(false);
  });
  it("does not replay uncertain mutations and keeps private state locked", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockRejectedValueOnce(new Error("sensitive transport detail")); vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check(); await account.mutate("logout");
    expect(account.snapshot().status).toBe("unavailable");
    expect(account.snapshot().session).toBeNull(); expect(account.snapshot().busy).toBe(false);
    expect(JSON.stringify(account.snapshot())).not.toContain("sensitive"); expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("drops a late mutation result after peer invalidation and rechecks instead", async () => {
    const old = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(old.promise).mockResolvedValueOnce(json(anonymous));
    vi.stubGlobal("fetch", fetcher); const account = create(); await account.check();
    const operation = account.mutate("rotate"); void account.revalidate();
    old.resolve(json(active)); await operation;
    await vi.waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
  it("posts the finite UI preference and navigates only with the untouched current URL", async () => {
    const url = "https://synthetic-issuer.test/authorize?state=x%2Fy&nonce=z";
    const fetcher = vi.fn().mockResolvedValue(json({ outcome: "authorization_started", authorization_url: url }));
    vi.stubGlobal("fetch", fetcher); const navigate = vi.fn(); const account = create();
    await account.startAuthorization("signIn", navigate);
    expect(fetcher.mock.calls[0][0]).toBe("/api/v1/auth/sign-in");
    expect(fetcher.mock.calls[0][1]).toMatchObject({ method: "POST", body: '{"ui_locale":"en"}', credentials: "same-origin", redirect: "error" });
    expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("X-GMI-CSRF");
    expect(navigate).toHaveBeenCalledExactlyOnceWith(url);
    expect(account.snapshot().status).not.toBe("authenticated");
  });
  it("cannot navigate from a stale initiation completion", async () => {
    const pending = deferred<Response>(); vi.stubGlobal("fetch", vi.fn(() => pending.promise));
    const account = create(); const navigate = vi.fn(); const operation = account.startAuthorization("signUp", navigate);
    account.invalidate(); pending.resolve(json({ outcome: "authorization_started", authorization_url: "https://issuer.test/?state=x" }));
    // Dispose prevents a queued recheck from issuing another request.
    account.dispose(); await operation; expect(navigate).not.toHaveBeenCalled();
  });
  it("keeps source failures local and checks a current unclassified 403 once", async () => {
    const fetcher = vi.fn(async () => json(active));
    vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check();
    const lease = account.lease();
    account.observeFailure({ ok: false, failure: { status: 502, code: "source_unavailable", outcomeUncertain: false } }, lease);
    expect(account.snapshot().status).toBe("authenticated");
    expect(fetcher).toHaveBeenCalledTimes(1);
    account.observeFailure({ ok: false, failure: { status: 403, code: "forbidden", outcomeUncertain: false } }, lease);
    expect(account.snapshot()).toMatchObject({ status: "checking", reviewingAccess: true });
    expect(lease.current()).toBe(false);
    await account.check();
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(lease.current()).toBe(true);
  });
  it.each(["valid", "unavailable"])("keeps the independent read deadline when a business 403 arrives late (%s)", async result => {
    const first = deferred<Response>(), review = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(review.promise);
    vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check();
    const lease = account.lease();
    vi.useFakeTimers();
    try {
      const original = account.inventory().catch((error: unknown) => (error as Error).name);
      await vi.advanceTimersByTimeAsync(29_990);
      first.resolve(Response.json({ data: null, warnings: [], errors: [{ code: "forbidden" }] }, { status: 403 }));
      await vi.advanceTimersByTimeAsync(20);
      expect(account.snapshot()).toMatchObject({ reviewingAccess: true, status: "checking" });
      expect(fetcher.mock.calls[2][1].signal.aborted).toBe(false);
      expect(lease.current()).toBe(false);
      const checking = account.check();
      if (result === "valid") review.resolve(json(active));
      else await vi.advanceTimersByTimeAsync(30_000);
      await checking;
      await original;
      expect(account.snapshot().status).toBe(result === "valid" ? "authenticated" : "unavailable");
      expect(lease.current()).toBe(result === "valid");
      expect(fetcher).toHaveBeenCalledTimes(3);
    } finally { vi.useRealTimers(); }
  });
  it.each(["retained", "revoked"])("requires a post-refusal read despite a valid older foreground reply (%s)", async outcome => {
    const original = deferred<Response>(), foreground = deferred<Response>(), review = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(original.promise)
      .mockReturnValueOnce(foreground.promise).mockReturnValueOnce(review.promise);
    vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check();
    const lease = account.lease(), before = account.snapshot();
    const work = account.inventory().catch((error: unknown) => (error as Error).name);
    const checking = account.check();
    const observations: string[] = [];
    account.subscribe(() => observations.push(account.snapshot().status));
    original.resolve(Response.json({ data: null, warnings: [], errors: [{ code: "forbidden" }] }, { status: 403 }));
    await vi.waitFor(() => expect(account.snapshot().reviewingAccess).toBe(true));
    lease.deny?.(403);
    foreground.resolve(json(active));
    await new Promise(resolve => setTimeout(resolve, 0));
    expect(account.snapshot()).toMatchObject({
      status: "checking", reviewingAccess: true, epoch: before.epoch, observation: before.observation
    });
    expect(observations).not.toContain("authenticated");
    expect(fetcher.mock.calls[2][1].signal.aborted).toBe(true);
    expect(() => account.lease()).toThrow();
    lease.deny?.(403);
    expect(fetcher.mock.calls.map(([path, init]) => [path, init.method])).toEqual([
      ["/api/v1/session", "GET"], ["/api/v1/sessions", "GET"], ["/api/v1/session", "GET"], ["/api/v1/session", "GET"]
    ]);
    review.resolve(json(outcome === "retained" ? active : anonymous));
    await checking;
    if (outcome === "retained") {
      expect(await work).toMatchObject({ ok: false, failure: { status: 403 } });
      expect(lease.current()).toBe(true);
    } else {
      expect(await work).toBe("AbortError");
      expect(account.snapshot().status).toBe("anonymous");
      expect(observations).not.toContain("authenticated");
    }
    expect(fetcher).toHaveBeenCalledTimes(4);
  });
  it("checks a fallback refusal received while a foreground read holds the business lease", async () => {
    const foreground = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(foreground.promise)
      .mockResolvedValueOnce(json(anonymous));
    vi.stubGlobal("fetch", fetcher);
    const account = create(); await account.check();
    const lease = account.lease();
    const checking = account.check();
    account.observeFailure({ ok: false, failure: { code: "forbidden", status: 403, outcomeUncertain: true } }, lease);
    foreground.resolve(json(active));
    await checking;
    expect(account.snapshot().status).toBe("anonymous");
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(lease.current()).toBe(false);
  });
  it("a stale 401 cannot invalidate a newer authenticated observation", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json(active))));
    const account = create(); await account.check(); const old = account.lease(); await account.revalidate();
    const epoch = account.snapshot().epoch;
    account.observeFailure({ ok: false, failure: { status: 401, code: "authentication_required", outcomeUncertain: false } }, old);
    expect(account.snapshot().epoch).toBe(epoch); expect(account.snapshot().status).toBe("authenticated");
  });
  it.each(["network", "401", "403", "invalid DTO", "deadline"])("clears a suspended candidate permanently on %s", async (failure) => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(pending.promise);
    vi.stubGlobal("fetch", fetcher); const account = create(); await account.check();
    const lease = account.lease(), cleanup = vi.fn(); account.cleanupOnInvalidation(cleanup);
    if (failure === "network") fetcher.mockReset().mockRejectedValueOnce(new Error("offline"));
    if (failure === "deadline") vi.useFakeTimers();
    try {
      const checking = account.check();
      if (failure === "deadline") await vi.advanceTimersByTimeAsync(30_000);
      else if (failure === "invalid DTO") pending.resolve(json({ ...active, csrf_token: "invalid" }));
      else if (failure !== "network") pending.resolve(new Response("untrusted", { status: Number(failure) }));
      await checking;
      expect(account.snapshot().status).toBe(failure === "401" ? "anonymous" : "unavailable");
      expect(account.snapshot().session).toBeNull();
      expect(cleanup).toHaveBeenCalledTimes(1); expect(lease.inFlight?.()).toBe(false);
      fetcher.mockResolvedValueOnce(json(active)); await account.check();
      expect(account.snapshot().status).toBe("authenticated"); expect(lease.current()).toBe(false);
    } finally { vi.useRealTimers(); }
  });
  it.each(["logout", "rotate", "revokeAll", "revokeOther", "peer", "signIn", "dispose"] as const)(
    "gives %s precedence over an in-progress same-session check", async (action) => {
      const pending = deferred<Response>();
      const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(pending.promise);
      vi.stubGlobal("fetch", fetcher); const account = create(); await account.check();
      const cleanup = vi.fn(), lease = account.lease(); account.cleanupOnInvalidation(cleanup);
      const checking = account.check();
      fetcher.mockImplementation(() => Promise.resolve(json(active)));
      let operation: Promise<void> = Promise.resolve();
      if (action === "peer") operation = account.revalidate("A peer changed the account.");
      else if (action === "dispose") account.dispose();
      else if (action === "signIn") operation = account.startAuthorization("signIn", vi.fn());
      else {
        fetcher.mockResolvedValueOnce(action === "rotate" ? json({ ...active, csrf_token: "c1.next." + "b".repeat(43) })
          : json({ outcome: "completed", operation: action === "revokeAll" ? "revoke_all" : action === "revokeOther" ? "revoke_other" : "logout" }));
        operation = account.mutate(action, action === "revokeOther" ? "00000000-0000-0000-0000-000000000002" : undefined);
      }
      expect(cleanup).toHaveBeenCalledTimes(1); expect(lease.inFlight?.()).toBe(false);
      await operation; await checking;
      const final = account.snapshot();
      pending.resolve(json(active)); await Promise.resolve(); await Promise.resolve();
      expect(account.snapshot()).toBe(final); expect(lease.current()).toBe(false);
    }
  );
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { SessionRevocationDialog } from "./SessionRevocationDialog";
import { createReportWorkflow } from "./reportWorkflow";

const current = "00000000-0000-0000-0000-000000000001";
const target = "00000000-0000-0000-0000-000000000002";
const id = "00000000-0000-0000-0000-000000000003";
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  session: { session_id: current, created_at: "2026-09-11T00:00:00Z",
    last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
    absolute_expires_at: "2026-09-11T04:00:00Z" } };
const intent = { intent_id: id, purpose: "revoke_other", target_session_id: target,
  expires_at: "2026-09-11T01:10:00Z", recent_authentication: true };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const failure = (status: number, code: string) => new Response(
  JSON.stringify({ data: null, warnings: [], errors: [{ code }] }),
  { status, headers: { "Content-Type": "application/json" } });
const pending = (item = intent) => json({ outcome: "pending", intent: item });
const accounts: AccountSession[] = [];
async function setup(fetcher: ReturnType<typeof vi.fn>) {
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check(); return account;
}
afterEach(() => { act(() => accounts.forEach((account) => account.dispose())); accounts.length = 0; });

describe("R5 purpose-bound recent authentication", () => {
  it.each(["r5-research-idle1800-absolute14400-v2", "r5-research-idle3600-absolute14400-v3"])("queries once after ordinary login with %s and renders an empty intent without error", async (policy) => {
    const fetcher = vi.fn().mockResolvedValueOnce(json({ ...active, session_policy: policy }))
      .mockResolvedValueOnce(json({ outcome: "empty", intent: null }));
    const account = await setup(fetcher);
    render(<SessionRevocationDialog account={account} restoreFocus={vi.fn()} />);
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(account.snapshot().busy).toBe(false));
    expect(account.snapshot().note).toBe("Current session confirmed.");
    expect(account.snapshot().revocationReadFailure).toBeNull();
    expect(account.snapshot().status).toBe("authenticated");
    expect(account.snapshot().revocationIntent).toBeNull();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/session", "/api/v1/sessions/revocation-intent"
    ]);
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({ action: "read" });
  });
  it("keeps a rejected automatic read visible without revocation or retry", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(failure(403, "forbidden"));
    const account = await setup(fetcher);
    render(<SessionRevocationDialog account={account} restoreFocus={vi.fn()} />);
    await waitFor(() => expect(account.snapshot().revocationReadFailure).toBe("forbidden"));
    expect(account.snapshot().note).toBe("Current session confirmed.");
    expect(screen.getByRole("region", { name: "Pending session confirmation" })).toHaveTextContent("security check rejected");
    expect(screen.getByRole("button", { name: "Retry confirmation check" })).toBeEnabled();
    expect(account.snapshot().revocationIntent).toBeNull();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it.each([
    [409, "reauthentication_required"], [403, "forbidden"], [503, "service_unavailable"]
  ])("retains ordinary private state on sensitive %i without retry", async (status, code) => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(pending())
      .mockResolvedValueOnce(failure(Number(status), String(code)));
    const account = await setup(fetcher), lease = account.lease(), clear = vi.fn();
    account.cleanupOnInvalidation(clear);
    await account.revocationIntent("create", "revoke_other", target);
    await account.confirmRevocation(id);
    expect(account.snapshot().status).toBe("authenticated");
    expect(lease.current()).toBe(true); expect(clear).not.toHaveBeenCalled();
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(fetcher.mock.calls[2][0]).toBe("/api/v1/sessions/" + target);
    expect(JSON.parse(fetcher.mock.calls[2][1].body)).toEqual({ intent_id: id });
    if (status === 409) expect(account.snapshot().revocationIntent?.recent_authentication).toBe(false);
    else expect(account.snapshot().revocationIntent).toBeNull();
    await account.confirmRevocation(id); expect(fetcher).toHaveBeenCalledTimes(3);
  });
  it("clears private state on a genuine 401 and never replays the revocation", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(pending())
      .mockResolvedValueOnce(failure(401, "authentication_required"))
      .mockResolvedValue(json({ authenticated: false, csrf_token: null, session: null }));
    const account = await setup(fetcher), lease = account.lease(), clear = vi.fn();
    account.cleanupOnInvalidation(clear);
    await account.revocationIntent("create", "revoke_other", target);
    await account.confirmRevocation(id);
    await vi.waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(clear).toHaveBeenCalledTimes(1); expect(lease.current()).toBe(false);
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/sessions/" + target)).toHaveLength(1);
  });
  it("requires explicit confirmation after reading a returned intent", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(pending())
      .mockResolvedValueOnce(json({ outcome: "completed", operation: "revoke_other" }));
    const account = await setup(fetcher);
    await account.revocationIntent("read");
    expect(fetcher).toHaveBeenCalledTimes(2);
    await account.confirmRevocation(target); expect(fetcher).toHaveBeenCalledTimes(2);
    await account.confirmRevocation(id);
    expect(account.snapshot().status).toBe("authenticated");
    expect(account.snapshot().revocationIntent).toBeNull();
    await account.confirmRevocation(id); expect(fetcher).toHaveBeenCalledTimes(3);
  });
  it.each(["en", "zh-CN", "zh-TW"] as const)("binds %s initiation to the exact pending intent and original CSRF", async (language) => {
    const url = "https://synthetic-issuer.test/authorize?state=one";
    const fetcher = vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(pending({ ...intent, recent_authentication: false }))
      .mockResolvedValueOnce(json({ outcome: "authorization_started", authorization_url: url }));
    const account = await setup(fetcher), navigate = vi.fn(), clear = vi.fn();
    account.setAuthorizationLanguage(language);
    account.cleanupOnInvalidation(clear);
    await account.revocationIntent("create", "revoke_other", target);
    await account.startAuthorization("signIn", navigate, target);
    expect(fetcher).toHaveBeenCalledTimes(2);
    await account.startAuthorization("signIn", navigate, id);
    expect(fetcher.mock.calls[2][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
    expect(JSON.parse(fetcher.mock.calls[2][1].body)).toEqual({ ui_locale: language, revocation_intent_id: id });
    expect(navigate).toHaveBeenCalledExactlyOnceWith(url);
    expect(clear).toHaveBeenCalledTimes(1);
    expect(account.snapshot().revocationIntent).toBeNull();
  });
  it("keeps an uncertain committed response closed to automatic retry", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(pending())
      .mockRejectedValueOnce(new TypeError("lost response"));
    const account = await setup(fetcher);
    await account.revocationIntent("create", "revoke_other", target);
    await account.confirmRevocation(id); await account.confirmRevocation(id);
    expect(account.snapshot().note).toContain("uncertain");
    expect(account.snapshot().status).toBe("authenticated");
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
  it("revokes all including the current session only after confirmation", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active))
      .mockResolvedValueOnce(json({ outcome: "pending", intent: { ...intent, purpose: "revoke_all", target_session_id: null } }))
      .mockResolvedValueOnce(json({ outcome: "completed", operation: "revoke_all" }));
    const account = await setup(fetcher), clear = vi.fn(); account.cleanupOnInvalidation(clear);
    await account.revocationIntent("create", "revoke_all"); expect(clear).not.toHaveBeenCalled();
    await account.confirmRevocation(id);
    expect(account.snapshot().status).toBe("anonymous"); expect(clear).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[2][0]).toBe("/api/v1/sessions/revoke-all");
  });
  it("renders returned confirmation with Cancel focused and no automatic mutation", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(pending())
      .mockResolvedValueOnce(json({ outcome: "cancelled", intent: null }));
    const account = await setup(fetcher), restore = vi.fn();
    render(<SessionRevocationDialog account={account} restoreFocus={restore} />);
    const cancel = await screen.findByRole("button", { name: "Cancel" });
    await waitFor(() => expect(cancel).toHaveFocus());
    expect(screen.getByText(target)).not.toBeVisible();
    fireEvent.click(screen.getByText("Selected login details"));
    expect(screen.getByText(target)).toBeVisible(); expect(fetcher).toHaveBeenCalledTimes(2);
    fireEvent.click(cancel);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(restore).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls.every(([url]) => url !== "/api/v1/sessions/" + target)).toBe(true);
  });
  it.each(["r5-research-idle1800-absolute14400-v2", "r5-research-idle3600-absolute14400-v3"])("does not coalesce an explicit history open into passive capacity with %s", async (policy) => {
    let resolve!: (value: Response) => void;
    const passive = new Promise<Response>((yes) => { resolve = yes; });
    const capacity = { active_count: 0, retention: {
      policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
    } };
    const fetcher = vi.fn().mockResolvedValueOnce(json({ ...active, session_policy: policy }))
      .mockReturnValueOnce(passive).mockResolvedValueOnce(json({ ...capacity, reports: [], next_cursor: null }));
    const account = await setup(fetcher), workflow = createReportWorkflow(account);
    workflow.ensureCapacity();
    await workflow.listReports();
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/session", "/api/v1/reports?view=capacity", "/api/v1/reports"
    ]);
    resolve(json(capacity));
    await vi.waitFor(() => expect(workflow.capacityStore.snapshot().status).toBe("ready"));
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it.each([false, true])("keeps V1 revocation without step-up for explicit fields=%s", async (explicitFields) => {
    const { authenticated, csrf_token, session } = active;
    const data = explicitFields ? { authenticated, csrf_token, session,
      session_policy: "r5-fresh-auth-300-v1", revocation_intents_enabled: false
    } : { authenticated, csrf_token, session };
    const fetcher = vi.fn(async (url: string) => {
      if (url === "/api/v1/session") return json(data);
      if (url === "/api/v1/sessions/" + target) return json({ outcome: "completed", operation: "revoke_other" });
      throw new Error("V1 must not request a revocation intent");
    });
    const account = await setup(fetcher);
    render(<SessionRevocationDialog account={account} restoreFocus={vi.fn()} />);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(1);
    await act(async () => { await account.mutate("revokeOther", target); });
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/session", "/api/v1/sessions/" + target, "/api/v1/session"
    ]);
    expect(account.snapshot().revocationEnabled).toBe(false);
  });

  it("returns focus to session status after a sensitive 401 removes the workspace", async () => {
    let expired = false;
    const fetcher = vi.fn(async (url: string) => {
      if (url === "/api/v1/session") return json(expired
        ? { authenticated: false, csrf_token: null, session: null } : active);
      if (url === "/api/v1/auth/capabilities") return json({ public_sign_up_enabled: false });
      if (url === "/api/v1/sessions/revocation-intent") return pending();
      if (url === "/api/v1/sessions/" + target) { expired = true; return failure(401, "authentication_required"); }
      throw new Error("Unexpected fixture request");
    });
    const account = await setup(fetcher);
    render(<AccountSessionBoundary account={account}><p>Private fixture</p></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("button", { name: "End this login" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await waitFor(() => expect(document.getElementById("account-session-status")).toHaveFocus());
    expect(screen.queryByText("Private fixture")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([url]) => url === "/api/v1/sessions/" + target)).toHaveLength(1);
  });
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountControls, AccountSessionProvider, PrivateWorkspace } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
    last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
    absolute_expires_at: "2026-09-11T04:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const fail = (status: number, code: string) => new Response(
  JSON.stringify({ data: null, warnings: [], errors: [{ code }] }),
  { status, headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.splice(0).forEach(a => a.dispose())); vi.useRealTimers(); });

function setup(read: () => Promise<Response>, language: "en" | "zh-CN" | "zh-TW" = "en",
  session: () => Promise<Response> = async () => json(active)) {
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/v1/session") return session();
    if (url === "/api/v1/auth/capabilities") return json({ public_sign_up_enabled: false });
    if (url !== "/api/v1/sessions/revocation-intent") throw new Error("Unexpected request");
    expect(JSON.parse(String(init?.body))).toEqual({ action: "read" });
    expect((init?.headers as Record<string, string>)["X-GMI-CSRF"]).toBe(active.csrf_token);
    return read();
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}>
      <div className="gml-account-strip"><AccountControls statusOnly /></div>
      <main id="main-content" tabIndex={-1}><PrivateWorkspace>
        <label>Draft<input defaultValue="Kept draft" /></label>
      </PrivateWorkspace></main>
    </AccountSessionProvider>
  </InterfaceLanguageProvider>);
  return { account, fetcher, reads: () => fetcher.mock.calls.filter(([url]) => url.endsWith("revocation-intent")) };
}

describe("optional session confirmation read recovery", () => {
  it.each([
    ["en", "Pending session confirmation", "Retry confirmation check", "security check rejected"],
    ["zh-CN", "待确认的会话操作", "重试读取确认状态", "安全校验"],
    ["zh-TW", "待確認的登入工作階段操作", "重試讀取確認狀態", "安全檢查"],
  ] as const)("keeps %s failure local until a successful explicit read", async (language, region, retry, reason) => {
    let recover = false;
    const { account, reads } = setup(async () => recover
      ? json({ outcome: "empty", intent: null }) : fail(403, "forbidden"), language);
    const notice = await screen.findByRole("region", { name: region });
    expect(notice).toHaveTextContent(reason);
    expect(account.snapshot().status).toBe("authenticated");
    expect(account.snapshot().note).toBe("Current session confirmed.");
    expect(screen.getByRole("textbox", { name: "Draft" })).toHaveValue("Kept draft");
    expect(screen.queryByText("This action is not available.")).not.toBeInTheDocument();
    expect(document.querySelector("[data-session-quiet]")).toHaveAttribute("data-session-quiet", "false");
    await act(() => account.check());
    expect(screen.getByRole("region", { name: region })).toHaveTextContent(reason);
    expect(reads()).toHaveLength(1);
    recover = true;
    const retryButton = within(screen.getByRole("region", { name: region })).getByRole("button", { name: retry });
    retryButton.focus();
    fireEvent.click(retryButton);
    await waitFor(() => expect(screen.queryByRole("region", { name: region })).not.toBeInTheDocument());
    expect(reads()).toHaveLength(2);
    expect(account.snapshot().revocationReadFailure).toBeNull();
    expect(document.getElementById("main-content")).toHaveFocus();
    expect(document.querySelector("[data-session-quiet]")).toHaveAttribute("data-session-quiet", "true");
    expect(screen.getByRole("textbox", { name: "Draft" })).toHaveValue("Kept draft");
  });

  it.each([
    [429, "rate_limited", "rate_limited", "too many requests"],
    [503, "service_unavailable", "unavailable", "temporarily unavailable"],
  ] as const)("keeps %i distinct without automatic retry", async (status, code, reason, text) => {
    const { account, reads } = setup(async () => fail(status, code));
    const notice = await screen.findByRole("region", { name: "Pending session confirmation" });
    expect(notice).toHaveTextContent(text);
    expect(account.snapshot().revocationReadFailure).toBe(reason);
    expect(account.snapshot().status).toBe("authenticated");
    expect(reads()).toHaveLength(1);
  });

  it("distinguishes a connection failure from a security rejection", async () => {
    const { account, reads } = setup(async () => { throw new TypeError("synthetic offline"); });
    expect(await screen.findByRole("region", { name: "Pending session confirmation" })).toHaveTextContent("network connection failed");
    expect(account.snapshot().revocationReadFailure).toBe("network");
    expect(reads()).toHaveLength(1);
  });

  it("rejects malformed responses locally without claiming no pending action", async () => {
    const { account } = setup(async () => json({ outcome: "empty", intent: {}, extra: true }));
    expect(await screen.findByRole("region", { name: "Pending session confirmation" })).toHaveTextContent("could not be verified");
    expect(account.snapshot().revocationReadFailure).toBe("invalid_response");
    expect(account.snapshot().revocationIntent).toBeNull();
  });

  it("keeps an in-flight retry single and ignores a late result after invalidation", async () => {
    let finish!: (response: Response) => void;
    let first = true;
    let rechecking = false;
    let finishSession!: (response: Response) => void;
    const { account, reads } = setup(async () => {
      if (first) { first = false; return fail(403, "forbidden"); }
      return new Promise<Response>(resolve => { finish = resolve; });
    }, "en", async () => rechecking
      ? new Promise<Response>(resolve => { finishSession = resolve; }) : json(active));
    const retry = await screen.findByRole("button", { name: "Retry confirmation check" });
    fireEvent.click(retry);
    expect(retry).toBeDisabled();
    await act(() => account.revocationIntent("read"));
    expect(reads()).toHaveLength(2);
    rechecking = true;
    act(() => account.invalidate());
    await act(async () => { finish(json({ outcome: "empty", intent: null })); });
    expect(account.snapshot().status).toBe("checking");
    expect(account.snapshot().revocationReadFailure).toBeNull();
    expect(screen.queryByRole("textbox", { name: "Draft" })).not.toBeInTheDocument();
    expect(reads()).toHaveLength(2);
    await act(async () => { finishSession(fail(401, "authentication_required")); });
    expect(account.snapshot().status).toBe("anonymous");
    expect(reads()).toHaveLength(2);
  });

  it("bounds a stalled explicit read without ending the valid session", async () => {
    let first = true;
    const { account, reads } = setup(async () => {
      if (first) { first = false; return fail(503, "service_unavailable"); }
      return new Promise<Response>(() => undefined);
    });
    const retry = await screen.findByRole("button", { name: "Retry confirmation check" });
    vi.useFakeTimers();
    fireEvent.click(retry);
    await act(() => vi.advanceTimersByTimeAsync(29_999));
    expect(account.snapshot().busy).toBe(true);
    expect(account.snapshot().status).toBe("authenticated");
    await act(() => vi.advanceTimersByTimeAsync(1));
    expect(account.snapshot().busy).toBe(false);
    expect(account.snapshot().revocationReadFailure).toBe("timeout");
    expect(screen.getByRole("region", { name: "Pending session confirmation" })).toHaveTextContent("timed out");
    expect(screen.getByRole("textbox", { name: "Draft" })).toHaveValue("Kept draft");
    expect(reads()).toHaveLength(2);
  });

  it("still clears private work for a genuine read 401", async () => {
    const { account, reads } = setup(async () => fail(401, "authentication_required"));
    await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(account.snapshot().revocationReadFailure).toBeNull();
    expect(screen.queryByRole("textbox", { name: "Draft" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry confirmation check" })).not.toBeInTheDocument();
    expect(reads()).toHaveLength(1);
  });
});

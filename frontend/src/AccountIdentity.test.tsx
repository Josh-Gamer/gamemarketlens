/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountMenu } from "./AccountMenu";
import { AccountControls, AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { isSessionData } from "./bffWire";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  account_email: "first@example.test",
  session: { session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-11T00:00:00Z", last_seen_at: "2026-09-11T01:00:00Z",
    idle_expires_at: "2026-09-11T01:30:00Z", absolute_expires_at: "2026-09-11T04:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { promise, resolve };
}
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function setup(fetcher: (path: string, init?: RequestInit) => Promise<Response>, language: InterfaceLanguage = "en") {
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) =>
    String(input) === "/api/v1/sessions/revocation-intent"
      ? Promise.resolve(json({ outcome: "empty", intent: null })) : fetcher(String(input), init));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<MemoryRouter><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}><AccountControls /><AccountMenu account={account} /></AccountSessionProvider>
  </InterfaceLanguageProvider></MemoryRouter>);
  return account;
}

describe("private current-account identity", () => {
  it.each([
    ["en", "Signed in", "Signed in as", "Sign out"],
    ["zh-CN", "已登录", "当前登录账号", "退出登录"],
    ["zh-TW", "已登入", "目前登入帳號", "登出"],
  ] as const)("shows the same email on the account page and expanded menu in %s", async (language, signedIn, label, signOut) => {
    const email = "long.account.".repeat(4) + "@example.test";
    setup(vi.fn().mockResolvedValue(json({ ...active, account_email: email })), language);
    await screen.findByText(email);
    expect(screen.getAllByText(email)).toHaveLength(1);
    const trigger = screen.getByRole("button", { name: signedIn });
    expect(trigger).not.toHaveTextContent(email);
    fireEvent.click(trigger);
    await screen.findByRole("menuitem", { name: signOut });
    expect(screen.getAllByText(email)).toHaveLength(2);
    expect(screen.getAllByText(label)).toHaveLength(2);
    expect(screen.getAllByRole("menuitem")).toHaveLength(1);
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("clears identity immediately during checks, replaces it on account switch and clears it on failure", async () => {
    const fresh = deferred<Response>(), failed = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(fresh.promise).mockReturnValue(failed.promise);
    const account = setup(fetcher);
    await screen.findByText(active.account_email);
    fireEvent.click(screen.getByRole("button", { name: "Signed in" }));
    await screen.findByRole("menuitem", { name: "Sign out" });
    let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    expect(account.snapshot().accountEmail).toBeNull();
    expect(screen.queryByText(active.account_email)).not.toBeInTheDocument();
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    await act(async () => {
      fresh.resolve(json({ ...active, account_email: "second@example.test",
        csrf_token: "c1.other." + "b".repeat(43),
        session: { ...active.session, session_id: "00000000-0000-0000-0000-000000000002" } }));
      await checking;
    });
    expect(await screen.findByText("second@example.test")).toBeVisible();
    expect(screen.queryByText(active.account_email)).not.toBeInTheDocument();
    act(() => { checking = account.check(); });
    expect(screen.queryByText("second@example.test")).not.toBeInTheDocument();
    await act(async () => { failed.resolve(new Response("", { status: 503 })); await checking; });
    expect(account.snapshot().accountEmail).toBeNull();
    expect(account.snapshot().status).toBe("unavailable");
  });

  it("does not restore an email from a response arriving after invalidation", async () => {
    const stale = deferred<Response>(), fresh = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(stale.promise).mockReturnValue(fresh.promise);
    const account = setup(fetcher);
    await screen.findByText(active.account_email);
    await waitFor(() => expect(account.snapshot().busy).toBe(false));
    let checking!: Promise<void>;
    act(() => { checking = account.check(); account.invalidate("Account changed"); });
    await act(async () => { stale.resolve(json(active)); });
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3));
    expect(account.snapshot().accountEmail).toBeNull();
    expect(screen.queryByText(active.account_email)).not.toBeInTheDocument();
    await act(async () => {
      fresh.resolve(json({ authenticated: false, session: null, csrf_token: null }));
      await checking;
    });
    expect(account.snapshot().accountEmail).toBeNull();
    expect(account.snapshot().status).toBe("anonymous");
  });

  it("clears email before logout completes and never carries it into anonymous state", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn((path: string) => path === "/api/v1/session" ? Promise.resolve(json(active))
      : path === "/api/v1/auth/logout" ? pending.promise : Promise.resolve(json({ public_sign_up_enabled: false })));
    const account = setup(fetcher);
    await screen.findByText(active.account_email);
    let logout!: Promise<void>;
    act(() => { logout = account.mutate("logout"); });
    expect(account.snapshot().accountEmail).toBeNull();
    expect(screen.queryByText(active.account_email)).not.toBeInTheDocument();
    await act(async () => { pending.resolve(json({ outcome: "completed", operation: "logout" })); await logout; });
    await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(account.snapshot().accountEmail).toBeNull();
  });

  it("accepts old projections and optional current email, but rejects malformed or anonymous identity", () => {
    const { account_email: email, ...old } = active;
    expect(email).toBe("first@example.test");
    expect(isSessionData(old)).toBe(true);
    expect(isSessionData({ ...active, account_email: null })).toBe(true);
    expect(isSessionData({ ...active, account_email: "甲@xn--fsqu00a.xn--0zwm56d" })).toBe(true);
    expect(isSessionData({ ...active, account_email: "local@localhost" })).toBe(true);
    for (const invalid of ["", "a\n@example.test", "a\u0000@example.test", "not-an-email", "a@@example.test", "a".repeat(255) + "@example.test", 7]) {
      expect(isSessionData({ ...active, account_email: invalid })).toBe(false);
    }
    expect(isSessionData({ authenticated: false, session: null, csrf_token: null, account_email: email })).toBe(false);
    expect(isSessionData({ ...active, owner_id: "private-owner" })).toBe(false);
  });
});

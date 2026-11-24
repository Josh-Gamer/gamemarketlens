/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountMenu } from "./AccountMenu";
import { AccountControls, AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";

const session = { session_id: "00000000-0000-0000-0000-000000000001",
  created_at: "2026-09-11T00:00:00Z", last_seen_at: "2026-09-11T01:00:00Z",
  idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" };
const active = { authenticated: true, session, csrf_token: "c1.test." + "a".repeat(43) };
const anonymous = { authenticated: false, session: null, csrf_token: null };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { promise, resolve };
}
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function setup(fetcher: ReturnType<typeof vi.fn>, language: InterfaceLanguage = "en") {
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<MemoryRouter initialEntries={["/research"]}><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}><AccountControls statusOnly /><AccountMenu account={account} /></AccountSessionProvider>
  </InterfaceLanguageProvider></MemoryRouter>);
  return account;
}
async function openLogout() {
  const trigger = await screen.findByRole("button", { name: "Signed in" });
  trigger.focus(); fireEvent.click(trigger);
  const signOut = await screen.findByRole("menuitem", { name: "Sign out" });
  expect(screen.getAllByRole("menuitem")).toEqual([signOut]);
  expect(screen.queryByRole("menuitem", { name: "Account & security" })).not.toBeInTheDocument();
  fireEvent.click(signOut);
  return { trigger, dialog: await screen.findByRole("dialog") };
}

describe("header account menu", () => {
  it("requires confirmation, preserves login on cancel and restores trigger focus", async () => {
    const fetcher = vi.fn().mockResolvedValue(json(active));
    setup(fetcher);
    const { trigger, dialog } = await openLogout();
    expect(dialog).toHaveTextContent("Saved reports and downloaded files will remain.");
    expect(dialog).toHaveTextContent("After signing out, you may be able to sign in again without entering your password.");
    expect(document.body).not.toHaveTextContent(session.session_id);
    expect(document.body).not.toHaveTextContent(active.csrf_token);
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it("sends one existing authenticated logout mutation after explicit confirmation", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockImplementation((path: string) => {
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (path === "/api/v1/auth/logout") return pending.promise;
      return Promise.resolve(json({ public_sign_up_enabled: false }));
    });
    const account = setup(fetcher);
    const { dialog } = await openLogout();
    const confirm = within(dialog).getByRole("button", { name: "Sign out of GameMarketLens" });
    fireEvent.click(confirm); fireEvent.click(confirm);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/auth/logout")).toHaveLength(1);
    const request = fetcher.mock.calls.find(([path]) => path === "/api/v1/auth/logout")!;
    expect(request[1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
    await act(async () => { pending.resolve(json({ outcome: "completed", operation: "logout" })); });
    await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
    expect(screen.getByRole("button", { name: "Signed out" })).toBeEnabled();
  });
  it("expires an open confirmation across a same-login check and rejects its old button", async () => {
    const fresh = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValue(fresh.promise);
    const account = setup(fetcher);
    const { dialog } = await openLogout();
    const confirm = within(dialog).getByRole("button", { name: "Sign out of GameMarketLens" });
    let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Checking…" })).toBeDisabled();
    fireEvent.click(confirm);
    await act(async () => { fresh.resolve(json(active)); await checking; });
    fireEvent.click(confirm);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("offers the secure sign-in action only after anonymous status is confirmed", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockReturnValueOnce(pending.promise).mockResolvedValue(json({ public_sign_up_enabled: false }));
    const account = setup(fetcher);
    const authorization = vi.spyOn(account, "startAuthorization").mockResolvedValue();
    expect(screen.getByRole("button", { name: "Checking…" })).toBeDisabled();
    expect(screen.queryByRole("menuitem", { name: "Sign in" })).not.toBeInTheDocument();
    await act(async () => { pending.resolve(json(anonymous)); });
    fireEvent.click(screen.getByRole("button", { name: "Signed out" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Sign in" }));
    expect(authorization).toHaveBeenCalledOnce();
    expect(authorization).toHaveBeenCalledWith("signIn", expect.any(Function), undefined, false);
    expect(fetcher.mock.calls.filter(([, request]) => request?.method === "POST")).toHaveLength(0);
  });
  it("offers a deliberate status check rather than treating unavailability as signed out", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockRejectedValueOnce(new TypeError("offline")).mockReturnValue(pending.promise);
    const account = setup(fetcher);
    fireEvent.click(await screen.findByRole("button", { name: "Unavailable" }));
    expect(screen.queryByRole("menuitem", { name: "Sign in" })).not.toBeInTheDocument();
    const retry = await screen.findByRole("menuitem", { name: "Check login status" });
    fireEvent.click(retry); fireEvent.click(retry);
    expect(fetcher).toHaveBeenCalledTimes(2);
    await act(async () => { pending.resolve(json(active)); await account.check(); });
    expect(screen.getByRole("button", { name: "Signed in" })).toBeEnabled();
  });
  it.each([
    ["en", "Signed in", "Sign out", "Sign out of GameMarketLens?", "Cancel"],
    ["zh-CN", "已登录", "退出登录", "确认退出 GameMarketLens？", "取消"],
    ["zh-TW", "已登入", "登出", "確認登出 GameMarketLens？", "取消"],
  ] as const)("localizes the menu and confirmation in %s", async (language, signedIn, signOut, title, cancel) => {
    setup(vi.fn().mockResolvedValue(json(active)), language);
    fireEvent.click(await screen.findByRole("button", { name: signedIn }));
    fireEvent.click(await screen.findByRole("menuitem", { name: signOut }));
    const dialog = await screen.findByRole("dialog", { name: title });
    expect(within(dialog).getByRole("button", { name: cancel })).toBeVisible();
  });
});

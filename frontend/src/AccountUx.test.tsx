/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { withEmptyCapacity } from "./test/capacityFetchFixture";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const anonymous = { authenticated: false, csrf_token: null, session: null };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((account) => account.dispose())); accounts.length = 0;
  window.history.replaceState(null, "", "/"); });
function setup(fetcher: ReturnType<typeof vi.fn>, realHistory = false) {
  window.history.replaceState(null, "", "/research");
  vi.stubGlobal("fetch", withDisabledAccountExtensions(realHistory ? fetcher as typeof fetch : withEmptyCapacity(fetcher as typeof fetch)));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  const view = render(<StrictMode><AccountSessionProvider account={account}><App /></AccountSessionProvider></StrictMode>);
  return { account, ...view };
}
const brand = () => screen.getByRole("link", { name: "GameMarketLens home" });
const noAuthorization = () => {
  expect(screen.queryByRole("button", { name: "Sign in" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Sign up" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
};
async function openSecurity(advanced = false) {
  fireEvent.click(screen.getByRole("link", { name: "Account" }));
  expect(await screen.findByRole("region", { name: "Account security details" })).toBeVisible();
  expect(window.location.pathname).toBe("/account");
  expect(screen.getByRole("link", { name: "Account" })).toHaveAttribute("aria-current", "page");
  if (advanced) fireEvent.click(screen.getByText("Technical details"));
}

describe("R4 account UX through actual AccountSession, BffTransport and App", () => {
  it("keeps a public shell during initial pending and anonymous without private initialization", async () => {
    const pending = deferred<Response>(), fetcher = vi.fn().mockReturnValue(pending.promise);
    setup(fetcher);
    const heading = brand(); expect(heading).toBeVisible(); noAuthorization();
    expect(screen.getByRole("link", { name: "Account" })).toHaveAccessibleDescription("Checking…");
    const navigation = screen.getByRole("navigation", { name: "Product destinations" });
    expect(within(navigation).getAllByRole("link").map(link => link.textContent)).toEqual(["Research", "Library", "Methodology"]);
    expect(within(screen.getByRole("banner")).getByRole("link", { name: "Account" })).toHaveAttribute("href", "/account");
    fireEvent.click(within(navigation).getByRole("link", { name: "Methodology" }));
    expect(window.location.pathname).toBe("/methodology");
    expect(screen.queryByLabelText("Game name")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(1);
    await act(async () => { pending.resolve(json(anonymous)); });
    expect(brand()).toBe(heading); expect(heading).toBeVisible();
    expect(screen.getByRole("link", { name: "Account" })).toHaveAccessibleDescription("Signed out");
    expect(screen.getByRole("region", { name: "Account" })).toHaveAttribute("data-session-quiet", "true");
    noAuthorization();
    fireEvent.click(screen.getByRole("link", { name: "Account" }));
    const signIn = screen.getByRole("button", { name: "Sign in" });
    expect(signIn).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Sign up" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Game name")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual(["/api/v1/session", "/api/v1/auth/capabilities"]);
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
  });
  it("offers one bounded retry on unavailable, without authorization or a private query", async () => {
    const pending = deferred<Response>(), fetcher = vi.fn().mockRejectedValueOnce(new TypeError("offline")).mockReturnValue(pending.promise);
    const { account } = setup(fetcher);
    const retry = await screen.findByRole("button", { name: "Check login status" });
    expect(screen.getByRole("link", { name: "Account" })).toHaveAccessibleDescription("Unavailable");
    expect(brand()).toBeVisible(); noAuthorization();
    expect(screen.getAllByText("We couldn't confirm your login status. This doesn't mean your login has expired.")).toHaveLength(1);
    expect(screen.queryByText("Your session could not be confirmed. Check again when ready.")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Game name")).not.toBeInTheDocument();
    fireEvent.click(retry); fireEvent.click(retry);
    expect(screen.getByRole("region", { name: "Account" })).toHaveAttribute("data-session-quiet", "false");
    expect(retry).toBeInTheDocument(); expect(retry).toBeDisabled();
    noAuthorization(); expect(fetcher).toHaveBeenCalledTimes(2);
    await act(async () => { pending.resolve(json(active)); await account.check(); });
    expect(account.snapshot().status).toBe("authenticated");
    const workspace = await screen.findByRole("region", { name: "Protected report workspace" });
    // Observe the real lazy boundary before querying its deferred input.
    await act(async () => { await vi.dynamicImportSettled(); });
    expect(await within(workspace).findByLabelText("Game name")).toBeVisible();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("keeps one checking notice when account details mount during a pending same-login check", async () => {
    const pending = deferred<Response>();
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(pending.promise);
    const { account } = setup(fetcher);
    await screen.findByLabelText("Game name");
    fireEvent.click(screen.getByRole("link", { name: "Methodology" }));
    let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    fireEvent.click(screen.getByRole("link", { name: "Account" }));
    expect(window.location.pathname).toBe("/account");
    expect(screen.getAllByText("Checking login status…")).toHaveLength(1);
    expect(screen.getByText("Current login").closest("section[hidden]")).toHaveAttribute("inert");
    expect(screen.queryByRole("region", { name: "Account security details" })).not.toBeInTheDocument();
    await act(async () => { pending.resolve(json(active)); await checking; });
    expect(screen.getByRole("region", { name: "Account security details" })).toBeVisible();
    expect(screen.queryByText("Checking login status…")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("folds technical values and only fetches inventory on an explicit request, retaining management confirmations", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json({ sessions: [
      { ...active.session, is_current: true, browser_family: "chrome", operating_system_family: "windows" },
      { ...active.session, session_id: "00000000-0000-0000-0000-000000000002", is_current: false, browser_family: "firefox", operating_system_family: "linux" }
    ] }));
    setup(fetcher); await screen.findByLabelText("Game name"); noAuthorization();
    expect(screen.getByRole("link", { name: "Account" })).toHaveAccessibleDescription("Signed in");
    expect(screen.queryByText(active.session.session_id)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Check login status" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Account & security" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Account" })).toHaveAttribute("data-session-quiet", "true");
    await openSecurity(); expect(fetcher).toHaveBeenCalledTimes(1);
    expect(screen.getByText(active.session.session_id)).not.toBeVisible();
    expect(screen.queryByRole("button", { name: "Replace login credentials", hidden: true })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out everywhere", hidden: true })).not.toBeVisible();
    fireEvent.click(screen.getByText("Other login management"));
    fireEvent.click(screen.getByRole("button", { name: "Show or refresh logins" }));
    const otherRecord = await screen.findByText("Firefox / Linux");
    expect(otherRecord).toBeVisible();
    expect(screen.queryByText("Chrome / Windows")).not.toBeInTheDocument();
    for (const label of ["End this login", "Sign out everywhere"]) {
      fireEvent.click(screen.getByRole("button", { name: label }));
      const dialog = screen.getByRole("dialog");
      expect(dialog).toHaveTextContent(/login/);
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    }
    expect(fetcher).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByText("Technical details"));
    expect(screen.getByText(active.session.session_id)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Replace login credentials" })).not.toBeInTheDocument();
  });
  it("clears history navigation before a changed credential can initialize a replacement private tree", async () => {
    const fresh = deferred<Response>();
    let sessionCalls = 0;
    const fetcher = vi.fn((url: string, init?: RequestInit) => {
      expect(init?.method ?? "GET").toBe("GET");
      if (url === "/api/v1/session") return ++sessionCalls === 1 ? Promise.resolve(json(active)) : fresh.promise;
      if (url === "/api/v1/research-products") return Promise.resolve(json({
        operation: "research_job_list", available: false, jobs: []
      }));
      if (url === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention: {
        policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
      } }));
      throw new Error("Unexpected private request: " + url);
    });
    const { account } = setup(fetcher, true); await screen.findByLabelText("Game name");
    const heading = brand();
    fireEvent.click(screen.getByRole("link", { name: "Library" }));
    // The entry shares its fresh report list with Library and discovers existing tasks once.
    await waitFor(() => expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/session", "/api/v1/reports", "/api/v1/research-products"
    ]));
    let checking!: Promise<void>; act(() => { checking = account.check(); });
    await act(async () => { fresh.resolve(json({ ...active, csrf_token: "c1.changed." + "b".repeat(43) })); await checking; });
    expect(brand()).toBe(heading);
    expect(await screen.findByLabelText("Game name")).toBeVisible();
    expect(screen.getByRole("link", { name: "Research" })).toHaveAttribute("aria-current", "page");
    expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method ?? "GET"])).toEqual([
      ["/api/v1/session", "GET"], ["/api/v1/reports", "GET"], ["/api/v1/research-products", "GET"],
      ["/api/v1/session", "GET"], ["/api/v1/reports", "GET"], ["/api/v1/research-products", "GET"]
    ]);
  });
  it.each([false, true])("keeps the same report workspace visible and respects focus choice during a soft check (%s)", async (userChoice) => {
    const fresh = deferred<Response>(), fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValue(fresh.promise);
    const { account } = setup(fetcher);
    const input = await screen.findByLabelText<HTMLInputElement>("Game name");
    const workspace = screen.getByRole("region", { name: "Protected report workspace" });
    const heading = brand(), frame = workspace.parentElement!;
    vi.spyOn(workspace, "getBoundingClientRect").mockImplementation(() => new DOMRect(0, 300, 1000, workspace.hidden ? 0 : 2400));
    fireEvent.change(input, { target: { value: "Retained draft" } }); input.focus();
    const focus = vi.spyOn(input, "focus");
    const retainedIcons = Array.from(frame.querySelectorAll("svg"));
    let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    expect(brand()).toBe(heading); expect(heading).toBeVisible(); noAuthorization();
    expect(input).toBeVisible(); expect(input).toBeDisabled();
    expect(workspace).not.toHaveAttribute("hidden"); expect(workspace).not.toHaveAttribute("inert");
    expect(frame).toHaveAttribute("data-session-layout", "revalidating");
    expect(workspace.getBoundingClientRect().height).toBe(2400);
    // Revalidation adds no spinner or replacement UI; retained content may contain status icons.
    expect(Array.from(frame.querySelectorAll("svg"))).toEqual(retainedIcons);
    expect(screen.getByRole("region", { name: "Account" })).toHaveAttribute("data-session-quiet", "true");
    expect(screen.getByRole("link", { name: "Account" })).toHaveAccessibleDescription("Checking…");
    expect(frame).not.toHaveAttribute("style"); expect(workspace).not.toHaveAttribute("style");
    expect(document.getElementById("account-session-status")).not.toHaveFocus();
    expect(focus).not.toHaveBeenCalled();
    expect(() => account.lease()).toThrow();
    fireEvent.submit(input.form!); expect(fetcher).toHaveBeenCalledTimes(2);
    if (userChoice) { heading.tabIndex = -1; heading.focus(); }
    await act(async () => { fresh.resolve(json(active)); await checking; });
    expect(screen.getByLabelText("Game name")).toBe(input); expect(input).toHaveValue("Retained draft");
    expect(input).toBeVisible(); expect(input).toBeEnabled();
    expect(Array.from(frame.querySelectorAll("svg"))).toEqual(retainedIcons);
    if (userChoice) { expect(heading).toHaveFocus(); expect(focus).not.toHaveBeenCalled(); }
    else { expect(input).toHaveFocus(); expect(focus).not.toHaveBeenCalled(); }
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("hides account details and expires the session portal through a soft check", async () => {
    const fresh = deferred<Response>(), fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValue(fresh.promise);
    const { account } = setup(fetcher); await screen.findByLabelText("Game name");
    await openSecurity(true);
    const details = screen.getByRole("region", { name: "Account security details" });
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    const confirm = within(screen.getByRole("dialog")).getByRole("button", { name: "Sign out of GameMarketLens" });
    let checking!: Promise<void>; act(() => { checking = account.check(); });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(); expect(details).not.toBeVisible();
    expect(document.getElementById("account-session-status")).toHaveFocus();
    fireEvent.click(confirm); expect(fetcher).toHaveBeenCalledTimes(2);
    await act(async () => { fresh.resolve(json(active)); await checking; });
    fireEvent.click(confirm); expect(fetcher).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(); expect(details).toBeVisible();
  });
  it.each([anonymous, { ...active, csrf_token: "c1.rotated." + "b".repeat(43) }])("clears drafts, dimensions and account disclosure at hard boundaries %#", async (next) => {
    const fresh = deferred<Response>(), fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValue(fresh.promise);
    const { account } = setup(fetcher); const input = await screen.findByLabelText<HTMLInputElement>("Game name");
    fireEvent.change(input, { target: { value: "Previous private draft" } });
    await openSecurity(true); const oldFrame = input.closest("[data-session-layout]")!;
    let checking!: Promise<void>; act(() => { checking = account.check(); });
    await act(async () => { fresh.resolve(json(next)); await checking; });
    expect(brand()).toBeVisible(); expect(input).not.toBeInTheDocument(); expect(oldFrame).not.toBeInTheDocument();
    expect(document.querySelector("[data-session-layout='pending']")).toBeNull();
    expect(screen.queryByRole("region", { name: "Account security details" })).not.toBeInTheDocument();
    if (next === anonymous) {
      fireEvent.click(screen.getByRole("link", { name: "Account" }));
      expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
    } else {
      expect(screen.getByLabelText("Game name")).toHaveValue("");
      expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Account" })).not.toHaveAttribute("aria-current");
    }
  });
});

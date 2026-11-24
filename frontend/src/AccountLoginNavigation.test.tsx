/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";

const anonymous = { authenticated: false, session: null, csrf_token: null };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const failed = () => new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }),
  { status: 503, headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>(yes => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function RouteProbe() {
  const route = useLocation(), navigate = useNavigate();
  return <aside aria-label="Test navigation"><output aria-label="Current route">{route.pathname}</output>
    <button onClick={() => void navigate(-1)}>Back</button><button onClick={() => void navigate(1)}>Forward</button></aside>;
}
function setup(path = "/account", deviceLogin = false) {
  const reply = deferred<Response>();
  const fetcher = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/v1/session") return json(anonymous);
    if (url === "/api/v1/auth/capabilities") return json({ public_sign_up_enabled: false, ...(deviceLogin ? { device_login_enabled: true } : {}) });
    if (url === "/api/v1/auth/sign-in") return reply.promise;
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  // Keep real authorization transport and capture only the browser departure.
  const original = account.startAuthorization.bind(account), departures = vi.fn();
  let depart: ((url: string) => void) | undefined;
  const start = vi.spyOn(account, "startAuthorization").mockImplementation((operation, callback, intent, keepDevice) => {
    depart = callback;
    return original(operation, departures, intent, keepDevice);
  });
  const view = render(<StrictMode><MemoryRouter initialEntries={[path]}>
    <AccountSessionProvider account={account}><RouteProbe /><App /></AccountSessionProvider>
  </MemoryRouter></StrictMode>);
  return { ...view, account, fetcher, reply, start, departures, depart: () => depart };
}
const route = () => screen.getByLabelText("Current route").textContent;
const authorization = { outcome: "authorization_started",
  authorization_url: "https://synthetic-issuer.test/authorize?state=x%2Fy&nonce=z" };

describe("login navigation through the real App", () => {
  it.each([false, true])("waits for the explicit submit and sends the chosen duration (remember=%s)", async remember => {
    const test = setup("/account", true);
    fireEvent.click(await screen.findByRole("button", { name: "Sign in" }));
    const choice = await screen.findByRole("checkbox", { name: "Keep me signed in on this device for 7 days" });
    expect(route()).toBe("/login");
    expect(choice).not.toBeChecked();
    expect(test.start).not.toHaveBeenCalled();
    if (remember) fireEvent.click(choice);
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    const posts = test.fetcher.mock.calls.filter(([path]) => path.endsWith("/auth/sign-in"));
    expect(posts).toHaveLength(1);
    expect(JSON.parse(String(posts[0][1]?.body))).toEqual(remember ? { ui_locale: "en", session_duration: "seven_days" } : { ui_locale: "en" });
    await act(async () => { test.reply.resolve(json(authorization)); });
    expect(test.departures).toHaveBeenCalledOnce();
  });
  it.each(["account", "header"] as const)("starts one authorization from the %s action and makes /login reachable", async source => {
    const test = setup();
    const signIn = await screen.findByRole("button", { name: "Sign in" });
    expect(await screen.findByText("Self-service registration is not available.")).toBeVisible();
    if (source === "header") {
      fireEvent.click(screen.getByRole("button", { name: "Signed out" }));
      const item = await screen.findByRole("menuitem", { name: "Sign in" });
      fireEvent.click(item); fireEvent.click(item);
    } else { fireEvent.click(signIn); fireEvent.click(signIn); }
    await waitFor(() => expect(route()).toBe("/login"));
    expect(screen.getByRole("heading", { name: "Sign in to GameMarketLens" })).toBeVisible();
    expect(document.getElementById("account-session-status")).toHaveTextContent("Opening secure sign-in");
    expect(test.start).toHaveBeenCalledOnce();
    const posts = test.fetcher.mock.calls.filter(([url]) => url === "/api/v1/auth/sign-in");
    expect(posts).toHaveLength(1);
    await act(async () => { test.reply.resolve(json(authorization)); });
    expect(test.departures).toHaveBeenCalledExactlyOnceWith(authorization.authorization_url);
    expect(test.account.snapshot().status).not.toBe("authenticated");
  });
  it("keeps a directly opened login page idle until its deliberate sign-in click", async () => {
    const test = setup("/login");
    const signIn = await screen.findByRole("button", { name: "Sign in" });
    expect(test.start).not.toHaveBeenCalled();
    fireEvent.click(signIn);
    expect(test.start).toHaveBeenCalledOnce();
    await act(async () => { test.reply.resolve(failed()); });
    expect(await screen.findByRole("button", { name: "Check login status" })).toBeEnabled();
    expect(test.start).toHaveBeenCalledOnce();
    expect(test.departures).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Sign in" })).not.toBeInTheDocument();
  });
  it("does not replay a failed authorization on Back/Forward and requires a fresh deliberate attempt", async () => {
    const test = setup();
    fireEvent.click(await screen.findByRole("button", { name: "Sign in" }));
    await act(async () => { test.reply.resolve(failed()); });
    const nav = within(screen.getByRole("complementary", { name: "Test navigation" }));
    fireEvent.click(nav.getByRole("button", { name: "Back" }));
    expect(route()).toBe("/account");
    fireEvent.click(nav.getByRole("button", { name: "Forward" }));
    expect(route()).toBe("/login");
    expect(test.start).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole("button", { name: "Check login status" }));
    const signIn = await screen.findByRole("button", { name: "Sign in" });
    expect(test.start).toHaveBeenCalledOnce();
    fireEvent.click(signIn);
    await waitFor(() => expect(test.start).toHaveBeenCalledTimes(2));
  });
  it.each(["leave", "leave-and-return", "unmount"] as const)("rejects late browser departure after %s", async action => {
    const test = setup();
    fireEvent.click(await screen.findByRole("button", { name: "Sign in" }));
    const callback = test.depart();
    expect(callback).toBeTypeOf("function");
    if (action === "unmount") test.unmount();
    else {
      const nav = within(screen.getByRole("complementary", { name: "Test navigation" }));
      fireEvent.click(nav.getByRole("button", { name: "Back" }));
      if (action === "leave-and-return") fireEvent.click(nav.getByRole("button", { name: "Forward" }));
    }
    expect(() => callback!(authorization.authorization_url)).toThrow("Sign-in route changed");
    await act(async () => { test.reply.resolve(failed()); });
    expect(test.start).toHaveBeenCalledOnce();
    expect(test.departures).not.toHaveBeenCalled();
  });
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { readPublicSignupCapability } from "./accountCapabilities";

const anonymous = { authenticated: false, csrf_token: null, session: null };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((yes) => { resolve = yes; });
  return { promise, resolve };
}
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach((account) => account.dispose()));
  accounts.length = 0;
});
function setup(capability: () => Promise<Response>, authorization?: () => Promise<Response>) {
  const fetcher = vi.fn((url: string) => {
    if (url === "/api/v1/session") return Promise.resolve(json(anonymous));
    if (url === "/api/v1/auth/capabilities") return capability();
    if (url === "/api/v1/auth/sign-up" || url === "/api/v1/auth/sign-in") {
      if (authorization) return authorization();
    }
    throw new Error("Unexpected synthetic request.");
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  const view = render(<StrictMode><AccountSessionBoundary account={account}><p>Private space</p></AccountSessionBoundary></StrictMode>);
  return { account, fetcher, ...view };
}
describe("R5 capability and explicit signup", () => {
  it.each([false, "true", 1, null, undefined])("fails closed for false or malformed capability %s", async (value) => {
    const { fetcher } = setup(() => Promise.resolve(json({ public_sign_up_enabled: value })));
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeEnabled();
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    await act(async () => {});
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
    expect(screen.queryByText("Private space")).not.toBeInTheDocument();
    expect(screen.getByText(/GameMarketLens does not receive your password/)).toBeInTheDocument();
    expect(document.querySelector("details")?.textContent).not.toMatch(/\bGMI\b/);
    expect(fetcher.mock.calls.filter(([path]) => path.includes("sign-up"))).toHaveLength(0);
  });
  it("keeps sign-in usable after unavailable capability, with no retry on remount or session checks", async () => {
    const { account, fetcher } = setup(() => Promise.reject(new Error("synthetic failure")),
      () => Promise.resolve(json({ outcome: "authorization_started", authorization_url: "https://identity.example.invalid/authorize?state=synthetic" })));
    await screen.findByText(/Registration status is temporarily unavailable/);
    const navigate = vi.fn();
    const original = account.startAuthorization.bind(account);
    vi.spyOn(account, "startAuthorization").mockImplementation((operation) => original(operation, navigate));
    await act(async () => { await account.check(); });
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/capabilities"))).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(navigate).toHaveBeenCalledTimes(1));
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/sign-in"))).toHaveLength(1);
  });
  it("uses actual signUp transport once, retains safe focus and explains email and allowance boundaries", async () => {
    const started = deferred<Response>();
    const { account, fetcher } = setup(() => Promise.resolve(json({ public_sign_up_enabled: true })), () => started.promise);
    const button = await screen.findByRole("button", { name: "Create account" });
    expect(screen.getByText(/GameMarketLens does not receive your password/)).toBeInTheDocument();
    expect(document.querySelector("details")?.textContent).not.toMatch(/\bGMI\b/);
    expect(screen.getByText(/does not grant research access/)).toBeInTheDocument();
    const navigate = vi.fn();
    const original = account.startAuthorization.bind(account);
    const authorize = vi.spyOn(account, "startAuthorization").mockImplementation((operation) => original(operation, navigate));
    button.focus();
    fireEvent.click(button); fireEvent.click(button);
    expect(authorize).toHaveBeenCalledTimes(1);
    expect(authorize).toHaveBeenCalledWith("signUp", expect.any(Function));
    expect(screen.getByRole("status")).toHaveFocus();
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
    const request = fetcher.mock.calls.find(([path]) => path.endsWith("/sign-up"));
    expect(request).toBeDefined();
    const call = vi.mocked(fetch).mock.calls.find(([path]) => path === "/api/v1/auth/sign-up")!;
    expect(call[1]).toMatchObject({ method: "POST", body: '{"ui_locale":"en"}', credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(navigate).not.toHaveBeenCalled();
    await act(async () => { started.resolve(json({ outcome: "authorization_started", authorization_url: "https://identity.example.invalid/authorize?state=synthetic" })); });
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/capabilities"))).toHaveLength(1);
  });
  it("activates prepared accounts without enabling public signup or granting access", async () => {
    const started = deferred<Response>();
    const { account, fetcher } = setup(() => Promise.resolve(json({ public_sign_up_enabled: false })), () => started.promise);
    await screen.findByText("Self-service registration is not available.");
    expect(screen.getByRole("button", { name: "Activate a prepared account" })).not.toBeVisible();
    expect(document.querySelector("details")).not.toHaveAttribute("open");
    fireEvent.click(screen.getByText("Registration, verification & account help"));
    const button = screen.getByRole("button", { name: "Activate a prepared account" });
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/sign-up"))).toHaveLength(0);
    const navigate = vi.fn(), original = account.startAuthorization.bind(account);
    const authorize = vi.spyOn(account, "startAuthorization").mockImplementation(operation => original(operation, navigate));
    button.focus(); fireEvent.click(button); fireEvent.click(button);
    expect(authorize).toHaveBeenCalledExactlyOnceWith("signUp", expect.any(Function));
    expect(screen.getByRole("status")).toHaveFocus();
    expect(vi.mocked(fetch).mock.calls.find(([path]) => path === "/api/v1/auth/sign-up")?.[1])
      .toMatchObject({ method: "POST", body: '{"ui_locale":"en"}', credentials: "same-origin", cache: "no-store", redirect: "error" });
    const url = "https://identity.example.invalid/authorize?state=controlled";
    await act(async () => { started.resolve(json({ outcome: "authorization_started", authorization_url: url })); });
    expect(navigate).toHaveBeenCalledExactlyOnceWith(url);
    expect(account.snapshot().status).not.toBe("authenticated");
    expect(screen.queryByText("Private space")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/sign-up"))).toHaveLength(1);
    expect(fetcher.mock.calls.some(([path]) => path.endsWith("/sign-in"))).toBe(false);
  });
  it.each([true, "false", null, undefined])("hides prepared activation for public or unknown capability %s", async value => {
    setup(() => Promise.resolve(json({ public_sign_up_enabled: value })));
    await screen.findByRole("button", { name: "Sign in" });
    await act(async () => {});
    fireEvent.click(screen.getByText("Registration, verification & account help"));
    expect(screen.queryByRole("button", { name: "Activate a prepared account" })).not.toBeInTheDocument();
  });
  it("keeps rejected activation closed without automatic retry", async () => {
    const { account, fetcher } = setup(() => Promise.resolve(json({ public_sign_up_enabled: false })),
      () => Promise.resolve(new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }),
        { status: 503, headers: { "Content-Type": "application/json" } })));
    await screen.findByText("Self-service registration is not available.");
    fireEvent.click(screen.getByText("Registration, verification & account help"));
    fireEvent.click(screen.getByRole("button", { name: "Activate a prepared account" }));
    await screen.findByRole("button", { name: "Check login status" });
    expect(account.snapshot().status).toBe("unavailable");
    expect(screen.queryByText("Private space")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/sign-up"))).toHaveLength(1);
  });
  it("refuses an activation departure after its account view unmounts", async () => {
    const started = deferred<Response>();
    const { account, unmount } = setup(() => Promise.resolve(json({ public_sign_up_enabled: false })), () => started.promise);
    await screen.findByText("Self-service registration is not available.");
    const original = account.startAuthorization.bind(account);
    let depart: ((url: string) => void) | undefined;
    vi.spyOn(account, "startAuthorization").mockImplementation((operation, callback) => {
      depart = callback; return original(operation, () => undefined);
    });
    fireEvent.click(screen.getByText("Registration, verification & account help"));
    fireEvent.click(screen.getByRole("button", { name: "Activate a prepared account" }));
    unmount();
    expect(() => depart!("https://identity.example.invalid/authorize")).toThrow("Activation view changed.");
    await act(async () => { started.resolve(json({ outcome: "authorization_started", authorization_url: "https://identity.example.invalid/authorize" })); });
  });
  it("keeps late capability separate from identity and hard-invalidated private content", async () => {
    const pending = deferred<Response>();
    const { account } = setup(() => pending.promise);
    await screen.findByRole("button", { name: "Sign in" });
    act(() => { account.invalidate("Synthetic pagehide"); });
    const before = account.snapshot();
    await act(async () => { pending.resolve(json({ public_sign_up_enabled: true })); });
    expect(account.snapshot()).toBe(before);
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
    expect(screen.queryByText("Private space")).not.toBeInTheDocument();
  });
  it.each([{ public_sign_up_enabled: true, issuer: "untrusted" }, {}, { publicSignUpEnabled: true }])(
    "rejects unknown or extra fields without changing account state", async (value) => {
      const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
      const fetcher = vi.fn().mockResolvedValue(json(value));
      vi.stubGlobal("fetch", fetcher);
      expect(await readPublicSignupCapability(transport)).toBe("unavailable");
      expect(await readPublicSignupCapability(transport)).toBe("unavailable");
      expect(fetcher).toHaveBeenCalledTimes(1);
    });
});

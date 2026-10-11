/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationReauthentication } from "./AdministrationReauthentication";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { adminJson, adminSession } from "./test/administrationFixtures";

const accounts: AccountSession[] = [];
afterEach(() => { cleanup(); accounts.splice(0).forEach(account => account.dispose()); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const authorization = { outcome: "authorization_started", authorization_url: "https://synthetic-issuer.test/authorize?state=synthetic" };
async function setup(language: InterfaceLanguage = "en") {
  let finish!: (response: Response) => void;
  const reply = new Promise<Response>(resolve => { finish = resolve; });
  const fetcher = vi.fn(async (path: string, _init?: RequestInit) => {
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path === "/api/v1/administration/reauthenticate") return reply;
    throw new Error("Unexpected synthetic authorization request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const denied = vi.fn(), departures = vi.fn();
  const view = render(<InterfaceLanguageProvider initialLanguage={language}>
    <AdministrationReauthentication account={account} denied={denied} />
  </InterfaceLanguageProvider>);
  // Preserve the real request/guard; replace only native browser departure in jsdom.
  const nativeWindow = window;
  vi.stubGlobal("window", new Proxy(nativeWindow, {
    get: (target, key) => key === "location" ? { origin: target.location.origin, protocol: target.location.protocol, assign: departures } : Reflect.get(target, key, target)
  }));
  return { ...view, account, fetcher, denied, departures, finish };
}
it.each(["en", "zh-CN", "zh-TW"] as const)("starts one explicit confirmation with the %s website language", async language => {
  const test = await setup(language);
  expect(test.fetcher).toHaveBeenCalledTimes(1);
  const button = screen.getByRole("button");
  act(() => { fireEvent.click(button); fireEvent.click(button); });
  expect(button).toBeDisabled();
  const calls = test.fetcher.mock.calls.filter(([path]) => path.endsWith("/reauthenticate"));
  expect(calls).toHaveLength(1);
  expect(calls[0][1]).toMatchObject({ method: "POST", headers: { "X-GMI-CSRF": adminSession.csrf_token } });
  expect(JSON.parse(calls[0][1]!.body as string)).toEqual({ ui_locale: language });
  await act(async () => test.finish(adminJson(authorization)));
  expect(test.departures).toHaveBeenCalledExactlyOnceWith(authorization.authorization_url);
  expect(test.denied).not.toHaveBeenCalled();
});
it.each(["http://synthetic-issuer.test/authorize?state=x", "https://user:password@synthetic-issuer.test/?state=x",
  "https://synthetic-issuer.test/?state=x#fragment"])("rejects an invalid authorization URL %s", async url => {
  const test = await setup();
  fireEvent.click(screen.getByRole("button"));
  await act(async () => test.finish(adminJson({ ...authorization, authorization_url: url })));
  expect(await screen.findByRole("alert")).toHaveTextContent("No sensitive change was submitted");
  expect(test.departures).not.toHaveBeenCalled();
  expect(test.fetcher).toHaveBeenCalledTimes(2);
});
it("keeps a real security refusal local to management and does not silently retry", async () => {
  const test = await setup();
  fireEvent.click(screen.getByRole("button"));
  await act(async () => test.finish(adminJson(null, 403, "access_denied")));
  await waitFor(() => expect(test.denied).toHaveBeenCalledOnce());
  expect(test.account.snapshot().status).toBe("authenticated");
  expect(test.departures).not.toHaveBeenCalled();
  expect(test.fetcher).toHaveBeenCalledTimes(2);
});
it.each(["invalidation", "unmount"] as const)("rejects late authorization after %s", async boundary => {
  const test = await setup();
  fireEvent.click(screen.getByRole("button"));
  if (boundary === "unmount") test.unmount();
  else act(() => test.account.invalidate("Synthetic account boundary"));
  await act(async () => test.finish(adminJson(authorization)));
  expect(test.departures).not.toHaveBeenCalled();
  expect(test.fetcher).toHaveBeenCalledTimes(2);
});

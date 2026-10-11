/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import { AccountControls, AccountSessionProvider, useAccountSession } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";
import { InterfaceLanguageProvider, LANGUAGE_STORAGE_KEY, UiLanguageScope, UiText,
  formatUi, useInterfaceLanguage, type InterfaceLanguage } from "./i18n/InterfaceLanguage";

const anonymous = { authenticated: false, session: null, csrf_token: null };
const accounts: AccountSession[] = [];
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function transport() {
  const fetcher = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(anonymous));
    if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_sign_up_enabled: false }));
    if (path === "/api/v1/auth/sign-in" || path === "/api/v1/auth/sign-up") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }),
      { status: 503, headers: { "Content-Type": "application/json" } }));
    throw new Error("Unexpected login-only request: " + path);
  });
  vi.stubGlobal("fetch", withDisabledAccountExtensions(fetcher));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  return { account, fetcher };
}
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  localStorage.clear(); window.history.replaceState(null, "", "/");
});
const languages = ["en", "zh-CN", "zh-TW"] as const;
const entryCases = languages.flatMap(language => [
  { language, path: "/", menu: true }, { language, path: "/account", menu: false },
  { language, path: "/research", menu: true }, { language, path: "/login", menu: false },
]);
it.each(entryCases)("uses website $language from $path (menu=$menu)", async ({ language, path, menu }) => {
  localStorage.setItem(LANGUAGE_STORAGE_KEY, language);
  vi.spyOn(navigator, "languages", "get").mockReturnValue([language === "en" ? "zh-TW" : "en"]);
  window.history.replaceState(null, "", path);
  const { account, fetcher } = transport();
  render(<StrictMode><InterfaceLanguageProvider><AccountSessionProvider account={account}>
    <App />
  </AccountSessionProvider></InterfaceLanguageProvider></StrictMode>);
  await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
  expect(fetcher.mock.calls.every(([url]) => !String(url).endsWith("/sign-in") && !String(url).endsWith("/sign-up"))).toBe(true);
  if (menu) {
    fireEvent.click(within(screen.getByRole("banner")).getByRole("button", { name: formatUi("Signed out", language) }));
    fireEvent.click(await screen.findByRole("menuitem", { name: formatUi("Sign in", language) }));
  } else {
    fireEvent.click(within(screen.getByRole("main")).getByRole("button", { name: formatUi("Sign in", language) }));
  }
  await waitFor(() => expect(fetcher.mock.calls.filter(([url]) => String(url).endsWith("/sign-in"))).toHaveLength(1));
  const call = fetcher.mock.calls.find(([url]) => url === "/api/v1/auth/sign-in")!;
  expect(JSON.parse(String(call[1]?.body))).toEqual({ ui_locale: language });
  expect(window.location.pathname).toBe("/login");
  expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe(language);
  expect(document.documentElement.lang).toBe(language);
});

it.each(languages)("keeps %s on an expired-session sign-in without replaying private work", async language => {
  const { account, fetcher } = transport();
  const now = Date.now();
  fetcher.mockResolvedValueOnce(json({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
    session: { session_id: "00000000-0000-0000-0000-000000000001",
      created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
      idle_expires_at: new Date(now + 1800000).toISOString(), absolute_expires_at: new Date(now + 14400000).toISOString() } }));
  render(<InterfaceLanguageProvider initialLanguage={language}><AccountSessionProvider account={account}>
    <AccountControls expanded />
  </AccountSessionProvider></InterfaceLanguageProvider>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  await act(async () => { await account.check(); });
  expect(account.snapshot().status).toBe("anonymous");
  fireEvent.click(await screen.findByRole("button", { name: formatUi("Sign in", language) }));
  await waitFor(() => expect(fetcher.mock.calls.filter(([url]) => String(url).endsWith("/sign-in"))).toHaveLength(1));
  const call = fetcher.mock.calls.find(([url]) => String(url).endsWith("/sign-in"))!;
  expect(JSON.parse(String(call[1]?.body))).toEqual({ ui_locale: language });
  expect(fetcher.mock.calls.every(([url]) => ["/api/v1/session", "/api/v1/auth/capabilities",
    "/api/v1/auth/sign-in"].includes(String(url)))).toBe(true);
});

function SwitchLanguage() {
  const { setLanguage } = useInterfaceLanguage();
  return <button onClick={() => setLanguage("zh-TW")}>Switch website to Traditional</button>;
}
function ReportLogin() {
  const account = useAccountSession()!;
  return <><p><UiText text="Signed in" /></p>
    <button onClick={() => { void account.startAuthorization("signIn", vi.fn()); }}>Report login</button></>;
}
it("keeps report scope separate and adopts a website switch without starting authentication", async () => {
  const { account, fetcher } = transport();
  const mount = () => render(<InterfaceLanguageProvider>
    <SwitchLanguage /><UiLanguageScope language="zh-CN"><AccountSessionProvider account={account}>
      <ReportLogin />
    </AccountSessionProvider></UiLanguageScope>
  </InterfaceLanguageProvider>);
  localStorage.setItem(LANGUAGE_STORAGE_KEY, "en");
  const view = mount();
  await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
  expect(screen.getByText(formatUi("Signed in", "zh-CN"))).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Switch website to Traditional" }));
  expect(fetcher.mock.calls).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: "Report login" }));
  await waitFor(() => expect(fetcher.mock.calls).toHaveLength(2));
  expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body))).toEqual({ ui_locale: "zh-TW" });
  expect(screen.getByText(formatUi("Signed in", "zh-CN"))).toBeVisible();
  expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("zh-TW");
  // A normal return remount restores the UI preference without a model or auth replay.
  view.unmount(); mount();
  await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
  expect(document.documentElement.lang).toBe("zh-TW");
  expect(fetcher.mock.calls.filter(([url]) => String(url).endsWith("/sign-in"))).toHaveLength(1);
});
it.each([
  { stored: null, browser: "en-US", expected: "en" },
  { stored: "unsupported", browser: "zh-Hans", expected: "zh-CN" },
  { stored: "zh-CN en", browser: "zh-Hant-TW", expected: "zh-TW" },
])("uses safe website fallback $expected for invalid/missing storage", async ({ stored, browser, expected }) => {
  if (stored !== null) localStorage.setItem(LANGUAGE_STORAGE_KEY, stored);
  vi.spyOn(navigator, "languages", "get").mockReturnValue([browser]);
  const { account, fetcher } = transport();
  render(<InterfaceLanguageProvider><AccountSessionProvider account={account}>
    <AccountControls expanded />
  </AccountSessionProvider></InterfaceLanguageProvider>);
  await waitFor(() => expect(account.snapshot().status).toBe("anonymous"));
  fireEvent.click(screen.getByRole("button", { name: formatUi("Sign in", expected as InterfaceLanguage) }));
  await waitFor(() => expect(fetcher.mock.calls.filter(([url]) => String(url).endsWith("/sign-in"))).toHaveLength(1));
  const call = fetcher.mock.calls.find(([url]) => String(url).endsWith("/sign-in"))!;
  expect(JSON.parse(String(call[1]?.body))).toEqual({ ui_locale: expected });
  expect(document.documentElement.lang).toBe(expected);
});

it.each(["en", "zh-CN", "zh-TW", "fr", "", "zh-CN en"])("bounds shared transport locale %s", async raw => {
  const { account, fetcher } = transport();
  account.setAuthorizationLanguage(raw as InterfaceLanguage);
  await account.startAuthorization("signUp", vi.fn());
  expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body))).toEqual({
    ui_locale: raw === "zh-CN" || raw === "zh-TW" ? raw : "en",
  });
});

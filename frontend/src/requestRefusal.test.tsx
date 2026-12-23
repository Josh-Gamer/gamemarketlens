/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import { AccountSessionProvider, PrivateWorkspace } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { trustedErrorClass } from "./requestRefusal";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";

const current = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
    last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const expired = { authenticated: false, csrf_token: null, session: null };
const accountB = { ...current, session: { ...current.session, session_id: "00000000-0000-0000-0000-000000000002" } };
const sessionPath = "/api/v1/session";
const planPath = "/api/v1/quality-study";
const registration = "e".repeat(64);
function isDiscovery(url: RequestInfo | URL, init?: RequestInit) {
  return url === planPath && init?.method === "POST" &&
    JSON.parse(String(init.body)).action === "locate";
}
function expectSingleSubmission(calls: [RequestInfo | URL, RequestInit?][], rechecked = false) {
  expect(calls.map(([url, init]) => [url, init?.method])).toEqual([
    [sessionPath, "GET"], [planPath, "POST"], [planPath, "POST"],
    ...(rechecked ? [[sessionPath, "GET"]] : [])
  ]);
  expect(calls.slice(1, 3).map(([, init]) => JSON.parse(String(init?.body)))).toEqual([
    { experiment: "controlled-pair-v1", action: "locate" },
    { experiment: "controlled-pair-v1", action: "stage", registration }
  ]);
}
const ok = (data: unknown) => Response.json({ data, warnings: [], errors: [] });
const denied = (id = "", reason = "") => Response.json({ data: null, warnings: [], errors: [{ code: "forbidden" }] },
  { status: 403, headers: { "X-GML-Request-ID": id, "X-GML-Error-Class": reason } });
function deferred() {
  let resolve!: (res: Response) => void;
  const promise = new Promise<Response>(done => { resolve = done; });
  return { promise, resolve };
}
const accounts: AccountSession[] = [];
function create(fetcher: typeof fetch) {
  vi.stubGlobal("fetch", withDisabledAccountExtensions(fetcher));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  return account;
}
afterEach(() => {
  act(() => accounts.splice(0).forEach(account => account.dispose()));
  window.history.replaceState(null, "", "/");
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it.each([
  [401, "session_invalid"], [401, "authentication_required"], [403, "account_denied"],
  [403, "authorization_denied"], [403, "binding_mismatch"], [403, "precondition"],
  [409, "precondition"], [422, "precondition"], [409, "conflict"], [403, "provider_denied"],
  [502, "provider_denied"], [503, "provider_authentication"], [503, "unavailable"], [500, "outcome_unknown"]
] as const)("accepts only correlated class %s / %s", (status, kind) => {
  const id = crypto.randomUUID();
  const response = new Response(null, { status, headers: { "X-GML-Request-ID": id, "X-GML-Error-Class": kind } });
  expect(trustedErrorClass(response, id)).toBe(kind);
  expect(trustedErrorClass(response, crypto.randomUUID())).toBeUndefined();
});

it.each([
  ["en", "Submit plan", "account_denied", "This account cannot perform that action."],
  ["zh-CN", "提交计划", "authorization_denied", "此操作需要有效的授权。"],
  ["zh-TW", "提交計畫", "binding_mismatch", "請求與核准內容不符。"],
  ["en", "Submit plan", "precondition", "This step is not ready."],
  ["en", "Submit plan", "provider_denied", "The source refused access."]
] as const)("isolates %s %s refusal %s and preserves the registration", async (language, submit, reason, label) => {
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  let id = "";
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    if (input === sessionPath) return ok(current);
    if (isDiscovery(input, init)) return ok({ found: false });
    id = new Headers(init?.headers).get("X-GML-Request-ID")!;
    return denied(id, reason);
  });
  window.history.replaceState(null, "", "/account?quality-study=controlled");
  const account = create(fetcher);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}><App /></AccountSessionProvider>
  </InterfaceLanguageProvider>);
  const digest = await screen.findByLabelText(/SHA-256/);
  const lease = account.lease();
  fireEvent.change(digest, { target: { value: registration } });
  fireEvent.click(screen.getByText(submit));
  expect(await screen.findByText(text => text.includes(label))).toBeVisible();
  expect(screen.getByText(text => text.includes(id))).toBeVisible();
  expect(screen.queryByText(/Result unconfirmed|结果未确认|結果尚未確認/)).toBeNull();
  expect(lease.current()).toBe(true);
  expect(digest).toHaveValue(registration);
  expect(screen.queryByText(submit)).toBeNull();
  expectSingleSubmission(fetcher.mock.calls);
  const diagnostic = JSON.stringify(log.mock.calls);
  expect(diagnostic).toContain(reason);
  expect(diagnostic).toContain(id);
  for (const value of [current.csrf_token, current.session.session_id, registration]) expect(diagnostic).not.toContain(value);
});

it.each(["unrecognized", "account_denied", "session_invalid"])(
  "checks an ambiguous, mismatched or contradictory %s exactly once and never posts the plan twice", async reason => {
    const fresh = deferred();
    let reads = 0;
    const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      if (url === sessionPath) return ++reads === 1 ? ok(current) : fresh.promise;
      if (isDiscovery(url, init)) return ok({ found: false });
      const id = new Headers(init?.headers).get("X-GML-Request-ID")!;
      return denied(reason === "account_denied" ? crypto.randomUUID() : id, reason);
    });
    window.history.replaceState(null, "", "/account?quality-study=controlled");
    const account = create(fetcher);
    render(<AccountSessionProvider account={account}><App /></AccountSessionProvider>);
    const digest = await screen.findByLabelText(/SHA-256/);
    fireEvent.change(digest, { target: { value: registration } });
    fireEvent.click(screen.getByText("Submit plan"));
    await waitFor(() => expect(digest).not.toBeVisible());
    expect(digest.closest("[inert]")).not.toBeNull();
    expect(account.snapshot().reviewingAccess).toBe(true);
    expect(() => account.lease()).toThrow();
    await act(async () => { fresh.resolve(ok(current)); });
    expect(await screen.findByText(/This action was refused/)).toBeVisible();
    expect(screen.getByLabelText(/SHA-256/)).toBe(digest);
    expect(digest).toHaveValue(registration);
    expect(screen.queryByText("Submit plan")).toBeNull();
    expect(screen.getByText("Check status")).toBeEnabled();
    expectSingleSubmission(fetcher.mock.calls, true);
    expect(fetcher.mock.calls[3][1]?.body).toBeUndefined();
    expect(new Headers(fetcher.mock.calls[3][1]?.headers).has("X-GMI-CSRF")).toBe(false);
  }
);

it("shields a previously readable report and coalesces concurrent PDF and image refusals", async () => {
  const fresh = deferred();
  let reads = 0;
  const fetcher = vi.fn(async (url: RequestInfo | URL) => {
    if (url === sessionPath) return ++reads === 1 ? ok(current) : fresh.promise;
    return denied();
  });
  const account = create(fetcher);
  render(<AccountSessionProvider account={account}><PrivateWorkspace preserveReading>
    <input aria-label="Private draft" defaultValue="Synthetic text" />
  </PrivateWorkspace></AccountSessionProvider>);
  const draft = await screen.findByLabelText("Private draft");
  const id = "report-0123456789ab";
  const pdf = account.transport.pdf(id, account.lease());
  const image = account.transport.presentation(id, account.lease());
  await waitFor(() => expect(draft).not.toBeVisible());
  expect(draft).toBeDisabled();
  await account.mutate("rotate");
  expect(fetcher.mock.calls).toHaveLength(4);
  await act(async () => {
    fresh.resolve(ok(current));
    for (const response of await Promise.all([pdf, image])) {
      expect(response).toMatchObject({ ok: false, failure: { code: "forbidden", status: 403 } });
    }
  });
  expect(draft).toBeVisible();
  expect(draft).toHaveValue("Synthetic text");
  expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
    sessionPath, "/api/v1/reports/" + id + "/pdf", "/api/v1/reports/" + id + "/presentation?read=saved", sessionPath
  ]);
});

it.each(["anonymous", "changed", "revoked", "offline", "invalid", "denied"])(
  "discards held results on %s and does not recursively request login status", async kind => {
    const fetcher = vi.fn().mockResolvedValueOnce(ok({ ...current,
      session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true }))
      .mockResolvedValueOnce(denied()).mockImplementationOnce(async () => {
        if (kind === "offline") throw new TypeError("private transport detail");
        if (kind === "denied") return denied();
        return ok(kind === "anonymous" ? expired : kind === "changed" ? accountB : kind === "revoked" ? current : {});
      });
    const account = create(fetcher); await account.check();
    const permit = account.lease(), clear = vi.fn();
    account.cleanupOnInvalidation(clear);
    await expect(account.inventory()).rejects.toHaveProperty("name", "AbortError");
    expect(permit.inFlight?.()).toBe(false);
    expect(clear).toHaveBeenCalledTimes(1);
    expect(account.snapshot().status).toBe(kind === "anonymous" ? "anonymous" :
      kind === "changed" || kind === "revoked" ? "authenticated" : "unavailable");
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([sessionPath, "/api/v1/sessions", sessionPath]);
  }
);

it.each([
  ["authentication_required", "Sign in to continue."],
  ["session_invalid", "Your session is no longer available. Sign in again to continue."]
])("distinguishes a confirmed %s at the account boundary", async (kind, note) => {
  const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => Response.json({
    data: null, warnings: [], errors: [{ code: "authentication_required" }]
  }, { status: 401, headers: {
    "X-GML-Request-ID": new Headers(init?.headers).get("X-GML-Request-ID")!, "X-GML-Error-Class": kind
  } }));
  const account = create(fetcher); await account.check();
  expect(account.snapshot()).toMatchObject({ status: "anonymous", note });
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it.each([
  [409, "conflict", "The status has changed"],
  [503, "unavailable", "The service is temporarily unavailable."],
  [500, "outcome_unknown", "The outcome is unknown."]
] as const)("keeps the %i / %s diagnostic and never resubmits a study", async (status, kind, note) => {
  const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    if (url === sessionPath) return ok(current);
    if (isDiscovery(url, init)) return ok({ found: false });
    const id = new Headers(init?.headers).get("X-GML-Request-ID")!;
    return Response.json({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] },
      { status, headers: { "X-GML-Request-ID": id, "X-GML-Error-Class": kind } });
  });
  window.history.replaceState(null, "", "/account?quality-study=controlled");
  const account = create(fetcher);
  render(<AccountSessionProvider account={account}><App /></AccountSessionProvider>);
  fireEvent.change(await screen.findByLabelText(/SHA-256/), { target: { value: registration } });
  fireEvent.click(screen.getByText("Submit plan"));
  expect(await screen.findByText(text => text.includes(note))).toBeVisible();
  expect(screen.queryByText("Submit plan")).toBeNull();
  expect(screen.getByText("Check status")).toBeEnabled();
  expect(account.snapshot().status).toBe("authenticated");
  expectSingleSubmission(fetcher.mock.calls);
});

it("discards a stale 403 arriving after another account took over", async () => {
  const late = deferred();
  const fetcher = vi.fn().mockResolvedValueOnce(ok(current)).mockReturnValueOnce(late.promise)
    .mockResolvedValueOnce(ok(accountB));
  const account = create(fetcher); await account.check();
  const original = account.inventory();
  await account.revalidate();
  const next = account.snapshot();
  late.resolve(denied());
  await expect(original).rejects.toHaveProperty("name", "AbortError");
  expect(account.snapshot()).toBe(next);
  expect(next.session).toEqual(accountB.session);
  expect(fetcher).toHaveBeenCalledTimes(3);
});

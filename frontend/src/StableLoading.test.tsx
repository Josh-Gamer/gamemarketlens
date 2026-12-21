/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSessionProvider, PrivateWorkspace } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { SavedStrategyReadError, useStrategy } from "./StrategyResearch";
import { SavedStrategyScope, StrategySection } from "./StrategyReader";
import { historyPage, pagedDetail, testRetention } from "./test/pagedHistoryFixture";
import receipt from "./test/strategy-http.json";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  session: { session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-11T00:00:00Z", last_seen_at: "2026-09-11T01:00:00Z",
    idle_expires_at: "2026-09-11T01:30:00Z", absolute_expires_at: "2026-09-11T04:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred() {
  let resolve!: (value: Response) => void, reject!: (reason: Error) => void;
  const promise = new Promise<Response>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });

function setup(override: (path: string) => Promise<Response> | undefined, strategy = false) {
  const fetcher = vi.fn((input: RequestInfo | URL) => {
    const path = String(input), custom = override(path);
    if (custom) return custom;
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports?view=capacity")
      return Promise.resolve(json({ active_count: 1, retention: testRetention }));
    if (path === "/api/v1/reports") return Promise.resolve(json(historyPage([pagedDetail(1)])));
    if (path === "/api/v1/reports/" + receipt.data.report_id + "/strategy")
      return Promise.resolve(json(receipt.data));
    throw new Error("Unexpected synthetic request " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<AccountSessionProvider account={account}><h1>Stable public shell</h1>
    <PrivateWorkspace preserveReading>{strategy ? <SavedStrategy /> : <RecentReportsWorkspace active />}</PrivateWorkspace>
  </AccountSessionProvider>);
  return { account, fetcher };
}
function SavedStrategy() {
  const state = useStrategy(receipt.data.report_id, true);
  return <><SavedStrategyReadError state={state} language="en" enabled area="report" recoveryFocusId="reader" />
    {state.data?.analysis && <div id="reader" tabIndex={-1}>
      <SavedStrategyScope value={state.data.analysis} language="en" />
      <StrategySection value={state.data.analysis} language="en" prefix="saved"
        section="pricing_and_promotions" onInspect={() => undefined} /></div>}</>;
}

it.each(["network", "service"] as const)("preserves verified rows and filter after a %s refresh failure without replay", async kind => {
  const pending = deferred(); let refreshing = false;
  const { fetcher } = setup(path => path === "/api/v1/reports" && refreshing ? pending.promise : undefined);
  const opener = await screen.findByRole("button", { name: "Open saved report: Synthetic report 1" });
  const region = within(screen.getByRole("region", { name: "Active saved reports" }));
  const filter = region.getByRole("searchbox", { name: "Find in your library" });
  fireEvent.change(filter, { target: { value: "Synthetic" } });
  const refresh = screen.getByRole("button", { name: "Refresh" });
  refreshing = true; refresh.focus(); fireEvent.click(refresh);
  expect(screen.getByText("Loading recent reports.").closest('[role="status"]')).toHaveAttribute("aria-live", "polite");
  expect(opener).toBeVisible(); expect(filter).toHaveValue("Synthetic");
  await act(async () => {
    if (kind === "network") pending.reject(new TypeError("Synthetic disconnected network"));
    else pending.resolve(new Response(JSON.stringify({ data: null, warnings: [], errors: [
      { code: "service_unavailable" }
    ] }), { status: 503, headers: { "Content-Type": "application/json" } }));
  });
  await screen.findByText("The list could not be refreshed. Previously loaded reports remain visible.");
  expect(opener).toBeVisible(); expect(filter).toHaveValue("Synthetic");
  expect(refresh).toBeEnabled(); expect(refresh).toHaveFocus();
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/reports")).toHaveLength(2);
  expect(screen.queryByText("Loading recent reports.")).not.toBeInTheDocument();
});

it.each([200, 403])("does not preserve a refreshed list after validation/access failure %s", async status => {
  let refreshing = false;
  const { account, fetcher } = setup(path => path === "/api/v1/reports" && refreshing
    ? Promise.resolve(new Response("untrusted response", { status })) : undefined);
  await screen.findByRole("button", { name: "Open saved report: Synthetic report 1" });
  refreshing = true; fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
  await waitFor(() => {
    expect(account.snapshot().status).toBe("authenticated");
    expect(screen.queryByRole("button", { name: "Open saved report: Synthetic report 1" })).not.toBeInTheDocument();
  });
  expect(screen.getByRole("heading", { name: "Stable public shell" })).toBeVisible();
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/session")).toHaveLength(status === 403 ? 2 : 1);
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/reports")).toHaveLength(2);
});

it.each(["same", "anonymous", "changed", "unavailable"] as const)(
  "retains strategic figures only across a same-account check: %s", async outcome => {
    const pending = deferred(); let checking = false, strategyReads = 0;
    const { account, fetcher } = setup(path => {
      if (path === "/api/v1/session" && checking) return pending.promise;
      if (path.endsWith("/strategy") && ++strategyReads > 1) return Promise.resolve(json({
        ...receipt.data, state: "closed", execution_available: false, analysis: null,
        cost: null, attempt_id: null, saved_attempt_id: null
      }));
      return undefined;
    }, true);
    const table = await screen.findByRole("table");
    const scope = screen.getByText("Saved scope and version"); fireEvent.click(scope);
    const details = scope.closest("details")!;
    scope.focus();
    expect(screen.queryByRole("button", { name: "Read saved status" })).not.toBeInTheDocument();
    const calls = fetcher.mock.calls.length;
    checking = true; let check!: Promise<void>;
    act(() => { check = account.check(); });
    expect(table).toBeVisible(); expect(details.open).toBe(true);
    expect(scope).toHaveFocus();
    expect(fetcher.mock.calls.length).toBe(calls + 1);
    await act(async () => {
      pending.resolve(outcome === "unavailable" ? new Response("", { status: 503 }) :
        json(outcome === "anonymous" ? { authenticated: false, csrf_token: null, session: null } :
          outcome === "changed" ? { ...active, session: { ...active.session,
            session_id: "00000000-0000-0000-0000-000000000002" } } : active));
      await check;
    });
    if (outcome === "same") {
      expect(screen.getByRole("table")).toBe(table); expect(details.open).toBe(true);
      expect(scope).toHaveFocus(); expect(strategyReads).toBe(1);
    } else await waitFor(() => expect(table).not.toBeInTheDocument());
    expect(screen.getByRole("heading", { name: "Stable public shell" })).toBeVisible();
  });

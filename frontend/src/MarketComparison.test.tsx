/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { ComparedEventRoute } from "./ComparedEventRoute";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { MarketComparison } from "./MarketComparison";
import { MarketComparisonResults } from "./MarketComparisonResults";
import { marketComparisonGuard, marketPageGuard } from "./marketComparisonWire";
import { protectedReportSummary } from "./reportWorkflow";
import { baselineId, chartComparisonFixture, eventComparisonFixture, marketLibrary, priceComparisonFixture, priceRefreshFixture, updateId } from "./test/marketComparisonFixture";
import { newsFixture } from "./test/newsFixture";
import { historyPage } from "./test/pagedHistoryFixture";

const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });

function json(data: unknown) {
  return new Response(JSON.stringify({ data, errors: [], warnings: [] }), { status: 200, headers: { "Content-Type": "application/json" } });
}
async function library(read: (init: RequestInit) => Promise<Response>) {
  const requests = vi.fn(read);
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init: RequestInit) => {
    if (String(input) === "/api/v1/session") {
      const now = Date.now(), date = (offset: number) => new Date(now + offset).toISOString();
      return Promise.resolve(json({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001", created_at: date(-1000), last_seen_at: date(0),
        idle_expires_at: date(1800000), absolute_expires_at: date(14400000) } }));
    }
    if (String(input) === "/api/v1/reports") return Promise.resolve(json(historyPage(marketLibrary())));
    if (String(input) !== "/api/v1/reports/" + baselineId + "/market-comparison") throw new Error("Unexpected library request");
    return requests(init);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account); await account.check();
  render(<InterfaceLanguageProvider initialLanguage="en"><AccountSessionProvider account={account}>
    <MarketComparison reports={marketLibrary().map(r => protectedReportSummary(r.summary))} hasMore={false} />
  </AccountSessionProvider></InterfaceLanguageProvider>);
  fireEvent.click(await screen.findByText("Compare reports or update prices"));
  fireEvent.change(screen.getByLabelText("Baseline report"), { target: { value: baselineId } });
  const later = screen.getByLabelText("Later report");
  expect(within(later).getAllByRole("option")).toHaveLength(2);
  fireEvent.change(later, { target: { value: updateId } });
  expect(requests).not.toHaveBeenCalled();
  return requests;
}

it("can reopen a dispatched price update after a lost reply without requesting a second collection", async () => {
  let starts = 0, checkedAfterStart = 0;
  const calls = await library(async init => {
    const body = JSON.parse(String(init.body));
    expect(body.scope).toBe("chart");
    if (body.action === "price_refresh_start") {
      starts++;
      throw new TypeError("connection closed");
    }
    expect(body.action).toBe("price_refresh_status");
    return json(priceRefreshFixture(starts === 0 ? "offered" : ++checkedAfterStart === 1 ? "sent_unconfirmed" : "saved"));
  });
  fireEvent.change(screen.getByLabelText("Later report"), { target: { value: "" } });
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "price_chart" } });
  expect(calls).toHaveBeenCalledTimes(0);
  const check = await screen.findByRole("button", { name: "Check price update" });
  fireEvent.click(check);
  fireEvent.click(await screen.findByRole("button", { name: "Request one price update" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("status is unknown");
  expect(check).toHaveFocus();
  fireEvent.click(check);
  expect(await screen.findByText(/request was dispatched/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Continue this update" })).toBeNull();
  fireEvent.click(check);
  expect(await screen.findByText("Price update saved.")).toBeVisible();
  expect(screen.getByText(/Updated observation/)).toBeVisible();
  expect(screen.getByText(/Original observation/)).toBeVisible();
  expect(starts).toBe(1);
});

it("reopens an earlier price version and reports a competing claim without starting a second update", async () => {
  const saved = priceRefreshFixture("saved").refresh;
  const offer = "01234567-1234-4123-b123-123456789014";
  const time = "2026-11-25T16:00:00Z";
  const versions = [{ operation: saved.operation, observed_at: time }];
  const calls = await library(async init => {
    const body = JSON.parse(String(init.body));
    if (body.action === "price_refresh_open") {
      expect(body.operation).toBe(saved.operation);
      return json({ refresh: saved, availability: "limited", retry_at: time, offer: null, versions });
    }
    if (body.action === "price_refresh_start") {
      expect(body.operation).toBe(offer);
      return json({ refresh: null, availability: "limited", retry_at: time, offer: null, versions });
    }
    expect(body).toEqual({ action: "price_refresh_status", scope: "chart", library: "versions" });
    return json({ refresh: saved, availability: "eligible", retry_at: null, offer, versions });
  });
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "price_chart" } });
  fireEvent.click(await screen.findByRole("button", { name: "Check price update" }));
  fireEvent.click(await screen.findByRole("button", { name: "Request one price update" }));
  expect(await screen.findByText(/No new price update was accepted/)).toBeVisible();
  expect(screen.queryByText("Price update saved.")).toBeNull();
  fireEvent.click(screen.getByText("Recent price updates"));
  fireEvent.click(screen.getByRole("button", { name: /Open update from/ }));
  expect(await screen.findByText("Price update saved.")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Request one price update" })).toBeNull();
  expect(calls).toHaveBeenCalledTimes(3);
});

it("reads the selected report pair and clears prices before showing reviewed events", async () => {
  const requests = await library(async (init) => {
    expect(init.method).toBe("POST"); expect(init.cache).toBe("no-store");
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe("c1.test." + "a".repeat(43));
    const body = JSON.parse(String(init.body));
    expect(body).toEqual({ action: "preview", scope: body.scope, update_id: updateId });
    return json(body.scope === "prices" ? priceComparisonFixture() : eventComparisonFixture());
  });
  fireEvent.click(screen.getByText("View changes"));
  expect(await screen.findByText("Additional price observation")).toBeVisible();
  expect(screen.getByText(/USD 4.9900/)).toBeVisible();
  fireEvent.click(screen.getByText("Saved price references"));
  const price = priceComparisonFixture().comparison;
  expect(screen.getByRole("link", { name: "Later report · /events/0" })).toHaveAttribute("href",
    "/reports/" + updateId + "#market-price/" + price.update.original_sha256 + "/" + price.update.selection.run_id + "/" +
    price.after.snapshot_sha256 + "/events/0");
  expect(screen.queryByRole("link", { name: /Baseline · \/events\// })).toBeNull();

  fireEvent.change(screen.getByRole("combobox", { name: "Compare" }), { target: { value: "events" } });
  expect(screen.queryByText(/4.9900/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByText("View changes"));
  expect(await screen.findByText("Included in the later report")).toBeVisible();
  const data = eventComparisonFixture().comparison;
  expect(screen.getByRole("link", { name: data.statements[0].after.title.en })).toHaveAttribute("href",
    "/reports/" + updateId + "#market-event/" + data.update.version.original_sha256 + "/" +
    data.update.version.events_sha256 + "/" + data.statements[0].after.event_id);
  expect(requests).toHaveBeenCalledTimes(2);
});

it("recovers a saved comparison through the library after an unconfirmed save", async () => {
  const digest = "a".repeat(64), comparison = priceComparisonFixture();
  const row = { baseline_id: baselineId, update_id: updateId, scope: "prices", version_sha256: digest, saved_at: "2026-10-21T12:00:00Z" };
  const actions: string[] = [];
  await library(async init => {
    const body = JSON.parse(String(init.body)); actions.push(body.action);
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe("c1.test." + "a".repeat(43));
    if (body.action === "preview") return json({ ...comparison, version_sha256: digest });
    if (body.action === "save") { expect(body.version_sha256).toBe(digest); throw new Error("Disconnected after submission"); }
    if (body.action === "versions") return json({ available: true, versions: [row], next_after: null });
    expect(body).toEqual({ action: "reopen", version_sha256: digest }); return json(comparison);
  });
  fireEvent.click(screen.getByText("View changes"));
  fireEvent.click(await screen.findByRole("button", { name: "Save this comparison" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Save status is unknown");
  fireEvent.click(screen.getByRole("button", { name: "View saved comparisons" }));
  const entry = await screen.findByRole("button", { name: /Historical prices ·/ });
  fireEvent.click(entry);
  expect(await screen.findByRole("heading", { name: /Historical prices ·/ })).toBeVisible();
  expect(actions).toEqual(["preview", "save", "versions", "reopen"]);
  expect(screen.getAllByText("Additional price observation")).toHaveLength(1);
  const guard = marketPageGuard(baselineId, null);
  expect(guard({ available: true, versions: [row, row], next_after: null })).toBe(false);
  expect(guard({ available: false, versions: [row], next_after: null })).toBe(false);
  expect(guard({ available: true, versions: [{ ...row, baseline_id: updateId }], next_after: null })).toBe(false);
});

it("opens the selected later saved price chart and follows its evidence without another request", async () => {
  const result = chartComparisonFixture();
  const calls = await library(async init => {
    expect(JSON.parse(String(init.body))).toEqual({ action: "preview", scope: "price_chart", update_id: updateId });
    return json(result);
  });
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "price_chart" } });
  fireEvent.click(screen.getByText("View changes"));
  expect(await screen.findByRole("figure")).toBeVisible();
  expect(screen.getByText("Dated prices in the table")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: result.comparison.figure.evidence_id }));
  expect(screen.getByText("Sources for these charts")).toHaveFocus();
  const { baseline, update, before, after, baseline_specification_sha256, figure } = result.comparison;
  expect(screen.getByText(figure.snapshot_sha256)).toBeVisible();
  for (const [label, version, source, spec] of [["Baseline", baseline, before, baseline_specification_sha256],
    ["Later report", update, after, figure.specification_sha256]] as const) {
    expect(screen.getByRole("link", { name: label })).toHaveAttribute("href", "/reports/" + version.selection.report_id +
      "#market-price/" + version.original_sha256 + "/" + version.selection.run_id + "/" + source.snapshot_sha256 + "/chart/" + spec);
  }
  expect(calls).toHaveBeenCalledTimes(1);
});

it("rejects chart data from a different source or a comparison without two comparable histories", () => {
  const result = chartComparisonFixture(), comparison = result.comparison;
  const guard = marketComparisonGuard(baselineId, updateId, "price_chart");
  expect(guard(result)).toBe(true);
  for (const before of [{ ...comparison.before, currency: "EUR" }, { ...comparison.before, itad_id: comparison.baseline.selection.run_id }]) {
    expect(guard({ ...result, comparison: { ...comparison, before } })).toBe(false);
  }
  expect(guard({ ...result, comparison: { ...comparison, status: "same_snapshot" } })).toBe(false);
  expect(guard({ ...result, comparison: { ...comparison, after: comparison.before } })).toBe(false);
  expect(guard({ ...result, comparison: { ...comparison, status: "incomparable" } })).toBe(false);
  expect(guard({ ...result, comparison: { ...comparison, status: "missing_history", before: null,
    figure: null, changes: null, baseline_specification_sha256: null } })).toBe(true);
});

it("discards a late result after the user changes the baseline", async () => {
  let finish!: (reply: Response) => void;
  await library(() => new Promise<Response>(resolve => { finish = resolve; }));
  fireEvent.click(screen.getByText("View changes"));
  await waitFor(() => expect(finish).toBeTypeOf("function"));
  fireEvent.change(screen.getByLabelText("Baseline report"), { target: { value: updateId } });
  await act(async () => { finish(json(priceComparisonFixture())); });
  expect(screen.queryByText(/4.9900/)).not.toBeInTheDocument();
  expect(screen.getByText("View changes")).toBeDisabled();
});

it.each([["en", "Neither review"], ["zh-CN", "两次审查"], ["zh-TW", "兩次審查"]] as const)(
  "distinguishes reviewed but empty coverage in %s", (language, message) => {
    const data = eventComparisonFixture();
    data.comparison.statements = [];
    const guard = marketComparisonGuard(baselineId, updateId, "events");
    if (!guard(data)) throw new Error("Fixture failed wire check");
    render(<MarketComparisonResults reply={data} language={language} />);
    expect(screen.getByText(new RegExp(message))).toBeVisible();
  });

it("rejects a foreign pin, an unbound citation and a forged numeric price", () => {
  const data = eventComparisonFixture(), prices = priceComparisonFixture();
  const guard = marketComparisonGuard(baselineId, updateId, "events");
  expect(guard({ ...data, comparison: { ...data.comparison, baseline: data.comparison.update } })).toBe(false);
  expect(guard({ ...data, comparison: { ...data.comparison, revisions: [{ kind: "reported_revision",
    baseline_statement: "foreign", update_prior_statement: "old", update_revising_statement: "unknown" }] } })).toBe(false);
  const point = prices.comparison.observations[0];
  expect(marketComparisonGuard(baselineId, updateId, "prices")({ ...prices, comparison: { ...prices.comparison,
    observations: [{ ...point, after: { ...point.after, deal: { ...point.after.deal, cut: 101 } } }] } })).toBe(false);
});

it("focuses only the visible event in the exact version reached through the reader", async () => {
  const saved = newsFixture(), eventId = saved.events[0].event.event_id;
  const hash = "b".repeat(64);
  const path = "/reports/" + updateId + "#market-event/" + hash + "/" + saved.saved_sha256 + "/" + eventId;
  const focusId = "reader-news-event-" + eventId;
  const tree = (seal: string) => <MemoryRouter initialEntries={[path]}>
    <ComparedEventRoute reportId={updateId} data={{ report_id: updateId, original_sha256: seal, news: saved }}
      enabled view="report" select={vi.fn()} prefix="reader" language="en" />
    <button ref={el => { if (el) el.scrollIntoView = vi.fn(); }} id={focusId}>View event</button>
  </MemoryRouter>;
  const view = render(tree("c".repeat(64)));
  expect(screen.getByRole("status")).toHaveTextContent("no longer available");
  expect(screen.getByRole("button")).not.toHaveFocus();
  view.rerender(tree(hash));
  await waitFor(() => expect(screen.getByRole("button")).toHaveFocus());
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { createReportWorkflow } from "./reportWorkflow";
import { availableReportGuard } from "./availableReport";
import { isPublishedAutomaticReportJson } from "./automaticResearchReport";
import { isReportRegenerationResultData } from "./automaticReportRegeneration";
import { isItadPriceSnapshotRunData, isPriceUrl, type ItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import { ItadPriceEvidence } from "./ItadPriceEvidence";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import fixture from "./test/itadPriceSnapshotFixture.json";

const result = (): ItadPriceSnapshotRunData => {
  const value: unknown = structuredClone(fixture);
  if (!isItadPriceSnapshotRunData(value)) throw new Error("Invalid synthetic fixture");
  return value;
};
const partialMessage = "Partial report: ITAD returned no usable price observations. IGDB profile evidence is included; prices are unavailable.";
function partialResult() {
  const original = result(), report = original.json_export.report;
  const section = report.sections.find((section) => section.section_id === "evidence_and_limitations")!;
  section.limitation = partialMessage + " " + (section.limitation ?? "");
  report.markdown += "\n- Limitation: " + partialMessage + "\n";
  return { operation: "research_report_igdb_game_profile_run" as const,
    research_source: { provider: "igdb" as const, source_game_id: 1942, title: "Synthetic Quest" },
    rendered_markdown: report.markdown, json_export: report, run_metadata: original.run_metadata };
}
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { status: 200, headers: { "Content-Type": "application/json" } });
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-19T00:00:00Z",
  last_seen_at: "2026-09-19T01:00:00Z", idle_expires_at: "2026-09-19T02:00:00Z", absolute_expires_at: "2026-09-20T00:00:00Z" } };
const listing = { reports: [], active_count: 0, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((a) => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });
function account(fetcher: typeof fetch) {
  vi.stubGlobal("fetch", fetcher);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  const a = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(a); return a;
}
describe("independent protected ITAD family", () => {
  it("binds both complete and partial results to the exact selected identity", () => {
    const selected = { provider: "igdb" as const, sourceGameId: 1942, title: "Synthetic Quest", selectionRevision: 1 };
    const guard = availableReportGuard({ kind: "igdb", value: selected });
    expect(guard(result())).toBe(true);
    expect(guard(partialResult())).toBe(true);
    for (const changed of [{ ...selected, sourceGameId: 1 }, { ...selected, title: "Different game" },
      { ...selected, selectionRevision: 2 }]) {
      const rejects = availableReportGuard({ kind: "igdb", value: changed });
      expect(rejects(result())).toBe(false);
      expect(rejects(partialResult())).toBe(false);
    }
    const combinedGuard = (igdbId: number, revision: number, memberTitle = "Synthetic Quest") => availableReportGuard({
      kind: "combined",
      value: { selectedMatchId: "gim-0123456789ab", selectedTitle: "Synthetic Quest",
        matchClassification: "possible_match", aggregationRevision: "agr-0123456789ab",
        selectionRevision: revision, requestedLanguage: "en", memberSourceReferences: [
          { provider: "wikidata", recordId: "pir-0123456789ab", providerRecordId: "Q42",
            selectedRecordTitle: "Synthetic Quest" },
          { provider: "igdb", recordId: "pir-abcdef012345", providerRecordId: igdbId,
            selectedRecordTitle: memberTitle }
        ] }
    });
    for (const report of [result(), partialResult()]) {
      expect(combinedGuard(1942, 1)(report)).toBe(true);
      expect(combinedGuard(1943, 1)(report)).toBe(false);
      expect(combinedGuard(1942, 2)(report)).toBe(false);
      expect(combinedGuard(1942, 1, "Different game")(report)).toBe(false);
    }
    const malformed = partialResult();
    Object.assign(malformed, { untrusted: true, stale: true });
    expect(guard(malformed)).toBe(false);
  });
  it("accepts exact backend Decimal wire only in protected decoders", () => {
    const data = result();
    expect(isItadPriceSnapshotRunData(data)).toBe(true);
    expect(isPublishedAutomaticReportJson(data.json_export)).toBe(false);
    expect(isPublishedAutomaticReportJson(data.json_export, "bff")).toBe(true);
    expect(isReportRegenerationResultData(data)).toBe(false);
    expect(isReportRegenerationResultData(data, "bff")).toBe(true);
    expect(data.json_export.price_evidence.source.projection.offers[0].price.amount).toBe("89.123456789012");
  });
  it.each(["amount", "reference", "duplicate", "scope", "unknown", "currency", "voucher", "url"])("rejects forged %s evidence", (kind) => {
    const data = result(), e = data.json_export.price_evidence;
    if (kind === "amount") e.facts[0].observation.price.amount = "0";
    if (kind === "reference") e.claims[0].fact_id = "price-fact-000000000000";
    if (kind === "duplicate") e.claims[1] = e.claims[0];
    if (kind === "scope") e.source.projection.binding.selection_revision += 1;
    if (kind === "unknown") Object.assign(e, { unofficial: true });
    if (kind === "currency") e.source.projection.offers[0].price.currency = "EUR";
    if (kind === "voucher") Object.assign(e.source.projection.offers[0], { voucher: "coupon" });
    if (kind === "url") e.source.projection.offers[0].url = "https://user:password@example.invalid/";
    expect(isItadPriceSnapshotRunData(data)).toBe(false);
  });
  it.each(["http://example.invalid/", "https://u:p@example.invalid/", "https://example.invalid/%0aevil",
    "javascript:alert(1)", "https://example.invalid/%5cevil"])("rejects unsafe link %s", (url) => {
    expect(isPriceUrl(url)).toBe(false);
  });
  it.each(["old", "future", "expired"])("preserves dated quotes but rejects %s invalid timing", (timing) => {
    const data = result(), evidence = data.json_export.price_evidence;
    for (const offer of [...evidence.source.projection.offers, ...evidence.facts.map((f) => f.observation)]) {
      offer.timestamp = timing === "future" ? "2099-01-01T00:00:00Z" : "2020-01-01T00:00:00Z";
      if (timing === "expired") offer.expiry = "2020-02-01T00:00:00Z";
    }
    expect(isItadPriceSnapshotRunData(data)).toBe(timing === "old");
    if (timing === "old") {
      render(<ItadPriceEvidence evidence={evidence} />);
      expect(screen.getAllByText(/quote freshness is not independently verified/)).toHaveLength(2);
      const datedQuotes = screen.getAllByText("2020-01-01 00:00:00 UTC");
      expect(datedQuotes).toHaveLength(2);
      for (const quote of datedQuotes) {
        expect(quote).toHaveAttribute("datetime", "2020-01-01T00:00:00Z");
        expect(quote).toHaveAttribute("title", "2020-01-01T00:00:00Z");
      }
    }
  });
  it("renders two-decimal prices without changing exact evidence or safe full affiliate links", () => {
    const e = result().json_export.price_evidence;
    const view = render(<ItadPriceEvidence evidence={e} />);
    expect(screen.getByRole("heading", { name: /complete coverage/ })).toBeVisible();
    expect(screen.getAllByText("USD 89.12")).toHaveLength(2);
    expect(screen.getAllByText("USD 100.00")).toHaveLength(2);
    expect(e.facts[0].observation.price.amount).toBe("89.123456789012");
    expect(e.source.projection.offers[0].price.amount).toBe("89.123456789012");
    expect(screen.getAllByText("7")).toHaveLength(2);
    expect(screen.getAllByText("Unspecified")).toHaveLength(2);
    const link = screen.getByRole("link", { name: e.facts[0].observation.url });
    expect(link).toHaveAttribute("href", e.facts[0].observation.url);
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    e.source.projection.offers.pop(); e.facts.pop(); e.claims.pop(); e.source.projection.coverage = "partial";
    e.source.projection.omissions = [{ shop_id: 35, reason: "voucher_condition" }];
    view.rerender(<ItadPriceEvidence evidence={e} />);
    expect(screen.getByRole("heading", { name: /partial coverage/ })).toBeVisible();
    expect(screen.getByText("Shop 35: no valid observation.")).toBeVisible();
    expect(screen.getByText("Excluded shop 35: voucher condition.")).toBeVisible();
  });
  it("does not create a local fallback or send while protected capacity is unknown", async () => {
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(json(String(input) === "/api/v1/session" ? active : listing)));
    const a = account(fetcher); await a.check();
    const selected = { provider: "igdb" as const, sourceGameId: 1942, title: "Synthetic Quest", selectionRevision: 1 };
    expect((await createReportWorkflow(null).runItadPriceSnapshot(selected)).data).toBeNull();
    expect((await createReportWorkflow(a).runItadPriceSnapshot(selected)).errors[0].category).toBe("report_capacity_unavailable");
    expect(fetcher.mock.calls.every(([path]) => String(path) === "/api/v1/session")).toBe(true);
  });
  for (const outcome of ["success", "partial", "unavailable"])
  it.each([outcome])("uses actual protected product action and renders %s", async (outcome) => {
    const matches = createGameIdentityMatchResolveData();
    matches.requested_name = "Synthetic Quest";
    matches.requested_language = "en";
    for (const record of matches.provider_records) {
      record.display_title = "Synthetic Quest";
      if (record.provider === "igdb") record.provider_record_id = 1942;
    }
    matches.matches[0].display_title = "Synthetic Quest";
    const data = outcome === "partial" ? partialResult() : result(), paths: string[] = [];
    const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input); paths.push(path);
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (path === "/api/v1/reports") return Promise.resolve(json(listing));
      if (path === "/api/v1/game-identities/matches/resolve") return Promise.resolve(json(matches));
      expect(path).toBe("/api/v1/research-reports/available-sources");
      const body = JSON.parse(String(init?.body));
      expect(Object.keys(body)).toEqual(["selection"]);
      expect(body.selection).toMatchObject({ selected_title: "Synthetic Quest", selection_revision: 1 });
      expect(body.selection.member_source_references).toContainEqual({
        provider: "igdb", record_id: "pir-a1bfa815b160", provider_record_id: 1942, selected_record_title: "Synthetic Quest"
      });
      if (outcome === "unavailable") return Promise.resolve(new Response(JSON.stringify({
        data: null, errors: [{ code: "itad_unavailable", message: "No valid ITAD price observations are available." }], warnings: []
      }), { status: 503, headers: { "Content-Type": "application/json" } }));
      return Promise.resolve(new Response(JSON.stringify({ data: { result: data, history_capture: {
        status: "conflict", report_id: data.run_metadata.report_id, detail_path: null
      } }, errors: [], warnings: [{ code: "conflict", message: "The report was generated successfully, but saving encountered a conflict." },
        ...(outcome === "partial" ? [{ code: "partial_price_source", message: partialMessage }] : [])] }),
      { status: 200, headers: { "Content-Type": "application/json" } }));
    });
    render(<AccountSessionBoundary account={account(fetcher)}><App /></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("link", { name: "Research" }));
    const research = document.querySelector<HTMLElement>('[data-lazy-workspace="research"]');
    expect(research).not.toBeNull();
    const input = await within(research!).findByRole<HTMLInputElement>(
      "textbox", { name: "Game name" }, { timeout: 5_000 }
    );
    fireEvent.change(input, { target: { value: "Synthetic Quest" } });
    fireEvent.click(within(input.form!).getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByText("Select Synthetic Quest", { selector: "button" }));
    expect(screen.getAllByRole("button", { name: /^Generate/ })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "Generate IGDB-only report" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Generate ITAD price snapshot" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    if (outcome === "unavailable") {
      expect(await screen.findByText("No valid ITAD price observations are available.")).toBeVisible();
      expect(screen.queryByRole("heading", { name: /ITAD price snapshot —/ })).toBeNull();
      expect(paths.filter((p) => p.includes("available-sources"))).toHaveLength(1);
      expect(paths.every((p) => p.startsWith("/api/v1/"))).toBe(true);
      return;
    }
    if (outcome === "partial") {
      const heading = await screen.findByRole("heading", { name: "Synthetic Quest automatic research report" });
      expect(heading).toBeVisible();
      await waitFor(() => expect(heading).toHaveFocus());
      expect(screen.getAllByText(partialMessage).length).toBeGreaterThan(0);
      expect(screen.queryByRole("heading", { name: /ITAD price snapshot —/ })).toBeNull();
      expect(paths.filter((p) => p.includes("available-sources"))).toHaveLength(1);
      expect(paths.every((p) => p.startsWith("/api/v1/"))).toBe(true);
      return;
    }
    const priceHeading = await screen.findByRole("heading", { name: /ITAD price snapshot — complete coverage/ });
    expect(priceHeading).toBeVisible();
    expect(screen.getByText("Report generated; saving encountered a conflict")).toBeVisible();
    const reportTab = screen.getByRole("tab", { name: "Report" });
    reportTab.focus(); fireEvent.keyDown(reportTab, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Evidence" })).toHaveFocus();
    expect(screen.getByRole("region", { name: "ITAD price evidence" })).toBeVisible();
    expect(paths.filter((p) => p.includes("available-sources"))).toHaveLength(1);
    expect(paths.every((p) => p.startsWith("/api/v1/"))).toBe(true);
  }, outcome === "unavailable" ? 5_000 : 10_000);
});

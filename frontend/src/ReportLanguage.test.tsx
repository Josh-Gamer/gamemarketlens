/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash } from "node:crypto";
import { act, fireEvent, render, screen, within, cleanup, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { isJointReport } from "./jointReport";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { translationSources, type ReportLanguage } from "./reportLanguage";
import { JointReportResult } from "./JointReportResult";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import { LanguageSwitcher } from "./i18n/LanguageSwitcher";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { pdfDownloadName } from "./presentation/downloadName";
import { completedLanguage } from "./test/reportLanguageVersionsFixture";

function translated(language: ReportLanguage = "zh-CN") {
  const value = jointFixture(), sources = translationSources(value);
  value.descriptor.report_language = language;
  value.presentation = {
    version: "joint-report-translation-v2", language,
    translations: sources.filter(row => row.modelEligible).map(row => ({
      unit_id: row.unitId, original_sha256: createHash("sha256").update(row.original).digest("hex"),
      text: "合成译文：" + row.original
    })),
    untranslated_unit_ids: sources.filter(row => !row.modelEligible).map(row => row.unitId),
    coverage: sources.some(row => !row.modelEligible) ? "partial" : "complete"
  };
  return value;
}
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose()));
  accounts.length = 0; cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("validates saved %s presentation without changing originals", language => {
  const original = jointFixture(), before = JSON.stringify(original), value = translated(language);
  expect(isJointReport(value)).toBe(true);
  expect(value.report).toEqual(original.report);
  expect(value.markdown).toBe(original.markdown);
  const critic = value.report.structured_facts.find(row => row.kind === "critic_entry")!;
  const source = translationSources(value).find(row => row.unitId === critic.fact_id)!;
  expect(source.original).toBe(value.critic_evidence!.projection.reviews[0].snippet);
  expect(source.original).not.toBe(critic.statement);
  expect(JSON.stringify(original)).toBe(before);
});
it.each(["language", "missing", "duplicate", "extra", "coverage", "permission", "hash",
  "numbers", "url", "blank", "bidi", "bound", "undeclared"])("rejects %s translation drift", fault => {
  const value = translated(), p = value.presentation!, row = p.translations[0];
  switch (fault) {
    case "language": p.language = "zh-TW"; break;
    case "missing": p.translations.pop(); break;
    case "duplicate": p.translations.push({ ...row }); break;
    case "extra": row.unit_id = "fact-ffffffffffff"; break;
    case "coverage": p.coverage = p.coverage === "complete" ? "partial" : "complete"; break;
    case "permission": value.report.structured_facts.find(f => f.fact_id === row.unit_id)!.model_eligible = false; break;
    case "hash": row.original_sha256 = "broken"; break;
    case "numbers": row.text += " 999999"; break;
    case "url": row.text += " https://unrelated.example.invalid/"; break;
    case "blank": row.text = " "; break;
    case "bidi": row.text += "\u202e"; break;
    case "bound": row.text = "a".repeat(12001); break;
    case "undeclared": delete value.descriptor.report_language; break;
  }
  expect(isJointReport(value)).toBe(false);
});

it("keeps a saved original readable before translation without an automatic request", () => {
  const value = jointFixture(); value.descriptor.report_language = "zh-CN";
  const network = vi.fn(() => Promise.reject(new Error("No implicit translation.")));
  vi.stubGlobal("fetch", network);
  expect(isJointReport(value)).toBe(true);
  render(<InterfaceLanguageProvider initialLanguage="en"><JointReportResult value={value}
    saved={jointDetail(value)} enabled={false} /></InterfaceLanguageProvider>);
  const notice = "Translation is not available yet. Showing the saved original text. Reopening this report does not start another model request.";
  expect(screen.getByText(formatUi(notice, "zh-CN"))).toBeVisible();
  expect(screen.queryByText(formatUi("AI translation", "zh-CN"))).not.toBeInTheDocument();
  expect(network).not.toHaveBeenCalled();
});

it("leaves typed release contexts out of model prose and keeps their source structure", () => {
  const value = jointFixture(), fact = value.report.structured_facts.find(row => row.kind === "metadata")!;
  fact.stream = "igdb";
  fact.locator = "json:igdb_game_profile_source_v1#/release_dates";
  expect(translationSources(value).some(row => row.unitId === fact.fact_id)).toBe(false);
  fact.stream = "wikidata";
  fact.locator = "json:wikidata_game_profile_source_v1#/statement_contexts";
  expect(translationSources(value).some(row => row.unitId === fact.fact_id)).toBe(false);
});

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("opens originals and keeps saved %s report language across UI changes and reopen", async language => {
  const value = translated(language), before = JSON.stringify(value);
  const network = vi.fn(() => Promise.reject(new Error("Reading cannot dispatch translation.")));
  vi.stubGlobal("fetch", network);
  const mount = () => render(<InterfaceLanguageProvider initialLanguage="en">
    <aside aria-label="Interface preferences"><LanguageSwitcher /></aside>
    <JointReportResult value={value} saved={jointDetail(value)} enabled={false} /></InterfaceLanguageProvider>);
  const view = mount();
  const report = screen.getByRole("region", { name: value.report.research_object.title });
  const chapter = within(report).getByRole("region", { name: formatUi("Game profile", language) });
  const source = value.report.structured_facts.find(row => row.fact_id === value.report.sections[1].fact_ids[0])!;
  const summary = within(chapter).getAllByText(formatUi("Read original text", language), { selector: "summary" })[0];
  const disclosure = summary.parentElement!;
  expect(within(disclosure).getByText(source.statement)).not.toBeVisible();
  fireEvent.click(summary);
  expect(within(disclosure).getByText(source.statement)).toBeVisible();
  const preferences = screen.getByRole("complementary", { name: "Interface preferences" });
  fireEvent.click(within(preferences).getByRole("button", { name: "Interface language" }));
  let menu!: HTMLElement;
  await waitFor(() => { menu = document.querySelector<HTMLElement>('[role="menu"]')!; expect(menu).not.toBeNull(); });
  fireEvent.click(within(menu).getByRole("menuitemradio", { name: language === "zh-TW" ? "简体中文" : "繁體中文" }));
  await waitFor(() => expect(menu).not.toBeInTheDocument());
  expect(chapter).toHaveAccessibleName(formatUi("Game profile", language));
  expect(report).toHaveAttribute("lang", language);
  const contents = within(report).getByRole("navigation", { name: formatUi("Joint report contents", language) });
  expect(within(contents).getAllByRole("link")).toHaveLength(14);
  view.unmount();
  mount();
  expect(screen.getByRole("region", { name: formatUi("Game profile", language) })).toBeVisible();
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

it("reopens a saved translation without POST and verifies the canonical original before PDF download", async () => {
  const projected = translated(), original = structuredClone(projected);
  delete original.presentation;
  const saved = jointDetail(original), id = original.report.report_id, now = Date.now();
  const session = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-0000-0000-000000000001",
    created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
    idle_expires_at: new Date(now + 299000).toISOString(), absolute_expires_at: new Date(now + 299000).toISOString()
  } };
  const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
  const reads: { path: string; method: string }[] = [];
  const pdf = new TextEncoder().encode("%PDF-1.7 synthetic translated PDF");
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input); reads.push({ path, method: init?.method ?? "GET" });
    if (path === "/api/v1/reports/" + id + "/commercial") {
      expect(init?.method).toBe("GET"); expect(init?.body).toBeUndefined();
      return json({ report_id: id, original_sha256: saved.artifacts.json.sha256, commercial: null });
    }
    if (path === "/api/v1/reports/" + id + "/news") return json({
      report_id: id, original_sha256: saved.artifacts.json.sha256, news: null });
    if (path === "/api/v1/reports/" + id + "/strategy") return json({
      report_id: id, original_sha256: saved.artifacts.json.sha256, state: "closed",
      attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null
    });
    if (path === "/api/v1/session") return json(session);
    if (path === "/api/v1/reports") return json({ reports: [saved.summary], active_count: 1, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } });
    if (path.endsWith("/presentation")) return new Response(JSON.stringify({
      data: null, warnings: [], errors: [{ code: "report_not_found" }]
    }), { status: 404, headers: { "Content-Type": "application/json" } });
    if (path === "/api/v1/reports/" + id + "/translation?language=zh-CN") return json({
      ...completedLanguage(), report: projected
    });
    if (path === "/api/v1/reports/" + id) return json(saved);
    expect(path).toBe("/api/v1/reports/" + id + "/pdf?language=zh-CN&revision=00000000-0000-0000-0000-000000000001");
    return new Response(pdf, { headers: {
      "Content-Type": "application/pdf", "Content-Length": String(pdf.length), "X-GML-Strategy-SHA256": "none",
      "X-GML-News-SHA256": "none", "X-GML-Commercial-Selection": "none",
      "Content-Disposition": 'attachment; filename="GameMarketLens-' + id + '.pdf"',
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store"
    } });
  }));
  const create = vi.fn(() => "blob:translation-pdf");
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  const content = (show: boolean) => <AccountSessionBoundary account={account}>
    <InterfaceLanguageProvider initialLanguage="en">{show && <JointReportResult value={original}
      capture={{ kind: "protected", value: { status: "saved", report_id: id, detail_path: "/api/v1/reports/" + id } }} />}
    </InterfaceLanguageProvider>
  </AccountSessionBoundary>;
  const view = render(content(true));
  await screen.findByText(/已保存的 AI 译文保留原文和引用/);
  const downloadButton = screen.getByRole("button", { name: "下载 PDF" });
  await waitFor(() => expect(downloadButton).toBeEnabled());
  fireEvent.click(downloadButton);
  await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
  const anchor = click.mock.instances[0];
  expect(anchor).toBeInstanceOf(HTMLAnchorElement);
  expect((anchor as HTMLAnchorElement).download).toBe(pdfDownloadName(
    original.report.research_object.title, original.report.generated_at, "zh-CN"));
  expect(reads.filter(row => row.path.includes("/translation?"))).toEqual([
    { path: "/api/v1/reports/" + id + "/translation?language=zh-CN", method: "GET" }
  ]);
  expect(reads.some(row => row.path === "/api/v1/reports/" + id)).toBe(true);
  view.rerender(content(false)); view.rerender(content(true));
  await screen.findByText(/已保存的 AI 译文保留原文和引用/);
  expect(reads.filter(row => row.path.includes("/translation?"))).toHaveLength(1);
  expect(original.presentation).toBeUndefined();
  expect(create).toHaveBeenCalledTimes(1);
});

it("renders saved translated hostile text inert while retaining the exact critic attribution and opinion", () => {
  const value = translated("en");
  const source = value.presentation!.translations.find(row => row.unit_id.startsWith("claim-"))!;
  source.text += ' <script>alert("x")</script>';
  expect(isJointReport(value)).toBe(true);
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  const view = render(<JointReportResult value={value} enabled={false} />);
  const critic = screen.getByRole("region", { name: "Professional critic evaluation" });
  expect(within(critic).getByText(source.text)).toBeVisible();
  expect(within(critic).getByRole("link", { name: value.critic_evidence!.projection.reviews[0].outlet_name })).toBeVisible();
  expect(view.container.querySelector("script")).toBeNull();
  expect(network).not.toHaveBeenCalled();
});

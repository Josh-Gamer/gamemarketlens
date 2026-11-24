// Offline B reader acceptance: injected IO only; source facts are fictional.
import { createRoot } from "react-dom/client";
import { useState } from "react";
import { MemoryRouter } from "react-router";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { JointReportResult } from "../src/JointReportResult";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { isStrategyPresentation, type StrategyData } from "../src/strategyWire";
import original from "../src/test/competition-original.json";
import languages from "../src/test/competition-languages.json";
import projection from "../src/test/competition-reader.json";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/report-reader.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

if (!isStrategyPresentation(projection) || projection.version !== "strategy-reader-v2")
  throw new Error("Backend B projection rejected");
const source = jointFixture(original), target = projection.scope.subjects[0];
const analysis = structuredClone(projection);
if (new URLSearchParams(location.search).has("citedGap")) {
  analysis.findings[0].finding.section = "competitor_comparison";
  if (!isStrategyPresentation(analysis)) throw new Error("Invalid cited comparison fixture");
}
const data: StrategyData = {
  report_id: source.report.report_id, original_sha256: target.original_sha256,
  state: "completed", attempt_id: "00000000-0000-0000-0000-000000000388",
  saved_attempt_id: "00000000-0000-0000-0000-000000000388", execution_available: false,
  analysis, cost: { unit: "usd_nano", synthetic: true, reserved: 1000,
    synthesis_spent: 100, review_spent: 100, synthesis_state: "settled", review_state: "settled", slot_released: true }
};
const calls: string[] = [];
let invalid = false;
let fixtureLanguage: InterfaceLanguage = "en";
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation);
    document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
    const now = Date.now();
    let value: unknown;
    if (operation === "session") value = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 3600000).toISOString(), absolute_expires_at: new Date(now + 14400000).toISOString() } };
    else if (operation === "reportNews") value = {
      report_id: source.report.report_id, original_sha256: target.original_sha256, news: null };
    else if (operation === "reportCommercial") value = {
      report_id: source.report.report_id, original_sha256: target.original_sha256, commercial: null };
    else if (operation === "artworkStatus") value = { enabled: false,
      web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } };
    else if (operation === "reportCapacity") value = { active_count: 1,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (operation === "reports") value = {
      reports: [jointDetail(source).summary], active_count: 1, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    };
    else if (operation === "reportStrategy") {
      value = invalid ? { ...data, analysis: { ...projection, version: "unknown" } } : data;
    }
    else if (operation === "capabilities") value = { public_signup: "disabled" };
    else throw new Error("Offline fixture prohibits operation: " + operation);
    const envelope = { data: value, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null)
      return { ok: false, failure: { code: "invalid_response", status: 503, outcomeUncertain: false } };
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(_id: string, permit: RequestPermit, signal?: AbortSignal) {
    requireCurrent(permit, signal);
    return { ok: false as const, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async pdf(...args: Parameters<BffTransport["pdf"]>): ReturnType<BffTransport["pdf"]> {
    const [id, permit, signal, selection, strategyHash] = args;
    requireCurrent(permit, signal);
    if (id !== source.report.report_id || strategyHash !== projection.analysis_sha256)
      throw new Error("Unbound synthetic export");
    const language = selection?.language ?? fixtureLanguage;
    // A task-owned loopback helper serves only the separately verified formal PDFs.
    const response = await fetch("http://127.0.0.1:19786/" + language + ".pdf", { signal, cache: "no-store" });
    const bytes = new Uint8Array(await response.arrayBuffer());
    requireCurrent(permit, signal);
    if (!response.ok || response.headers.get("Content-Type") !== "application/pdf" ||
        response.headers.get("Content-Length") !== String(bytes.length) ||
        response.headers.get("X-GML-Strategy-SHA256") !== strategyHash ||
        new TextDecoder().decode(bytes.slice(0, 5)) !== "%PDF-")
      throw new Error("Invalid synthetic export");
    calls.push("pdf");
    return { ok: true, data: { bytes, filename: null }, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  const [revision, setRevision] = useState(0);
  fixtureLanguage = language;
  // Presentation-only language selection; original wording is never rewritten.
  const value = jointFixture({ ...source, reader_language: language, presentation: languages[language] });
  const detail = jointDetail(source); detail.artifacts.json.sha256 = target.original_sha256;
  return <>
    <aside aria-label="Offline acceptance controls" style={{ padding: "1rem", overflowWrap: "anywhere" }}>
      <p>Fictional B reader. No live collection, model calls or account writes.</p>
      <label>Language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
        <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
      </select></label>{" "}
      <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as Appearance)}>
        <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
      </select></label>{" "}
      <button onClick={() => { invalid = !invalid; setRevision(n => n + 1); }}>Toggle unknown saved version</button>{" "}
      <button onClick={() => setRevision(n => n + 1)}>Reopen unchanged saved report</button>
      <p><output id="fixture-calls" /></p>
    </aside>
    <main style={{ maxWidth: "76rem", margin: "auto", padding: "1rem" }}>
      <AccountSessionBoundary account={account}>
        <MemoryRouter key={language + revision} initialEntries={["/reports/" + data.report_id + location.hash]}>
          <JointReportResult value={value} saved={detail} idPrefix="competition" />
        </MemoryRouter>
      </AccountSessionBoundary>
    </main>
  </>;
}
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider></AppearanceProvider>
);

// Synthetic SC45 saved-reader acceptance; every transport operation stays offline.
import { useEffect, useMemo, useState } from "react";
import { pendingLanguage } from "../src/test/reportLanguageVersionsFixture";
import { reviewedOriginal } from "../src/reviewedReading";
import type { ReportLanguageSelection } from "../src/reportLanguageSelection";
import { createRoot } from "react-dom/client";
import { MemoryRouter, Link } from "react-router";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider, PrivateWorkspace } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { JointReportResult } from "../src/JointReportResult";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/report-reader.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";
import "./news-reader-smoke.css";

const original = jointFixture(), detail = jointDetail(original), id = original.report.report_id;
const originalPdfMode = new URLSearchParams(location.search).get("originalPdf") === "1";
const reviewedMode = new URLSearchParams(location.search).get("reviewed") === "1";
const reviewedText = {
  en: "One player described this experience.",
  "zh-CN": "这是一位玩家描述的游玩体验。",
  "zh-TW": "這是一位玩家描述的遊玩體驗。"
};
let recordPdf: (selection: string) => void = () => undefined;
let mode = "shared";
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { signal?: AbortSignal; selection?: ReportLanguageSelection } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    let data: unknown;
    const now = Date.now();
    if (operation === "session") data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
        last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 3600000).toISOString(),
        absolute_expires_at: new Date(now + 14400000).toISOString() } };
    else if (operation === "reviewedReading" && reviewedMode && options.selection) {
      const language = options.selection.language;
      const claim = original.report.report_claims.find(c => c.fact_ids.length)!;
      data = { version: "reviewed-reading-v1", language, original_sha256: reviewedOriginal,
        edition_sha256: "c".repeat(64), review_sha256: "d".repeat(64),
        paragraphs: [{ unit_id: claim.claim_id, section: claim.section_id, credit: "",
          text: reviewedText[language], supporting: claim.fact_ids, opposing: [] }] };
    } else if (operation === "reportTranslation") {
      if (mode === "unknown") return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      data = pendingLanguage(options.selection?.language ?? "en");
    } else if (operation === "reportCommercial") data = {
      report_id: id, original_sha256: detail.artifacts.json.sha256, commercial: null };
    else if (operation === "reportNews") data = {
      report_id: id, original_sha256: detail.artifacts.json.sha256, news: null };
    else if (operation === "reportStrategy") {
      if (mode === "unknown") return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      data = { report_id: id, original_sha256: detail.artifacts.json.sha256,
        state: "failed", attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null };
    } else if (operation === "reportCapacity") data = { active_count: 1,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (operation === "artworkStatus") data = { enabled: false,
      web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } };
    else throw new Error("Offline reader prohibits " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Invalid synthetic " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(_id: string, permit: RequestPermit, signal?: AbortSignal) {
    requireCurrent(permit, signal);
    return { ok: false as const, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async pdf(...args: Parameters<BffTransport["pdf"]>): ReturnType<BffTransport["pdf"]> {
    requireCurrent(args[1], args[2]);
    recordPdf(typeof args[3] === "string" ? args[3] : "unexpected selection");
    // Exercise the normal error/focus path; real PDF bytes are verified separately.
    return { ok: false, failure: { code: "pdf_unavailable", status: 503, outcomeUncertain: false } };
  }
}
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  // Each language represents a different synthetic immutable original. Do not
  // reuse an owner cache across intentionally changed original descriptors.
  const account = useMemo(() => new AccountSession(new FixtureTransport({
    kind: "protected", origin: "https://synthetic.example.invalid" })), [language]);
  useEffect(() => () => account.dispose(), [account]);
  const [revision, setRevision] = useState(0), [pdfSelection, setPdfSelection] = useState("not requested");
  useEffect(() => { recordPdf = setPdfSelection; return () => { recordPdf = () => undefined; }; }, []);
  const value = useMemo(() => {
    const value = jointFixture();
    if (reviewedMode) return value;
    if (originalPdfMode) value.descriptor.report_language = language;
    else value.reader_language = language;
    const notes = {
      en: "No usable review sample was retained. This does not mean players have no concerns.",
      "zh-CN": "未保留可用的评论样本；这不能证明玩家没有顾虑。",
      "zh-TW": "未保留可用的評論樣本；這不能證明玩家沒有顧慮。",
    };
    value.report.structured_facts = value.report.structured_facts.filter(f => f.kind !== "player_text");
    for (const section of value.report.sections) if (["strengths", "weaknesses_and_player_pain_points", "player_feedback_themes"].includes(section.section_id)) {
      Object.assign(section, { status: "not_collected", summary: null, limitation: notes[language],
        claim_ids: [], fact_ids: [], source_ids: [] });
      if (mode === "distinct" && section.section_id === "weaknesses_and_player_pain_points") section.limitation = "A distinct saved reason.";
    }
    return value;
  }, [language, revision]);
  const saved = jointDetail(value);
  if (reviewedMode) saved.artifacts.json.sha256 = reviewedOriginal;
  return <><aside className="news-fixture-controls" aria-label="Offline acceptance controls">
    <p>Fictional saved report · No live collection or model calls.</p>
    <label>Language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>{" "}
    <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as Appearance)}>
      <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
    </select></label>{" "}
    <label>Saved state <select value={mode} onChange={e => { mode = e.target.value; setRevision(n => n + 1); }}>
      <option value="shared">Identical empty topics</option><option value="distinct">Distinct saved reason</option>
      <option value="unknown">Analysis read unknown</option>
    </select></label>{" "}
    <button onClick={() => setRevision(n => n + 1)}>Reopen saved report</button>{" "}
    <Link to={"/reports/" + id + "#evidence"}>Open saved Evidence link</Link>{" "}
    <Link to={"/reports/" + id}>Report route</Link>
    {originalPdfMode && <p role="status">Last offline PDF selection: {pdfSelection}. No PDF request leaves this fixture.</p>}
  </aside><main className="news-fixture-main"><AccountSessionProvider account={account}>
    <PrivateWorkspace preserveReading><JointReportResult key={revision + language} value={value} saved={saved} idPrefix="reader" /></PrivateWorkspace>
  </AccountSessionProvider></main></>;
}
createRoot(document.getElementById("root")!).render(
  <MemoryRouter initialEntries={["/reports/" + id]}><AppearanceProvider>
    <InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider>
  </AppearanceProvider></MemoryRouter>
);

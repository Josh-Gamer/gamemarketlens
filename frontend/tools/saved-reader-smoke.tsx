// Synthetic SC45 saved-reader acceptance; every transport operation stays offline.
import { useState } from "react";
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
let mode = "shared";
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    let data: unknown;
    const now = Date.now();
    if (operation === "session") data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
        last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 3600000).toISOString(),
        absolute_expires_at: new Date(now + 14400000).toISOString() } };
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
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("PDF is verified separately"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  const [revision, setRevision] = useState(0);
  const value = jointFixture();
  value.reader_language = language;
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
  </aside><main className="news-fixture-main"><AccountSessionProvider account={account}>
    <PrivateWorkspace preserveReading><JointReportResult key={revision + language} value={value} saved={detail} idPrefix="reader" /></PrivateWorkspace>
  </AccountSessionProvider></main></>;
}
createRoot(document.getElementById("root")!).render(
  <MemoryRouter initialEntries={["/reports/" + id]}><AppearanceProvider>
    <InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider>
  </AppearanceProvider></MemoryRouter>
);

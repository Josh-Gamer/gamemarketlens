// Offline-only synthetic C reader. No provider, model, account or database writes.
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider, PrivateWorkspace } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { JointReportResult } from "../src/JointReportResult";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import { datedNewsFixture } from "../src/test/newsFixture";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/report-reader.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";
import "./news-reader-smoke.css";

let mode = "saved";
const original = jointFixture(), detail = jointDetail(original), id = original.report.report_id;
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
    else if (operation === "reportNews") {
      if (mode === "read_failure") return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      const news = datedNewsFixture();
      if (mode === "source_timeout" || mode === "all_failed") {
        const missing = news.collection[0].subject_id;
        news.collection = news.collection.map(c => c.subject_id === missing || mode === "all_failed" ?
          { ...c, state: "failed", reason: "news_timeout", permitted_excerpt_count: null, visible_excerpt_count: 0 } : c);
        news.events = news.events.filter(r => mode !== "all_failed" && r.event.subject_id !== missing);
        news.evidence = news.evidence.filter(r => mode !== "all_failed" && r.evidence.subject_id !== missing);
        if (mode === "all_failed") { news.state = "no_usable_news_evidence"; news.review_coverage = null; }
      }
      data = { report_id: id, original_sha256: detail.artifacts.json.sha256, news: mode === "historical" ? null : news };
    } else if (operation === "reportStrategy") data = { report_id: id, original_sha256: detail.artifacts.json.sha256,
      state: "failed", attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null };
    else if (operation === "reportCapacity") data = { active_count: 1,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (operation === "artworkStatus") data = { enabled: false,
      web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } };
    else throw new Error("Offline reader prohibits " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic reader guard rejected " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(_id: string, permit: RequestPermit, signal?: AbortSignal) {
    requireCurrent(permit, signal);
    return { ok: false as const, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("PDF acceptance is separate"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  const [revision, setRevision] = useState(0);
  const value = { ...original, reader_language: language };
  return <><aside className="news-fixture-controls" aria-label="Offline acceptance controls">
    <p>Fictional C reading fixture · No live collection or model calls.</p>
    <label>Language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>{" "}
    <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as Appearance)}>
      <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
    </select></label>{" "}
    <label>Saved state <select value={mode} onChange={e => { mode = e.target.value; setRevision(n => n + 1); }}>
      <option value="saved">Saved events</option><option value="source_timeout">One source timed out</option>
      <option value="all_failed">No usable news evidence</option><option value="read_failure">Read unavailable</option>
      <option value="historical">Historical without C</option>
    </select></label>{" "}
    <button onClick={() => setRevision(n => n + 1)}>Reopen saved report</button>{" "}
    <a href="#news-recent_developments">Go to recent events</a>
  </aside><main className="news-fixture-main"><AccountSessionProvider account={account}>
    <PrivateWorkspace preserveReading><JointReportResult key={revision} value={value} saved={detail} idPrefix="news" /></PrivateWorkspace>
  </AccountSessionProvider></main></>;
}
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider></AppearanceProvider>
);

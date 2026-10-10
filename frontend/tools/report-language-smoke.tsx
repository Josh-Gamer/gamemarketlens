// Synthetic local acceptance. All transport methods below prohibit external IO.
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { jointDetail, jointFixture, jointRun } from "../src/test/jointFixture";
import { JointReportWorkspace } from "../src/JointReportWorkspace";
import { JointReportResult } from "../src/JointReportResult";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import type { JointIdentity, JointReportExport } from "../src/jointReport";
import { translationSources, type ReportLanguage } from "../src/reportLanguage";
import type { ReportLanguageData } from "../src/reportLanguageVersions";
import type { ReportLanguageSelection } from "../src/reportLanguageSelection";
import { pendingLanguage, revisionMetadata } from "../src/test/reportLanguageVersionsFixture";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const calls: string[] = [];
let saved: JointReportExport | null = null;
let translated: ReportLanguageData | null = null;
let outcome: "completed" | "failed_after_settlement" | "uncertain" = "completed";
let finishTranslation: (() => void) | null = null;
let pauseLanguageReads = false;
let finishLanguageRead: (() => void) | null = null;
const fixture = jointFixture(), now = Date.now();
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 1950, selected_title: fixture.report.research_object.title, research_object_revision: 1 },
  requested_streams: fixture.descriptor.scope.requested_streams,
  verified_at: new Date(now).toISOString(), expires_at: new Date(now + 3600000).toISOString(),
  private_access: true, fresh_source_requests: 0, report_generated: false
};
function log(operation: string) {
  calls.push(operation);
  document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
}
async function projection(original: JointReportExport) {
  const value = structuredClone(original), sources = translationSources(value);
  value.presentation = {
    version: "joint-report-translation-v2", language: value.descriptor.report_language!,
    translations: await Promise.all(sources.filter(row => row.modelEligible).map(async row => ({
      unit_id: row.unitId,
      original_sha256: [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(row.original)))]
        .map(byte => byte.toString(16).padStart(2, "0")).join(""),
      text: (value.descriptor.report_language === "zh-TW" ? "合成譯文：" : "合成译文：") + row.original
    }))),
    untranslated_unit_ids: sources.filter(row => !row.modelEligible).map(row => row.unitId),
    coverage: sources.some(row => !row.modelEligible) ? "partial" : "complete"
  };
  return value;
}
async function languageOutcome(original: JointReportExport): Promise<ReportLanguageData> {
  const language = original.descriptor.report_language!, report = outcome === "completed" ? await projection(original) : null;
  const revision = revisionMetadata(2);
  return { ...pendingLanguage(language), report_id: original.report.report_id,
    state: outcome, attempt_id: revision.revision_id, add_allowed: false,
    retry_allowed: outcome === "failed_after_settlement" || report?.presentation?.coverage === "partial", report,
    retranslate_allowed: outcome === "completed" && report?.presentation?.coverage === "complete",
    availability: report?.presentation?.coverage ?? "not_generated",
    source: report ? "translation" : null,
    current_revision: report ? revision.revision_id : null, selected_revision: report ? revision.revision_id : null,
    revisions: report ? [{ ...revision, coverage: report.presentation!.coverage }] : [],
    blocked_by: outcome === "uncertain" ? { language, state: "uncertain", attempt_id: revision.revision_id } : null };
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal; selection?: ReportLanguageSelection } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    log(operation);
    let data: unknown;
    if (operation === "session") {
      const clock = Date.now();
      data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
        session: { session_id: "00000000-0000-0000-0000-000000000001",
          created_at: new Date(clock - 1000).toISOString(), last_seen_at: new Date(clock).toISOString(),
          idle_expires_at: new Date(clock + 299000).toISOString(), absolute_expires_at: new Date(clock + 299000).toISOString() } };
    } else if (operation === "reports" || operation === "reportCapacity") {
      data = { ...(operation === "reports" ? { reports: saved ? [jointDetail(saved).summary] : [], next_cursor: null } : {}),
        active_count: saved ? 1 : 0, retention: {
          policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    } else if (operation === "available") {
      const language = (options.body as { report_language: ReportLanguage }).report_language;
      if (!["en", "zh-CN", "zh-TW"].includes(language)) throw new Error("Fixture report language missing");
      saved = jointFixture(); saved.descriptor.report_language = language;
      log("serverInitialLanguage"); translated = await languageOutcome(saved);
      data = { result: jointRun(saved), history_capture: {
        status: "saved", report_id: saved.report.report_id, detail_path: "/api/v1/reports/" + saved.report.report_id } };
    } else if (operation === "detail" && saved) data = jointDetail(saved);
    else if (operation === "translateReport" && saved) {
      await new Promise<void>(resolve => { finishTranslation = resolve; });
      requireCurrent(permit, options.signal);
      translated = await languageOutcome(saved);
      data = translated;
    } else if (operation === "reportTranslation" && saved) {
      if (pauseLanguageReads) {
        await new Promise<void>(resolve => { finishLanguageRead = resolve; });
        requireCurrent(permit, options.signal);
      }
      const language = options.selection?.language ?? saved.descriptor.report_language!;
      data = language === translated?.language ? translated : pendingLanguage(language);
    } else throw new Error("Unimplemented synthetic request: " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic result rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(...args: Parameters<BffTransport["presentation"]>): ReturnType<BffTransport["presentation"]> {
    requireCurrent(args[1], args[2]); log("syntheticImage");
    return { ok: false, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async preparationPresentation(...args: Parameters<BffTransport["preparationPresentation"]>): ReturnType<BffTransport["preparationPresentation"]> {
    requireCurrent(args[1], args[2]); log("syntheticPreparationImage");
    return { ok: false, failure: { code: "source_unavailable", status: 503, outcomeUncertain: false } };
  }
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("Synthetic fixture does not download"); }
  override async artifact(): ReturnType<BffTransport["artifact"]> { throw new Error("Synthetic fixture does not download"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
function FixtureControls() {
  const { language, setLanguage } = useInterfaceLanguage();
  const [view, setView] = useState<"prepare" | "closed" | "saved">("prepare");
  const [selectedOutcome, setOutcome] = useState(outcome);
  return <>
    <section aria-label="Synthetic acceptance controls" className="fixture-controls">
      <label>Fixture interface language <select value={language} onChange={event => setLanguage(event.target.value as InterfaceLanguage)}>
        <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
      </select></label>
      <label>Fixture translation outcome <select value={selectedOutcome} onChange={event => {
        outcome = event.target.value as typeof outcome; setOutcome(outcome);
      }}><option value="completed">Completed</option><option value="failed_after_settlement">Known failure</option><option value="uncertain">Unknown outcome</option></select></label>
      <button onClick={() => { finishTranslation?.(); finishTranslation = null; }}>Finish synthetic translation</button>
      <label>Pause saved language reads <input type="checkbox" onChange={event => { pauseLanguageReads = event.target.checked; }} /></label>
      <button onClick={() => { finishLanguageRead?.(); finishLanguageRead = null; }}>Finish saved language read</button>
      <button onClick={() => setView("closed")}>Close report view</button>
      <button onClick={() => { if (saved) setView("saved"); }}>Reopen saved report</button>
    </section>
    <AccountSessionBoundary account={account}>
      {view === "prepare" && <JointReportWorkspace identity={identity} />}
      {view === "saved" && saved && <JointReportResult value={saved} saved={jointDetail(saved)} />}
    </AccountSessionBoundary>
  </>;
}
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="zh-CN"><FixtureControls /></InterfaceLanguageProvider></AppearanceProvider>
);

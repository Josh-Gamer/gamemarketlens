// Offline-only synthetic C reader. No provider, model, account or database writes.
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider, PrivateWorkspace } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { JointReportResult } from "../src/JointReportResult";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import savedChild from "../src/test/joint-child.json";
import { datedNewsFixture, repeatedWebsiteFixture } from "../src/test/newsFixture";
import { semanticReaderFixture } from "./event-semantic-fixture";
import mixedEventFixture from "../src/test/event-reader.json";
import { isNewsPresentation } from "../src/newsWire";
import commercialFixture from "../src/test/commercialReportFixture.json";
import countryFixture from "../src/test/commercialCountriesFixture.json";
import { commercialGuard } from "../src/commercialWire";
import { audienceReaderFixture } from "../src/test/audienceReaderFixture";
import { playReaderFixture } from "../src/test/playReaderFixture";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/report-reader.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";
import "./news-reader-smoke.css";
import { savedSyntheticImage } from "./saved-image-fixture";
import type { SavedImageView } from "../src/savedImageState";

const semanticMode = new URLSearchParams(window.location.search).has("semantic");
const singleReview = new URLSearchParams(window.location.search).has("singleReview");
let mode = singleReview ? "available" : semanticMode ? "legacy" : "saved";
const focusRecoveryMode = new URLSearchParams(window.location.search).has("focus");
let strategyReadCount = 0;
let completeCommercialRead: (() => void) | undefined;
const artworkMode = new URLSearchParams(window.location.search).has("artwork");
let artworkRecovered = false;
const webMode = new URLSearchParams(window.location.search).has("web");
const playMode = new URLSearchParams(window.location.search).has("play");
const audienceMode = playMode || new URLSearchParams(window.location.search).has("audience");
const commercialMode = audienceMode || new URLSearchParams(window.location.search).has("commercial");
const savedReport = new URLSearchParams(window.location.search).has("wikiWait")
  ? { ...savedChild, outcomes: savedChild.outcomes.map(row => row.stream === "wikidata"
      ? { ...row, reason: "transient_rate_limit", limitations: ["transient_rate_limit"] } : row) }
  : undefined;
const original = jointFixture(savedReport), detail = jointDetail(original), id = original.report.report_id;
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
    else if (operation === "reportCommercial") {
      if (focusRecoveryMode) {
        await new Promise<void>(resolve => { completeCommercialRead = resolve; });
        requireCurrent(permit, options.signal);
      }
      if (commercialMode && mode === "read_failure") return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      const input = playMode ? playReaderFixture() : audienceMode ? audienceReaderFixture() :
        mode.startsWith("countries") ? countryFixture : commercialFixture;
      const retained: unknown = structuredClone(input);
      if (!commercialGuard(input.report_id)(retained)) throw Error("Invalid commercial fixture");
      retained.report_id = id; retained.original_sha256 = detail.artifacts.json.sha256;
      if (retained.commercial) {
        retained.commercial.original_sha256 = retained.original_sha256;
        retained.commercial.phases = retained.commercial.phases.map((slot, index) => {
          if (mode === "missing" && index === 1) return { ...slot, state: "not_saved", material: null };
          if (slot.material && (mode === "all_failed" || mode === "source_timeout" && index === 0)) return {
            ...slot, material: { ...slot.material, subjects: slot.material.subjects.map(subject => {
              const failed = { ...subject, state: "failed" as const, reason: "collection_failed",
                source: null, metrics: [], description: null, field_gaps: [] };
              delete failed.countries;
              return failed;
            }) }
          };
          if (mode === "countries_missing" && slot.material) {
            slot.material.subjects.forEach(subject => {
              if (subject.countries) Object.assign(subject.countries.outcome, {
                state: "unavailable", rows: [], omissions: [], reason: "null", returned_count: null
              });
            });
          }
          return { ...slot };
        });
      }
      if (retained.commercial?.audience && mode === "language_missing")
        retained.commercial.audience = { state: "not_saved", material: null };
      if (retained.commercial?.audience?.material && mode === "language_withheld") {
        retained.commercial.audience.material.version = "audience-language-reader-v1";
        retained.commercial.audience.material.subjects = retained.commercial.audience.material.subjects.map(subject =>
          ({ subject_id: subject.subject_id, state: "withheld", source: null, coverage: null }));
      }
      if (!commercialMode || mode === "historical") retained.commercial = null;
      data = retained;
    } else if (singleReview && operation === "continueEventReview") {
      mode = mode === "available" ? "registered" : "published";
      data = { status: mode };
    } else if (singleReview && operation === "reportNews") {
      data = { report_id: id, original_sha256: detail.artifacts.json.sha256, review_status: mode,
        news: mode === "published" ? mixedEventFixture.mixed : null };
    } else if (operation === "reportNews") {
      if (!commercialMode && mode === "read_failure") return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      if (webMode) {
        const noExtraction = mode === "no_web_record" || mode === "discovery_only";
        const key = noExtraction || mode === "source_timeout" ? "gap" : mode === "all_failed" ? "absence" :
          mode === "web_only" ? "web" : "mixed";
        const news = structuredClone(mixedEventFixture[key]);
        if (noExtraction) {
          news.web_collection = news.web_collection.filter(row => mode === "discovery_only" && row.kind === "search");
        }
        if (mode === "reviewed_empty") {
          news.excluded_events += news.events.length;
          news.events = [];
        }
        if (mode === "uncited_web") {
          const official = news.evidence.find(row => row.capture_extent === "provider_extracted_excerpt");
          if (!official) throw new Error("Expected a retained official excerpt");
          const retained = news.events.filter(row => !row.evidence_ids.includes(official.evidence.evidence_id));
          news.excluded_events = news.events.length - retained.length;
          news.events = retained;
        }
        if (!isNewsPresentation(news)) throw new Error("Invalid event presentation for the selected scenario");
        data = { report_id: id, original_sha256: detail.artifacts.json.sha256,
          news: mode === "historical" ? null : mode === "repeated_web" ? repeatedWebsiteFixture() : news };
      } else {
      const news = semanticMode ? semanticReaderFixture(mode) : datedNewsFixture();
      if (mode === "source_timeout" || mode === "all_failed") {
        const missing = news.collection[0].subject_id;
        news.collection = news.collection.map(c => c.subject_id === missing || mode === "all_failed" ?
          { ...c, state: "failed", reason: "news_timeout", permitted_excerpt_count: null, visible_excerpt_count: 0 } : c);
        news.events = news.events.filter(r => mode !== "all_failed" && r.event.subject_id !== missing);
        news.evidence = news.evidence.filter(r => mode !== "all_failed" && r.evidence.subject_id !== missing);
        if (mode === "all_failed") { news.state = "no_usable_news_evidence"; news.review_coverage = null; }
      }
      data = { report_id: id, original_sha256: detail.artifacts.json.sha256, news: commercialMode || mode === "historical" ? null : news };
      }
    } else if (operation === "reportStrategy") {
      if (focusRecoveryMode && ++strategyReadCount === 1)
        return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      if (focusRecoveryMode) {
        const finish = completeCommercialRead;
        window.setTimeout(() => finish?.(), 1500);
      }
      data = { report_id: id, original_sha256: detail.artifacts.json.sha256,
        state: "failed", attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null };
    }
    else if (operation === "reportCapacity") data = { active_count: 1,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (artworkMode && (operation === "artworkStatus" || operation === "prepareArtwork")) {
      if (operation === "prepareArtwork") artworkRecovered = true;
      const state = mode === "artwork_revoked" ? "revoked" :
        mode === "artwork_missing" && !artworkRecovered ? "not_started" : "ready";
      const use = { state, can_prepare: state === "not_started" };
      data = { enabled: true, web: use, pdf: use };
    }
    else if (operation === "artworkStatus") data = { enabled: false,
      web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } };
    else throw new Error("Offline reader prohibits " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic reader guard rejected " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(_id: string, permit: RequestPermit, signal?: AbortSignal, view: SavedImageView = "hero", modeRead: "saved" | "initial" = "saved") {
    requireCurrent(permit, signal);
    if (artworkMode) {
      if (modeRead !== "saved") throw new Error("Offline chapter image cannot acquire");
      if (mode === "artwork_revoked" || mode === "artwork_missing" && !artworkRecovered ||
          mode === "artwork_one" && view === "experience")
        return { ok: false as const, failure: { code: mode === "artwork_revoked" ? "image_denied" : "image_not_saved", status: 404, outcomeUncertain: false } };
      if (mode === "read_failure" && view !== "hero")
        return { ok: false as const, failure: { code: "image_read_unavailable", status: 503, outcomeUncertain: false } };
      return { ok: true as const, warnings: [], data: {
        bytes: savedSyntheticImage(view === "hero", view === "experience" ? 2 : 1),
        kind: view === "hero" ? "cover" as const : "screenshot" as const, synthetic: true,
        expiresAt: new Date(Date.now() + 1800000).toISOString(), expiresMonotonic: performance.now() + 1800000
      } };
    }
    return { ok: false as const, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("PDF acceptance is separate"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  const [revision, setRevision] = useState(0);
  const value = { ...original, reader_language: language,
    report: { ...original.report, sections: original.report.sections.map(section =>
      mode === "coverage_gaps" && ["strengths", "weaknesses_and_player_pain_points"].includes(section.section_id)
        ? { ...section, status: "not_collected" as const, summary: null,
          claim_ids: [], fact_ids: [], source_ids: [], limitation: language === "en"
            ? "No usable review sample was retained. This does not mean players have no concerns."
            : language === "zh-CN" ? "未保留可用的评论样本。这不代表玩家没有意见。"
              : "未保留可用的評論樣本。這不代表玩家沒有意見。" } : section) } };
  return <><aside className="news-fixture-controls" aria-label="Offline acceptance controls">
    <p>Fictional C reading fixture · No live collection or model calls.</p>
    <label>Language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>{" "}
    <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as Appearance)}>
      <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
    </select></label>{" "}
    <label>Saved state <select value={mode} onChange={e => { mode = e.target.value; artworkRecovered = false; setRevision(n => n + 1); }}>
      {singleReview && ["available", "registered", "settled", "published", "closed", "not_run"].map(state =>
        <option key={state} value={state}>{state}</option>)}
      <option value="saved">{commercialMode ? "Saved commercial material" : "Saved events"}</option><option value="source_timeout">One source timed out</option>
      {semanticMode && <>
        <option value="legacy">Earlier summary (unverified attribution and relation)</option>
        <option value="reviewed">Named subject and supported relation</option>
        <option value="relation_omitted">Unsupported link omitted; event retained</option>
        <option value="subject_excluded">Wrong-subject event excluded</option>
      </>}
      {webMode && <option value="reviewed_empty">Review found no eligible events</option>}
      <option value="all_failed">No usable source evidence</option><option value="read_failure">Read unavailable</option>
      {artworkMode && <>
        <option value="artwork_missing">Unused artwork allowance</option>
        <option value="artwork_one">Only one saved screenshot</option>
        <option value="artwork_revoked">Artwork permission revoked</option>
      </>}
      {webMode && <>
        <option value="web_only">Only web evidence survives</option>
        <option value="no_web_record">Steam events without a web collection record</option>
        <option value="discovery_only">Steam events with web discovery only</option>
        <option value="uncited_web">Official excerpt retained in the appendix only</option>
        <option value="repeated_web">Two official pages with the same excerpt</option>
      </>}
      {commercialMode && <>
        <option value="missing">Later material not yet saved</option>
        <option value="countries">Country estimates (bounded ten-country sample)</option>
        <option value="countries_missing">Country field unavailable; other estimates retained</option>
      </>}
      {audienceMode && <>
        <option value="language_missing">No saved language material</option>
        <option value="language_withheld">Language use withheld; geography retained</option>
      </>}
      <option value="historical">Historical without C</option>
      <option value="coverage_gaps">Adjacent topics with the same saved gap</option>
    </select></label>{" "}
    <button onClick={() => {
      if (focusRecoveryMode) { strategyReadCount = 0; completeCommercialRead = undefined; }
      setRevision(n => n + 1);
    }}>Reopen saved report</button>{" "}
    <a href={playMode ? "#news-core_experience_and_differentiation" : audienceMode ? "#news-audience_context" : commercialMode ? "#news-commercial_context" : "#news-recent_developments"}>
      {playMode ? "Go to play modes and player limits" : audienceMode ? "Go to audience and languages" : commercialMode ? "Go to scale and play investment" : "Go to recent events"}</a>
  </aside><main className="news-fixture-main"><AccountSessionProvider account={account}>
    <PrivateWorkspace preserveReading><JointReportResult key={revision} value={value} saved={detail} idPrefix="news" /></PrivateWorkspace>
  </AccountSessionProvider></main></>;
}
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider></AppearanceProvider>
);

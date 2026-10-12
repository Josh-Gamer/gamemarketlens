// Controlled synthetic acceptance through actual App, account, Library and reader components.
// No server credentials or remote IO; every transport and outcome is fixture-owned.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { savedSyntheticImage } from "./saved-image-fixture";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import type { ReportLanguageSelection } from "../src/reportLanguageSelection";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import supplementReceipt from "../src/test/c17-supplement.json";
import { syntheticProductStatus } from "../src/test/researchProductStatusFixture";
import { completedLanguage, languageOriginal } from "../src/test/reportLanguageVersionsFixture";
import { createGameIdentityMatchResolveData } from "../src/test/gameIdentityMatchFixture";
import { JOINT_STREAMS } from "../src/jointReport";
import type { StrategyData } from "../src/strategyWire";
import strategyReceipt from "../src/test/strategy-http.json";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

window.fetch = async () => { throw new Error("External fetch prohibited in offline fixture"); };
const recoveryReview = new URLSearchParams(location.search).has("recoveryArtwork");
const original = recoveryReview ? jointFixture(supplementReceipt) : languageOriginal();
original.descriptor.report_language = "zh-CN";
const saved = jointDetail(original), id = saved.summary.report_id;
let initialArtworkClaimed = false;
const sessionTime = Date.now();
let sessionMode = "active", generation = 1, empty = false;
let strategyMode = "closed";
let imageMode = recoveryReview ? "recovered_initial" : "image_not_saved";
// Product state is synthetic server state; the real coordinator owns its UUID journal.
let productMode = "running";
function savedStrategy() {
  const data = structuredClone(strategyReceipt.data) as StrategyData;
  data.report_id = id; data.original_sha256 = saved.artifacts.json.sha256;
  const target = data.analysis!.scope.subjects[0];
  target.original_report_id = id; target.original_sha256 = data.original_sha256;
  data.analysis!.evidence.filter(e => e.subject_id === target.subject_id)
    .forEach(e => { e.original_sha256 = data.original_sha256; });
  if (strategyMode === "closed" || strategyMode === "not_requested")
    Object.assign(data, { state: strategyMode, analysis: null, attempt_id: null, saved_attempt_id: null,
      execution_available: strategyMode === "not_requested", cost: null });
  else if (strategyMode === "running") Object.assign(data, { state: "running", execution_available: false });
  return data;
}
let heldOperation = "session", outcome = "success";
let release: (() => void) | null = null;
const calls: string[] = [], listeners = new Set<() => void>();
const notify = () => listeners.forEach(listener => listener());
const record = (operation: string) => { calls.push(operation); notify(); };
const active = () => {
  const now = sessionTime;
  return { authenticated: true, csrf_token: "c1.test." + String(generation).padStart(43, "0"),
    session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
    session: { session_id: "00000000-0000-4000-8000-" + String(generation).padStart(12, "0"),
      created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
      idle_expires_at: new Date(now + 1800000).toISOString(), absolute_expires_at: new Date(now + 14400000).toISOString() } };
};
async function hold(operation: string) {
  record(operation);
  if (operation !== heldOperation) return "success";
  heldOperation = "";
  const result = outcome;
  await new Promise<void>(resolve => { release = () => { release = null; notify(); resolve(); }; notify(); });
  return result;
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal; selection?: ReportLanguageSelection;
      productRequestId?: string } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    const result = await hold(operation);
    requireCurrent(permit, options.signal);
    if (result !== "success") {
      if (result === "forbidden") permit.deny?.(403);
      return { ok: false, failure: { code: result === "network" ? "network_unavailable" :
        result === "timeout" ? "response_timeout" : result === "invalid" ? "invalid_response" :
        result === "forbidden" ? "forbidden" : "service_unavailable", status: result === "forbidden" ? 403 : 503,
        outcomeUncertain: ["available", "translateReport"].includes(operation) } };
    }
    if (operation === "logout") sessionMode = "anonymous";
    const retention = { policy: "designated_test_account_explicit_delete", retention_limit: null, secure_erase_guaranteed: false };
    let data: unknown = null;
    if (operation === "session") data = sessionMode === "anonymous" ? { authenticated: false, csrf_token: null, session: null } : active();
    else if (operation === "reports" || operation === "reportCapacity") data = {
      ...(operation === "reports" ? { reports: empty ? [] : [saved.summary], next_cursor: null } : {}),
      active_count: empty ? 0 : 1, retention
    };
    else if (operation === "detail" && options.id === id) data = saved;
    else if (operation === "capabilities") data = { public_sign_up_enabled: false };
    else if (operation === "sessions") data = { sessions: [{ ...active().session, is_current: true,
      browser_family: "chrome", operating_system_family: "windows" }] };
    else if (operation === "logout") data = { outcome: "completed", operation: "logout" };
    else if (operation === "sessionRevocationIntent" && (options.body as { action?: string })?.action === "read")
      data = { outcome: "empty", intent: null };
    else if (operation === "reportStrategy") data = savedStrategy();
    else if (operation === "reportTranslation") data = completedLanguage(options.selection?.language ?? "en", 1, original);
    else if (operation === "search") {
      const matches = createGameIdentityMatchResolveData();
      matches.requested_language = (options.body as { language?: string })?.language ?? "en";
      data = { operation: "trial_game_search", matches, ends_at: null };
    } else if (operation === "prepareTrial") {
      const now = Date.now();
      data = { operation: "joint_game_identity_manifest",
        selection: { igdb_id: 101, selected_title: "Synthetic Lantern", research_object_revision: 17 },
        requested_streams: [...JOINT_STREAMS], bound_streams: ["igdb", "wikidata", "steam_store", "steam_reviews"],
        binding_exclusions: [{ stream: "opencritic", reason: "identity_conflict" }, { stream: "itad", reason: "provider_permission" }],
        verified_at: new Date(now).toISOString(), expires_at: new Date(now + 3600000).toISOString(),
        trial_ends_at: null, private_access: true, fresh_source_requests: 4, report_generated: false };
    } else if (operation === "productStatus") {
      if (!options.id) throw new Error("Missing synthetic product reference");
      data = syntheticProductStatus(options.id, id, productMode, sessionTime);
    } else if (operation === "available" || operation === "translateReport") {
      if (!options.productRequestId) throw new Error("Missing product idempotency key");
      record("productPost:" + options.productRequestId);
      if (["research_daily_reports", "research_daily_attempts", "research_daily_risk",
        "research_daily_policy_unavailable"].includes(productMode)) {
        const resets_at = productMode === "research_daily_policy_unavailable" ? null :
          new Date(sessionTime + 3600000).toISOString();
        return { ok: false, failure: { code: productMode, status: resets_at ? 429 : 503,
          outcomeUncertain: false, admission: { code: productMode, resets_at } } };
      }
      return { ok: false, failure: { code: "network_unavailable", status: null, outcomeUncertain: true } };
    } else throw new Error("Unsupported offline fixture operation: " + operation);
    const envelope = { data, warnings: [], errors: [] };
    try {
      if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic envelope rejected: " + operation);
      return { ok: true, data: envelope.data, warnings: [] };
    } catch (error) {
      record("fixtureRejected:" + operation);
      throw error;
    }
  }
  override async presentation(...args: Parameters<BffTransport["presentation"]>): ReturnType<BffTransport["presentation"]> {
    requireCurrent(args[1], args[2]);
    const result = await hold("artwork"); requireCurrent(args[1], args[2]);
    if (args[4] !== "saved") {
      if (!recoveryReview || imageMode !== "recovered_initial" || initialArtworkClaimed || args[3] === "thumbnail")
        throw new Error("Initial artwork is limited to one recovered-new-report fixture claim");
      initialArtworkClaimed = true; record("initialHero");
    } else record(args[3] === "thumbnail" ? "savedThumbnail" : "savedHero");
    const savedMode = imageMode === "recovered_initial" ? initialArtworkClaimed ? "available" : "image_not_saved" : imageMode;
    const code = result === "timeout" ? "response_timeout" : result === "network" ? "network_unavailable" : savedMode;
    if (code !== "available" && code !== "decode" && code !== "short_display")
      return { ok: false, failure: { code, status: code === "image_expired" ? 410 : code === "image_denied" || code === "image_changed" ? 409 : code.endsWith("not_found") || code === "image_not_saved" ? 404 : 503, outcomeUncertain: false } };
    const lifetime = code === "short_display" ? 5000 : 300000;
    return { ok: true, data: { bytes: code === "decode" ? new Uint8Array([0xff, 0xd8, 0xff, 0xd9]) : savedSyntheticImage(args[3] === "thumbnail"),
      kind: args[3] === "thumbnail" ? "cover" : "artwork", synthetic: true,
      expiresAt: new Date(Date.now() + lifetime).toISOString(), expiresMonotonic: performance.now() + lifetime }, warnings: [] };
  }
  override async preparationPresentation(...args: Parameters<BffTransport["preparationPresentation"]>): ReturnType<BffTransport["preparationPresentation"]> {
    requireCurrent(args[1], args[2]); record("preparationArtwork");
    return { ok: false, failure: { code: "source_unavailable", status: 503, outcomeUncertain: false } };
  }
  override async pdf(...args: Parameters<BffTransport["pdf"]>): ReturnType<BffTransport["pdf"]> {
    requireCurrent(args[1], args[2]); await hold("pdf"); requireCurrent(args[1], args[2]);
    return { ok: false, failure: { code: "pdf_busy", status: 409, outcomeUncertain: false } };
  }
  override async artifact(): ReturnType<BffTransport["artifact"]> { throw new Error("Artifact download outside this fixture"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Controls() {
  const state = useSyncExternalStore(listener => { listeners.add(listener); return () => listeners.delete(listener); },
    () => JSON.stringify({ heldOperation, outcome, sessionMode, generation, empty, strategyMode, imageMode, productMode, pending: !!release, calls }));
  return <details><summary>Offline fixture · controls</summary><div>
    <p>Synthetic data and transport. No live account, provider or model. Real product components.</p>
    <label>Hold next operation <select value={heldOperation} onChange={e => { heldOperation = e.target.value; notify(); }}>
      <option value="">None</option>{["session", "reports", "detail", "reportStrategy", "reportTranslation", "translateReport", "search", "prepareTrial", "available", "productStatus", "sessions", "pdf", "artwork"].map(item =>
        <option key={item}>{item}</option>)}</select></label>
    <label>Held response <select value={outcome} onChange={e => { outcome = e.target.value; notify(); }}>
      {["success", "network", "timeout", "service", "invalid", "forbidden"].map(item => <option key={item}>{item}</option>)}</select></label>
    <button onClick={() => release?.()}>Finish held response</button>
    <label>Saved analysis fixture <select value={strategyMode} onChange={e => { strategyMode = e.target.value; notify(); }}>
      {["closed", "not_requested", "completed", "running"].map(item => <option key={item}>{item}</option>)}</select></label>
    <label>Saved image fixture <select value={imageMode} onChange={e => { imageMode = e.target.value; notify(); }}>
      {[...(recoveryReview ? ["recovered_initial"] : []), "available", "image_not_saved", "report_not_found", "image_read_unavailable", "image_expired", "image_denied", "image_changed", "decode", "short_display"].map(item => <option key={item}>{item}</option>)}</select></label>
    <label>Product request fixture <select value={productMode} onChange={e => { productMode = e.target.value; notify(); }}>
      {["running", "completed", "partial", "failed", "research_daily_reports", "research_daily_attempts",
        "research_daily_risk", "research_daily_policy_unavailable"].map(item => <option key={item}>{item}</option>)}
    </select></label>
    <button onClick={() => void account.check()}>Recheck same account</button>
    <button onClick={() => { sessionMode = "anonymous"; void account.check(); notify(); }}>Anonymous account</button>
    <button onClick={() => { sessionMode = "active"; void account.check(); notify(); }}>Restore synthetic account</button>
    <button onClick={() => { generation++; void account.check(); notify(); }}>Switch synthetic identity</button>
    <button onClick={() => { empty = !empty; notify(); }}>Toggle empty library</button>
    <output aria-label="Synthetic request log">{state}</output>
  </div></details>;
}
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<AppearanceProvider><InterfaceLanguageProvider initialLanguage="en">
  <AccountSessionProvider account={account}><App /></AccountSessionProvider>
</InterfaceLanguageProvider></AppearanceProvider>);

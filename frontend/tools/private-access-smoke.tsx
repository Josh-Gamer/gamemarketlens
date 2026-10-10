// Synthetic local acceptance; no provider, model, account or database IO.
import { createRoot } from "react-dom/client";
import { jointFixture } from "../src/test/jointFixture";
import { GameResearchWorkspace } from "../src/GameMatchTechnicalPreviewWorkspace";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { AppearanceControl } from "../src/appearance/AppearanceControl";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import { RESEARCH_ERROR_MESSAGES, type BffEnvelope, type Guard } from "../src/bffWire";
import { createGameIdentityMatchResolveData } from "../src/test/gameIdentityMatchFixture";
import { syntheticProductStatus } from "../src/test/researchProductStatusFixture";
import { JOINT_STREAMS } from "../src/jointReport";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const calls: string[] = [];
let finishVerification: (() => void) | null = null;
function FixtureControls() {
  const { language, setLanguage } = useInterfaceLanguage();
  return <section aria-label="Synthetic acceptance controls">
    <label>Fixture language <select value={language} onChange={event => setLanguage(event.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>
    <AppearanceControl expanded />
    <button onClick={() => { finishVerification?.(); finishVerification = null; }}>Finish synthetic verification</button>
  </section>;
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation);
    document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
    const identityCode = new URLSearchParams(location.search).get("identity");
    if (operation === "search" && identityCode && [
      "identity_queue_full", "identity_queue_duplicate", "identity_queue_expired",
      "source_queue_busy", "source_wait_expired"
    ].includes(identityCode)) {
      const message = RESEARCH_ERROR_MESSAGES[identityCode][0];
      if (!guard({ data: null, warnings: [], errors: [{ code: identityCode, message }] })) {
        throw new Error("Synthetic identity envelope rejected.");
      }
      return { ok: false, failure: { code: identityCode,
        status: identityCode === "identity_queue_duplicate" ? 409
          : identityCode === "source_wait_expired" ? 503 : 429, outcomeUncertain: false } };
    }
    if (operation === "prepareTrial" || (operation === "available" &&
      new URLSearchParams(location.search).get("progress") === "waiting")) {
      await new Promise<void>(resolve => { finishVerification = resolve; });
      requireCurrent(permit, options.signal);
    }
    const fixtureCostCode = new URLSearchParams(location.search).get("cost");
    if (operation === "available" && fixtureCostCode && [
      "research_cost_unavailable", "research_cost_recovery_required",
      "research_execution_busy", "research_execution_paused",
      "research_owner_risk_pending", "research_risk_capacity",
      "research_owner_risk_cooldown", "research_owner_risk_rate_limit",
      "research_risk_cooldown", "research_risk_budget",
      "research_queue_full", "research_queue_duplicate", "research_queue_expired",
      "research_entry_account_busy", "research_entry_account_rate_limited"
    ].includes(fixtureCostCode)) {
      const envelope = { data: null, warnings: [],
        errors: [{ code: fixtureCostCode, message: RESEARCH_ERROR_MESSAGES[fixtureCostCode][0] }] };
      if (!guard(envelope)) throw new Error("Synthetic cost envelope rejected.");
      const status = ["research_owner_risk_cooldown", "research_owner_risk_rate_limit",
        "research_risk_cooldown", "research_entry_account_rate_limited"].includes(fixtureCostCode) ? 429
        : ["research_cost_recovery_required", "research_execution_busy", "research_entry_account_busy",
          "research_owner_risk_pending", "research_risk_capacity", "research_risk_budget",
          "research_queue_full", "research_queue_duplicate", "research_queue_expired"].includes(fixtureCostCode) ? 409 : 503;
      return { ok: false, failure: { code: fixtureCostCode, status, outcomeUncertain: false,
        diagnostic: { requestId: "00000000-0000-4000-8000-000000000014",
          operation, phase: "validating_response", reason: "server_response",
          httpStatus: status, check: null, elapsedMs: 12, deadlineMs: 180000 } } };
    }
    const now = Date.now(); // Normal operations keep the synthetic account state.
    const matches = createGameIdentityMatchResolveData();
    matches.requested_language = (options.body as { language?: string })?.language ?? "en";
    const data = operation === "productStatus" && options.id &&
      ["research_entry_account_busy", "research_entry_account_rate_limited"].includes(fixtureCostCode ?? "")
      ? syntheticProductStatus(options.id, "report-0123456789ab", "failed", now)
      : operation === "session" ? { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 300000).toISOString(), absolute_expires_at: new Date(now + 300000).toISOString() } }
      : operation === "reports" || operation === "reportCapacity" ? {
        ...(operation === "reports" ? { reports: [], next_cursor: null } : {}), active_count: 0, retention: {
          policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }
      : operation === "search" ? { operation: "trial_game_search", matches, ends_at: null }
      : operation === "prepareTrial" ? { operation: "joint_game_identity_manifest",
        selection: { igdb_id: 101, selected_title: "Synthetic Lantern", research_object_revision: 17 },
        requested_streams: [...JOINT_STREAMS], bound_streams: ["igdb", "wikidata", "steam_store", "steam_reviews"],
        binding_exclusions: new URLSearchParams(location.search).get("sources") === "waiting"
          ? [{ stream: "opencritic", reason: "source_queue_busy" },
            { stream: "itad", reason: "source_wait_expired" }]
          : [{ stream: "opencritic", reason: "identity_conflict" },
            { stream: "itad", reason: "provider_permission" }],
        verified_at: new Date(now).toISOString(), expires_at: new Date(now + 3600000).toISOString(),
        trial_ends_at: null, private_access: true, fresh_source_requests: 4, report_generated: false,
        steam_candidate: { title: "Synthetic Lantern", source_url: "https://www.igdb.com/games/synthetic-lantern",
          binding: { ...jointFixture().descriptor.scope.bindings.find(row => row.stream === "steam_store")!,
            provider_id: "391540" } } }
      : null;
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope)) throw new Error("Synthetic private fixture rejected: " + operation);
    if (envelope.data === null) throw new Error("Synthetic empty result");
    return { ok: true, data: envelope.data, warnings: envelope.warnings };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="zh-CN">
    <FixtureControls />
    <main className="gml-root"><AccountSessionBoundary account={account}><GameResearchWorkspace active /></AccountSessionBoundary></main>
  </InterfaceLanguageProvider></AppearanceProvider>
);

// Synthetic local acceptance; no provider, model, account or database IO.
import { createRoot } from "react-dom/client";
import { jointFixture } from "../src/test/jointFixture";
import { GameResearchWorkspace } from "../src/GameMatchTechnicalPreviewWorkspace";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { createGameIdentityMatchResolveData } from "../src/test/gameIdentityMatchFixture";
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
    <button onClick={() => { finishVerification?.(); finishVerification = null; }}>Finish synthetic verification</button>
  </section>;
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation);
    document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
    if (operation === "prepareTrial") {
      await new Promise<void>(resolve => { finishVerification = resolve; });
      requireCurrent(permit, options.signal);
    }
    const now = Date.now();
    const matches = createGameIdentityMatchResolveData();
    matches.requested_language = (options.body as { language?: string })?.language ?? "en";
    const data = operation === "session" ? { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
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
        binding_exclusions: [{ stream: "opencritic", reason: "identity_conflict" },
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
    <AccountSessionBoundary account={account}><GameResearchWorkspace active /></AccountSessionBoundary>
  </InterfaceLanguageProvider></AppearanceProvider>
);

// Offline browser acceptance of production panels and guarded protected transport.
import { useEffect, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { ReportLanguagePanel } from "../src/ReportLanguagePanel";
import { StrategyResearch, useStrategy } from "../src/StrategyResearch";
import { StrategySection, StrategyEvidence } from "../src/StrategyReader";
import { useReportWorkflow } from "../src/reportWorkflow";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { languageOriginal, completedLanguage, languageRevision } from "../src/test/reportLanguageVersionsFixture";
import type { ReportLanguageSelection } from "../src/reportLanguageSelection";
import strategyReceipt from "../src/test/strategy-http.json";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const original = languageOriginal();
const calls: string[] = [];
let translated = false, analyzed = false;
function Panels() {
  const { language, setLanguage } = useInterfaceLanguage();
  const workflow = useReportWorkflow(), store = workflow.translations;
  useSyncExternalStore(store.subscribe, store.snapshot);
  useEffect(() => { store.ensure(original); }, [store]);
  const strategy = useStrategy(strategyReceipt.data.report_id, true);
  return <>
    <h1>Finite model-risk acceptance · original synthetic fixtures</h1>
    <label>Interface language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>
    <p>No provider, model, account or database calls. Existing product panels use a guarded synthetic transport.</p>
    <ReportLanguagePanel original={original} store={store} enabled idPrefix="finite" />
    <StrategyResearch state={strategy} reportId={strategyReceipt.data.report_id} language={language} enabled />
    {strategy.data?.analysis && <>
      <div id="finite-saved-analysis" tabIndex={-1}>
        <StrategySection value={strategy.data.analysis} language={language} prefix="finite-strategy"
          section="executive_summary" onInspect={id => document.getElementById("finite-strategy-strategy-" + id)?.focus()} />
      </div>
      <StrategyEvidence value={strategy.data.analysis} language={language} prefix="finite-strategy"
        onNavigate={() => document.getElementById("finite-saved-analysis")?.focus()} />
    </>}
  </>;
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { signal?: AbortSignal; selection?: ReportLanguageSelection } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation);
    document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
    const fault = new URLSearchParams(location.search).get("fault");
    if (["translateReport", "executeStrategy"].includes(operation) && fault &&
        ["research_owner_risk_cooldown", "research_owner_risk_rate_limit", "research_risk_cooldown", "research_risk_budget"].includes(fault)) {
      const envelope = { data: null, warnings: [], errors: [{ code: fault }] };
      if (!guard(envelope)) throw new Error("Finite refusal envelope rejected");
      return { ok: false, failure: { code: fault, status: fault === "research_risk_budget" ? 409 : 429,
        outcomeUncertain: false } };
    }
    if (operation === "translateReport") translated = true;
    if (operation === "executeStrategy") analyzed = true;
    const language = completedLanguage(options.selection?.language ?? "zh-CN", translated ? 3 : 1);
    if (!translated) Object.assign(language, { state: "uncertain", attempt_id: languageRevision(2),
      retry_allowed: true, retranslate_allowed: false, blocked_by: null });
    const strategy = structuredClone(strategyReceipt.data);
    if (!analyzed) Object.assign(strategy, { state: "uncertain", execution_available: true,
      cost: { ...strategy.cost, synthesis_spent: null, review_spent: null,
        synthesis_state: "dispatched", review_state: "released", slot_released: true } });
    const now = Date.now();
    const data = operation === "session" ? { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 300000).toISOString(), absolute_expires_at: new Date(now + 300000).toISOString() } }
      : operation === "reportCapacity" || operation === "reports" ? {
        ...(operation === "reports" ? { reports: [], next_cursor: null } : {}),
        active_count: 0, retention: {
        policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }
      : ["reportTranslation", "translateReport"].includes(operation) ? language
      : ["reportStrategy", "executeStrategy"].includes(operation) ? strategy : null;
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Finite fixture rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: envelope.warnings };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="en">
    <main className="gml-root"><AccountSessionBoundary account={account}><Panels /></AccountSessionBoundary></main>
  </InterfaceLanguageProvider></AppearanceProvider>
);

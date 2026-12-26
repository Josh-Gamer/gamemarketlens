// Local layout acceptance using product components and guarded synthetic IO only.
import { useState, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider, useAppearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { SteamPurchaseReview } from "../src/SteamPurchaseReview";
import { JointReportResult } from "../src/JointReportResult";
import type { JointIdentity } from "../src/jointReport";
import { jointFixture } from "../src/test/jointFixture";
import { selectedPurchase } from "../src/steamPurchaseSelection";
import type { SteamPurchaseProduct } from "../src/steamPurchase";
import fixture from "../src/test/steam-purchase-report.json";
import panel from "../src/SteamCandidates.module.css";
import "./purchase-smoke.css";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

if (!["localhost", "127.0.0.1"].includes(location.hostname)) throw new Error("Loopback only");
window.fetch = async () => { throw new Error("No live IO in purchase acceptance"); };
const report = jointFixture(fixture), catalog = report.steam_purchase!.catalog;
const initial: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 1950, selected_title: "Clockwork Orchard", research_object_revision: 1 },
  requested_streams: ["steam_store"], bound_streams: ["igdb", "steam_store"], binding_exclusions: [],
  private_access: true, verified_at: "2030-10-02T06:00:00Z", expires_at: "2030-10-03T06:00:00Z",
  fresh_source_requests: 1, report_generated: false,
  steam_candidate: { title: "Clockwork Orchard", binding: report.descriptor.scope.bindings.find(b => b.stream === "steam_store")!,
    source_url: "https://store.steampowered.com/app/123456/" }
};
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    let data: unknown;
    if (operation === "session") {
      const now = Date.now();
      data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
        session: { session_id: "00000000-0000-0000-0000-000000000001",
          created_at: new Date(now).toISOString(), last_seen_at: new Date(now).toISOString(),
          idle_expires_at: new Date(now + 1800000).toISOString(), absolute_expires_at: new Date(now + 3600000).toISOString() } };
    } else if (operation === "reportCapacity" || operation === "reports") {
      data = { ...(operation === "reports" ? { reports: [], next_cursor: null } : {}),
        active_count: 0, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    } else if (operation === "prepareTrial") {
      const body = options.body as { action: string; stage: string; product: SteamPurchaseProduct | null; selection: JointIdentity["selection"] };
      if (body.action !== "review_purchase") throw new Error("Unexpected synthetic request");
      const reviewed = body.product ? selectedPurchase(catalog, body.product) : null;
      data = body.stage === "inspect" ? { operation: "steam_purchase_review", selection: body.selection,
        catalog, requested_product: body.product, reviewed, report_generated: false }
        : { ...initial, selection: { ...initial.selection, research_object_revision: 2 }, purchase_selection: reviewed };
    } else throw new Error("Unsupported synthetic operation: " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Fixture guard: " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(): ReturnType<BffTransport["presentation"]> {
    return { ok: false, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
  }
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("Use the separately verified PDF fixture"); }
  override async artifact(): ReturnType<BffTransport["artifact"]> { throw new Error("No fixture download"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
function Preview() {
  const session = useSyncExternalStore(account.subscribe, account.snapshot);
  const [identity, setIdentity] = useState(initial), [busy, setBusy] = useState(false);
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  return <main className="gml-root purchase-smoke">
    <aside aria-label="Offline acceptance controls">
      <p>离线验收 · 模拟购买资料 · 不连接线上账户或来源</p>
      <label>Language <select value={language} onChange={e => setLanguage(e.target.value as typeof language)}>
        <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
      </select></label>
      <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as typeof appearance)}>
        <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
      </select></label>
    </aside>
    <h1>Clockwork Orchard — purchase research</h1>
    <section className={panel.panel}>
      <SteamPurchaseReview identity={identity} active={session.status === "authenticated"} locked={false}
        onBusy={setBusy} onConfirmed={setIdentity} />
      <p role="status">{busy ? "Purchase review open" : "Purchase review closed"}</p>
    </section>
    <JointReportResult value={report} enabled={false} />
  </main>;
}
createRoot(document.getElementById("root")!).render(<AppearanceProvider>
  <InterfaceLanguageProvider initialLanguage="en"><AccountSessionProvider account={account}>
    <Preview />
  </AccountSessionProvider></InterfaceLanguageProvider>
</AppearanceProvider>);

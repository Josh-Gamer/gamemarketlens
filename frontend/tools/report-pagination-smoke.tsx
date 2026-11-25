// Local synthetic library only: no accounts, server reports or provider IO.
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { RecentReportsWorkspace } from "../src/RecentReportsWorkspace";
import { SavedReportCapacity } from "../src/SavedReportCapacity";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { historyPage, ordinaryRetention, pagedDetail, reportCursor, testRetention } from "../src/test/pagedHistoryFixture";
import "../src/styles/game-market-lens.css";
import { baselineId, chartComparisonFixture, eventComparisonFixture, marketLibrary, priceComparisonFixture, priceRefreshFixture, updateId } from "../src/test/marketComparisonFixture";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const mode = new URLSearchParams(location.search).get("mode");
const retention = mode === "ordinary" || mode === "revoked" ? ordinaryRetention : testRetention;
let retained = mode === "market" ? marketLibrary() :
  Array.from({ length: mode === "ordinary" ? 5 : 12 }, (_, index) => pagedDetail(index + 1));
let failNext = false;
const savedMarket = new Map<string, { baseline_id: string | undefined; scope: unknown; version_sha256: string }>();
let startedPriceUpdate = false;
const calls: string[] = [];

class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation);
    document.getElementById("fixture-calls")!.textContent = calls.join(" / ");
    if (operation === "reportPage" && failNext) {
      failNext = false;
      return { ok: false, failure: { code: "SERVICE_UNAVAILABLE", status: 503, outcomeUncertain: false } };
    }
    const now = Date.now();
    let data: unknown;
    if (operation === "session") data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
      session: { session_id: "00000000-0000-0000-0000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 1800000).toISOString(), absolute_expires_at: new Date(now + 14400000).toISOString() } };
    else if (operation === "reportCapacity") data = { active_count: retained.length, retention };
    else if (operation === "reports") data = historyPage(retained, 0, retention);
    else if (operation === "reportPage") {
      const index = retained.findIndex(item => reportCursor(item.summary.report_id) === options.id);
      if (index < 0) throw new Error("Synthetic cursor missing");
      data = historyPage(retained, index + 1, retention);
    } else if (operation === "marketComparison" && mode === "market" && options.body && typeof options.body === "object") {
      const body = options.body as Record<string, unknown>;
      const resultFor = (scope: unknown) => scope === "price_chart" ? chartComparisonFixture() :
        scope === "events" ? eventComparisonFixture() : priceComparisonFixture();
      const digest = (body.scope === "price_chart" ? "b" : body.scope === "events" ? "c" : "a").repeat(64);
      if (body.action === "price_refresh_status" || body.action === "price_refresh_start" || body.action === "price_refresh_open") {
        const operation = priceRefreshFixture("saved").refresh.operation, observed = "2026-11-25T08:00:00Z";
        const atLimit = new URLSearchParams(location.search).get("quota") === "full";
        if (options.id !== baselineId || body.scope !== "chart") data = { refresh: null };
        else {
          const firstStart = body.action === "price_refresh_start" && !atLimit && !startedPriceUpdate && body.operation === operation;
          if (firstStart) startedPriceUpdate = true;
          const limited = atLimit || startedPriceUpdate;
          data = { refresh: startedPriceUpdate ? priceRefreshFixture(firstStart ? "sent_unconfirmed" : "saved").refresh : null,
            availability: limited ? "limited" : "eligible", retry_at: limited ? "2026-11-26T08:00:00Z" : null,
            offer: limited ? null : operation, versions: startedPriceUpdate ? [{ operation, observed_at: observed }] : [] };
        }
      } else if (body.action === "versions") {
        const versions = [...savedMarket.values()].filter(row => row.baseline_id === options.id);
        data = { available: true, versions: versions.sort((a, b) => a.version_sha256.localeCompare(b.version_sha256)), next_after: null };
      } else if (body.action === "reopen") {
        const row = savedMarket.get(String(body.version_sha256));
        if (!row || row.baseline_id !== options.id) return { ok: false, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
        data = resultFor(row.scope);
      } else if (body.action === "save") {
        const row = { baseline_id: options.id, update_id: body.update_id, scope: body.scope, version_sha256: digest, saved_at: new Date(now).toISOString() };
        if (!savedMarket.has(digest)) savedMarket.set(digest, row);
        data = savedMarket.get(digest);
      } else data = options.id === baselineId && body.update_id === updateId ?
        { ...resultFor(body.scope), version_sha256: digest } :
        { baseline_id: options.id, update_id: body.update_id, scope: body.scope, state: "update_not_later", comparison: null, version_sha256: null };
    } else if (operation === "detail") {
      data = retained.find(item => item.summary.report_id === options.id);
    }
    else if (operation === "deleteReport") {
      retained = retained.filter(item => item.summary.report_id !== options.id);
      data = { operation: "delete", outcome: "completed", report_id: options.id };
    } else throw new Error("Synthetic operation unavailable: " + operation);
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic envelope rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: envelope.warnings };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://127.0.0.1:8443" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage();
  const { appearance, setAppearance } = useAppearance();
  const [managing, setManaging] = useState(true);
  return <>
    <aside aria-label="Offline acceptance controls" style={{ padding: "1rem", overflowWrap: "anywhere" }}>
      <p>Offline synthetic reports — no live account or provider calls.</p>
      <label>Language <select value={language} onChange={event => setLanguage(event.target.value as InterfaceLanguage)}>
        <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
      </select></label>{" "}
      <label>Theme <select value={appearance} onChange={event => setAppearance(event.target.value as Appearance)}>
        <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
      </select></label>{" "}
      <button onClick={() => { failNext = true; }}>Fail next page</button>
      <p><a href="?mode=test">Designated</a> · <a href="?mode=ordinary">Ordinary</a> · <a href="?mode=revoked">Revoked</a></p>
      <output id="fixture-calls" />
    </aside>
    <main style={{ maxWidth: "76rem", margin: "auto", padding: "1rem" }}>
      <AccountSessionBoundary account={account}>
        <SavedReportCapacity managing={managing} onManage={() => setManaging(!managing)} />
        <RecentReportsWorkspace managing={managing} />
      </AccountSessionBoundary>
    </main>
  </>;
}
createRoot(document.getElementById("root")!).render(
  <AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider></AppearanceProvider>
);

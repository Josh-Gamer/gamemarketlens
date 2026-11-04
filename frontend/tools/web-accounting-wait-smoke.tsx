// Task-only fictional transport; actual recovery, language and appearance components.
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { ResearchProductRecovery } from "../src/ResearchProductRecovery";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { syntheticJob, JOB_ID } from "../src/test/researchProductJobFixture";
import type { ResearchJobStatus } from "../src/researchProductJobs";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const report = "report-0123456789ab";
let scenario = "waiting";
const calls: string[] = [];
const envelope = (data: unknown, status = 200) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
function status(): ResearchJobStatus {
  const state = scenario === "completed" ? "completed" : "recovering";
  const job = { ...syntheticJob(state), report_id: report };
  if (scenario !== "completed") job.waiting_for = "source_accounting";
  if (scenario === "cancelling") {
    job.cancellation_requested_at = "2026-10-18T10:02:00Z";
    delete job.waiting_for;
  }
  return job;
}
window.fetch = async () => { throw new Error("External fetch prohibited in offline fixture"); };
const fixtureRequest = async (input: string, init?: RequestInit) => {
  if (typeof input !== "string" || !input.startsWith("/api/v1/")) throw new Error("External IO prohibited");
  calls.push((init?.method ?? "GET") + " " + input);
  if (input === "/api/v1/session") {
    const now = Date.now();
    return envelope({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
      last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 3600000).toISOString(),
      absolute_expires_at: new Date(now + 14400000).toISOString() } });
  }
  if (input === "/api/v1/reports") return envelope({ reports: [], active_count: 0, next_cursor: null,
    retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } });
  if (input === "/api/v1/research-products") {
    const { operation: _op, status_url: _url, ...job } = status();
    return envelope({ operation: "research_job_list", available: true, jobs: [job] });
  }
  if (input === "/api/v1/research-products/" + JOB_ID) {
    if (scenario === "unavailable") throw new TypeError("Fictional connection loss");
    return envelope(status(), scenario === "completed" ? 200 : 202);
  }
  if (input === "/api/v1/research-products/" + JOB_ID + "/cancel" && init?.method === "POST") {
    scenario = "cancelling"; return envelope(status(), 202);
  }
  throw new Error("Unexpected fictional request: " + input);
};
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    const routes: Partial<Record<BffOperation, string>> = {
      session: "/api/v1/session", reports: "/api/v1/reports", productJobs: "/api/v1/research-products",
      productStatus: "/api/v1/research-products/" + options.id,
      cancelProduct: "/api/v1/research-products/" + options.id + "/cancel"
    };
    const path = routes[operation];
    if (!path) throw new Error("Unexpected fixture operation: " + operation);
    if (scenario === "unavailable" && operation === "productStatus")
      return { ok: false, failure: { code: "network_unavailable", status: null, outcomeUncertain: false } };
    const result = await fixtureRequest(path, { method: operation === "cancelProduct" ? "POST" : "GET" });
    requireCurrent(permit, options.signal);
    const body: unknown = await result.json();
    if (!guard(body) || body.data === null) throw new Error("Fictional response rejected: " + operation);
    return { ok: true, data: body.data, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Review() {
  const { language, setLanguage } = useInterfaceLanguage();
  const { appearance, setAppearance } = useAppearance();
  const [revision, refresh] = useState(0);
  return <main className="workspace" style={{ maxWidth: "60rem", margin: "1rem auto", padding: "1rem" }}>
    <details><summary>Offline acceptance controls</summary>
      <p>Fictional account and request; no model, provider, password or production operation.</p>
      <label>Language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
        <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
      </select></label>{" "}
      <label>Theme <select value={appearance} onChange={e => setAppearance(e.target.value as Appearance)}>
        <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
      </select></label>{" "}
      <label>Server state <select value={scenario} onChange={e => { scenario = e.target.value; refresh(revision + 1); }}>
        {["waiting", "unavailable", "cancelling", "completed"].map(value => <option key={value}>{value}</option>)}
      </select></label>
      <p>Only state reads and the explicit cancel action are implemented.</p>
      <button onClick={() => refresh(revision + 1)}>Rediscover saved task</button>
      <output style={{ display: "block", overflowWrap: "anywhere" }}>{calls.join("; ")}</output>
    </details>
    <Routes><Route path="/reports/:id" element={<><h1>Saved report placeholder</h1><p>This fixture tests navigation only.</p><Link to="/library">Return to Library</Link></>} />
      <Route path="*" element={<><h1 id="recent-reports-heading" tabIndex={-1}>Library</h1>
        <AccountSessionProvider account={account}><ResearchProductRecovery key={revision} active /></AccountSessionProvider></>} />
    </Routes>
  </main>;
}
createRoot(document.getElementById("root")!).render(<BrowserRouter><AppearanceProvider>
  <InterfaceLanguageProvider initialLanguage="en"><Review /></InterfaceLanguageProvider>
</AppearanceProvider></BrowserRouter>);

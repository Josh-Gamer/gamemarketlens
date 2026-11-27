// Synthetic UI acceptance only; no production identity, provider or network transport.
import { StrictMode, useSyncExternalStore } from "react";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import { syntheticJob } from "../src/test/researchProductJobFixture";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const saved = jointDetail(jointFixture()), id = saved.summary.report_id;
const rows = [saved.summary, ...[1, 2, 3, 4].map(index => ({
  ...saved.summary, report_id: "report-f" + String(index).padStart(11, "0"),
  root_report_id: "report-f" + String(index).padStart(11, "0"),
  research_object_title: "Synthetic saved row " + index
}))];
let held = false, active = 0, peak = 0;
const jobs = (["partial", "completed", "recovering"] as const).map((state, i) => {
  const request_id = "10000000-0000-4000-8000-00000000000" + (i + 1);
  return { ...syntheticJob(state), request_id, report_id: rows[i].report_id,
    status_url: "/api/v1/research-products/" + request_id };
});
const releases: Array<() => void> = [];
const calls: string[] = [], listeners = new Set<() => void>();
const notify = () => listeners.forEach(listener => listener());
const record = (value: string) => { calls.push(value); notify(); };
const issued = Date.now(), cutoff = new Date(issued + 3600000).toISOString();
const canvas = document.createElement("canvas");
canvas.width = 640; canvas.height = 360;
const context = canvas.getContext("2d")!;
context.fillStyle = "#0c6c72"; context.fillRect(0, 0, 640, 360);
context.fillStyle = "#ffffff"; context.font = "28px sans-serif";
context.fillText("Synthetic artwork", 36, 180);
const bytes = Uint8Array.from(atob(canvas.toDataURL("image/jpeg").split(",")[1]), char => char.charCodeAt(0));

class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal); record(operation);
    let data: unknown = null;
    if (operation === "session") data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(issued).toISOString(),
      last_seen_at: new Date(issued).toISOString(), idle_expires_at: cutoff, absolute_expires_at: cutoff
    } };
    else if (operation === "reports" || operation === "reportCapacity") data = {
      reports: rows, active_count: rows.length, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    };
    else if (operation === "detail" && options.id === id) data = saved;
    else if (operation === "productJobs") data = { operation: "research_job_list", available: true,
      jobs: jobs.map(({ operation: _op, status_url: _url, ...job }) => job) };
    else if (operation === "productStatus") data = jobs.find(job => job.request_id === options.id);
    else if (operation === "capabilities") data = { public_signup: "disabled" };
    else return { ok: false, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic envelope rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(reportId: string, permit: RequestPermit, signal?: AbortSignal, view: "hero" | "thumbnail" = "hero") {
    requireCurrent(permit, signal);
    if (!rows.some(row => row.report_id === reportId)) throw new Error("Unexpected synthetic report");
    active++; peak = Math.max(peak, active); record("image:" + view);
    try {
      if (held) await new Promise<void>((resolve, reject) => {
        const cleanup = () => {
          signal?.removeEventListener("abort", abort);
          const index = releases.indexOf(finish);
          if (index >= 0) releases.splice(index, 1);
        };
        const finish = () => { cleanup(); resolve(); };
        const abort = () => { cleanup(); reject(new Error("Synthetic image cancelled")); };
        releases.push(finish); signal?.addEventListener("abort", abort, { once: true });
      });
      requireCurrent(permit, signal);
    } finally { active--; notify(); }
    return { ok: true as const, data: { bytes, kind: "artwork" as const, synthetic: true, expiresAt: cutoff,
      expiresMonotonic: performance.now() + Math.max(0, Date.parse(cutoff) - Date.now()) }, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Controls() {
  const log = useSyncExternalStore(listener => { listeners.add(listener); return () => listeners.delete(listener); },
    () => "Active images: " + active + "; peak: " + peak + "; held: " + held + "; " + calls.join(", "));
  return <aside aria-label="Synthetic acceptance controls" className="gml-container">
    <p>Offline UI fixture. Actual App and report/library components; synthetic transport and artwork. No live account or provider calls.</p>
    <output aria-label="Synthetic request log">{log}</output>
    <button onClick={() => { held = true; peak = active; notify(); }}>Hold subsequent artwork</button>
    <button onClick={() => releases[0]?.()}>Finish one artwork response</button>
  </aside>;
}
window.history.replaceState(null, "", "/reports/" + id);
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<StrictMode><AppearanceProvider>
  <InterfaceLanguageProvider initialLanguage="en">
    <AccountSessionProvider account={account}><App /></AccountSessionProvider>
  </InterfaceLanguageProvider>
</AppearanceProvider></StrictMode>);

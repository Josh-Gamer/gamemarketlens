// Synthetic UI acceptance only; no production identity, provider or network transport.
import { StrictMode, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const saved = jointDetail(jointFixture()), id = saved.summary.report_id;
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
      reports: [saved.summary], active_count: 1, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    };
    else if (operation === "detail" && options.id === id) data = saved;
    else if (operation === "capabilities") data = { public_signup: "disabled" };
    else return { ok: false, failure: { code: "report_not_found", status: 404, outcomeUncertain: false } };
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic envelope rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(reportId: string, permit: RequestPermit, signal?: AbortSignal, view: "hero" | "thumbnail" = "hero") {
    requireCurrent(permit, signal);
    if (reportId !== id) throw new Error("Unexpected synthetic report");
    record("image:" + view);
    return { ok: true as const, data: { bytes, kind: "artwork" as const, synthetic: true, expiresAt: cutoff,
      expiresMonotonic: performance.now() + Math.max(0, Date.parse(cutoff) - Date.now()) }, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Controls() {
  const log = useSyncExternalStore(listener => { listeners.add(listener); return () => listeners.delete(listener); }, () => calls.join(", "));
  return <aside aria-label="Synthetic acceptance controls" style={{ padding: "1rem", overflowWrap: "anywhere" }}>
    <p>Offline UI fixture. Actual App and report/library components; synthetic transport and artwork. No live account or provider calls.</p>
    <output aria-label="Synthetic request log">{log}</output>
  </aside>;
}
window.history.replaceState(null, "", "/reports/" + id);
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<StrictMode><AppearanceProvider>
  <AccountSessionProvider account={account}><App /></AccountSessionProvider>
</AppearanceProvider></StrictMode>);

// Synthetic UI interaction fixture. Standard-entry PG separately proves real BFF wiring.
import { StrictMode, useState, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { PrivateGameVisual } from "../src/components/PrivateGameVisual";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { LanguageSwitcher } from "../src/i18n/LanguageSwitcher";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { AppearanceControl } from "../src/appearance/AppearanceControl";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const listeners = new Set<() => void>();
const notify = () => listeners.forEach(listener => listener());
let requests = 0, preparations = 0, hits = 0;
let mode: "approved" | "denied" | "unknown" = "approved";
const issued = Date.now(), cutoff = new Date(issued + 1800000).toISOString();
const used = new Set<string>(), cache = new Map<string, Uint8Array>();
function artwork(): Uint8Array {
  const canvas = document.createElement("canvas"); canvas.width = 1200; canvas.height = 675;
  const ctx = canvas.getContext("2d")!;
  const gradient = ctx.createLinearGradient(0, 0, 0, 675);
  gradient.addColorStop(0, "#174c61"); gradient.addColorStop(1, "#091c26");
  ctx.fillStyle = gradient; ctx.fillRect(0, 0, 1200, 675);
  ctx.fillStyle = "#aed5c7"; ctx.beginPath(); ctx.arc(880, 180, 75, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = "#285e65"; ctx.beginPath(); ctx.moveTo(0, 550); ctx.lineTo(440, 230);
  ctx.lineTo(760, 540); ctx.lineTo(1100, 330); ctx.lineTo(1200, 675); ctx.lineTo(0, 675); ctx.fill();
  return Uint8Array.from(atob(canvas.toDataURL("image/jpeg").split(",")[1]), ch => ch.charCodeAt(0));
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit): Promise<BffReply<T>> {
    requireCurrent(permit);
    const envelope = { data: operation === "session" ? { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-4000-8000-000000000001",
      created_at: new Date(issued).toISOString(), last_seen_at: new Date(issued).toISOString(),
      idle_expires_at: cutoff, absolute_expires_at: cutoff
    } } : null, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Unexpected fixture operation");
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async presentation(id: string, permit: RequestPermit, signal?: AbortSignal) {
    requireCurrent(permit, signal); ++requests; notify();
    await new Promise(resolve => setTimeout(resolve, 200)); requireCurrent(permit, signal);
    if (mode !== "approved" || (used.has(id) && !cache.has(id))) return {
      ok: false as const, failure: { code: mode === "unknown" ? "service_unavailable" : "report_not_found", status: mode === "unknown" ? 503 : 404, outcomeUncertain: mode === "unknown" }
    };
    let bytes = cache.get(id);
    if (bytes) ++hits;
    else { bytes = artwork(); used.add(id); cache.set(id, bytes); ++preparations; }
    notify();
    return { ok: true as const, data: { bytes, kind: "artwork" as const, synthetic: true, expiresAt: cutoff,
      expiresMonotonic: performance.now() + Math.max(0, Date.parse(cutoff) - Date.now()) }, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const [visible, show] = useState(true), [sequence, advance] = useState(1);
  const [selection, select] = useState(mode);
  const counts = useSyncExternalStore(listener => { listeners.add(listener); return () => listeners.delete(listener); },
    () => `Requests ${requests} · Preparations ${preparations} · Cache hits ${hits}`);
  return <main className="gml-root" style={{ padding: "16px", maxWidth: "960px", margin: "auto", overflowWrap: "anywhere" }}>
    <h1>GameMarketLens · Visual automation</h1>
    <p>Synthetic UI acceptance only. No account, provider or production requests.</p>
    <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}><LanguageSwitcher /><AppearanceControl /></div>
    <p role="status">{counts}</p>
    <label>Server outcome <select aria-label="Server outcome" value={selection} onChange={event => {
      mode = event.currentTarget.value as typeof mode; select(mode);
    }}><option value="approved">Approved</option><option value="denied">Denied</option><option value="unknown">Unknown 503</option></select></label>
    <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginBlock: "16px" }}>
      <button onClick={() => show(!visible)}>{visible ? "Close report" : "Open report"}</button>
      <button onClick={() => { advance(sequence + 1); show(true); }}>New synthetic report</button>
      <button onClick={() => { cache.clear(); show(false); }}>Simulate server restart</button>
      <button onClick={() => { account.invalidate(); show(false); }}>Invalidate session</button>
    </div>
    <AccountSessionBoundary account={account}>{visible && <PrivateGameVisual title="Synthetic mountain garden — 长标题与私人报告展示测试"
      reportId={"report-" + sequence.toString(16).padStart(12, "0")} enabled />}</AccountSessionBoundary>
  </main>;
}
createRoot(document.getElementById("root")!).render(<StrictMode><InterfaceLanguageProvider initialLanguage="en">
  <AppearanceProvider><Fixture /></AppearanceProvider></InterfaceLanguageProvider></StrictMode>);
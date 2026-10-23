// Synthetic UI fixture. All product transport is injected; no live provider IO.
import { StrictMode, useState, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider, useAppearance, type Appearance } from "../src/appearance/Appearance";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { ReportHeader } from "../src/components/ReportHeader";
import { InterfaceLanguageProvider, UiText, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { artworkCopy, type ArtworkData, type ArtworkState, type ArtworkUse } from "../src/reportArtwork";
import { jointDetail, jointFixture } from "../src/test/jointFixture";
import { savedSyntheticImage } from "./saved-image-fixture";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";
import "./durable-artwork-smoke.css";

const original = jointFixture(), detail = jointDetail(original), reportId = original.report.report_id;
const issued = Date.now(), cutoff = new Date(issued + 14400000).toISOString();
const states: ArtworkState[] = ["not_started", "preparing", "ready", "no_suitable_image", "fetch_failed", "save_failed", "unknown", "expired", "revoked", "unavailable"];
let data: ArtworkData = { enabled: true, web: { state: "not_started", can_prepare: true }, pdf: { state: "not_started", can_prepare: true } };
let unavailable = false, revision = 0;
let finish: (() => void) | null = null;
const counts = { status: 0, webPrepare: 0, pdfPrepare: 0, savedRead: 0 };
const calls: string[] = [], listeners = new Set<() => void>();
const notify = () => { ++revision; listeners.forEach(listener => listener()); };
const record = (text: string) => { calls.push(text); notify(); };
const subscribe = (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; };
function reply<T>(guard: Guard<BffEnvelope<T>>, value: unknown): BffReply<T> {
  const envelope = { data: value, warnings: [], errors: [] };
  if (!guard(envelope) || envelope.data === null) throw new Error("Invalid synthetic envelope");
  return { ok: true, data: envelope.data, warnings: [] };
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    if (operation === "session") return reply(guard, { authenticated: true,
      csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(issued).toISOString(),
        last_seen_at: new Date(issued).toISOString(), idle_expires_at: cutoff, absolute_expires_at: cutoff
      } });
    if (operation === "reports" || operation === "reportCapacity") return reply(guard, {
      ...(operation === "reports" ? { reports: [detail.summary], next_cursor: null } : {}), active_count: 1,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    });
    if (options.id !== reportId) throw new Error("Unexpected synthetic report binding");
    if (operation === "artworkStatus") {
      ++counts.status; record("read status");
      if (unavailable) return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
      return reply(guard, structuredClone(data));
    }
    if (operation === "prepareArtwork") {
      const use = (options.body as { use?: unknown } | undefined)?.use;
      if (use !== "web" && use !== "pdf") throw new Error("Unexpected synthetic artwork use");
      if (!data[use].can_prepare || finish) return { ok: false, failure: { code: "image_denied", status: 409, outcomeUncertain: false } };
      ++counts[use === "web" ? "webPrepare" : "pdfPrepare"];
      data = { ...data, [use]: { state: "preparing", can_prepare: false } };
      await new Promise<void>(resolve => {
        finish = () => {
          finish = null;
          data = { ...data, [use]: { state: "ready", can_prepare: false } };
          record("saved " + use); resolve();
        };
        record("accepted " + use);
      });
      // The fake server may save after component unmount; stale browser replies stay rejected.
      requireCurrent(permit, options.signal);
      return reply(guard, structuredClone(data));
    }
    throw new Error("Offline fixture prohibits operation: " + operation);
  }
  override async presentation(id: string, permit: RequestPermit, signal?: AbortSignal,
    view: "hero" | "thumbnail" = "hero", mode: "saved" | "initial" = "saved"): ReturnType<BffTransport["presentation"]> {
    requireCurrent(permit, signal);
    if (id !== reportId || mode !== "saved") throw new Error("Read-only fixture image binding failed");
    ++counts.savedRead; record("read saved " + view);
    if (data.web.state !== "ready") return { ok: false, failure: { code: "image_not_saved", status: 404, outcomeUncertain: false } };
    return { ok: true, data: { bytes: savedSyntheticImage(false), kind: "artwork", synthetic: true,
      expiresAt: cutoff, expiresMonotonic: performance.now() + 3600000 }, warnings: [] };
  }
  override async preparationPresentation(): ReturnType<BffTransport["preparationPresentation"]> { throw new Error("No preparation source calls"); }
  override async pdf(): ReturnType<BffTransport["pdf"]> { throw new Error("No offline download"); }
  override async artifact(): ReturnType<BffTransport["artifact"]> { throw new Error("No offline download"); }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage(), { appearance, setAppearance } = useAppearance();
  useSyncExternalStore(subscribe, () => revision);
  const [web, setWeb] = useState<ArtworkState>("not_started"), [pdf, setPdf] = useState<ArtworkState>("not_started");
  const [open, setOpen] = useState(true), [viewRevision, setViewRevision] = useState(0);
  const setState = (use: ArtworkUse, state: ArtworkState) => ({ [use]: { state, can_prepare: state === "not_started" } });
  function apply() {
    if (finish) return;
    data = { enabled: true, ...setState("web", web), ...setState("pdf", pdf) } as ArtworkData;
    unavailable = false; calls.length = 0;
    counts.status = counts.webPrepare = counts.pdfPrepare = counts.savedRead = 0;
    setViewRevision(value => value + 1); setOpen(true); notify();
  }
  return <main className="gml-root artwork-fixture">
    <aside className="artwork-fixture-controls" aria-label="Offline acceptance controls">
      <h1>Durable report artwork — synthetic acceptance</h1>
      <p>Actual report header and artwork controls; synthetic session, state and image bytes. No live account, model or source requests. Reopen retains this fixture's in-memory server state; a full browser reload starts a new simulation.</p>
      <div className="artwork-fixture-fields">
        <label>Language <select value={language} onChange={event => setLanguage(event.target.value as InterfaceLanguage)}>
          <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
        </select></label>
        <label>Theme <select value={appearance} onChange={event => setAppearance(event.target.value as Appearance)}>
          <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
        </select></label>
        <label>Web fixture state <select value={web} disabled={!!finish} onChange={event => setWeb(event.target.value as ArtworkState)}>
          {states.map(state => <option key={state}>{state}</option>)}
        </select></label>
        <label>PDF fixture state <select value={pdf} disabled={!!finish} onChange={event => setPdf(event.target.value as ArtworkState)}>
          {states.map(state => <option key={state}>{state}</option>)}
        </select></label>
        <label>Fail status reads <input type="checkbox" checked={unavailable} onChange={event => { unavailable = event.target.checked; notify(); }} /></label>
      </div>
      <button disabled={!!finish} onClick={apply}>Apply synthetic scenario</button>
      <button disabled={!finish} onClick={() => finish?.()}>Finish accepted preparation</button>
      <button onClick={() => setOpen(false)}>Close report view</button>
      <button onClick={() => { setOpen(true); setViewRevision(value => value + 1); }}>Reopen saved report</button>
      <button onClick={() => void account.check("Synthetic foreground session check.")}>Recheck same session</button>
      <output aria-label="Synthetic request counts">Status reads: {counts.status}; Web preparations: {counts.webPrepare}; PDF preparations: {counts.pdfPrepare}; saved-image reads: {counts.savedRead}; live provider/model calls: 0.</output>
      <output aria-label="Synthetic stored state">Web: {data.web.state}; PDF: {data.pdf.state}; accepted request waiting: {finish ? "yes" : "no"}.</output>
      <output aria-label="Synthetic request log">{calls.slice(-16).join(" / ")}</output>
    </aside>
    <AccountSessionBoundary account={account}>
      {open ? <section className="artwork-fixture-report" key={viewRevision} aria-labelledby="artwork-report-title">
        <ReportHeader value={original} saved headingId="artwork-report-title" reportId={reportId} enabled>
          <p className="gml-report-note"><UiText text="A complete branded edition with sources and limitations. Exporting adds no model research and does not refresh facts. A downloaded file remains on your device after logout." /></p>
        </ReportHeader>
        <div className="artwork-fixture-copy">
          <h3><UiText text="Executive summary" /></h3>
          <p>{language === "en" ? "This synthetic report stays readable while artwork is prepared. Its findings, evidence and saved result do not depend on keeping the first result page open."
            : language === "zh-CN" ? "图片准备期间，这份合成报告仍可阅读。已保存的结论、证据和结果不依赖用户一直停留在首次结果页面。"
              : "圖片準備期間，這份合成報告仍可閱讀。已儲存的結論、證據和結果不依賴使用者一直停留在首次結果頁面。"}</p>
          <p>{language === "en" ? "Use the report's own recovery buttons to spend an unused allowance once. The controls above change only this synthetic scenario."
            : language === "zh-CN" ? "使用报告内的恢复按钮，可领取一次尚未使用的图片额度。上方控件只改变此合成场景。"
              : "使用報告內的恢復按鈕，可領取一次尚未使用的圖片額度。上方控制項只改變此合成情境。"}</p>
        </div>
      </section> : <p>Report view closed. Accepted synthetic preparation can still finish. Reopen queries its saved state.</p>}
    </AccountSessionBoundary>
    <details><summary>Fixture state vocabulary</summary><ul>{states.map(state => <li key={state}><code>{state}</code>: {artworkCopy[state]}</li>)}</ul></details>
  </main>;
}
createRoot(document.getElementById("root")!).render(<StrictMode><AppearanceProvider>
  <InterfaceLanguageProvider initialLanguage="en"><Fixture /></InterfaceLanguageProvider>
</AppearanceProvider></StrictMode>);

// Task-only HTTP bridge to actual protected BFF; synthetic account, no TLS claim.
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { AccountSessionBoundary } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { AppearanceControl } from "../src/appearance/AppearanceControl";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { LanguageSwitcher } from "../src/i18n/LanguageSwitcher";
import { RecentReportsWorkspace } from "../src/RecentReportsWorkspace";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import { languageQuery, type ReportLanguageSelection } from "../src/reportLanguageSelection";
import { privateImageExpiry } from "../src/privateImageExpiry";
import { validPdfDisposition } from "../src/presentation/downloadName";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

class SyntheticBridge extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal; selection?: ReportLanguageSelection } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    const routes: Partial<Record<BffOperation, string>> = {
      session: "/api/v1/session", reports: "/api/v1/reports", detail: "/api/v1/reports/" + options.id,
      reportStrategy: "/api/v1/reports/" + options.id + "/strategy",
      reportTranslation: "/api/v1/reports/" + options.id + "/translation" + languageQuery(options.selection, true),
      sessionRevocationIntent: "/api/v1/sessions/revocation-intent"
    };
    if (!routes[operation]) return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
    const confirmationRead = operation === "sessionRevocationIntent";
    if (confirmationRead && JSON.stringify(options.body) !== '{"action":"read"}')
      return { ok: false, failure: { code: "response_unavailable", status: 403, outcomeUncertain: false } };
    const response = await fetch(routes[operation]!, { method: confirmationRead ? "POST" : "GET",
      headers: confirmationRead ? { "X-GMI-CSRF": permit.csrf!, "Content-Type": "application/json" } : {},
      body: confirmationRead ? JSON.stringify(options.body) : undefined, signal: options.signal, cache: "no-store" });
    const value: unknown = await response.json(); requireCurrent(permit, options.signal);
    if (!guard(value) || value.data === null) return { ok: false, failure: {
      code: response.status === 401 ? "authentication_required" : "response_unavailable", status: response.status, outcomeUncertain: false } };
    return { ok: true, data: value.data, warnings: value.warnings };
  }
  override async presentation(id: string, permit: RequestPermit, signal?: AbortSignal, view: "hero" | "thumbnail" = "hero") {
    requireCurrent(permit, signal);
    const started = performance.now();
    const response = await fetch(`/api/v1/reports/${id}/presentation?read=saved` + (view === "thumbnail" ? "&view=thumbnail" : ""), {
      method: "POST", body: "{}", signal, cache: "no-store",
      headers: { "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf! }
    });
    const bytes = new Uint8Array(await response.arrayBuffer()); requireCurrent(permit, signal);
    const kind = response.headers.get("X-GML-Image-Kind");
    const expiresAt = response.headers.get("X-GML-Image-Expires");
    if (response.status === 404) {
      const value = JSON.parse(new TextDecoder().decode(bytes)) as { errors?: { code?: string }[] };
      if (value.errors?.[0]?.code === "image_not_saved")
        return { ok: false as const, failure: { code: "image_not_saved", status: 404, outcomeUncertain: false } };
    }
    if (response.status !== 200 || !expiresAt || !["artwork", "cover", "screenshot"].includes(kind ?? ""))
      return { ok: false as const, failure: { code: "image_unavailable", status: response.status, outcomeUncertain: response.status === 503 } };
    const lifetime = privateImageExpiry(response.headers, started);
    return { ok: true as const, data: { bytes, kind: kind as "artwork" | "cover" | "screenshot", synthetic: true, ...lifetime }, warnings: [] };
  }
  override async pdf(
    id: string, permit: RequestPermit, signal?: AbortSignal, selection?: ReportLanguageSelection,
    strategyHash?: string | null
  ): Promise<BffReply<{ bytes: Uint8Array; filename: string | null }>> {
    requireCurrent(permit, signal);
    const response = await fetch(`/api/v1/reports/${id}/pdf` + languageQuery(selection), { method: "POST", body: "{}", signal,
      headers: { "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf!,
        ...(strategyHash !== undefined ? { "X-GML-Strategy-SHA256": strategyHash ?? "none" } : {}) }, cache: "no-store" });
    const data = new Uint8Array(await response.arrayBuffer()); requireCurrent(permit, signal);
    const disposition = response.headers.get("Content-Disposition");
    if (response.status !== 200 || !validPdfDisposition(disposition, id) ||
        response.headers.get("Content-Type") !== "application/pdf" || response.headers.get("Cache-Control") !== "no-store" ||
        response.headers.get("Content-Length") !== String(data.length) || new TextDecoder().decode(data.slice(0, 5)) !== "%PDF-" ||
        strategyHash !== undefined && response.headers.get("X-GML-Strategy-SHA256") !== (strategyHash ?? "none"))
      return { ok: false, failure: { code: "pdf_unavailable", status: response.status, outcomeUncertain: false } };
    const encoded = disposition!.split("; filename*=UTF-8''")[1];
    return { ok: true, data: { bytes: data, filename: encoded ? decodeURIComponent(encoded) : null }, warnings: [] };
  }
}
const account = new AccountSession(new SyntheticBridge({ kind: "protected", origin: "https://synthetic.example.invalid" }));
createRoot(document.getElementById("root")!).render(<InterfaceLanguageProvider initialLanguage="en"><AppearanceProvider>
  <main style={{ padding: "clamp(8px, 2vw, 32px)", overflowWrap: "anywhere" }}>
    <h1>GameMarketLens · Synthetic Web/PDF acceptance</h1>
    <LanguageSwitcher /><AppearanceControl />
    <p>Local task only. Actual React and protected BFF, synthetic session/storage/provider boundaries.
      This HTTP bridge does not claim production TLS or browser-cookie acceptance. No live research.</p>
    <AccountSessionBoundary account={account}><RecentReportsWorkspace /></AccountSessionBoundary>
  </main>
</AppearanceProvider></InterfaceLanguageProvider>);

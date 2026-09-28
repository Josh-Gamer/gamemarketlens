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
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

class SyntheticBridge extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    const routes: Partial<Record<BffOperation, string>> = {
      session: "/api/v1/session", reports: "/api/v1/reports", detail: "/api/v1/reports/" + options.id,
      logout: "/api/v1/auth/logout"
    };
    if (!routes[operation]) return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
    const response = await fetch(routes[operation]!, { method: operation === "logout" ? "POST" : "GET",
      headers: permit.csrf ? { "X-GMI-CSRF": permit.csrf, "Content-Type": "application/json" } : {},
      body: operation === "logout" ? "{}" : undefined, signal: options.signal, cache: "no-store" });
    const value: unknown = await response.json(); requireCurrent(permit, options.signal);
    if (!guard(value) || value.data === null) return { ok: false, failure: {
      code: response.status === 401 ? "authentication_required" : "response_unavailable", status: response.status, outcomeUncertain: false } };
    return { ok: true, data: value.data, warnings: value.warnings };
  }
  override async presentation(id: string, permit: RequestPermit, signal?: AbortSignal) {
    requireCurrent(permit, signal);
    const response = await fetch(`/api/v1/reports/${id}/presentation`, {
      method: "POST", body: "{}", signal, cache: "no-store",
      headers: { "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf! }
    });
    const bytes = new Uint8Array(await response.arrayBuffer()); requireCurrent(permit, signal);
    const kind = response.headers.get("X-GML-Image-Kind");
    const expiresAt = response.headers.get("X-GML-Image-Expires");
    if (response.status !== 200 || !expiresAt || !["artwork", "cover", "screenshot"].includes(kind ?? ""))
      return { ok: false as const, failure: { code: "image_unavailable", status: response.status, outcomeUncertain: response.status === 503 } };
    return { ok: true as const, data: { bytes, kind: kind as "artwork" | "cover" | "screenshot", synthetic: true, expiresAt }, warnings: [] };
  }
  override async pdf(
    id: string, permit: RequestPermit, signal?: AbortSignal
  ): Promise<BffReply<Uint8Array>> {
    requireCurrent(permit, signal);
    const response = await fetch(`/api/v1/reports/${id}/pdf`, { method: "POST", body: "{}", signal,
      headers: { "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf! }, cache: "no-store" });
    const data = new Uint8Array(await response.arrayBuffer()); requireCurrent(permit, signal);
    if (response.status !== 200) return { ok: false, failure: { code: "pdf_unavailable", status: response.status, outcomeUncertain: false } };
    return { ok: true, data, warnings: [] };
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

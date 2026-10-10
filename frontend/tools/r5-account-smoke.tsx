// Local verification only. Actual App/AccountSession; synthetic transport, no BFF/TLS claim.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { BffTransport, requireCurrent, staleRequest, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard, PendingSessionRevocation } from "../src/bffWire";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const confirmationFixture = new URLSearchParams(location.search).get("confirmation") === "read";
const idle60 = new URLSearchParams(location.search).get("idle") === "60";
let mode: "active" | "expired" | "unavailable" = confirmationFixture || idle60 ? "active" : "expired";
let readFailure: 0 | 401 | 403 | 429 | 503 = confirmationFixture ? 403 : 0;
let generation = 1;
let v2 = true;
let recent = false;
let otherPresent = true;
let intentSequence = 100;
let pending: PendingSessionRevocation | null = null;
let mutationFailure: 0 | 401 | 403 | 409 | 503 = 0;
const otherId = "00000000-0000-4000-8000-000000000099";
const calls: string[] = [];
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((listener) => listener());
const active = () => ({ authenticated: true, csrf_token: "c1.test." + String(generation).padStart(43, "0"),
  ...(v2 ? { session_policy: idle60 ? "r5-research-idle3600-absolute14400-v3"
    : "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true } : {}),
  session: {
    session_id: "00000000-0000-4000-8000-" + String(generation).padStart(12, "0"),
    created_at: "2026-09-22T00:00:00Z", last_seen_at: "2026-09-22T00:00:00Z",
    idle_expires_at: v2 ? idle60 ? "2026-09-22T01:00:00Z" : "2026-09-22T00:30:00Z" : "2026-09-22T00:05:00Z",
    absolute_expires_at: v2 ? "2026-09-22T04:00:00Z" : "2026-09-22T00:05:00Z"
  } });
function intentData(body: unknown) {
  const command = body as { action: string; purpose?: "revoke_other" | "revoke_all"; target_session_id?: string };
  if (command.action === "create" && command.purpose) pending = {
    intent_id: "00000000-0000-4000-8000-" + String(++intentSequence).padStart(12, "0"),
    purpose: command.purpose, target_session_id: command.target_session_id ?? null,
    expires_at: "2026-09-22T00:10:00Z", recent_authentication: recent
  };
  if (command.action === "cancel") pending = null;
  return { outcome: pending ? "pending" : command.action === "read" ? "empty" : "cancelled", intent: pending };
}
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    const action = operation === "sessionRevocationIntent" ? (options.body as { action?: string })?.action : null;
    calls.push(operation + (action ? ":" + action : "")); notify();
    if (operation === "sessionRevocationIntent" && action === "read" && readFailure) {
      return { ok: false, failure: { status: readFailure, outcomeUncertain: false,
        code: readFailure === 401 ? "authentication_required" : readFailure === 403 ? "forbidden"
          : readFailure === 429 ? "rate_limited" : "service_unavailable" } };
    }
    if (operation === "signIn" || operation === "signUp" || mode === "unavailable") {
      return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
    }
    if (mode === "expired" && !["session", "capabilities"].includes(operation)) {
      permit.deny?.(401);
      throw staleRequest();
    }
    if ((operation === "revokeOther" || operation === "revokeAll") && mutationFailure) {
      const status = mutationFailure;
      if (status === 401) mode = "expired";
      return { ok: false, failure: { status, outcomeUncertain: status === 503,
        code: status === 401 ? "authentication_required" : status === 409 ? "reauthentication_required"
          : status === 403 ? "forbidden" : "service_unavailable" } };
    }
    if (operation === "revokeOther") { otherPresent = false; pending = null; }
    if (operation === "revokeAll" || operation === "logout") { mode = "expired"; pending = null; }
    const data = operation === "session" ? mode === "expired"
      ? { authenticated: false, csrf_token: null, session: null } : active()
      : operation === "capabilities" ? { public_sign_up_enabled: false }
        : operation === "reports" || operation === "reportCapacity" ? {
          ...(operation === "reports" ? { reports: [], next_cursor: null } : {}), active_count: 0, retention: {
            policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
        } } : operation === "sessions" ? { sessions: [{ ...active().session,
          is_current: true, browser_family: "chrome", operating_system_family: "windows"
        }, ...(otherPresent ? [{ ...active().session, session_id: otherId,
          is_current: false, browser_family: "chrome", operating_system_family: "windows"
        }] : [])] } : operation === "sessionRevocationIntent" ? intentData(options.body)
          : operation === "revokeOther" || operation === "revokeAll" || operation === "logout"
            ? { outcome: "completed", operation: operation === "revokeOther" ? "revoke_other"
              : operation === "revokeAll" ? "revoke_all" : "logout" } : null;
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) {
      return { ok: false, failure: { code: "response_unavailable", status: 503, outcomeUncertain: false } };
    }
    return { ok: true, data: envelope.data, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({
  kind: "protected", origin: "https://synthetic.example.invalid"
}));
function Controls() {
  useSyncExternalStore((listener) => { listeners.add(listener); return () => listeners.delete(listener); },
    () => calls.join(",") + mode + v2 + recent + mutationFailure + readFailure);
  return <section aria-label="Synthetic acceptance controls" style={{ overflowWrap: "anywhere" }}>
    <h2>R5 local synthetic fixture</h2>
    <p>Actual account components; injected transport. No Auth0, model, source, database or TLS acceptance.</p>
    <button onClick={() => { mode = "expired"; notify(); }}>Cross D before next user action</button>
    <button onClick={() => { mode = "unavailable"; notify(); void account.check(); }}>Observe session 503</button>
    <button onClick={() => { mode = "active"; notify(); }}>Restore synthetic service</button>
    <button onClick={() => { mode = "active"; recent = true; ++generation;
      if (pending) pending = { ...pending, recent_authentication: true };
      notify(); void account.check(); }}>Complete explicit synthetic fresh sign-in</button>
    <button onClick={() => { v2 = !v2; pending = null; ++generation; mode = "active";
      notify(); void account.check(); }}>Switch policy: {v2 ? idle60 ? "V3" : "V2" : "V1"}</button>
    <button onClick={() => { recent = !recent; notify(); }}>Recent authentication: {String(recent)}</button>
    <button onClick={() => { otherPresent = true; pending = null; mode = "active"; mutationFailure = 0;
      ++generation; notify(); void account.check(); }}>Reset synthetic sessions</button>
    <label>Next synthetic mutation response <select aria-label="Next synthetic mutation response"
      value={mutationFailure} onChange={(event) => { mutationFailure = Number(event.target.value) as typeof mutationFailure; notify(); }}>
      <option value={0}>Success</option><option value={401}>401 invalid session</option>
      <option value={409}>409 recent authentication required</option><option value={403}>403 unavailable action</option>
      <option value={503}>503 uncertain mutation</option>
    </select></label>
    <label>Next synthetic confirmation read <select aria-label="Next synthetic confirmation read"
      value={readFailure} onChange={event => { readFailure = Number(event.target.value) as typeof readFailure; notify(); }}>
      <option value={0}>200 empty</option><option value={401}>401 invalid session</option>
      <option value={403}>403 security refusal</option><option value={429}>429 rate limited</option>
      <option value={503}>503 unavailable</option>
    </select></label>
    <button onClick={() => void account.check()}>Check same synthetic session</button>
    <output aria-label="Synthetic request log">{calls.join(", ")}</output>
  </section>;
}
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<AppearanceProvider><InterfaceLanguageProvider>
  <AccountSessionProvider account={account}><App /></AccountSessionProvider>
</InterfaceLanguageProvider></AppearanceProvider>);

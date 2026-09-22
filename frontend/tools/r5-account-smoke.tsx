// Local verification only. Actual App/AccountSession; synthetic transport, no BFF/TLS claim.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppThemeProvider } from "../src/theme/AppThemeProvider";
import { BffTransport, requireCurrent, staleRequest, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import "../src/styles/tokens.css";
import "../src/styles/global.css";
import "../src/styles.css";

let mode: "active" | "expired" | "unavailable" = "active";
let generation = 1;
const calls: string[] = [];
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((listener) => listener());
const active = () => ({ authenticated: true, csrf_token: "c1.test." + String(generation).repeat(43),
  session: {
    session_id: "00000000-0000-4000-8000-" + String(generation).padStart(12, "0"),
    created_at: "2026-09-22T00:00:00Z", last_seen_at: "2026-09-22T00:00:00Z",
    idle_expires_at: "2026-09-22T00:05:00Z", absolute_expires_at: "2026-09-22T00:05:00Z"
  } });
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    calls.push(operation); notify();
    if (operation === "signIn" || operation === "signUp" || mode === "unavailable") {
      return { ok: false, failure: { code: "service_unavailable", status: 503, outcomeUncertain: false } };
    }
    if (mode === "expired" && !["session", "capabilities"].includes(operation)) {
      permit.deny?.();
      throw staleRequest();
    }
    const data = operation === "session" ? mode === "expired"
      ? { authenticated: false, csrf_token: null, session: null } : active()
      : operation === "capabilities" ? { public_sign_up_enabled: false }
        : operation === "reports" ? { reports: [], retention: {
          policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
        } } : operation === "sessions" ? { sessions: [{ ...active().session,
          is_current: true, browser_family: "chrome", operating_system_family: "windows"
        }] } : null;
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
    () => calls.join(",") + mode);
  return <section aria-label="Synthetic acceptance controls">
    <h2>R5 local synthetic fixture</h2>
    <p>Actual account components; injected transport. No Auth0, model, source, database or TLS acceptance.</p>
    <button onClick={() => { mode = "expired"; notify(); }}>Cross D before next user action</button>
    <button onClick={() => { mode = "unavailable"; notify(); void account.check(); }}>Observe session 503</button>
    <button onClick={() => { mode = "active"; notify(); }}>Restore synthetic service</button>
    <button onClick={() => { mode = "active"; ++generation; notify(); void account.check(); }}>Complete explicit synthetic fresh sign-in</button>
    <output aria-label="Synthetic request log">{calls.join(", ")}</output>
  </section>;
}
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<AppThemeProvider>
  <AccountSessionProvider account={account}><App /></AccountSessionProvider>
</AppThemeProvider>);

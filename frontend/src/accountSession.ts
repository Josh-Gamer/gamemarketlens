import { BffTransport, requireCurrent, staleRequest, type BffReply, type RequestPermit } from "./bffTransport";
import type { InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { AUTH_ERRORS, SESSION_ERRORS, envelopeGuard, isAuthenticatedSession, isAuthorizationData,
  isCompleted, isInventoryData, isResearchSessionPolicy, isSessionData, type AuthenticatedSession, type CompletedData,
  isSessionRevocationData, type PendingSessionRevocation,
  type InventoryData, type SessionSummary } from "./bffWire";

export type AccountStatus = "checking" | "authenticated" | "anonymous" | "unavailable";
export interface AccountSnapshot {
  status: AccountStatus;
  /** Unlike a routine foreground check, a refused operation also shields existing reports. */
  reviewingAccess?: boolean;
  epoch: number;
  observation: number;
  session: SessionSummary | null;
  accountEmail: string | null;
  sessionPolicy: AuthenticatedSession["session_policy"] | null;
  revocationEnabled: boolean;
  revocationIntent: PendingSessionRevocation | null;
  revocationReadFailure: "forbidden" | "rate_limited" | "unavailable" | "timeout" | "network" | "invalid_response" | null;
  busy: boolean;
  note: string;
}
export type AccountOperation = "rotate" | "logout" | "revokeOther" | "revokeAll";

/** A tab-local UI boundary, never an identity or server-authorization authority. */
export class AccountSession {
  #snapshot: AccountSnapshot = { status: "checking", epoch: 0, observation: 0, session: null,
    accountEmail: null, sessionPolicy: null, revocationEnabled: false, revocationIntent: null,
    revocationReadFailure: null, busy: false, note: "Checking your session." };
  #authenticated: AuthenticatedSession | null = null;
  #listeners = new Set<() => void>();
  #cleanups = new Set<() => void>();
  #bootstrap: Promise<void> | null = null;
  #bootstrapAbort: AbortController | null = null;
  #bootstrapRevision = 0;
  #controlRevision = 0;
  #broadcast: () => void = () => undefined;
  #disposed = false;
  #pendingRevalidation = false;
  #authorizationLanguage: InterfaceLanguage = "en";
  setAuthorizationLanguage(language: InterfaceLanguage): void {
    this.#authorizationLanguage = language === "zh-CN" || language === "zh-TW" ? language : "en";
  }
  constructor(readonly transport: BffTransport) {}
  snapshot = (): AccountSnapshot => this.#snapshot;
  subscribe = (listener: () => void): (() => void) => {
    this.#listeners.add(listener);
    return () => { this.#listeners.delete(listener); };
  };
  setBroadcast(callback: () => void): void { this.#broadcast = callback; }
  #publish(changes: Partial<AccountSnapshot>): void {
    this.#snapshot = Object.freeze({ ...this.#snapshot, ...changes });
    for (const listener of this.#listeners) listener();
  }
  cleanupOnInvalidation(cleanup: () => void): () => void {
    this.#cleanups.add(cleanup);
    return () => { this.#cleanups.delete(cleanup); };
  }
  #advance(note: string, status: AccountStatus = "checking"): number {
    this.#authenticated = null;
    this.#snapshot = Object.freeze({ ...this.#snapshot, epoch: this.#snapshot.epoch + 1, session: null,
      accountEmail: null, sessionPolicy: null, revocationEnabled: false, revocationIntent: null,
      revocationReadFailure: null, reviewingAccess: false, status, note });
    const cleanups = Array.from(this.#cleanups);
    this.#cleanups.clear();
    for (const cleanup of cleanups) {
      try { cleanup(); } catch { /* One resource must not prevent clearing the remaining private work. */ }
    }
    for (const listener of this.#listeners) listener();
    return this.#snapshot.epoch;
  }
  lease(): RequestPermit {
    if (!this.#authenticated || this.#snapshot.status !== "authenticated" || this.#disposed) throw staleRequest();
    const epoch = this.#snapshot.epoch;
    const inFlight = () => !this.#disposed && epoch === this.#snapshot.epoch;
    const current = () => inFlight() && this.#snapshot.status === "authenticated";
    return { current, inFlight, csrf: this.#authenticated.csrf_token,
      session: () => current() && this.#authenticated ? this.#authenticated.session : null,
      confirmed: (signal) => new Promise<void>((resolve, reject) => {
        let unsubscribe = () => undefined as void;
        const finish = () => {
          if (inFlight() && !signal.aborted && !current()) return;
          unsubscribe(); signal.removeEventListener("abort", finish);
          if (current() && !signal.aborted) resolve(); else reject(staleRequest());
        };
        unsubscribe = this.subscribe(finish);
        signal.addEventListener("abort", finish, { once: true });
        finish();
      }),
      deny: (status, errorClass) => {
        // A held business reply can expire while a separate session GET is still valid.
        if (!inFlight() || (status === undefined && this.#snapshot.reviewingAccess)) return;
        if (status !== 403) this.#denyAccess(status, errorClass === "authentication_required");
        else if (!errorClass) this.#reviewAccess();
      }
    };
  }
  #reviewAccess(): void {
    if (this.#snapshot.reviewingAccess || !this.#authenticated) return;
    // A foreground GET started before the refusal cannot confirm continued access.
    // Fence the reply even if it won the abort race. Its finally starts one fresh GET.
    if (this.#bootstrap) {
      ++this.#bootstrapRevision;
      this.#pendingRevalidation = true;
      this.#bootstrapAbort?.abort();
    }
    this.#publish({ status: "checking", reviewingAccess: true, accountEmail: null, note: "Checking your session." });
    if (!this.#bootstrap) void this.check();
  }
  #controlPermit(epoch: number, csrf?: string): RequestPermit {
    return { csrf, current: () => !this.#disposed && this.#snapshot.epoch === epoch };
  }
  #adopt(data: AuthenticatedSession): void {
    if (this.#authenticated && this.transport instanceof BffTransport) {
      this.transport.checkReplacement(this.#authenticated.session, data.session);
    }
    this.#authenticated = data;
    this.#publish({ status: "authenticated", reviewingAccess: false, session: data.session,
      accountEmail: data.account_email ?? null, sessionPolicy: data.session_policy ?? "r5-fresh-auth-300-v1",
      revocationEnabled: data.revocation_intents_enabled === true,
      observation: this.#snapshot.observation + 1, note: "Current session confirmed." });
  }
  invalidate(reason = "Your session needs to be checked again.", broadcast = false): void {
    if (this.#disposed) return;
    ++this.#bootstrapRevision;
    this.#bootstrapAbort?.abort();
    this.#advance(reason);
    if (this.#snapshot.busy || this.#bootstrap) this.#pendingRevalidation = true;
    if (broadcast) this.#broadcast();
  }
  revalidate(reason?: string): Promise<void> {
    this.invalidate(reason);
    return this.check();
  }
  /** Ordinary foreground / explicit checks retain one candidate in the same hard epoch. */
  check(reason = "Checking your session."): Promise<void> {
    if (this.#disposed) return Promise.resolve();
    if (this.#snapshot.busy) { this.#pendingRevalidation = true; return Promise.resolve(); }
    if (this.#bootstrap) return this.#bootstrap;
    const revision = ++this.#bootstrapRevision;
    const candidate = this.#authenticated;
    const epoch = candidate ? this.#snapshot.epoch : this.#advance(reason);
    if (candidate && !this.#snapshot.reviewingAccess) this.#publish({ status: "checking", accountEmail: null, note: reason });
    const permit = this.#controlPermit(epoch);
    const controller = new AbortController();
    this.#bootstrapAbort = controller;
    const work = async () => {
      try {
        const reply = await this.transport.request("session", envelopeGuard(isSessionData, SESSION_ERRORS), permit, { signal: controller.signal });
        if (!permit.current() || revision !== this.#bootstrapRevision) return;
        if (!reply.ok) {
          if (reply.failure.status === 401 || (reply.failure.status === 403 && !this.#snapshot.reviewingAccess)) {
            this.#denyAccess(reply.failure.status, reply.failure.diagnostic?.errorClass === "authentication_required");
          } else this.#advance(reply.failure.status === 429
            ? "Too many requests. Try checking your session later."
            : "Your session could not be confirmed. Check again when ready.", "unavailable");
          return;
        }
        if (reply.data.authenticated) {
          const next = reply.data;
          if (candidate && (candidate.csrf_token !== next.csrf_token ||
              (candidate.account_email && next.account_email && candidate.account_email !== next.account_email) ||
              (candidate.revocation_intents_enabled && !next.revocation_intents_enabled) ||
              (isResearchSessionPolicy(candidate.session_policy) && !isResearchSessionPolicy(next.session_policy)) ||
              candidate.session.session_id !== next.session.session_id ||
              candidate.session.created_at !== next.session.created_at ||
              candidate.session.absolute_expires_at !== next.session.absolute_expires_at)) {
            this.#advance("The session changed. Previous private work was cleared.");
          }
          this.#adopt(next);
        } else this.#advance("Sign in to continue.", "anonymous");
      } catch {
        if (permit.current() && revision === this.#bootstrapRevision) this.#advance("Your session could not be confirmed.", "unavailable");
      } finally {
        this.#bootstrap = null;
        this.#bootstrapAbort = null;
        if (this.#pendingRevalidation && !this.#snapshot.busy && !this.#disposed) {
          this.#pendingRevalidation = false;
          await this.check();
        }
      }
    };
    this.#bootstrap = work();
    return this.#bootstrap;
  }
  #denyAccess(status?: 401 | 403, needsSignIn = false): void {
    this.invalidate(status === 401
      ? needsSignIn ? "Sign in to continue." : "Your session is no longer available. Sign in again to continue."
      : status === 403 ? "This action is not available. Check your session before continuing."
        : "Access could not be confirmed. Check your session before continuing.");
    this.#pendingRevalidation = false;
    this.#publish({ status: status === 401 ? "anonymous" : "unavailable" });
  }
  observeFailure(reply: BffReply<unknown>, permit: RequestPermit): void {
    if (reply.ok || !(permit.inFlight?.() ?? permit.current())) return;
    if (reply.failure.status === 401) this.#denyAccess(401);
    // The bounded transport handles access at the headers, before reading even a malformed body.
    // Only a reply without a transport record still needs the fallback check.
    if (reply.failure.status === 403 && !reply.failure.diagnostic) this.#reviewAccess();
  }
  async inventory(): Promise<BffReply<InventoryData>> {
    const permit = this.lease();
    const reply = await this.transport.request("sessions", envelopeGuard(isInventoryData, SESSION_ERRORS), permit);
    requireCurrent(permit);
    if (reply.ok && reply.data.sessions.find((item) => item.is_current)?.session_id !== this.#snapshot.session?.session_id) {
      this.invalidate("The observed session changed. Check your session again.");
      throw staleRequest();
    }
    this.observeFailure(reply, permit);
    return reply;
  }
  async revocationIntent(action: "read" | "create" | "cancel", purpose?: "revoke_other" | "revoke_all", target?: string): Promise<void> {
    if (this.#snapshot.busy || this.#disposed || this.#snapshot.status !== "authenticated" ||
        !this.#authenticated || !this.#snapshot.revocationEnabled) return;
    const item = this.#snapshot.revocationIntent;
    if (action === "cancel" && !item) return;
    const revision = ++this.#controlRevision;
    const permit = this.#controlPermit(this.#snapshot.epoch, this.#authenticated.csrf_token);
    this.#publish({ busy: true, ...(action === "read" ? {} : { revocationReadFailure: null }) });
    try {
      const body = action === "read" ? { action } : action === "cancel" && item
        ? { action, intent_id: item.intent_id, purpose: item.purpose, target_session_id: item.target_session_id }
        : { action, purpose, target_session_id: target ?? null };
      const reply = await this.transport.request("sessionRevocationIntent", envelopeGuard(isSessionRevocationData, SESSION_ERRORS), permit, { body });
      requireCurrent(permit);
      if (reply.ok) this.#publish({ revocationIntent: reply.data.intent, revocationReadFailure: null,
        ...(action === "read" ? {} : { note: reply.data.intent
          ? "Review the exact session action before confirming." : "Session action cancelled." }) });
      else if (reply.failure.status === 401) this.#denyAccess(401);
      else if (action === "read") this.#publish({ revocationIntent: null,
        revocationReadFailure: reply.failure.status === 403 ? "forbidden"
          : reply.failure.status === 429 ? "rate_limited"
            : reply.failure.code === "response_timeout" ? "timeout"
              : reply.failure.code === "network_unavailable" ? "network"
                : reply.failure.status === 503 ? "unavailable" : "invalid_response" });
      else this.#publish({ revocationIntent: null,
        note: reply.failure.status === 403 ? "This action is not available."
          : reply.failure.status === 429 ? "Too many requests. Try again later."
            : reply.failure.status === 503 ? "The service is temporarily unavailable. The session action was not confirmed."
              : "The session action could not be confirmed. It will not be retried automatically." });
    } catch {
      if (permit.current()) this.#publish({ revocationIntent: null,
        ...(action === "read" ? { revocationReadFailure: "unavailable" as const }
          : { note: "The session action could not be confirmed." }) });
    } finally {
      if (revision === this.#controlRevision && !this.#disposed) {
        this.#publish({ busy: false });
        if (this.#pendingRevalidation) { this.#pendingRevalidation = false; void this.check(); }
      }
    }
  }
  async confirmRevocation(intentId: string): Promise<void> {
    const item = this.#snapshot.revocationIntent;
    if (this.#snapshot.busy || this.#disposed || this.#snapshot.status !== "authenticated" ||
        !this.#authenticated || !item || item.intent_id !== intentId || !item.recent_authentication) return;
    const revision = ++this.#controlRevision;
    const permit = this.#controlPermit(this.#snapshot.epoch, this.#authenticated.csrf_token);
    this.#publish({ busy: true });
    try {
      const reply = await this.transport.request(item.purpose === "revoke_other" ? "revokeOther" : "revokeAll",
        envelopeGuard(isCompleted(item.purpose), SESSION_ERRORS), permit,
        { id: item.target_session_id ?? undefined, body: { intent_id: item.intent_id } });
      requireCurrent(permit);
      if (reply.ok) {
        if (item.purpose === "revoke_all") this.#advance("All your application sessions were revoked, including this one.", "anonymous");
        else this.#publish({ revocationIntent: null, note: "The selected other application session was revoked." });
        this.#broadcast();
      } else if (reply.failure.status === 409 && reply.failure.code === "reauthentication_required") {
        this.#publish({ revocationIntent: { ...item, recent_authentication: false },
          note: "Sign in again to confirm this action. Your ordinary session remains available." });
      } else if (reply.failure.status === 401) this.#denyAccess(401);
      else this.#publish({ revocationIntent: null,
        note: reply.failure.status === 403 ? "This action is not available."
          : reply.failure.status === 429 ? "Too many requests. Inspect your sessions before choosing another action."
            : "The revocation outcome is uncertain. It will not be replayed. Explicitly inspect your sessions before choosing another action." });
    } catch {
      if (permit.current()) this.#publish({ revocationIntent: null,
        note: "The revocation outcome is uncertain. It will not be replayed." });
    } finally {
      if (revision === this.#controlRevision && !this.#disposed) {
        this.#publish({ busy: false });
        if (this.#pendingRevalidation) { this.#pendingRevalidation = false; void this.check(); }
      }
    }
  }
  async startAuthorization(operation: "signUp" | "signIn", navigate: (url: string) => void, revocationIntentId?: string, keepDevice = false): Promise<void> {
    if (this.#snapshot.busy || this.#disposed || this.#snapshot.reviewingAccess) return;
    if (keepDevice && (operation !== "signIn" || revocationIntentId !== undefined || this.#snapshot.status !== "anonymous")) return;
    if (revocationIntentId && (operation !== "signIn" ||
        revocationIntentId !== this.#snapshot.revocationIntent?.intent_id || !this.#authenticated)) return;
    const csrf = revocationIntentId ? this.#authenticated?.csrf_token : undefined;
    const revision = ++this.#controlRevision;
    ++this.#bootstrapRevision;
    this.#bootstrapAbort?.abort();
    const epoch = this.#advance("Starting secure sign-in. The outcome is not yet confirmed.");
    this.#publish({ busy: true });
    this.#broadcast();
    const permit = this.#controlPermit(epoch, csrf);
    try {
      const reply = await this.transport.request(operation, envelopeGuard(isAuthorizationData, [...AUTH_ERRORS, ...SESSION_ERRORS]), permit,
        { body: { ui_locale: this.#authorizationLanguage,
          ...(keepDevice ? { session_duration: "seven_days" } : {}),
          ...(revocationIntentId ? { revocation_intent_id: revocationIntentId } : {}) } });
      requireCurrent(permit);
      if (reply.ok) navigate(reply.data.authorization_url);
      else if (reply.failure.status === 401) this.#denyAccess(401);
      else this.#publish({ status: "unavailable",
        note: reply.failure.status === 403 ? "This action is not available."
          : reply.failure.status === 429 ? "Too many requests. Try again later."
            : reply.failure.status === 503 ? "The service is temporarily unavailable. Try again later."
              : "Sign-in could not be started. Its outcome is not confirmed. Check your session or explicitly try signing in again." });
    } catch {
      if (permit.current()) this.#publish({ status: "unavailable", note: "Sign-in navigation could not be confirmed. Check your session again." });
    } finally {
      if (revision === this.#controlRevision && !this.#disposed) {
        this.#publish({ busy: false });
        if (this.#pendingRevalidation) { this.#pendingRevalidation = false; void this.check(); }
      }
    }
  }
  async mutate(operation: AccountOperation, id?: string): Promise<void> {
    if (this.#snapshot.busy || this.#disposed || !this.#authenticated || this.#snapshot.reviewingAccess) return;
    // An already requested account action wins over a routine foreground check.
    const before = this.#authenticated;
    const revision = ++this.#controlRevision;
    ++this.#bootstrapRevision;
    this.#bootstrapAbort?.abort();
    const epoch = this.#advance("Session operation in progress. Private work has been cleared.");
    this.#publish({ busy: true });
    this.#broadcast();
    const permit = this.#controlPermit(epoch, before.csrf_token);
    try {
      if (operation === "rotate") {
        const reply = await this.transport.request(operation, envelopeGuard(isAuthenticatedSession, SESSION_ERRORS), permit, { body: {} });
        requireCurrent(permit);
        if (reply.ok) this.#adopt(reply.data);
        else if (reply.failure.status === 401 || reply.failure.status === 403) this.#denyAccess(reply.failure.status);
        else this.#publish({ status: "unavailable", note: reply.failure.status === 429
          ? "Too many requests. Check your session later."
          : "Session rotation could not be confirmed. It will not be replayed. Check your session again." });
      } else {
        const completed: CompletedData["operation"] = operation === "logout" ? "logout" : operation === "revokeAll" ? "revoke_all" : "revoke_other";
        const reply = await this.transport.request(operation, envelopeGuard(isCompleted(completed), SESSION_ERRORS), permit, { id, body: {} });
        requireCurrent(permit);
        if (!reply.ok) {
          if (reply.failure.status === 401 || reply.failure.status === 403) this.#denyAccess(reply.failure.status);
          else this.#publish({ status: "unavailable", note: reply.failure.status === 429
            ? "Too many requests. Check your session later."
            : "The session operation outcome is uncertain. It will not be replayed. Check your session again." });
        } else if (operation === "revokeOther") {
          this.#publish({ note: "The other-session operation completed. This does not reveal whether that session existed." });
          this.#pendingRevalidation = true;
        } else this.#publish({ status: "anonymous", note: operation === "logout" ? "Current application session signed out." : "All your application sessions were revoked, including this one." });
      }
    } catch {
      if (permit.current()) this.#publish({ status: "unavailable", note: "The session operation outcome could not be confirmed. Check your session again." });
    } finally {
      if (revision === this.#controlRevision && !this.#disposed) {
        this.#publish({ busy: false });
        this.#broadcast();
        if (this.#pendingRevalidation) { this.#pendingRevalidation = false; void this.check(); }
      }
    }
  }
  dispose(): void {
    if (this.#disposed) return;
    this.#disposed = true;
    this.#bootstrapAbort?.abort();
    this.#advance("Session view closed.", "unavailable");
    ++this.#bootstrapRevision;
    ++this.#controlRevision;
    this.#broadcast = () => undefined;
    this.#listeners.clear();
  }
}

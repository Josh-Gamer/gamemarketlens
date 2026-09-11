import { BffTransport, requireCurrent, staleRequest, type BffReply, type RequestPermit } from "./bffTransport";
import { AUTH_ERRORS, SESSION_ERRORS, envelopeGuard, isAuthenticatedSession, isAuthorizationData,
  isCompleted, isInventoryData, isSessionData, type AuthenticatedSession, type CompletedData,
  type InventoryData, type SessionSummary } from "./bffWire";

export type AccountStatus = "checking" | "authenticated" | "anonymous" | "unavailable";
export interface AccountSnapshot {
  status: AccountStatus;
  epoch: number;
  observation: number;
  session: SessionSummary | null;
  busy: boolean;
  note: string;
}
export type AccountOperation = "rotate" | "logout" | "revokeOther" | "revokeAll";

/** A tab-local UI boundary, never an identity or server-authorization authority. */
export class AccountSession {
  #snapshot: AccountSnapshot = { status: "checking", epoch: 0, observation: 0, session: null, busy: false, note: "Checking your session." };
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
    this.#snapshot = Object.freeze({ ...this.#snapshot, epoch: this.#snapshot.epoch + 1, session: null, status, note });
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
    const observation = this.#snapshot.observation;
    return { csrf: this.#authenticated.csrf_token, current: () => !this.#disposed &&
      this.#snapshot.status === "authenticated" && epoch === this.#snapshot.epoch && observation === this.#snapshot.observation };
  }
  #controlPermit(epoch: number, csrf?: string): RequestPermit {
    return { csrf, current: () => !this.#disposed && this.#snapshot.epoch === epoch };
  }
  #adopt(data: AuthenticatedSession): void {
    this.#authenticated = data;
    this.#publish({ status: "authenticated", session: data.session,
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
  check(): Promise<void> {
    if (this.#disposed) return Promise.resolve();
    if (this.#snapshot.busy) { this.#pendingRevalidation = true; return Promise.resolve(); }
    if (this.#bootstrap) return this.#bootstrap;
    const revision = ++this.#bootstrapRevision;
    const epoch = this.#advance("Checking your session.");
    const permit = this.#controlPermit(epoch);
    const controller = new AbortController();
    this.#bootstrapAbort = controller;
    const work = async () => {
      try {
        const reply = await this.transport.request("session", envelopeGuard(isSessionData, SESSION_ERRORS), permit, { signal: controller.signal });
        if (!permit.current() || revision !== this.#bootstrapRevision) return;
        if (!reply.ok) { this.#publish({ status: "unavailable", note: "Your session could not be confirmed. Check again when ready." }); return; }
        if (reply.data.authenticated) this.#adopt(reply.data);
        else this.#publish({ status: "anonymous", session: null, note: "No active application session was confirmed." });
      } catch {
        if (permit.current() && revision === this.#bootstrapRevision) this.#publish({ status: "unavailable", note: "Your session could not be confirmed." });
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
  observeFailure(reply: BffReply<unknown>, permit: RequestPermit): void {
    if (!permit.current() || reply.ok) return;
    if (reply.failure.status === 401 || reply.failure.status === 403) {
      this.invalidate("Access could not be confirmed. Check your session before continuing.");
      this.#publish({ status: "unavailable" });
    }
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
  async startAuthorization(operation: "signUp" | "signIn", navigate: (url: string) => void): Promise<void> {
    if (this.#snapshot.busy || this.#disposed) return;
    const revision = ++this.#controlRevision;
    ++this.#bootstrapRevision;
    this.#bootstrapAbort?.abort();
    const epoch = this.#advance("Starting secure sign-in. The outcome is not yet confirmed.");
    this.#publish({ busy: true });
    this.#broadcast();
    const permit = this.#controlPermit(epoch);
    try {
      const reply = await this.transport.request(operation, envelopeGuard(isAuthorizationData, AUTH_ERRORS), permit, { body: {} });
      requireCurrent(permit);
      if (reply.ok) navigate(reply.data.authorization_url);
      else this.#publish({ status: "unavailable", note: "Sign-in could not be started. Its outcome is not confirmed. Check your session or explicitly try signing in again." });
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
    if (this.#snapshot.busy || this.#disposed || this.#snapshot.status !== "authenticated") return;
    const before = this.lease();
    const revision = ++this.#controlRevision;
    ++this.#bootstrapRevision;
    this.#bootstrapAbort?.abort();
    const epoch = this.#advance("Session operation in progress. Private work has been cleared.");
    this.#publish({ busy: true });
    this.#broadcast();
    const permit = this.#controlPermit(epoch, before.csrf);
    try {
      if (operation === "rotate") {
        const reply = await this.transport.request(operation, envelopeGuard(isAuthenticatedSession, SESSION_ERRORS), permit, { body: {} });
        requireCurrent(permit);
        if (reply.ok) this.#adopt(reply.data);
        else this.#publish({ status: "unavailable", note: "Session rotation could not be confirmed. It will not be replayed. Check your session again." });
      } else {
        const completed: CompletedData["operation"] = operation === "logout" ? "logout" : operation === "revokeAll" ? "revoke_all" : "revoke_other";
        const reply = await this.transport.request(operation, envelopeGuard(isCompleted(completed), SESSION_ERRORS), permit, { id, body: {} });
        requireCurrent(permit);
        if (!reply.ok) this.#publish({ status: "unavailable", note: "The session operation outcome is uncertain. It will not be replayed. Check your session again." });
        else if (operation === "revokeOther") {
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

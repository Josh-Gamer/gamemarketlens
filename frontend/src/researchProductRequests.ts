/** Tab-local deduplication and an opaque, read-only recovery journal. */
import { staleRequest, type BffFailure, type BffReply } from "./bffTransport";
import { productRequestId, type ResearchProductStatus } from "./researchProductStatus";

export const PRODUCT_JOURNAL_KEY = "gml.product-requests.v1";
const LIMIT = 8;
type Journal = Pick<Storage, "getItem" | "setItem" | "removeItem">;
export interface ProductRecovery {
  requestId: string;
  phase: "sending" | "reading" | "waiting" | "unavailable" | "finished";
  status: ResearchProductStatus | null;
  failure: BffFailure | null;
  reads: number;
  recoveryNotStored?: true;
}
function browserJournal(): Journal | null {
  try { return window.sessionStorage; } catch { return null; }
}
/** Persist only random request IDs: no account, CSRF, input, report or response. */
export function createProductRequests(
  read: (id: string) => Promise<BffReply<ResearchProductStatus>>,
  current: () => boolean, alive: () => boolean,
  journal: Journal | null = browserJournal()
) {
  const rows = new Map<string, ProductRecovery>(), fingerprints = new Map<string, string>();
  const pendingReads = new Map<string, Promise<void>>();
  // Memory-only intent from opening a recovered new report, never a server permission.
  const openedRecoveries = new Set<string>(), initialArtwork = new Set<string>();
  const listeners = new Set<() => void>();
  let snapshot: readonly ProductRecovery[] = [], initialized = false, cleared = false;
  const publish = () => { snapshot = [...rows.values()]; listeners.forEach(notify => notify()); };
  const active = () => !cleared && alive();
  function saved(): string[] {
    const raw = journal?.getItem(PRODUCT_JOURNAL_KEY);
    if (!raw) return [];
    if (raw.length > 1024) throw new Error("Invalid recovery journal.");
    const value: unknown = JSON.parse(raw);
    if (!Array.isArray(value) || value.length > LIMIT || !value.every(productRequestId) ||
      new Set(value).size !== value.length) throw new Error("Invalid recovery journal.");
    return value;
  }
  function persist(ids: string[]): void {
    if (!journal) throw new Error("Recovery journal unavailable.");
    if (ids.length) journal.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify(ids));
    else journal.removeItem(PRODUCT_JOURNAL_KEY);
  }
  function forget(id: string): void {
    try { persist(saved().filter(value => value !== id)); }
    catch { /* A stale opaque reference may be safely read again after reload. */ }
  }
  function update(id: string, row: ProductRecovery): void {
    if (!active() || !rows.has(id)) return;
    rows.set(id, { ...rows.get(id), ...row }); publish();
  }
  function refresh(id: string): Promise<void> {
    if (!active() || !current()) return Promise.resolve();
    const existing = pendingReads.get(id);
    if (existing) return existing;
    const prior = rows.get(id);
    if (!prior || prior.phase === "sending") return Promise.resolve();
    update(id, { ...prior, phase: "reading", failure: null });
    let finish!: () => void;
    const job = new Promise<void>(resolve => { finish = resolve; });
    pendingReads.set(id, job);
    void (async () => {
      try {
        const reply = await read(id);
        if (!active()) return;
        if (!current()) { update(id, { ...prior, phase: "waiting" }); return; }
        if (reply.ok) {
          const done = reply.data.state !== "running";
          if (done) forget(id);
          update(id, { requestId: id, phase: done ? "finished" : "waiting",
            status: reply.data, failure: null, reads: prior.reads + 1 });
        } else {
          update(id, { ...prior, phase: "unavailable", failure: reply.failure, reads: prior.reads + 1 });
        }
      } catch {
        if (active()) update(id, current()
          ? { ...prior, phase: "unavailable", reads: prior.reads + 1,
            failure: { code: "response_unavailable", status: null, outcomeUncertain: false } }
          : { ...prior, phase: "waiting" });
      } finally { pendingReads.delete(id); finish(); }
    })();
    return job;
  }
  async function ensure(): Promise<void> {
    if (!active() || !current()) return;
    if (!initialized) {
      initialized = true;
      let ids: string[];
      try { ids = saved(); } catch { return; }
      for (const id of ids) if (!rows.has(id)) rows.set(id, {
        requestId: id, phase: "waiting", status: null, failure: null, reads: 0
      });
      publish();
    }
    // Resume interrupted initial reads after a same-account session check.
    // Failed reads still require the explicit read-only retry.
    for (const row of rows.values()) {
      if (!active() || !current()) break;
      if (row.phase === "waiting" && !row.status) await refresh(row.requestId);
    }
  }
  function execute<T>(fingerprint: string, send: (id: string) => Promise<BffReply<T>>,
    handledChoice?: (data: T) => boolean): Promise<BffReply<T>> {
    if (!current() || !active()) return Promise.reject(staleRequest());
    const priorId = fingerprints.get(fingerprint);
    if (priorId) {
      const prior = rows.get(priorId);
      if (prior?.status) return Promise.resolve({ ok: false, failure: {
        code: "research_product_" + prior.status.state, status: null,
        outcomeUncertain: prior.status.state === "running", product: prior.status, recoveryRequestId: priorId
      } });
      return Promise.resolve({ ok: false, failure: {
        code: "research_product_pending", status: null, outcomeUncertain: true, recoveryRequestId: priorId
      } });
    }
    const id = crypto.randomUUID();
    let recoveryNotStored: true | undefined;
    try {
      // This is a bounded browser cache, never a second account-admission quota.
      const ids = saved();
      persist([...ids.slice(-(LIMIT - 1)), id]);
    } catch { recoveryNotStored = true; }
    fingerprints.set(fingerprint, id);
    rows.set(id, { requestId: id, phase: "sending", status: null, failure: null, reads: 0,
      ...(recoveryNotStored ? { recoveryNotStored } : {}) }); publish();
    // Dispatch remains synchronous; ordinary session checks cannot move it into a later epoch.
    let sent: Promise<BffReply<T>>;
    try { sent = send(id); } catch (error) { sent = Promise.reject(error); }
    return sent.then(reply => {
      if (!active()) throw staleRequest();
      if (reply.ok) {
        // A validated zero-model Steam choice is already shown by its workspace.
        // Only its failed, unsaved request reference is retired; server records stay intact.
        const choiceHandled = handledChoice?.(reply.data) === true &&
          (!reply.productState || reply.productState.state === "failed");
        if (reply.productState && reply.productState.state !== "completed" && !choiceHandled) {
          update(id, { requestId: id, phase: "waiting", status: null, failure: null, reads: 0 });
          if (current()) void refresh(id);
        } else {
          forget(id); rows.delete(id); fingerprints.delete(fingerprint); publish();
        }
      } else if (reply.failure.admission || reply.failure.code === "source_age_gate_required") {
        // Exact pre-dispatch refusal, or the existing user-operated Steam handoff.
        // Dropping the browser reference changes no server fee or execution state.
        forget(id); rows.delete(id); fingerprints.delete(fingerprint); publish();
      } else {
        const status = reply.failure.product ?? null;
        if (status && status.state !== "running") forget(id);
        update(id, { requestId: id, phase: status ? status.state === "running" ? "waiting" : "finished" : "unavailable",
          status, failure: status ? null : reply.failure, reads: 0 });
        // A failed response is not evidence that the server stopped. Only read its status.
        if (!status && current()) void refresh(id);
        return { ...reply, failure: { ...reply.failure, recoveryRequestId: id } };
      }
      return reply;
    }, error => {
      if (active()) update(id, { requestId: id, phase: "unavailable", status: null, reads: 0,
        failure: { code: "response_unavailable", status: null, outcomeUncertain: true } });
      throw error;
    });
  }
  return {
    snapshot: () => snapshot,
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; },
    execute, ensure, refresh,
    prepareReportOpening: (id: string) => {
      if (!active() || !current() || openedRecoveries.has(id) || openedRecoveries.size >= 128) return;
      const row = rows.get(id), result = row?.status;
      if (row?.phase !== "finished" || !result?.report_id ||
          !["completed", "partial"].includes(result.state) ||
          !["extraction", "synthesis"].every(stage =>
            result.stages.some(item => item.stage === stage && item.state === "complete"))) return;
      openedRecoveries.add(id); initialArtwork.add(result.report_id);
    },
    takeRecoveredArtwork: (report: string): boolean =>
      active() && current() && initialArtwork.delete(report),
    poll: async () => {
      for (const row of rows.values()) if (row.phase === "waiting" && row.status?.state === "running" && row.reads < 60) {
        if (!current() || !active()) break;
        await refresh(row.requestId);
      }
    },
    dismiss: (id: string) => {
      const row = rows.get(id);
      if (!current() || !row || row.phase !== "finished") return;
      for (const [fingerprint, requestId] of fingerprints) if (requestId === id) fingerprints.delete(fingerprint);
      rows.delete(id); publish();
    },
    clear: () => {
      cleared = true; rows.clear(); fingerprints.clear(); pendingReads.clear();
      openedRecoveries.clear(); initialArtwork.clear(); publish();
    }
  };
}

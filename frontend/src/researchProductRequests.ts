/** Tab-local deduplication and an opaque, read-only recovery journal. */
import { staleRequest, type BffFailure, type BffReply } from "./bffTransport";
import { productPending, productRequestId, type ProductStatus } from "./researchProductStatus";
import type { ResearchJobList, ResearchJobStatus } from "./researchProductJobs";
export type ProductJobAction = "cancel" | "reauthorize";
export interface ProductJobActions {
  mutate(id: string, action: ProductJobAction): Promise<BffReply<ResearchJobStatus>>;
}

export interface ProductDiscovery {
  phase: "idle" | "loading" | "ready" | "unavailable";
  available: boolean;
  jobs: readonly ResearchJobStatus[];
}

/** Status reads back off when unchanged and spread across simultaneous clients. */
export function startProductPolling(
  store: Pick<ReturnType<typeof createProductRequests>, "snapshot" | "poll">,
  visible: () => boolean = () => document.visibilityState === "visible",
  random: () => number = Math.random,
  readOnStart = false
): () => void {
  let stopped = false, unchanged = 0;
  const signature = () => JSON.stringify(store.snapshot().map(row => {
    const status = row.status;
    return [row.requestId, status && [status.state, status.report_id,
      status.operation === "research_job_status" ? [status.revision, status.phase] :
        status.stages.map(stage => [stage.stage, stage.state])]];
  }));
  let previous = signature();
  let timer: ReturnType<typeof setTimeout>;
  const schedule = () => {
    const base = Math.min(60_000, 30_000 * 1.5 ** Math.min(unchanged, 2));
    timer = setTimeout(() => void tick(), Math.round(base * (0.8 + random() * 0.4)));
  };
  const tick = async () => {
    if (stopped) return;
    if (visible()) {
      await store.poll(); // Serialize reads; never overlap slow polling cycles.
      const next = signature();
      unchanged = next === previous ? Math.min(unchanged + 1, 2) : 0;
      previous = next;
    }
    if (!stopped) schedule();
  };
  if (readOnStart) void tick();
  else schedule();
  return () => { stopped = true; clearTimeout(timer); };
}

export const PRODUCT_JOURNAL_KEY = "gml.product-requests.v1";
const LIMIT = 8;
type Journal = Pick<Storage, "getItem" | "setItem" | "removeItem">;
export interface ProductRecovery {
  requestId: string;
  phase: "sending" | "reading" | "acting" | "waiting" | "unavailable" | "finished";
  action?: ProductJobAction;
  status: ProductStatus | null;
  failure: BffFailure | null;
  reads: number;
  recoveryNotStored?: true;
}
function browserJournal(): Journal | null {
  try { return window.sessionStorage; } catch { return null; }
}
/** Persist only random request IDs: no account, CSRF, input, report or response. */
export function createProductRequests(
  read: (id: string) => Promise<BffReply<ProductStatus>>,
  current: () => boolean, alive: () => boolean,
  journal: Journal | null = browserJournal(),
  actions: ProductJobActions | null = null,
  list: (() => Promise<BffReply<ResearchJobList>>) | null = null
) {
  const rows = new Map<string, ProductRecovery>(), fingerprints = new Map<string, string>();
  const pendingReads = new Map<string, Promise<void>>();
  // Memory-only intent from opening a recovered new report, never a server permission.
  const openedRecoveries = new Set<string>(), initialArtwork = new Set<string>();
  const listeners = new Set<() => void>();
  let snapshot: readonly ProductRecovery[] = [], initialized = false, cleared = false;
  let discovery: ProductDiscovery = { phase: "idle", available: false, jobs: [] };
  let listing: Promise<void> | null = null;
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
    const previous = rows.get(id)!, old = previous.status, next = row.status;
    if (old?.operation === "research_job_status" && next) {
      if (next.operation !== "research_job_status" || next.revision < old.revision ||
          !productPending(old) && productPending(next)) {
        row = { ...row, status: old, phase: productPending(old) ? "waiting" : "finished" };
      }
    }
    rows.set(id, { ...previous, ...row }); publish();
  }
  function refresh(id: string): Promise<void> {
    if (!active() || !current()) return Promise.resolve();
    const existing = pendingReads.get(id);
    if (existing) return existing;
    const prior = rows.get(id);
    if (!prior || prior.phase === "sending" || prior.phase === "acting") return Promise.resolve();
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
          const done = !productPending(reply.data);
          if (done) forget(id);
          update(id, { requestId: id, phase: done ? "finished" : "waiting",
            status: reply.data, failure: null, action: undefined, reads: prior.reads + 1 });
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
  function discover(force = false): Promise<void> {
    if (!list || !active() || !current()) return Promise.resolve();
    if (listing) return listing;
    if (!force && discovery.phase !== "idle") return Promise.resolve();
    discovery = { ...discovery, phase: "loading" }; publish();
    let finish!: () => void;
    listing = new Promise<void>(resolve => { finish = resolve; });
    const pending = listing;
    void (async () => {
      try {
        const reply = await list();
        if (!active()) return;
        if (!current()) { discovery = { ...discovery, phase: "idle" }; publish(); return; }
        if (!reply.ok) { discovery = { ...discovery, phase: "unavailable" }; publish(); return; }
        const jobs: ResearchJobStatus[] = reply.data.jobs.map(job => ({ ...job,
          operation: "research_job_status", status_url: "/api/v1/research-products/" + job.request_id }));
        for (const job of jobs) {
          const prior = rows.get(job.request_id);
          // A simultaneous action/read owns its response. A missing row in this
          // bounded recent list is never evidence that a task stopped.
          if (prior && ["sending", "reading", "acting"].includes(prior.phase)) continue;
          if (!prior && !productPending(job)) continue;
          if (!prior) rows.set(job.request_id, { requestId: job.request_id, phase: "waiting",
            status: null, failure: null, reads: 0 });
          update(job.request_id, { requestId: job.request_id,
            phase: productPending(job) ? "waiting" : "finished", status: job,
            failure: null, reads: prior?.reads ?? 0 });
          if (!productPending(job)) forget(job.request_id);
        }
        discovery = { phase: "ready", available: reply.data.available, jobs }; publish();
      } catch {
        if (active()) { discovery = { ...discovery, phase: current() ? "unavailable" : "idle" }; publish(); }
      } finally { listing = null; finish(); }
    })();
    return pending;
  }
  function inspect(id: string): void {
    if (!active() || !current() || rows.has(id)) return;
    const job = discovery.jobs.find(item => item.request_id === id);
    if (!job) return;
    rows.set(id, { requestId: id, phase: productPending(job) ? "waiting" : "finished",
      status: job, failure: null, reads: 0 }); publish();
    void refresh(id);
  }
  async function ensure(): Promise<void> {
    if (!active() || !current()) return;
    if (!initialized) {
      initialized = true;
      let ids: string[];
      try { ids = saved(); } catch { ids = []; }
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
    await discover();
  }
  function execute<T>(fingerprint: string, send: (id: string) => Promise<BffReply<T>>,
    handledChoice?: (data: T) => boolean): Promise<BffReply<T>> {
    if (!current() || !active()) return Promise.reject(staleRequest());
    const priorId = fingerprints.get(fingerprint);
    if (priorId) {
      const prior = rows.get(priorId);
      if (prior?.status) return Promise.resolve({ ok: false, failure: {
        code: "research_product_" + prior.status.state, status: null,
        outcomeUncertain: productPending(prior.status), product: prior.status, recoveryRequestId: priorId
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
      } else if (reply.failure.admission || reply.failure.jobRefusal || reply.failure.submissionBusy ||
        reply.failure.code === "source_age_gate_required") {
        // execute() sent this fresh random ID exactly once. An ingress refusal
        // never entered it. Existing/recovered IDs take the read-only path above.
        // Other exact refusals and the existing user-operated Steam handoff also
        // retire only this browser reference, never server fees or execution state.
        forget(id); rows.delete(id); fingerprints.delete(fingerprint); publish();
      } else {
        const status = reply.failure.product ?? null;
        if (status && !productPending(status)) forget(id);
        update(id, { requestId: id, phase: status ? productPending(status) ? "waiting" : "finished" : "unavailable",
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
  async function act(id: string, action: ProductJobAction): Promise<void> {
    const prior = rows.get(id), status = prior?.status;
    if (!actions || !active() || !current() || !prior || prior.phase !== "waiting" ||
        !status || status.operation !== "research_job_status" || !productPending(status) ||
        pendingReads.has(id) || (action === "reauthorize" && status.state !== "awaiting_auth") ||
        (action === "cancel" && status.cancellation_requested_at !== null)) return;
    update(id, { ...prior, phase: "acting", action, failure: null });
    try {
      const reply = await actions.mutate(id, action);
      if (!active()) return;
      if (!current()) { update(id, { ...prior, phase: "waiting", action: undefined }); return; }
      if (reply.ok) {
        const done = !productPending(reply.data);
        if (done) forget(id);
        update(id, { ...prior, phase: done ? "finished" : "waiting", status: reply.data,
          failure: null, action: undefined, reads: 0 });
      } else update(id, { ...prior, phase: "unavailable", failure: reply.failure, action });
    } catch {
      if (active()) update(id, { ...prior, phase: "unavailable", action,
        failure: { code: "response_unavailable", status: null, outcomeUncertain: true } });
    }
  }
  return {
    snapshot: () => snapshot,
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; },
    execute, ensure, refresh, act, discover, inspect,
    discoverySnapshot: () => discovery,
    actionsAvailable: () => actions !== null,
    prepareReportOpening: (id: string) => {
      if (!active() || !current() || openedRecoveries.has(id) || openedRecoveries.size >= 128) return;
      const row = rows.get(id), result = row?.status;
      if (row?.phase !== "finished" || !result?.report_id ||
          !["completed", "partial"].includes(result.state) ||
          !(result.operation === "research_job_status" ? result.kind === "report" :
            ["extraction", "synthesis"].every(stage =>
              result.stages.some(item => item.stage === stage && item.state === "complete")))) return;
      openedRecoveries.add(id); initialArtwork.add(result.report_id);
    },
    takeRecoveredArtwork: (report: string): boolean =>
      active() && current() && initialArtwork.delete(report),
    poll: async () => {
      for (const row of rows.values()) if (row.phase === "waiting" && row.status && productPending(row.status) && row.reads < 60) {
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
      openedRecoveries.clear(); initialArtwork.clear();
      discovery = { phase: "idle", available: false, jobs: [] }; publish();
    }
  };
}

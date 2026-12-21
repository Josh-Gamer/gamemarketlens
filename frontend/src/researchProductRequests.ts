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
  recovering?: boolean;
}

/** A failed read is not a failed task. Only repeat transient, owner-scoped GETs. */
function transient(failure: BffFailure | null): boolean {
  if (!failure) return false;
  const status = failure.status ?? failure.diagnostic?.httpStatus;
  if (status === 503 && ["service_unavailable", "research_product_unavailable"].includes(failure.code)) return true;
  return (status == null || status === 200 || status === 202) &&
    (["network_unavailable", "response_timeout"].includes(failure.code) ||
      failure.code === "response_unavailable" && failure.outcomeUncertain);
}

export function recoveringStatus(row: ProductRecovery): boolean {
  return row.phase === "unavailable" && transient(row.failure);
}

/** Wait after each serial cycle. Neither the 30 s GET timeout nor the server's
 * queue and execution deadlines are renewed by a status check. */
export function startProductPolling(
  store: Pick<ReturnType<typeof createProductRequests>, "snapshot" | "poll"> &
    { discoverySnapshot?(): ProductDiscovery },
  visible: () => boolean = () => document.visibilityState === "visible",
  random: () => number = Math.random,
  readOnStart = false
): () => void {
  const interval = 15_000;
  let stopped = false, busy = false, unchanged = 0;
  const signature = () => JSON.stringify(store.snapshot().map(row => {
    const status = row.status;
    return [row.requestId, status && [status.state, status.report_id,
      status.operation === "research_job_status" ? [status.revision, status.phase] :
        status.stages.map(stage => [stage.stage, stage.state])]];
  }));
  const needsRecovery = () => store.discoverySnapshot?.().recovering || store.snapshot().some(recoveringStatus);
  let previous = signature();
  let timer: ReturnType<typeof setTimeout>;
  const schedule = (slow = false) => {
    const base = interval * 2 ** Math.max(unchanged, slow ? 1 : 0);
    timer = setTimeout(() => void tick(), Math.round(base * (0.8 + random() * 0.4)));
  };
  const tick = async () => {
    if (stopped || busy) return;
    if (!visible()) { schedule(); return; }
    busy = true;
    const started = performance.now();
    try {
      await store.poll();
      if (stopped) return;
      const next = signature();
      const recovering = needsRecovery();
      const tracking = recovering || store.snapshot().some(row => row.phase === "waiting");
      unchanged = tracking && next === previous ? Math.min(unchanged + 1, 2) : 0;
      previous = next;
      // Leave double the interval when a read took at least half a normal cycle.
      schedule(performance.now() - started >= interval / 2 || recovering);
    } finally { busy = false; }
  };
  const reconnect = () => {
    if (busy || stopped || !visible() || !needsRecovery()) return;
    clearTimeout(timer);
    void tick();
  };
  window.addEventListener("online", reconnect);
  if (readOnStart) void tick();
  else schedule();
  return () => {
    stopped = true; clearTimeout(timer);
    window.removeEventListener("online", reconnect);
  };
}

export const PRODUCT_JOURNAL_KEY = "gml.product-requests.v1";
const LIMIT = 8;
type Journal = Pick<Storage, "getItem" | "setItem" | "removeItem">;
export interface ProductRecovery {
  requestId: string;
  phase: "sending" | "reading" | "acting" | "waiting" | "unavailable" | "finished";
  action?: ProductJobAction;
  /** An unresolved write survives a separate, possibly denied, status read. */
  actionFailure?: BffFailure;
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
  function staleStatus(old: ProductStatus | null, next: ProductStatus): boolean {
    return old?.operation === "research_job_status" && (next.operation !== "research_job_status" ||
      next.revision < old.revision || !productPending(old) && productPending(next));
  }
  function update(id: string, row: ProductRecovery): void {
    if (!active() || !rows.has(id)) return;
    const previous = rows.get(id)!, old = previous.status, next = row.status;
    if (old && next && staleStatus(old, next)) {
      row = { ...row, status: old, phase: productPending(old) ? "waiting" : "finished" };
    }
    // A stale terminal projection must not retire the reference to newer work.
    if (row.phase === "finished") forget(id);
    rows.set(id, { ...previous, ...row }); publish();
  }
  function refresh(id: string): Promise<void> {
    if (!active() || !current()) return Promise.resolve();
    const existing = pendingReads.get(id);
    if (existing) return existing;
    const prior = rows.get(id);
    if (!prior || prior.phase === "sending" || prior.phase === "acting") return Promise.resolve();
    let finish!: () => void;
    const job = new Promise<void>(resolve => { finish = resolve; });
    pendingReads.set(id, job);
    update(id, { ...prior, phase: "reading", failure: null });
    void (async () => {
      try {
        if (!active() || !current()) { update(id, prior); return; }
        const reply = await read(id);
        if (!active()) return;
        if (!current()) { update(id, prior); return; }
        if (reply.ok) {
          // An old snapshot cannot settle a timed-out cancellation or confirmation.
          const unchanged = prior.status?.operation === "research_job_status" &&
            reply.data.operation === "research_job_status" && reply.data.revision === prior.status.revision &&
            reply.data.state === prior.status.state && reply.data.cancellation_requested_at === prior.status.cancellation_requested_at;
          if (prior.action && (staleStatus(prior.status, reply.data) || unchanged)) {
            update(id, { ...prior, failure: prior.actionFailure ?? prior.failure, reads: prior.reads + 1 });
            return;
          }
          const done = !productPending(reply.data);
          update(id, { requestId: id, phase: done ? "finished" : "waiting",
            status: reply.data, failure: null, action: undefined, actionFailure: undefined, reads: prior.reads + 1 });
        } else {
          update(id, { ...prior, phase: "unavailable", failure: reply.failure, reads: prior.reads + 1 });
        }
      } catch {
        if (active()) update(id, current()
          ? { ...prior, phase: "unavailable", reads: prior.reads + 1,
            failure: { code: "response_unavailable", status: null, outcomeUncertain: false } }
          : prior);
      } finally { pendingReads.delete(id); finish(); }
    })();
    return job;
  }
  function discover(force = false): Promise<void> {
    if (!list || !active() || !current()) return Promise.resolve();
    if (listing) return listing;
    if (!force && discovery.phase !== "idle") return Promise.resolve();
    const observed = new Map(rows);
    let finish!: () => void;
    listing = new Promise<void>(resolve => { finish = resolve; });
    const pending = listing;
    discovery = { phase: "loading", available: discovery.available, jobs: discovery.jobs }; publish();
    void (async () => {
      try {
        if (!active()) return;
        if (!current()) { discovery = { ...discovery, phase: "idle" }; publish(); return; }
        const reply = await list();
        if (!active()) return;
        if (!current()) { discovery = { ...discovery, phase: "idle" }; publish(); return; }
        if (!reply.ok) {
          discovery = { ...discovery, phase: "unavailable", recovering: transient(reply.failure) };
          publish(); return;
        }
        const jobs: ResearchJobStatus[] = reply.data.jobs.map(job => ({ ...job,
          operation: "research_job_status", status_url: "/api/v1/research-products/" + job.request_id }));
        for (const job of jobs) {
          const prior = rows.get(job.request_id);
          // A simultaneous action/read owns its response. A missing row in this
          // bounded recent list is never evidence that a task stopped.
          if (prior !== observed.get(job.request_id) ||
              prior && (["sending", "reading", "acting"].includes(prior.phase) ||
                prior.phase === "unavailable" && (!recoveringStatus(prior) || prior.action))) continue;
          if (!prior && !productPending(job)) continue;
          if (!prior) rows.set(job.request_id, { requestId: job.request_id, phase: "waiting",
            status: null, failure: null, reads: 0 });
          update(job.request_id, { requestId: job.request_id,
            phase: productPending(job) ? "waiting" : "finished", status: job,
            failure: null, reads: prior?.reads ?? 0 });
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
    // Transient failures are handled by the polling loop after admission.
    for (const row of rows.values()) {
      if (!active() || !current()) break;
      if (row.phase === "waiting" && !row.status) await refresh(row.requestId);
    }
    await discover();
  }
  function pendingRegeneration(key: string): ProductRecovery | undefined {
    const id = fingerprints.get(key), row = id ? rows.get(id) : undefined;
    return row?.phase === "finished" ? undefined : row;
  }
  function execute<T>(key: string | { regeneration: string }, send: (id: string) => Promise<BffReply<T>>,
    handledChoice?: (data: T) => boolean): Promise<BffReply<T>> {
    if (!current() || !active()) return Promise.reject(staleRequest());
    // Ordinary requests replay their saved notice. An explicit new regeneration
    // may use the same parent only after the original task has settled.
    const fingerprint = typeof key === "string" ? key : key.regeneration;
    const priorId = typeof key === "string" ? fingerprints.get(key) : pendingRegeneration(fingerprint)?.requestId;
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
    const unavailable = (failure: BffFailure = { code: "response_unavailable", status: null, outcomeUncertain: true }) => {
      const refused = !failure.outcomeUncertain || (failure.diagnostic?.reason === "server_response" &&
        ["account_denied", "authorization_denied", "precondition", "binding_mismatch", "authentication_required"]
          .includes(failure.diagnostic.errorClass ?? ""));
      update(id, { ...prior, phase: "unavailable", failure, action: refused ? undefined : action,
        actionFailure: refused ? undefined : failure });
    };
    try {
      const reply = await actions.mutate(id, action);
      if (!active()) return;
      if (!current() || reply.ok && staleStatus(status, reply.data)) { unavailable(); return; }
      if (reply.ok) {
        const done = !productPending(reply.data);
        update(id, { ...prior, phase: done ? "finished" : "waiting", status: reply.data,
          failure: null, action: undefined, actionFailure: undefined, reads: 0 });
      } else unavailable(reply.failure);
    } catch {
      if (active()) unavailable();
    }
  }
  return {
    snapshot: () => snapshot,
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; },
    execute, pendingRegeneration, ensure, refresh, act, discover, inspect,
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
      for (const row of rows.values()) {
        if (!current() || !active()) return;
        if (recoveringStatus(row) || row.phase === "waiting" && row.status && productPending(row.status)) {
          await refresh(row.requestId);
        }
      }
      if (discovery.recovering) await discover(true);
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

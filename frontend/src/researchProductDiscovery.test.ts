/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import type { BffReply } from "./bffTransport";
import type { ResearchJobList, ResearchJobStatus } from "./researchProductJobs";
import { createProductRequests, PRODUCT_JOURNAL_KEY, startProductPolling } from "./researchProductRequests";
import { JOB_ID, syntheticJob } from "./test/researchProductJobFixture";
const reply = (jobs: ResearchJobStatus[], available = true): BffReply<ResearchJobList> => ({ ok: true,
  data: { operation: "research_job_list", available, jobs: jobs.map(({ operation: _op, status_url: _url, ...job }) => job) }, warnings: [] });
const status = (data: ResearchJobStatus): BffReply<ResearchJobStatus> => ({ ok: true, data, warnings: [] });
afterEach(() => { sessionStorage.clear(); vi.clearAllTimers(); vi.useRealTimers(); vi.restoreAllMocks(); });

it("finds an active accepted task with no browser journal and never dispatches it", async () => {
  const read = vi.fn(), mutate = vi.fn(), list = vi.fn().mockResolvedValue(reply([syntheticJob()]));
  const store = createProductRequests(read, () => true, () => true, sessionStorage, { mutate }, list);
  await store.ensure(); await store.ensure();
  expect(store.snapshot()).toHaveLength(1);
  expect(store.snapshot()[0]).toMatchObject({ requestId: JOB_ID, phase: "waiting", status: { state: "queued" } });
  expect(list).toHaveBeenCalledTimes(1); expect(read).not.toHaveBeenCalled(); expect(mutate).not.toHaveBeenCalled();
  expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
});
it("still discovers server tasks when browser storage is unavailable or corrupt", async () => {
  sessionStorage.setItem(PRODUCT_JOURNAL_KEY, "invalid");
  const list = vi.fn().mockResolvedValue(reply([syntheticJob("recovering")]));
  const store = createProductRequests(vi.fn(), () => true, () => true, sessionStorage, null, list);
  await store.ensure(); expect(store.snapshot()[0].status?.state).toBe("recovering");
});
it("distinguishes a disabled predecessor from an unavailable list without claiming no work exists", async () => {
  const list = vi.fn().mockResolvedValueOnce({ ok: false, failure: { code: "response_unavailable", status: null, outcomeUncertain: false } })
    .mockResolvedValueOnce(reply([], false));
  const store = createProductRequests(vi.fn(), () => true, () => true, null, null, list);
  await store.ensure(); expect(store.discoverySnapshot().phase).toBe("unavailable");
  await store.ensure(); expect(list).toHaveBeenCalledTimes(1);
  await store.discover(true); expect(store.discoverySnapshot()).toEqual({ phase: "ready", available: false, jobs: [] });
});
it("keeps finished history collapsed until deliberately inspected and reads only that task", async () => {
  const read = vi.fn().mockResolvedValue(status(syntheticJob("completed")));
  const list = vi.fn().mockResolvedValue(reply([syntheticJob("completed")]));
  const store = createProductRequests(read, () => true, () => true, null, null, list);
  await store.ensure(); expect(store.snapshot()).toEqual([]);
  store.inspect("00000000-0000-4000-8000-000000000099"); expect(read).not.toHaveBeenCalled();
  store.inspect(JOB_ID); await store.refresh(JOB_ID);
  expect(read).toHaveBeenCalledExactlyOnceWith(JOB_ID);
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "completed" } });
  store.dismiss(JOB_ID); await store.discover(true); expect(store.snapshot()).toEqual([]);
});
it("does not infer cancellation or completion when an accepted task is absent from a recent page", async () => {
  const list = vi.fn().mockResolvedValueOnce(reply([syntheticJob()])).mockResolvedValueOnce(reply([]));
  const store = createProductRequests(vi.fn(), () => true, () => true, null, null, list);
  await store.ensure(); await store.discover(true);
  expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", status: { state: "queued" } });
});
it("preserves a newer revision when an older list arrives after a status read", async () => {
  const read = vi.fn().mockResolvedValue(status({ ...syntheticJob("processing"), revision: 9 }));
  const list = vi.fn().mockResolvedValue(reply([syntheticJob()]));
  const store = createProductRequests(read, () => true, () => true, null, null, list);
  await store.ensure(); await store.refresh(JOB_ID); await store.discover(true);
  expect(store.snapshot()[0].status).toMatchObject({ state: "processing", revision: 9 });
  read.mockResolvedValue(status({ ...syntheticJob("completed"), revision: 10 }));
  await store.refresh(JOB_ID); await store.discover(true);
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "completed", revision: 10 } });
});
it("does not let a stale terminal projection retire the only reference to a newer task", async () => {
  sessionStorage.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify([JOB_ID]));
  const read = vi.fn().mockResolvedValueOnce(status({ ...syntheticJob("processing"), revision: 6 }))
    .mockResolvedValueOnce(status({ ...syntheticJob("partial"), revision: 7 }));
  const store = createProductRequests(read, () => true, () => true, sessionStorage, null,
    vi.fn().mockResolvedValue(reply([syntheticJob("expired")])));
  await store.ensure();
  expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", status: { revision: 6 } });
  expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([JOB_ID]));
  await store.poll();
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { revision: 7 } });
  expect(sessionStorage.length).toBe(0);
});

it.each(["cancel", "reauthorize"] as const)("blocks duplicate %s after a stale status read", async action => {
  const job = syntheticJob(action === "cancel" ? "processing" : "awaiting_auth");
  const read = vi.fn().mockResolvedValueOnce(status({ ...job, revision: 5 }))
    .mockResolvedValueOnce(status({ ...job, revision: 6 }))
    .mockResolvedValueOnce(status({ ...syntheticJob(action === "cancel" ? "cancelled" : "processing"), revision: 7 }));
  const mutate = vi.fn().mockResolvedValue({ ok: false,
    failure: { code: "response_timeout", status: null, outcomeUncertain: true } });
  const store = createProductRequests(read, () => true, () => true, null, { mutate },
    vi.fn().mockResolvedValue(reply([{ ...job, revision: 6 }])));
  await store.ensure();
  await store.act(JOB_ID, action);
  await store.poll();
  const stale = store.snapshot()[0];
  await store.act(JOB_ID, action);
  expect(mutate).toHaveBeenCalledTimes(1);
  expect(stale).toMatchObject({ phase: "unavailable", action, status: { revision: 6 }, failure: { code: "response_timeout" } });
  await store.poll();
  await store.act(JOB_ID, action);
  expect(mutate).toHaveBeenCalledTimes(1);
  expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", action, status: { revision: 6 } });
  await store.poll();
  expect(store.snapshot()[0]).toMatchObject({ phase: action === "cancel" ? "finished" : "waiting",
    action: undefined, failure: null, status: { revision: 7 } });
  expect(read.mock.calls).toEqual([[JOB_ID], [JOB_ID], [JOB_ID]]);
});

it.each(["cancel", "reauthorize"] as const)("keeps unknown %s distinct from a denied status read", async action => {
  const job = { ...syntheticJob(action === "cancel" ? "processing" : "awaiting_auth"), revision: 6 };
  const read = vi.fn().mockResolvedValueOnce({ ok: false,
    failure: { code: "forbidden", status: 403, outcomeUncertain: false } }).mockResolvedValueOnce(status(job));
  const mutate = vi.fn().mockResolvedValue({ ok: false,
    failure: { code: "response_timeout", status: null, outcomeUncertain: true } });
  const store = createProductRequests(read, () => true, () => true, null, { mutate },
    vi.fn().mockResolvedValue(reply([job])));
  await store.ensure(); await store.act(JOB_ID, action); await store.poll();
  expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", action,
    failure: { status: 403 }, actionFailure: { code: "response_timeout" } });
  await store.poll();
  expect(read).toHaveBeenCalledTimes(1);
  await store.refresh(JOB_ID); await store.act(JOB_ID, action);
  expect(mutate).toHaveBeenCalledTimes(1);
});

it("accepts unchanged status after a definite action refusal", async () => {
  const job = syntheticJob();
  const mutate = vi.fn().mockResolvedValue({ ok: false,
    failure: { code: "forbidden", status: 403, outcomeUncertain: false } });
  const store = createProductRequests(vi.fn().mockResolvedValue(status(job)), () => true, () => true, null, { mutate },
    vi.fn().mockResolvedValue(reply([job])));
  await store.ensure(); await store.act(JOB_ID, "cancel"); await store.refresh(JOB_ID);
  expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", failure: null, action: undefined });
});

it("keeps a cancellation outcome pending until the original task is read, even if a prior list arrives late", async () => {
  let finish!: (value: BffReply<ResearchJobList>) => void;
  const list = vi.fn().mockResolvedValueOnce(reply([syntheticJob()]))
    .mockImplementationOnce(() => new Promise<BffReply<ResearchJobList>>(resolve => { finish = resolve; }));
  const read = vi.fn().mockResolvedValue(status({ ...syntheticJob("cancelled"), revision: 4 }));
  const mutate = vi.fn().mockResolvedValue({ ok: false,
    failure: { code: "response_timeout", status: null, outcomeUncertain: true } });
  const store = createProductRequests(read, () => true, () => true, null, { mutate }, list);
  await store.ensure();
  const late = store.discover(true);
  await store.act(JOB_ID, "cancel");
  finish(reply([syntheticJob()])); await late;
  expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", action: "cancel" });
  await store.act(JOB_ID, "cancel"); await store.poll(); await store.poll();
  expect(mutate).toHaveBeenCalledTimes(1);
  expect(read).toHaveBeenCalledExactlyOnceWith(JOB_ID);
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "cancelled" } });
});

it("does not race an in-flight cancellation with task discovery", async () => {
  let finish!: (value: BffReply<ResearchJobStatus>) => void;
  const mutate = vi.fn(() => new Promise<BffReply<ResearchJobStatus>>(resolve => { finish = resolve; }));
  const list = vi.fn().mockResolvedValue(reply([syntheticJob()]));
  const store = createProductRequests(vi.fn(), () => true, () => true, null, { mutate }, list);
  await store.ensure(); const cancelling = store.act(JOB_ID, "cancel");
  await store.discover(true); expect(store.snapshot()[0].phase).toBe("acting");
  finish(status(syntheticJob("cancelled"))); await cancelling;
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "cancelled" } });
});
it("coalesces concurrent discovery and discards its result after account invalidation", async () => {
  let finish!: (value: BffReply<ResearchJobList>) => void;
  const list = vi.fn(() => new Promise<BffReply<ResearchJobList>>(resolve => { finish = resolve; }));
  const store = createProductRequests(vi.fn(), () => true, () => true, null, null, list);
  const first = store.discover(), second = store.discover(true);
  expect(first).toBe(second); expect(list).toHaveBeenCalledTimes(1);
  store.clear(); finish(reply([syntheticJob()])); await first;
  expect(store.snapshot()).toEqual([]); expect(store.discoverySnapshot().jobs).toEqual([]);
});
it("waits for current authentication and retries an interrupted read without mutation", async () => {
  let current = false, finish!: (value: BffReply<ResearchJobList>) => void;
  const list = vi.fn(() => new Promise<BffReply<ResearchJobList>>(resolve => { finish = resolve; }));
  const store = createProductRequests(vi.fn(), () => current, () => true, null, null, list);
  await store.ensure(); expect(list).not.toHaveBeenCalled(); current = true;
  const pending = store.ensure(); current = false; finish(reply([syntheticJob()])); await pending;
  expect(store.snapshot()).toEqual([]); expect(store.discoverySnapshot().phase).toBe("idle");
  current = true; const resumed = store.ensure(); finish(reply([syntheticJob()])); await resumed;
  expect(store.snapshot()).toHaveLength(1); expect(list).toHaveBeenCalledTimes(2);
});

it("backs off unchanged status, resets after progress and stops reading terminal work", async () => {
  vi.useFakeTimers();
  const read = vi.fn().mockResolvedValue(status(syntheticJob()));
  const store = createProductRequests(read, () => true, () => true, null, null,
    vi.fn().mockResolvedValue(reply([syntheticJob()])));
  await store.ensure();
  const stop = startProductPolling(store, () => true, () => 0.5);
  await vi.advanceTimersByTimeAsync(14_999); expect(read).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(29_999); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(1); expect(read).toHaveBeenCalledTimes(2);
  read.mockResolvedValue(status({ ...syntheticJob("processing"), revision: 9 }));
  await vi.advanceTimersByTimeAsync(59_999); expect(read).toHaveBeenCalledTimes(2);
  await vi.advanceTimersByTimeAsync(1); expect(read).toHaveBeenCalledTimes(3);
  read.mockResolvedValue(status({ ...syntheticJob("completed"), revision: 10 }));
  await vi.advanceTimersByTimeAsync(15_000); expect(read).toHaveBeenCalledTimes(4);
  await vi.advanceTimersByTimeAsync(180_000); expect(read).toHaveBeenCalledTimes(4);
  stop(); expect(vi.getTimerCount()).toBe(0);
});
it("pauses hidden pages, serializes slow reads and cannot reschedule after disposal", async () => {
  vi.useFakeTimers();
  let visible = false, finish!: (value: BffReply<ResearchJobStatus>) => void;
  const read = vi.fn(() => new Promise<BffReply<ResearchJobStatus>>(resolve => { finish = resolve; }));
  const store = createProductRequests(read, () => true, () => true, null, null,
    vi.fn().mockResolvedValue(reply([syntheticJob()])));
  await store.ensure();
  const stop = startProductPolling(store, () => visible, () => 0);
  await vi.advanceTimersByTimeAsync(24_000); expect(read).not.toHaveBeenCalled();
  visible = true;
  await vi.advanceTimersByTimeAsync(24_000); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(240_000); expect(read).toHaveBeenCalledTimes(1);
  stop(); finish(status(syntheticJob())); await Promise.resolve(); await Promise.resolve();
  await vi.advanceTimersByTimeAsync(240_000); expect(read).toHaveBeenCalledTimes(1);
  expect(vi.getTimerCount()).toBe(0);
});
it.each(["completed", "partial"] as const)("finds a %s report after receipt loss and 60 automatic reads", async end => {
  vi.useFakeTimers();
  const lost = { ok: false as const, failure: { code: "network_unavailable", status: null, outcomeUncertain: true } };
  const send = vi.fn(async (_id: string) => lost);
  let visible = true, count = 0;
  const read = vi.fn(async (id: string) => {
    const revision = ++count + 1;
    if (count === 61) return { ...lost, failure: { ...lost.failure, code: "response_timeout", outcomeUncertain: false } };
    if (count === 62) await new Promise(resolve => setTimeout(resolve, 9_000));
    return status({ ...syntheticJob(count >= 63 ? end : "processing"), revision,
      request_id: id, status_url: "/api/v1/research-products/" + id });
  });
  const store = createProductRequests(read, () => true, () => true, sessionStorage);
  await store.execute("report", send);
  const id = store.snapshot()[0].requestId;
  const stop = startProductPolling(store, () => visible, () => 0.5);
  try {
    await vi.advanceTimersByTimeAsync(60 * 15_000);
    expect(store.snapshot()[0]).toMatchObject({ reads: 61, phase: "unavailable", failure: { code: "response_timeout" } });
    visible = false;
    window.dispatchEvent(new Event("online"));
    await vi.advanceTimersByTimeAsync(30_000);
    expect(read).toHaveBeenCalledTimes(61);
    visible = true;
    window.dispatchEvent(new Event("online"));
    await vi.advanceTimersByTimeAsync(38_999);
    expect(read).toHaveBeenCalledTimes(62);
    await vi.advanceTimersByTimeAsync(1);
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: end, request_id: id } });
    expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
    await vi.advanceTimersByTimeAsync(120_000);
    expect(read).toHaveBeenCalledTimes(63);
    expect(read.mock.calls.every(([key]) => key === id)).toBe(true);
    expect(send).toHaveBeenCalledExactlyOnceWith(id);
  } finally { stop(); }
});

it("spreads simultaneous client status reads within finite bounds", async () => {
  vi.useFakeTimers();
  const first = { snapshot: () => [], poll: vi.fn().mockResolvedValue(undefined) };
  const second = { snapshot: () => [], poll: vi.fn().mockResolvedValue(undefined) };
  const stopFirst = startProductPolling(first, () => true, () => 0);
  const stopSecond = startProductPolling(second, () => true, () => 0.75);
  await vi.advanceTimersByTimeAsync(11_999); expect(first.poll).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1); expect(first.poll).toHaveBeenCalledTimes(1);
  expect(second.poll).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(4_500); expect(second.poll).toHaveBeenCalledTimes(1);
  stopFirst(); stopSecond(); expect(vi.getTimerCount()).toBe(0);
});

it("slows down after a high-latency read, then resumes normal checks on prompt progress", async () => {
  vi.useFakeTimers();
  const read = vi.fn()
    .mockImplementationOnce(() => new Promise(resolve => setTimeout(() => resolve(status(syntheticJob("processing"))), 9_000)))
    .mockResolvedValueOnce(status({ ...syntheticJob("processing"), revision: 3 }))
    .mockResolvedValueOnce(status({ ...syntheticJob("partial"), revision: 4 }));
  const store = createProductRequests(read, () => true, () => true, null, null,
    vi.fn().mockResolvedValue(reply([syntheticJob()])));
  await store.ensure();
  const stop = startProductPolling(store, () => true, () => 0.5, true);
  await vi.advanceTimersByTimeAsync(38_999); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(1); expect(read).toHaveBeenCalledTimes(2);
  await vi.advanceTimersByTimeAsync(15_000); expect(read).toHaveBeenCalledTimes(3);
  expect(store.snapshot()[0].status?.state).toBe("partial");
  stop();
});

it("rediscovers a task after network loss without a journal, then stops on expiry", async () => {
  vi.useFakeTimers();
  const unavailable = { ok: false, failure: { code: "network_unavailable", status: null, outcomeUncertain: false } };
  const list = vi.fn().mockResolvedValueOnce(unavailable).mockResolvedValueOnce(reply([syntheticJob()]));
  const read = vi.fn().mockResolvedValue(status({ ...syntheticJob("expired"), revision: 5 }));
  const store = createProductRequests(read, () => true, () => true, null, null, list);
  await store.ensure();
  const stop = startProductPolling(store, () => true, () => 0.5);
  await vi.advanceTimersByTimeAsync(180_000);
  expect(list).toHaveBeenCalledTimes(2);
  expect(read).toHaveBeenCalledExactlyOnceWith(JOB_ID);
  expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "expired" } });
  stop();
});

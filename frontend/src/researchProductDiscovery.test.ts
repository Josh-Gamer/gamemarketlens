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
it("does not race a pending cancellation with task discovery", async () => {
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
  await vi.advanceTimersByTimeAsync(30_000); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(44_999); expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(1); expect(read).toHaveBeenCalledTimes(2);
  read.mockResolvedValue(status({ ...syntheticJob("processing"), revision: 9 }));
  await vi.advanceTimersByTimeAsync(60_000); expect(read).toHaveBeenCalledTimes(3);
  read.mockResolvedValue(status({ ...syntheticJob("completed"), revision: 10 }));
  await vi.advanceTimersByTimeAsync(30_000); expect(read).toHaveBeenCalledTimes(4);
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
it("spreads simultaneous client status reads within finite bounds", async () => {
  vi.useFakeTimers();
  const first = { snapshot: () => [], poll: vi.fn().mockResolvedValue(undefined) };
  const second = { snapshot: () => [], poll: vi.fn().mockResolvedValue(undefined) };
  const stopFirst = startProductPolling(first, () => true, () => 0);
  const stopSecond = startProductPolling(second, () => true, () => 0.75);
  await vi.advanceTimersByTimeAsync(23_999); expect(first.poll).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1); expect(first.poll).toHaveBeenCalledTimes(1);
  expect(second.poll).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(9_000); expect(second.poll).toHaveBeenCalledTimes(1);
  stopFirst(); stopSecond(); expect(vi.getTimerCount()).toBe(0);
});

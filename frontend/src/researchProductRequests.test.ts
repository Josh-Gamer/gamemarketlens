import { describe, expect, it, vi } from "vitest";
import type { BffReply } from "./bffTransport";
import { createProductRequests, PRODUCT_JOURNAL_KEY } from "./researchProductRequests";
import { productRequestId, type ResearchProductStatus } from "./researchProductStatus";

const ID = "10000000-0000-4000-8000-000000000001";
function journal(initial: string[] = []) {
  const values = new Map<string, string>(initial.length ? [[PRODUCT_JOURNAL_KEY, JSON.stringify(initial)]] : []);
  return { values, getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => { values.set(key, value); },
    removeItem: (key: string) => { values.delete(key); } };
}
const unavailable: BffReply<never> = { ok: false,
  failure: { code: "network_unavailable", status: null, outcomeUncertain: true } };
function status(id: string, state: "running" | "completed" | "partial" = "running"): BffReply<ResearchProductStatus> {
  return { ok: true, warnings: [], data: { operation: "research_product_status", request_id: id, state,
    report_id: state === "running" ? null : "report-0123456789ab", created_at: "2026-10-08T12:00:00Z",
    closed_at: state === "running" ? null : "2026-10-08T12:10:00Z",
    stages: [{ stage: "language", state: state === "completed" ? "complete" : "uncertain" }] } };
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { promise, resolve };
}

describe("product request ownership and read-only recovery", () => {
  it("keeps the explicit Steam refusal on its existing handoff path", async () => {
    const storage = journal(), read = vi.fn(), store = createProductRequests(read, () => true, () => true, storage);
    const send = vi.fn(async () => ({ ok: false as const, failure: {
      code: "source_age_gate_required", status: 409, outcomeUncertain: true } }));
    expect(await store.execute("steam", send)).toMatchObject({ ok: false, failure: { code: "source_age_gate_required" } });
    expect(storage.values.size).toBe(0); expect(store.snapshot()).toEqual([]);
    expect(read).not.toHaveBeenCalled(); expect(send).toHaveBeenCalledTimes(1);
  });
  it("deduplicates a double click before dispatch and persists only its random reference", async () => {
    const storage = journal(), response = deferred<BffReply<{ saved: boolean }>>(), read = vi.fn();
    const store = createProductRequests(read, () => true, () => true, storage);
    const send = vi.fn(() => response.promise);
    const first = store.execute("PRIVATE INPUT AND PAIRING SECRET", send);
    expect(send).toHaveBeenCalledTimes(1);
    const id = store.snapshot()[0].requestId;
    expect(productRequestId(id)).toBe(true);
    expect(storage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([id]));
    expect(await store.execute("PRIVATE INPUT AND PAIRING SECRET", send)).toMatchObject({
      ok: false, failure: { code: "research_product_pending" } });
    response.resolve({ ok: true, data: { saved: true }, warnings: [] });
    expect(await first).toMatchObject({ ok: true });
    expect(store.snapshot()).toEqual([]); expect(storage.values.size).toBe(0);
    expect(send).toHaveBeenCalledTimes(1); expect(read).not.toHaveBeenCalled();
  });
  it("reads an uncertain mutation without resending, then reopens its completed outcome", async () => {
    const storage = journal(), read = vi.fn(async (id: string) => status(id));
    const store = createProductRequests(read, () => true, () => true, storage);
    const send = vi.fn(async () => unavailable);
    await store.execute("one", send);
    const id = store.snapshot()[0].requestId;
    await store.refresh(id);
    expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", failure: null });
    expect(await store.execute("one", send)).toMatchObject({ ok: false, failure: { code: "research_product_running" } });
    read.mockImplementation(async value => status(value, "completed"));
    await store.refresh(id);
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { report_id: "report-0123456789ab" }, failure: null });
    expect(storage.values.size).toBe(0);
    expect(await store.execute("one", send)).toMatchObject({ ok: false, failure: { code: "research_product_completed" } });
    expect(send).toHaveBeenCalledTimes(1);
  });
  it("restores references after reload using serial GETs and does not replay a mutation", async () => {
    const second = "10000000-0000-4000-8000-000000000002", storage = journal([ID, second]);
    const gate = deferred<BffReply<ResearchProductStatus>>();
    const read = vi.fn().mockReturnValueOnce(gate.promise).mockImplementation(async id => status(id, "completed"));
    const restored = createProductRequests(read, () => true, () => true, storage);
    const recovery = restored.ensure();
    expect(read).toHaveBeenCalledTimes(1);
    const joined = restored.refresh(ID);
    expect(read).toHaveBeenCalledTimes(1);
    gate.resolve(status(ID, "completed"));
    await recovery; await joined; await restored.ensure();
    expect(read.mock.calls).toEqual([[ID], [second]]);
    expect(restored.snapshot().every(row => row.phase === "finished")).toBe(true);
    expect(storage.values.size).toBe(0);
  });
  it("clears private results on an account boundary and rejects late delivery", async () => {
    const storage = journal([ID]), response = deferred<BffReply<ResearchProductStatus>>();
    const store = createProductRequests(() => response.promise, () => true, () => true, storage);
    const recovery = store.ensure(); store.clear();
    response.resolve(status(ID, "completed")); await recovery;
    expect(store.snapshot()).toEqual([]);
    expect(storage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([ID]));
    const send = vi.fn();
    await expect(store.execute("changed-account", send)).rejects.toHaveProperty("name", "AbortError");
    expect(send).not.toHaveBeenCalled();
  });
  it("does not infer completion or zero fees from an owner-hidden or missing request", async () => {
    const read = vi.fn(async () => ({ ok: false as const,
      failure: { code: "report_not_found", status: 404, outcomeUncertain: false } }));
    const storage = journal([ID]), store = createProductRequests(read, () => true, () => true, storage);
    await store.ensure(); await store.poll();
    expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", status: null, failure: { status: 404 } });
    expect(read).toHaveBeenCalledTimes(1);
    expect(storage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([ID]));
  });
  it("keeps long jobs visible past 60 observations until a confirmed end, with manual reads still available", async () => {
    const read = vi.fn(async id => status(id)), store = createProductRequests(read, () => true, () => true, journal([ID]));
    await store.ensure();
    for (let index = 0; index < 65; ++index) await store.poll();
    expect(read).toHaveBeenCalledTimes(66);
    read.mockImplementation(async id => status(id, "partial"));
    await store.refresh(ID); await store.poll();
    expect(read).toHaveBeenCalledTimes(67);
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "partial" } });
  });
  it.each(["response_timeout", "network_unavailable"])("recovers a lost write receipt and %s by GET alone", async code => {
    const storage = journal(), send = vi.fn(async () => unavailable);
    const read = vi.fn().mockResolvedValueOnce({ ok: false, failure: { code, status: null, outcomeUncertain: false } })
      .mockImplementation(async id => status(id, "completed"));
    const store = createProductRequests(read, () => true, () => true, storage);
    await store.execute("same", send);
    const id = store.snapshot()[0].requestId;
    expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", status: null });
    await Promise.all([store.poll(), store.poll(), store.execute("same", send)]);
    expect(read.mock.calls).toEqual([[id], [id]]);
    expect(send).toHaveBeenCalledTimes(1);
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { request_id: id } });
    expect(storage.values.size).toBe(0);
  });
  it.each([[403, "forbidden"], [401, "response_timeout"], [null, "invalid_response"]] as const)(
    "does not auto-read a refusal or invalid projection (%s, %s)", async (httpStatus, code) => {
      const read = vi.fn().mockResolvedValue({ ok: false, failure: { code, status: httpStatus, outcomeUncertain: false } });
      const store = createProductRequests(read, () => true, () => true, journal([ID]));
      await store.ensure(); await store.poll();
      expect(read).toHaveBeenCalledTimes(1);
      expect(store.snapshot()[0].phase).toBe("unavailable");
    });
  it("does not count a partial saved response as a completed product", async () => {
    const read = vi.fn(async id => status(id, "partial")), storage = journal();
    const store = createProductRequests(read, () => true, () => true, storage);
    await store.execute("root", async id => ({ ok: true, data: { original: true }, warnings: [],
      productState: { requestId: id, state: "partial" } }));
    await Promise.resolve();
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "partial" } });
    expect(read).toHaveBeenCalledTimes(1);
  });
  it("retains in-memory deduplication when browser recovery storage is unavailable", async () => {
    const malformed = journal();
    malformed.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify([{ private: "unexpected" }]));
    for (const storage of [null, malformed]) {
      const response = deferred<BffReply<{ saved: boolean }>>(), send = vi.fn(() => response.promise), read = vi.fn();
      const store = createProductRequests(read, () => true, () => true, storage);
      const pending = store.execute("input", send);
      expect(store.snapshot()[0]).toMatchObject({ phase: "sending", recoveryNotStored: true });
      expect(await store.execute("input", send)).toMatchObject({ ok: false, failure: { code: "research_product_pending" } });
      response.resolve({ ok: true, data: { saved: true }, warnings: [] }); await pending;
      expect(send).toHaveBeenCalledTimes(1); expect(read).not.toHaveBeenCalled();
    }
  });
  it("bounds the browser cache without turning old references into an account quota", async () => {
    const ids = Array.from({ length: 8 }, (_, index) => "10000000-0000-4000-8000-" + String(index + 1).padStart(12, "0"));
    const storage = journal(ids), response = deferred<BffReply<{ saved: boolean }>>();
    const store = createProductRequests(vi.fn(), () => true, () => true, storage);
    const send = vi.fn(() => response.promise), pending = store.execute("new request", send);
    const id = store.snapshot()[0].requestId;
    expect(storage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([...ids.slice(1), id]));
    expect(send).toHaveBeenCalledTimes(1);
    response.resolve({ ok: true, data: { saved: true }, warnings: [] }); await pending;
    expect(storage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify(ids.slice(1)));
  });
  it("dismisses a terminal notice without leaving a permanent local submission lock", async () => {
    const store = createProductRequests(async id => status(id, "completed"), () => true, () => true, journal());
    await store.execute("first", async () => unavailable);
    const id = store.snapshot()[0].requestId; await store.refresh(id); store.dismiss(id);
    const send = vi.fn(async () => ({ ok: true as const, data: { saved: true }, warnings: [] }));
    expect(await store.execute("first", send)).toMatchObject({ ok: true });
    expect(send).toHaveBeenCalledTimes(1);
  });
  it("resumes serial initial reads after a same-account session check", async () => {
    let current = true;
    const second = "10000000-0000-4000-8000-000000000002";
    const response = deferred<BffReply<ResearchProductStatus>>();
    const read = vi.fn().mockReturnValueOnce(response.promise).mockImplementation(async id => status(id, "completed"));
    const store = createProductRequests(read, () => current, () => true, journal([ID, second]));
    const loading = store.ensure(); current = false;
    response.resolve(status(ID, "completed")); await loading;
    expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", status: null });
    expect(read).toHaveBeenCalledTimes(1);
    current = true; await store.ensure();
    expect(read.mock.calls).toEqual([[ID], [ID], [second]]);
    expect(store.snapshot().every(row => row.phase === "finished")).toBe(true);
  });
  it("recovers a thrown submission by reading the original identifier after permission returns", async () => {
    let current = true;
    const read = vi.fn(async id => status(id, "completed")), send = vi.fn().mockRejectedValue(new Error("lost"));
    const store = createProductRequests(read, () => current, () => true, journal());
    await expect(store.execute("one", send)).rejects.toThrow("lost");
    const id = store.snapshot()[0].requestId;
    current = false;
    await store.poll();
    expect(read).not.toHaveBeenCalled();
    current = true;
    await store.poll(); await store.execute("one", send);
    expect(read).toHaveBeenCalledExactlyOnceWith(id);
    expect(send).toHaveBeenCalledTimes(1);
    expect(store.snapshot()[0].phase).toBe("finished");
  });
  it("registers the status read before publishing and ignores a response after hard invalidation", async () => {
    const response = deferred<BffReply<ResearchProductStatus>>();
    const read = vi.fn(() => response.promise);
    const store = createProductRequests(read, () => true, () => true, journal([ID]));
    let joined: Promise<void> | undefined;
    const unsubscribe = store.subscribe(() => {
      if (store.snapshot()[0]?.phase === "reading") joined = store.refresh(ID);
    });
    const loading = store.ensure();
    expect(joined).toBeDefined();
    expect(read).toHaveBeenCalledTimes(1);
    store.clear(); response.resolve(status(ID, "completed")); await loading; await joined;
    unsubscribe();
    expect(store.snapshot()).toEqual([]);
  });
  it("keeps a local read exception available for manual recovery", async () => {
    const read = vi.fn().mockImplementationOnce(() => { throw new Error("local failure"); })
      .mockImplementation(async id => status(id, "completed"));
    const store = createProductRequests(read, () => true, () => true, journal([ID]));
    await store.ensure(); await store.ensure(); await store.poll();
    expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable" });
    expect(read).toHaveBeenCalledTimes(1);
    await store.refresh(ID);
    expect(store.snapshot()[0]).toMatchObject({ phase: "finished", failure: null });
    expect(read).toHaveBeenCalledTimes(2);
  });
});

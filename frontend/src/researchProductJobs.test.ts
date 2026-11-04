/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS, keys } from "./bffWire";
import { jobListEnvelope, jobListGuard, jobRefusal, jobStatusGuard, submissionBusy } from "./researchProductJobs";
import { productPending, productStatusEnvelope } from "./researchProductStatus";
import { createProductRequests } from "./researchProductRequests";
import { JOB_ID, syntheticJob } from "./test/researchProductJobFixture";
const transport = new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" });
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const ordinary = envelopeGuard((v): v is { saved: true } => keys(v, ["saved"]) && v.saved === true, HISTORY_ERRORS);
const response = (data: unknown, status: number) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { status, headers: { "Content-Type": "application/json" } });
const refused = (reason: string) => ({ data: { operation: "research_job_rejected", accepted: false, reason },
  warnings: [], errors: [{ code: "research_job_" + reason }] });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); sessionStorage.clear(); });

describe("durable task wire and recovery", () => {
  it.each([
    { code: "service_unavailable" },
    { code: "service_unavailable", message: "The research service is unavailable." }
  ])("keeps a processing task after a guarded 503 and recovers only by an explicit read %#", async error => {
    vi.spyOn(crypto, "randomUUID").mockReturnValue(JOB_ID);
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({ data: null, warnings: [],
      errors: [error] }),
    { status: 503, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(response(syntheticJob("completed"), 200));
    vi.stubGlobal("fetch", fetcher);
    const read = vi.fn((id: string) => transport.request("productStatus", productStatusEnvelope(id), permit(), { id }));
    const store = createProductRequests(read, () => true, () => true, sessionStorage);
    const send = vi.fn().mockResolvedValue({ ok: false, failure: { code: "research_product_processing", status: 202,
      outcomeUncertain: true, product: syntheticJob("processing") } });
    await store.execute("same game", send);
    await store.poll();
    expect(store.snapshot()[0]).toMatchObject({ requestId: JOB_ID, phase: "unavailable",
      status: { state: "processing" }, failure: { code: "service_unavailable", status: 503 } });
    expect(sessionStorage.length).toBe(1);
    await store.poll();
    await store.execute("same game", send);
    expect(read).toHaveBeenCalledTimes(1); expect(send).toHaveBeenCalledTimes(1);
    await store.refresh(JOB_ID);
    expect(store.snapshot()[0]).toMatchObject({ requestId: JOB_ID, phase: "finished",
      status: { state: "completed" }, failure: null });
    expect(read.mock.calls).toEqual([[JOB_ID], [JOB_ID]]);
    expect(fetcher.mock.calls.map(call => call[1].method)).toEqual(["GET", "GET"]);
    expect(sessionStorage.length).toBe(0); expect(send).toHaveBeenCalledTimes(1); store.clear();
  });
  it.each([
    { code: "service_unavailable", message: "Private diagnostic text" },
    { code: "service_unavailable", message: "The research service is unavailable.", retry: true },
    { code: "research_product_completed", message: "Request completed. Saved results are available." },
    { code: "service_unavailable", message: null }
  ])("rejects unapproved status error fields and messages %#", error => {
    expect(productStatusEnvelope(JOB_ID)({ data: null, warnings: [], errors: [error] })).toBe(false);
  });
  it("accepts only server-bound partial reading outcomes without changing terminal state", () => {
    const partial = syntheticJob("partial");
    for (const reading_outcome of ["outputs_received", "interrupted"]) {
      expect(jobStatusGuard(JOB_ID)({ ...partial, reading_outcome })).toBe(true);
      expect(jobStatusGuard(JOB_ID)({ ...syntheticJob("completed"), reading_outcome })).toBe(false);
    }
    expect(jobStatusGuard(JOB_ID)({ ...partial, reading_outcome: "success" })).toBe(false);
    expect(jobStatusGuard(JOB_ID)({ ...partial, reading_outcome: null })).toBe(false);
  });
  it("accepts source-accounting waits only on a coherent existing report task", () => {
    const waiting = { ...syntheticJob("recovering"), waiting_for: "source_accounting" };
    expect(jobStatusGuard(JOB_ID)(waiting)).toBe(true);
    const { operation: _operation, status_url: _url, ...job } = waiting;
    expect(jobListGuard({ operation: "research_job_list", available: true, jobs: [job] })).toBe(true);
    for (const change of [
      { waiting_for: null }, { waiting_for: "source" }, { state: "processing" },
      { kind: "translation" }, { cancellation_requested_at: "2026-10-18T10:02:00Z" },
      { execution_started_at: null, execution_deadline: null, phase: null },
      { reading_outcome: "outputs_received" }, { provider_request_id: "private" }
    ]) expect(jobStatusGuard(JOB_ID)({ ...waiting, ...change })).toBe(false);
    expect(jobStatusGuard(JOB_ID)(syntheticJob("recovering"))).toBe(true);
  });
  it("separates a never-processed submission from an existing task and never retries automatically", async () => {
    const busy = { data: { operation: "research_submission_busy", processed: false },
      warnings: [], errors: [{ code: "research_submission_busy" }] };
    expect(submissionBusy(busy, 429)).toBe(true);
    expect(submissionBusy(busy, 503)).toBe(false);
    expect(submissionBusy({ ...busy, data: { ...busy.data, processed: true } }, 429)).toBe(false);
    expect(submissionBusy({ ...busy, data: { ...busy.data, accepted: false } }, 429)).toBe(false);
    expect(submissionBusy({ ...busy, errors: [{ code: "service_unavailable" }] }, 429)).toBe(false);
    expect(jobRefusal(busy, 429)).toBeNull();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(busy),
      { status: 429, headers: { "Content-Type": "application/json" } })));
    const reply = await transport.request("available", ordinary, permit(), { productRequestId: JOB_ID });
    expect(reply).toMatchObject({ ok: false, failure: {
      code: "research_submission_busy", outcomeUncertain: false, submissionBusy: true
    } });
    const read = vi.fn(), store = createProductRequests(read, () => true, () => true, sessionStorage);
    const send = vi.fn().mockResolvedValue(reply);
    // This store generated the fresh ID and sent it only once: it can retire it.
    await store.execute("fresh game", send);
    expect(store.snapshot()).toEqual([]);
    expect(sessionStorage.length).toBe(0);
    await store.poll();
    expect(read).not.toHaveBeenCalled(); expect(send).toHaveBeenCalledTimes(1);
    // An already acknowledged task takes the read path, never the busy POST.
    const accepted = syntheticJob();
    const prior = vi.fn().mockResolvedValue({ ok: false, failure: {
      code: "research_product_queued", status: 202, outcomeUncertain: true, product: accepted
    } });
    await store.execute("existing game", prior);
    await store.execute("existing game", send);
    expect(send).toHaveBeenCalledTimes(1);
    expect(store.snapshot()[0].status).toEqual(accepted);
  });
  it.each(["queued", "processing", "awaiting_auth", "recovering", "completed", "partial", "failed", "cancelled", "expired"] as const)(
    "reads %s without treating acceptance as a report or repeating dispatch", async state => {
      const job = syntheticJob(state), http = productPending(job) ? 202 : 200;
      const fetcher = vi.fn().mockImplementation(() => Promise.resolve(response(job, http)));
      vi.stubGlobal("fetch", fetcher);
      expect(jobStatusGuard(JOB_ID)(job)).toBe(true);
      expect(await transport.request("productStatus", productStatusEnvelope(JOB_ID), permit(), { id: JOB_ID }))
        .toEqual({ ok: true, data: job, warnings: [] });
      expect(await transport.request("available", ordinary, permit(), { productRequestId: JOB_ID }))
        .toMatchObject({ ok: false, failure: { product: job, outcomeUncertain: productPending(job) } });
      expect(fetcher).toHaveBeenCalledTimes(2);
      expect(fetcher.mock.calls.map(call => call[1].method)).toEqual(["GET", "POST"]);
    });
  it.each([
    { wait_deadline: "2026-10-18T10:00:00Z" }, { revision: 0 }, { revision: 1.5 },
    { state: "stopped" }, { request_id: "00000000-0000-0000-0000-000000000000" },
    { status_url: "https://foreign.invalid/task" }, { owner_user_id: JOB_ID }, { command_content: "secret" },
    { execution_deadline: "2026-10-18T11:00:00Z" }, { phase: "sources" },
    { closed_at: "2026-10-18T10:10:00Z" }, { cancellation_requested_at: "2026-10-18T09:00:00Z" }
  ])("rejects malformed, private or inconsistent queue projection %#", async change => {
    const job = { ...syntheticJob(), ...change };
    expect(jobStatusGuard(JOB_ID)(job)).toBe(false);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(job, 202)));
    expect(await transport.request("productStatus", productStatusEnvelope(JOB_ID), permit(), { id: JOB_ID }))
      .toMatchObject({ ok: false, failure: { code: "invalid_response", outcomeUncertain: false } });
  });
  it("keeps microsecond ordering and refuses false saved success", () => {
    const job = { ...syntheticJob("completed"), execution_started_at: "2026-10-18T10:00:00.000002Z" };
    expect(jobStatusGuard(JOB_ID)({ ...job, closed_at: "2026-10-18T10:00:00.000001Z" })).toBe(false);
    expect(jobStatusGuard(JOB_ID)({ ...job, closed_at: "2026-10-18T10:00:00.000002Z" })).toBe(true);
    expect(jobStatusGuard(JOB_ID)({ ...job, report_id: null })).toBe(false);
    expect(jobStatusGuard(JOB_ID)({ ...job, execution_started_at: null, execution_deadline: null, phase: null })).toBe(false);
  });
  it("validates the bounded owner list without private fields, duplicate IDs or arbitrary URLs", async () => {
    const { operation: _operation, status_url: _url, ...job } = syntheticJob();
    const data = { operation: "research_job_list", available: true, jobs: [job] };
    expect(jobListGuard(data)).toBe(true);
    expect(jobListGuard({ ...data, available: false })).toBe(false);
    expect(jobListGuard({ ...data, available: false, jobs: [] })).toBe(true);
    expect(jobListGuard({ ...data, available: undefined })).toBe(false);
    expect(jobListGuard({ ...data, jobs: [job, job] })).toBe(false);
    expect(jobListGuard({ ...data, jobs: [syntheticJob()] })).toBe(false);
    expect(jobListGuard({ ...data, jobs: Array.from({ length: 21 }, (_, i) => ({ ...job,
      request_id: "10000000-0000-4000-8000-" + String(i + 1).padStart(12, "0") })) })).toBe(false);
    const fetcher = vi.fn().mockResolvedValue(response(data, 200)); vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("productJobs", jobListEnvelope, permit())).toEqual({ ok: true, data, warnings: [] });
    expect(fetcher.mock.calls[0][0]).toBe("/api/v1/research-products");
    expect(fetcher.mock.calls[0][1].method).toBe("GET");
  });
  it.each([["queue_full", 429], ["closed", 503], ["owner_busy", 409], ["saved_capacity", 409],
    ["acceptance_rate", 429], ["owner_rate", 429], ["daily_unconfigured", 503],
    ["daily_reports", 429], ["daily_attempts", 429], ["daily_risk", 429]] as const)(
    "accepts only exact %s refusal evidence", async (reason, http) => {
      expect(jobRefusal(refused(reason), http)).toBe(reason);
      expect(jobRefusal(refused(reason), 200)).toBeNull();
      expect(jobRefusal({ ...refused(reason), errors: [{ code: "service_unavailable" }] }, http)).toBeNull();
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(refused(reason)),
        { status: http, headers: { "Content-Type": "application/json" } })));
      expect(await transport.request("available", ordinary, permit(), { productRequestId: JOB_ID }))
        .toMatchObject({ ok: false, failure: { jobRefusal: reason, outcomeUncertain: false } });
    });
  it.each(["cancelProduct", "reauthorizeProduct"] as const)("binds %s to current CSRF and existing task", async operation => {
    const job = syntheticJob("recovering"), fetcher = vi.fn().mockResolvedValue(response(job, 202));
    vi.stubGlobal("fetch", fetcher);
    expect(await transport.request(operation, productStatusEnvelope(JOB_ID), permit(), { id: JOB_ID }))
      .toEqual({ ok: true, data: job, warnings: [] });
    const [path, init] = fetcher.mock.calls[0];
    expect(path).toBe("/api/v1/research-products/" + JOB_ID + (operation === "cancelProduct" ? "/cancel" : "/reauthorize"));
    expect(init).toMatchObject({ method: "POST", body: "{}", headers: { "X-GMI-CSRF": permit().csrf } });
    expect(init.headers).not.toHaveProperty("Idempotency-Key");
    await expect(transport.request(operation, productStatusEnvelope(JOB_ID), { current: () => true }, { id: JOB_ID })).rejects.toThrow();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it("serializes explicit cancellation, keeps an unknown response and checks without resubmitting", async () => {
    vi.spyOn(crypto, "randomUUID").mockReturnValue(JOB_ID);
    const read = vi.fn().mockResolvedValue({ ok: true, data: syntheticJob("cancelled"), warnings: [] });
    let resolve!: (value: import("./bffTransport").BffReply<ReturnType<typeof syntheticJob>>) => void;
    const mutate = vi.fn(() => new Promise<import("./bffTransport").BffReply<ReturnType<typeof syntheticJob>>>(done => { resolve = done; }));
    const store = createProductRequests(read, () => true, () => true, sessionStorage, { mutate });
    const send = vi.fn().mockResolvedValue({ ok: false, failure: { code: "research_product_queued", status: 202,
      outcomeUncertain: true, product: syntheticJob() } });
    await store.execute("game", send);
    const pending = store.act(JOB_ID, "cancel");
    expect(store.snapshot()[0]).toMatchObject({ phase: "acting", action: "cancel" });
    await store.act(JOB_ID, "cancel"); await store.refresh(JOB_ID); await store.poll();
    expect(mutate).toHaveBeenCalledTimes(1); expect(read).not.toHaveBeenCalled();
    resolve({ ok: false, failure: { code: "response_timeout", status: null, outcomeUncertain: true } });
    await pending; expect(store.snapshot()[0]).toMatchObject({ phase: "unavailable", status: { state: "queued" } });
    await store.act(JOB_ID, "cancel"); expect(mutate).toHaveBeenCalledTimes(1);
    await store.refresh(JOB_ID); expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "cancelled" } });
    expect(store.snapshot()[0].action).toBeUndefined(); expect(sessionStorage.length).toBe(0);
    expect(send).toHaveBeenCalledTimes(1); store.clear();
  });
  it("reauthorizes only an existing paused request and discards results after account change", async () => {
    vi.spyOn(crypto, "randomUUID").mockReturnValue(JOB_ID);
    let alive = true;
    const mutate = vi.fn().mockImplementation(async () => {
      alive = false;
      return { ok: true, data: syntheticJob(), warnings: [] };
    });
    const store = createProductRequests(vi.fn(), () => true, () => alive, null, { mutate });
    await store.execute("game", async () => ({ ok: false, failure: { code: "research_product_awaiting_auth", status: 202,
      outcomeUncertain: true, product: syntheticJob("awaiting_auth") } }));
    await store.act(JOB_ID, "reauthorize");
    expect(mutate).toHaveBeenCalledExactlyOnceWith(JOB_ID, "reauthorize");
    expect(store.snapshot()[0].status?.state).toBe("awaiting_auth");
    await store.act(JOB_ID, "cancel"); expect(mutate).toHaveBeenCalledTimes(1); store.clear();
  });
  it("retains queued and recovering references until the server reports terminal status", async () => {
    const read = vi.fn().mockResolvedValue({ ok: true, data: syntheticJob("recovering"), warnings: [] });
    const store = createProductRequests(read, () => true, () => true);
    vi.spyOn(crypto, "randomUUID").mockReturnValue(JOB_ID);
    const send = vi.fn().mockResolvedValue({ ok: false, failure: { code: "research_product_queued", status: 202,
      outcomeUncertain: true, product: syntheticJob() } });
    await store.execute("game", send);
    expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", status: { state: "queued" } });
    await store.execute("game", send); expect(send).toHaveBeenCalledTimes(1);
    await store.poll(); expect(store.snapshot()[0]).toMatchObject({ phase: "waiting", status: { state: "recovering" } });
    read.mockResolvedValue({ ok: true, data: syntheticJob("partial"), warnings: [] });
    await store.poll(); expect(store.snapshot()[0]).toMatchObject({ phase: "finished", status: { state: "partial" } });
    expect(sessionStorage.length).toBe(0); store.clear();
  });
});

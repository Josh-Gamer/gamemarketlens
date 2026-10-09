/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS, keys } from "./bffWire";
import { productRequestId, productStatusEnvelope, productStatusGuard, type ResearchProductStatus } from "./researchProductStatus";
import { syntheticProductStatus } from "./test/researchProductStatusFixture";

const ID = "10000000-0000-4000-8000-000000000001";
const OTHER = "10000000-0000-4000-8000-000000000002";
const REPORT = "report-0123456789ab";
const transport = new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" });
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const ordinary = envelopeGuard((value): value is { saved: true } => keys(value, ["saved"]) && value.saved === true, HISTORY_ERRORS);
function status(state: ResearchProductStatus["state"] = "running"): ResearchProductStatus {
  return { operation: "research_product_status", request_id: ID, state,
    report_id: state === "failed" || state === "running" ? null : REPORT,
    created_at: "2026-10-08T12:00:00Z", closed_at: state === "running" ? null : "2026-10-08T12:10:00Z",
    stages: [{ stage: "extraction", state: state === "completed" ? "complete" : "output_received" },
      { stage: "synthesis", state: state === "completed" ? "complete" : "pending" }] };
}
const response = (data: unknown, code = 200) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { status: code, headers: { "Content-Type": "application/json" } });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("bounded product status and idempotent transport", () => {
  it.each(["running", "completed", "partial", "failed"] as const)("accepts the actual five-stage browser fixture for %s", async state => {
    const data = syntheticProductStatus(ID, REPORT, state, Date.parse("2026-10-08T12:10:00Z"));
    expect(data.stages.map(row => row.stage)).toEqual([
      "extraction", "synthesis", "strategic_synthesis", "strategic_review", "language"
    ]);
    expect(productStatusEnvelope(ID)({ data, warnings: [], errors: [] })).toBe(true);
    const fetcher = vi.fn().mockResolvedValue(response(data, state === "running" ? 202 : 200));
    vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID }))
      .toEqual({ ok: true, data, warnings: [] });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0][1].method).toBe("GET");
  });
  it("rejects the stale browser fixture's misspelled strategic stages without a new task", async () => {
    const valid = syntheticProductStatus(ID, REPORT, "completed", Date.parse("2026-10-08T12:10:00Z"));
    const data = { ...valid, stages: valid.stages.map(row => ({ ...row,
      stage: row.stage.replace("strategic_", "strategy_") })) };
    expect(productStatusEnvelope(ID)({ data, warnings: [], errors: [] })).toBe(false);
    const fetcher = vi.fn().mockResolvedValue(response(data)); vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID }))
      .toMatchObject({ ok: false, failure: { code: "invalid_response", outcomeUncertain: false } });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0][1].method).toBe("GET");
  });
  it.each(["running", "completed", "partial", "failed"] as const)("retains the bound %s receipt on an ordinary response", async state => {
    const received = response({ saved: true });
    received.headers.set("X-GML-Product-Request", ID); received.headers.set("X-GML-Product-State", state);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(received));
    expect(await transport.request("available", ordinary, permit(), { productRequestId: ID }))
      .toEqual({ ok: true, data: { saved: true }, warnings: [], productState: { requestId: ID, state } });
  });
  it.each([[OTHER, "completed"], [ID, "made_up"], [ID, null]] as const)("rejects a mismatched product receipt %#", async (id, state) => {
    const received = response({ saved: true });
    received.headers.set("X-GML-Product-Request", id);
    if (state) received.headers.set("X-GML-Product-State", state);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(received));
    expect(await transport.request("available", ordinary, permit(), { productRequestId: ID }))
      .toMatchObject({ ok: false, failure: { code: "invalid_response" } });
  });
  it.each(["running", "completed", "partial", "failed"] as const)("reads %s using only the bound GET", async state => {
    const data = status(state), code = state === "running" ? 202 : 200;
    const fetcher = vi.fn().mockResolvedValue(response(data, code)); vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID }))
      .toEqual({ ok: true, data, warnings: [] });
    const [path, init] = fetcher.mock.calls[0];
    expect(path).toBe("/api/v1/research-products/" + ID);
    expect(init).toMatchObject({ method: "GET", credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(init.body).toBeUndefined(); expect(init.headers).not.toHaveProperty("Idempotency-Key");
    expect(init.headers).not.toHaveProperty("Content-Type"); expect(init.headers).not.toHaveProperty("X-GMI-CSRF");
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it.each(["available", "runIntent", "translateReport", "executeStrategy"] as const)(
    "passes a stable key to %s and accepts the SC20 ordinary result", async operation => {
      const fetcher = vi.fn().mockResolvedValue(response({ saved: true })); vi.stubGlobal("fetch", fetcher);
      const id = operation === "translateReport" || operation === "executeStrategy" ? REPORT : undefined;
      expect(await transport.request(operation, ordinary, permit(), { id, body: {}, productRequestId: ID }))
        .toEqual({ ok: true, data: { saved: true }, warnings: [] });
      expect(fetcher.mock.calls[0][1].headers).toMatchObject({ "Idempotency-Key": ID, "X-GMI-CSRF": permit().csrf });
      expect(fetcher.mock.calls[0][1].headers["X-GML-Request-ID"]).not.toBe(ID);
    });
  it.each(["running", "completed", "partial", "failed"] as const)("keeps %s replay separate from a report", async state => {
    const data = status(state), code = state === "running" ? 202 : 200;
    const fetcher = vi.fn().mockResolvedValue(response(data, code)); vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("available", ordinary, permit(), { productRequestId: ID }))
      .toEqual({ ok: false, failure: { code: "research_product_" + state, status: code,
        outcomeUncertain: state === "running", product: data } });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it.each([
    { ...status(), request_id: OTHER },
    { ...status(), closed_at: "2026-10-08T12:10:00Z" },
    { ...status("completed"), report_id: null },
    { ...status("partial"), closed_at: "2026-10-08T11:00:00Z" },
    { ...status("completed"), stages: status().stages },
    { ...status(), stages: [status().stages[0], status().stages[0]] },
    { ...status(), private_body: "forbidden" },
    { ...status(), stages: [{ stage: "language", state: "model_returned" }] },
  ])("rejects mismatched identity, false success and malformed graphs %#", async data => {
    expect(productStatusGuard(ID)(data)).toBe(false);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(data, 202)));
    expect(await transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID }))
      .toMatchObject({ ok: false, failure: { code: "invalid_response", outcomeUncertain: false } });
  });
  it.each([[status(), 200], [status("completed"), 202]] as const)("rejects state/HTTP mismatches %#", async (data, code) => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(response(data, code))));
    expect(await transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID })).toMatchObject({ ok: false });
    expect(await transport.request("available", ordinary, permit(), { productRequestId: ID })).toMatchObject({
      ok: false, failure: { code: "invalid_response", outcomeUncertain: true } });
  });
  it("refuses invalid keys and attaching a paid key to an unrelated route before dispatch", async () => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    for (const id of ["../reports", "00000000-0000-0000-0000-000000000000", ID.toUpperCase() + "A"]) {
      expect(productRequestId(id)).toBe(false);
      await expect(transport.request("productStatus", productStatusEnvelope(id), permit(), { id })).rejects.toThrow();
      await expect(transport.request("available", ordinary, permit(), { productRequestId: id })).rejects.toThrow();
    }
    await expect(transport.request("reports", ordinary, permit(), { productRequestId: ID })).rejects.toThrow();
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("does not treat ordinary 202 as success or retry a timed-out status read", async () => {
    vi.useFakeTimers();
    const fetcher = vi.fn().mockResolvedValueOnce(response({ saved: true }, 202))
      .mockImplementationOnce(() => new Promise<Response>(() => undefined));
    vi.stubGlobal("fetch", fetcher);
    expect(await transport.request("available", ordinary, permit(), { productRequestId: ID })).toMatchObject({ ok: false });
    const pending = transport.request("productStatus", productStatusEnvelope(ID), permit(), { id: ID });
    await vi.advanceTimersByTimeAsync(30_000);
    expect(await pending).toMatchObject({ ok: false, failure: { code: "response_timeout", outcomeUncertain: false } });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("cannot release a status after the account boundary changes", async () => {
    let current = true, resolve!: (value: Response) => void;
    const fetcher = vi.fn(() => new Promise<Response>(done => { resolve = done; })); vi.stubGlobal("fetch", fetcher);
    const pending = transport.request("productStatus", productStatusEnvelope(ID), { current: () => current }, { id: ID });
    current = false; resolve(response(status(), 202));
    await expect(pending).rejects.toHaveProperty("name", "AbortError");
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});

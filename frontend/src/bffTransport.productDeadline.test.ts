/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { SESSION_ERRORS, envelopeGuard, isSessionData } from "./bffWire";

const transport = new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" });
const guard = envelopeGuard(isSessionData, SESSION_ERRORS);
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const requestId = "00000000-0000-4000-8000-000000000071";

afterEach(() => vi.useRealTimers());

it("keeps one tracked product beyond ten minutes, then times out without resubmission", async () => {
  vi.useFakeTimers();
  const fetcher = vi.fn<typeof fetch>(() => new Promise<Response>(() => undefined));
  vi.stubGlobal("fetch", fetcher);
  let settled = false;
  const result = transport.request("available", guard, permit(), {
    productRequestId: requestId,
  }).then(value => { settled = true; return value; });
  await vi.advanceTimersByTimeAsync(600_000);
  expect(settled).toBe(false);
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect(fetcher.mock.calls[0][1]).toMatchObject({
    headers: { "Idempotency-Key": requestId },
    signal: expect.any(AbortSignal),
  });
  await vi.advanceTimersByTimeAsync(1_230_000);
  expect(await result).toMatchObject({
    ok: false,
    failure: { code: "response_timeout", outcomeUncertain: true,
      diagnostic: { deadlineMs: 1_830_000, operation: "available" } },
  });
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("keeps saved-report read and untracked execution limits unchanged", async () => {
  vi.useFakeTimers();
  const fetcher = vi.fn(() => new Promise<Response>(() => undefined));
  vi.stubGlobal("fetch", fetcher);
  const read = transport.request("detail", guard, permit(), { id: "report-0123456789ab" });
  const execution = transport.request("available", guard, permit());
  await vi.advanceTimersByTimeAsync(600_000);
  expect(await read).toMatchObject({ ok: false, failure: {
    outcomeUncertain: false, diagnostic: { deadlineMs: 600_000 },
  } });
  expect(await execution).toMatchObject({ ok: false, failure: {
    outcomeUncertain: true, diagnostic: { deadlineMs: 600_000 },
  } });
  expect(fetcher).toHaveBeenCalledTimes(2);
});

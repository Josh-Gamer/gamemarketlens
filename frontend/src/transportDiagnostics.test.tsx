/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, isSessionData, SESSION_ERRORS } from "./bffWire";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { isRequestId, TRANSPORT_MESSAGES, UNCERTAIN_REPORT } from "./transportDiagnostics";

const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
const permit = { current: () => true, csrf: "c1.test." + "a".repeat(43) };
const guard = envelopeGuard(isSessionData, SESSION_ERRORS);
const PRIVATE = "PRIVATE_URL_COOKIE_BODY_EXCEPTION";
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it.each(["network", "body", "headers", "contract", "timeout"] as const)("distinguishes %s without leaking private values or retrying", async failure => {
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  if (failure === "timeout") vi.useFakeTimers();
  const fetcher = vi.fn((): Promise<Response> => {
    if (failure === "network") return Promise.reject(new TypeError(PRIVATE));
    if (failure === "timeout") return new Promise(() => undefined);
    if (failure === "body") return Promise.resolve(new Response(new ReadableStream({
      start(controller) { controller.error(new Error(PRIVATE)); }
    }), { headers: { "Content-Type": "application/json" } }));
    if (failure === "headers") return Promise.resolve(new Response(PRIVATE, { headers: { "Content-Length": "9999999" } }));
    return Promise.resolve(new Response(PRIVATE, { headers: { "Content-Type": "application/json" } }));
  });
  vi.stubGlobal("fetch", fetcher);
  const pending = transport.request("prepareTrial", guard, permit, { body: { selected_title: PRIVATE } });
  if (failure === "timeout") await vi.advanceTimersByTimeAsync(315_000);
  const reply = await pending;
  expect(reply.ok).toBe(false);
  if (reply.ok) throw new Error("Expected a diagnostic.");
  const expected = failure === "timeout" ? "response_timeout" : ["network", "body"].includes(failure) ? "network_unavailable" : "invalid_response";
  expect(reply.failure.code).toBe(expected);
  expect(reply.failure.outcomeUncertain).toBe(true);
  const diagnostic = reply.failure.diagnostic!;
  expect(isRequestId(diagnostic.requestId)).toBe(true);
  expect(diagnostic.phase).toBe(({ network: "waiting_headers", body: "reading_body", headers: "checking_headers", contract: "validating_response", timeout: "waiting_headers" })[failure]);
  expect(Object.keys(diagnostic).sort()).toEqual(["check", "deadlineMs", "elapsedMs", "httpStatus", "operation", "phase", "reason", "requestId"]);
  expect(diagnostic.operation).toBe("prepareTrial");
  expect(diagnostic.deadlineMs).toBe(315_000);
  expect(log).toHaveBeenCalledExactlyOnceWith("gml_transport_failure", JSON.stringify(diagnostic));
  expect(JSON.stringify(log.mock.calls)).not.toContain(PRIVATE);
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].headers).toHaveProperty("X-GML-Request-ID", diagnostic.requestId);
});

it("does not log user cancellation or turn it into a retryable network failure", async () => {
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
  const controller = new AbortController();
  const pending = transport.request("session", guard, permit, { signal: controller.signal });
  controller.abort();
  await expect(pending).rejects.toHaveProperty("name", "AbortError");
  expect(log).not.toHaveBeenCalled();
});

it("waits beyond 30 seconds for an image, with a bounded 60-second deadline and no replay", async () => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.useFakeTimers();
  const fetcher = vi.fn(() => new Promise<Response>(() => undefined)); vi.stubGlobal("fetch", fetcher);
  let completed = false;
  const result = transport.presentation("report-0123456789ab", permit).then(reply => { completed = true; return reply; });
  await vi.advanceTimersByTimeAsync(30_001);
  expect(completed).toBe(false);
  await vi.advanceTimersByTimeAsync(29_999);
  expect(await result).toMatchObject({ ok: false, failure: { code: "response_timeout", diagnostic: { operation: "presentation", deadlineMs: 60_000 } } });
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("identifies the exact image validator without exposing header values", async () => {
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new Uint8Array([255,216,255,217]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4", "X-Content-Type-Options": "nosniff",
    "X-GML-Image-Expires": new Date(Date.now()+300_000).toISOString().replace(/\.\d{3}Z$/, "Z"),
    "X-GML-Image-Kind": PRIVATE, "X-GML-Image-Synthetic": "false"
  } })));
  expect(await transport.presentation("report-0123456789ab", permit)).toMatchObject({
    ok: false, failure: { code: "invalid_response", diagnostic: { httpStatus: 200, check: "image_kind", phase: "validating_response" } }
  });
  expect(JSON.stringify(log.mock.calls)).not.toContain(PRIVATE);
});

it("shows a translatable reason, library guidance and validated reference", () => {
  const id = "11111111-1111-4111-8111-111111111111";
  render(<InterfaceLanguageProvider><EnvelopeMessages warnings={[]} errors={[{
    category: "response_timeout", message: TRANSPORT_MESSAGES.response_timeout,
    field: null, request_id: id, check_library: true
  }]} /></InterfaceLanguageProvider>);
  expect(screen.getByText(TRANSPORT_MESSAGES.response_timeout)).toBeVisible();
  expect(screen.getByText(UNCERTAIN_REPORT)).toBeVisible();
  expect(screen.getByText("Diagnostic reference: " + id)).toBeVisible();
});

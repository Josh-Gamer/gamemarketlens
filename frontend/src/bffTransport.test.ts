/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { webcrypto } from "node:crypto";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport, type BffOperation } from "./bffTransport";
import { SESSION_ERRORS, envelopeGuard, isSessionData } from "./bffWire";

const transport = new BffTransport({ kind: "protected", origin: "https://127.0.0.1:8443" });
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const anonymous = { authenticated: false, session: null, csrf_token: null };
const guard = envelopeGuard(isSessionData, SESSION_ERRORS);
const json = (value: unknown = { data: anonymous, warnings: [], errors: [] }, init: ResponseInit = {}) =>
  new Response(JSON.stringify(value), { ...init, headers: { "Content-Type": "application/json", ...init.headers } });
afterEach(() => vi.useRealTimers());

describe("protected transport bounds and browser request semantics", () => {
  it.each([
    ["session", "GET", "/api/v1/session", undefined],
    ["rotate", "POST", "/api/v1/session/rotate", undefined],
    ["logout", "POST", "/api/v1/auth/logout", undefined],
    ["revokeOther", "DELETE", "/api/v1/sessions/00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000001"],
    ["deleteReport", "DELETE", "/api/v1/reports/report-0123456789ab", "report-0123456789ab"],
  ] as const)("uses only the fixed %s route and correct browser credentials", async (operation, method, path, id) => {
    const fetcher = vi.fn().mockResolvedValue(json()); vi.stubGlobal("fetch", fetcher);
    expect((await transport.request(operation, guard, permit(), { id })).ok).toBe(true);
    const [actualPath, init] = fetcher.mock.calls[0];
    expect(actualPath).toBe(path);
    expect(init).toMatchObject({ method, credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(init.headers).not.toHaveProperty("Authorization"); expect(init.headers).not.toHaveProperty("Origin");
    if (method === "GET") { expect(init.body).toBeUndefined(); expect(init.headers).not.toHaveProperty("X-GMI-CSRF"); }
    else { expect(init.body).toBe("{}"); expect(init.headers["Content-Type"]).toBe("application/json"); expect(init.headers["X-GMI-CSRF"]).toBe(permit().csrf); }
  });
  it("rejects stale admission, wrong page origin, invalid IDs and missing c1 before fetch", async () => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    await expect(transport.request("session", guard, { current: () => false })).rejects.toHaveProperty("name", "AbortError");
    await expect(transport.request("rotate", guard, { current: () => true })).rejects.toThrow();
    await expect(transport.request("detail", guard, permit(), { id: "../session" })).rejects.toThrow();
    const other = new BffTransport({ kind: "protected", origin: "https://other.test" });
    await expect(other.request("session", guard, permit())).rejects.toThrow();
    expect(fetcher).not.toHaveBeenCalled();
  });
  it.each([
    () => json(undefined, { headers: { "Content-Length": "16385" } }),
    () => json({ data: { ...anonymous, unexpected: true }, warnings: [], errors: [] }),
    () => json(undefined, { status: 302 }),
    () => new Response("not-json", { headers: { "Content-Type": "text/html" } }),
    () => new Response(new Uint8Array([255]), { headers: { "Content-Type": "application/json" } }),
    () => new Response("x".repeat(16385), { headers: { "Content-Type": "application/json" } }),
  ])("rejects oversized, malformed or redirected response %# without exposing content", async (response) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response()));
    expect(await transport.request("session", guard, permit())).toEqual({ ok: false,
      failure: { code: "invalid_response", status: null, outcomeUncertain: false, diagnostic: expect.objectContaining({ reason: "invalid_response", operation: "session" }) } });
  });
  it.each(["session", "reportStrategy", "reportNews"] as const)("bounds a %s read that ignores AbortSignal, with no retry", async operation => {
    vi.useFakeTimers();
    const fetcher = vi.fn(() => new Promise<Response>(() => undefined)); vi.stubGlobal("fetch", fetcher);
    const result = transport.request(operation, guard, permit(), operation !== "session" ? { id: "report-0123456789ab" } : {});
    await vi.advanceTimersByTimeAsync(30_000);
    expect(await result).toMatchObject({ ok: false, failure: { code: "response_timeout", outcomeUncertain: false,
      diagnostic: { reason: "timeout", phase: "waiting_headers", operation, deadlineMs: 30_000 } } });
    expect(fetcher).toHaveBeenCalledTimes(1); expect(fetcher.mock.calls[0]).toBeDefined();
  });
  it("bounds a stalled streamed body and cancels its reader", async () => {
    vi.useFakeTimers(); const cancel = vi.fn();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new ReadableStream({ cancel }),
      { headers: { "Content-Type": "application/json" } })));
    const result = transport.request("session", guard, permit());
    await vi.advanceTimersByTimeAsync(30_000);
    expect(await result).toMatchObject({ ok: false }); expect(cancel).toHaveBeenCalledTimes(1);
  });
  it("enforces each mutation request byte budget before dispatch", async () => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    for (const operation of ["signIn", "rotate"] satisfies BffOperation[]) {
      await expect(transport.request(operation, guard, permit(), { body: { value: "界".repeat(1024) } })).rejects.toThrow();
    }
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("discards late response bytes when the epoch changes", async () => {
    let resolve!: (response: Response) => void; let current = true;
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((yes) => { resolve = yes; })));
    const result = transport.request("session", guard, { current: () => current });
    current = false; resolve(json());
    await expect(result).rejects.toHaveProperty("name", "AbortError");
  });
  it("returns exact saved bytes only after count, path, type and digest validation", async () => {
    vi.stubGlobal("crypto", webcrypto);
    const bytes = new TextEncoder().encode('{ "preserved": true }\n');
    const sha = await webcrypto.subtle.digest("SHA-256", bytes);
    const hash = Array.from(new Uint8Array(sha), (value) => value.toString(16).padStart(2, "0")).join("");
    const fetcher = vi.fn().mockImplementation(() => Promise.resolve(new Response(bytes, { headers: { "Content-Type": "application/json" } })));
    vi.stubGlobal("fetch", fetcher);
    const binding = { reportId: "report-0123456789ab", kind: "json" as const, downloadPath: "/api/v1/reports/report-0123456789ab/artifacts/json", byteCount: bytes.length, sha256: hash };
    const result = await transport.artifact(binding, permit());
    expect(result.ok && Array.from(result.data)).toEqual(Array.from(bytes));
    expect(fetcher.mock.calls[0][0]).toBe(binding.downloadPath);
    expect(await transport.artifact({ ...binding, sha256: "0".repeat(64) }, permit())).toMatchObject({ ok: false });
    expect(await transport.artifact({ ...binding, byteCount: bytes.length - 1 }, permit())).toMatchObject({ ok: false });
    await expect(transport.artifact({ ...binding, downloadPath: "/api/v1/reports/other/artifacts/json" }, permit())).rejects.toThrow();
  });
});

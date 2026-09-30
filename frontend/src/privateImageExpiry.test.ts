/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { privateImageExpiry } from "./privateImageExpiry";

const server = Date.parse("2026-09-30T08:00:00Z");
const bytes = new Uint8Array([255, 216, 255, 217]);
const headers = {
  Date: new Date(server).toUTCString(),
  "Content-Type": "image/jpeg", "Content-Length": "4", "X-Content-Type-Options": "nosniff",
  "X-GML-Image-Kind": "artwork", "X-GML-Image-Synthetic": "false",
  "X-GML-Image-Expires": "2026-09-30T09:00:00Z",
  "Cache-Control": "no-store", "CDN-Cache-Control": "no-store",
  "Cloudflare-CDN-Cache-Control": "no-store"
};
const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
const permit = { current: () => true, csrf: "c1.test." + "a".repeat(43) };
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it.each([-2000, -3_600_000, 3_600_000])("accepts a server-bounded hour when the local wall clock differs by %s ms", async skew => {
  vi.spyOn(Date, "now").mockReturnValue(server + skew);
  const fetcher = vi.fn().mockResolvedValue(new Response(bytes, { headers }));
  vi.stubGlobal("fetch", fetcher);
  const before = performance.now();
  const reply = await transport.presentation("report-0123456789ab", permit);
  expect(reply.ok).toBe(true);
  if (!reply.ok) throw new Error("Expected a valid private image.");
  expect(reply.data.expiresAt).toBe(headers["X-GML-Image-Expires"]);
  expect(reply.data.expiresMonotonic).toBeGreaterThanOrEqual(before + 3_599_000);
  expect(reply.data.expiresMonotonic).toBeLessThanOrEqual(performance.now() + 3_599_000);
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("discounts response delay and rejects a lease exhausted before display", () => {
  const clock = vi.spyOn(performance, "now").mockReturnValue(8000);
  const response = new Headers({ ...headers, "X-GML-Image-Expires": "2026-09-30T08:00:10Z" });
  expect(privateImageExpiry(response, 5000).expiresMonotonic).toBe(14000);
  clock.mockReturnValue(14000);
  expect(() => privateImageExpiry(response, 5000)).toThrow();
});

it.each([
  { date: null, expires: headers["X-GML-Image-Expires"] },
  { date: "invalid", expires: headers["X-GML-Image-Expires"] },
  { date: headers.Date, expires: "2026-09-30T08:00:00Z" },
  { date: headers.Date, expires: "2026-09-30T09:00:01Z" },
])("rejects missing, malformed, expired or overlong server time: %j", async value => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  const next = new Headers({ ...headers, "X-GML-Image-Expires": value.expires });
  if (value.date === null) next.delete("Date"); else next.set("Date", value.date);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(bytes, { headers: next })));
  expect(await transport.presentation("report-0123456789ab", permit)).toMatchObject({
    ok: false, failure: { code: "invalid_response", diagnostic: { check: "image_expiry" } }
  });
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";

const id = "report-0123456789ab";
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
afterEach(() => vi.unstubAllGlobals());

const cases = [
  { label: "direct origin", edge: "no-store", status: null, age: null, pass: true },
  { label: "documented Cloudflare transform", edge: null, status: "DYNAMIC", age: null, pass: true },
  { label: "missing unqualified edge header", edge: null, status: null, age: null, pass: false },
  { label: "edge cache hit", edge: null, status: "HIT", age: null, pass: false },
  { label: "edge miss is not no-store proof", edge: null, status: "MISS", age: null, pass: false },
  { label: "stale edge response", edge: null, status: "STALE", age: null, pass: false },
  { label: "cache age present", edge: null, status: "DYNAMIC", age: "0", pass: false },
  { label: "contradictory edge directive", edge: "public", status: "DYNAMIC", age: null, pass: false },
];
for (const use of ["pdf", "presentation"] as const) {
  it.each(cases)(`${use}: $label`, async ({ edge, status, age, pass }) => {
    const bytes = use === "pdf" ? new TextEncoder().encode("%PDF-1.7 bounded fixture") : new Uint8Array([255, 216, 255, 217]);
    const headers = new Headers({
      Date: new Date().toUTCString(),
      "Content-Type": use === "pdf" ? "application/pdf" : "image/jpeg",
      "Content-Length": String(bytes.length), "X-Content-Type-Options": "nosniff",
      "Content-Disposition": `attachment; filename="GameMarketLens-${id}.pdf"`,
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store",
      "X-GML-Image-Kind": "artwork", "X-GML-Image-Synthetic": "false",
      "X-GML-Image-Expires": new Date(Date.now() + 60000).toISOString().slice(0, 19) + "Z",
    });
    if (edge !== null) headers.set("Cloudflare-CDN-Cache-Control", edge);
    if (status !== null) headers.set("CF-Cache-Status", status);
    if (age !== null) headers.set("Age", age);
    const fetcher = vi.fn().mockResolvedValue(new Response(bytes, { headers }));
    vi.stubGlobal("fetch", fetcher);
    const result = await transport[use](id, permit());
    expect(result.ok).toBe(pass);
    expect(fetcher).toHaveBeenCalledTimes(1);
    if (result.ok) expect(Array.from(use === "pdf" ? result.data as Uint8Array : (result.data as { bytes: Uint8Array }).bytes)).toEqual(Array.from(bytes));
  });
}

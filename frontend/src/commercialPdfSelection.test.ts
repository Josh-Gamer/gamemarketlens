/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { commercialSelection, validCommercialSelection } from "./commercialSelection";
import { commercialGuard } from "./commercialWire";
import fixture from "./test/commercialReportFixture.json";

afterEach(() => vi.unstubAllGlobals());
const id = fixture.report_id;
const hash = fixture.original_sha256;
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const bytes = new TextEncoder().encode("%PDF-1.7 synthetic commercial binding");
const headers = { "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
  "Content-Disposition": `attachment; filename="GameMarketLens-${id}.pdf"`,
  "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store" };

it.each(["none", "commercial_target:" + "a".repeat(64),
  "commercial_target:" + "a".repeat(64) + ",commercial_comparisons:not_saved"])(
  "requires the same commercial phase selection on PDF release: %s", async revision => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(bytes, {
      headers: { ...headers, "X-GML-Commercial-Selection": revision } }))
      .mockResolvedValueOnce(new Response(bytes, { headers }))
      .mockResolvedValueOnce(new Response(bytes, { headers: { ...headers, "X-GML-Commercial-Selection": "changed" } }));
    vi.stubGlobal("fetch", fetcher);
    const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
    const download = () => transport.pdf(id, permit(), undefined, undefined, undefined, undefined, revision);
    expect((await download()).ok).toBe(true);
    expect((await download()).ok).toBe(false);
    expect((await download()).ok).toBe(false);
    for (const [path, init] of fetcher.mock.calls) {
      expect(path).toBe(`/api/v1/reports/${id}/pdf`);
      expect(init).toMatchObject({ method: "POST", body: "{}", cache: "no-store",
        headers: { "X-GML-Commercial-Selection": revision } });
    }
  });

it.each(["", "commercial_comparisons:not_saved", "commercial_target:invalid",
  "commercial_target:not_saved,commercial_target:not_saved", "NONE"])(
  "rejects malformed phase selection before dispatch: %s", async revision => {
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
    await expect(transport.pdf(id, permit(), undefined, undefined, undefined, undefined, revision)).rejects.toThrow();
    expect(fetcher).not.toHaveBeenCalled();
    expect(validCommercialSelection(revision)).toBe(false);
  });

it("derives seals from the saved projection without changing it", () => {
  const input: unknown = structuredClone(fixture);
  const before = JSON.stringify(input);
  if (!commercialGuard(id, hash)(input) || !input.commercial) throw Error("Fixture not valid");
  const selection = commercialSelection(input.commercial);
  expect(validCommercialSelection(selection)).toBe(true);
  expect(selection).toBe(input.commercial.phases.map(slot =>
    slot.phase + ":" + (slot.material?.saved_sha256 ?? "not_saved")).join(","));
  expect(commercialSelection(null)).toBe("none");
  expect(JSON.stringify(input)).toBe(before);
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";
import { reviewedOriginal, reviewedReadingGuard } from "./reviewedReading";
import { reportLanguageGuard } from "./reportLanguageVersions";
import type { ReportLanguageSelection } from "./reportLanguageSelection";
import { completedLanguage, languageOriginal, languageRevision } from "./test/reportLanguageVersionsFixture";

const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
const permit = { current: () => true, csrf: "c1.test." + "a".repeat(43) };
afterEach(() => vi.unstubAllGlobals());

it.each(["en", "zh-CN", "zh-TW"] as const)("pins %s reads, mutations and PDFs to finite selectors", async language => {
  const original = languageOriginal(), id = original.report.report_id, revision = languageRevision(1);
  const selection = { language, revision };
  const data = completedLanguage(language), guard = envelopeGuard(reportLanguageGuard(original, selection), HISTORY_ERRORS);
  const bytes = new TextEncoder().encode("%PDF-1.7 synthetic selected revision");
  const calls: [string, RequestInit][] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init: RequestInit) => {
    calls.push([String(input), init]);
    return String(input).includes("/pdf?") ? new Response(bytes, { headers: {
      "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
      "Content-Disposition": 'attachment; filename="GameMarketLens-' + id + '.pdf"',
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store"
    } }) : new Response(JSON.stringify({ data, errors: [], warnings: [] }), {
      headers: { "Content-Type": "application/json" }
    });
  }));
  expect((await transport.request("reportTranslation", guard, permit, { id, selection })).ok).toBe(true);
  expect((await transport.request("translateReport", guard, permit, {
    id, selection: { language }, body: { mode: "retranslate", prior_attempt: revision }
  })).ok).toBe(true);
  expect((await transport.pdf(id, permit, undefined, selection)).ok).toBe(true);
  expect(calls.map(([path]) => path)).toEqual([
    "/api/v1/reports/" + id + "/translation?language=" + language + "&revision=" + revision,
    "/api/v1/reports/" + id + "/translation?language=" + language,
    "/api/v1/reports/" + id + "/pdf?language=" + language + "&revision=" + revision
  ]);
  expect(calls.map(([, init]) => init.method)).toEqual(["GET", "POST", "POST"]);
  expect(calls[0][1].body).toBeUndefined();
  for (const [, init] of calls) expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(calls[1][1].headers).toHaveProperty("X-GMI-CSRF", permit.csrf);
  expect(calls[2][1].body).toBe("{}");
});

it.each([
  { language: "en&revision=bad" }, { language: "zh-cn" }, { language: "en", extra: "x" },
  { language: "en", revision: "00000000-0000-0000-0000-000000000000" },
  { language: "en", revision: "../session" },
  { language: "en", revision: languageRevision(1), before: languageRevision(2) }
])("rejects malformed selection before a request %#", async selection => {
  const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
  const original = languageOriginal(), id = original.report.report_id;
  const guard = envelopeGuard(reportLanguageGuard(original, { language: "en" }), HISTORY_ERRORS);
  await expect(transport.request("reportTranslation", guard, permit, {
    id, selection: selection as ReportLanguageSelection
  })).rejects.toThrow();
  await expect(transport.pdf(id, permit, undefined, selection as ReportLanguageSelection)).rejects.toThrow();
  expect(fetcher).not.toHaveBeenCalled();
});

it.each(["en", "zh-CN", "zh-TW"] as const)("checks that the downloaded PDF matches the %s reading", async language => {
  const original = languageOriginal(), id = original.report.report_id;
  const claim = original.report.report_claims.find(c => c.fact_ids.length)!;
  const paragraph = { unit_id: claim.claim_id, section: claim.section_id, text: "Source-backed reading",
    credit: "", supporting: claim.fact_ids, opposing: [] };
  const edition = { version: "reviewed-reading-v1", original_sha256: reviewedOriginal, language,
    edition_sha256: "a".repeat(64), review_sha256: "b".repeat(64), paragraphs: [paragraph] };
  const separate = { ...original, report: { ...original.report, report_id: "report-cb609f31f15f" } };
  const qualified = reviewedReadingGuard(separate, language);
  expect(qualified(edition)).toBe(false);
  const saved = { ...edition, original_sha256: "078cc973fa7916edea10be5e193a8ee18b33341fed4e3b18d3bc5f2a17f0973f" };
  expect(qualified(saved)).toBe(language === "zh-TW");
  expect(qualified({ ...saved, paragraphs: [{ ...paragraph, supporting: ["fact-ffffffffffff"] }] })).toBe(false);
  const guard = reviewedReadingGuard(original, language);
  expect(guard(edition)).toBe(true);
  const fields = { condition: "Only for the named player", validation_metric: "Reported experience",
    stop_condition: "Scope no longer matches", priority: "Normal" };
  expect(guard({ ...edition, paragraphs: [{ ...paragraph, ...fields }] })).toBe(true);
  expect(guard({ ...edition, paragraphs: [{ ...paragraph, ...fields, condition: 1 }] })).toBe(false);
  expect(guard({ ...edition, paragraphs: [{ ...paragraph, supporting: ["fact-ffffffffffff"] }] })).toBe(false);

  const bytes = new TextEncoder().encode("%PDF-1.7 synthetic reviewed report");
  let responseDigest = edition.edition_sha256;
  const fetcher = vi.fn(async (input: RequestInfo | URL, init: RequestInit) => {
    if (init.method === "GET") {
      expect(input).toBe("/api/v1/reports/" + id + "?reviewed=" + language);
      return new Response(JSON.stringify({ data: edition, errors: [], warnings: [] }), {
        headers: { "Content-Type": "application/json" }
      });
    }
    expect(input).toBe("/api/v1/reports/" + id + "/pdf?reviewed=" + language);
    return new Response(bytes, { headers: {
      "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
      "Content-Disposition": 'attachment; filename="GameMarketLens-' + id + '.pdf"',
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
      "X-GML-Reviewed-Edition": responseDigest
    } });
  });
  vi.stubGlobal("fetch", fetcher);
  expect((await transport.request("reviewedReading", envelopeGuard(guard, HISTORY_ERRORS), permit,
    { id, selection: { language } })).ok).toBe(true);
  const selection = { reviewed: language, digest: edition.edition_sha256 };
  expect((await transport.pdf(id, permit, undefined, selection)).ok).toBe(true);
  responseDigest = "c".repeat(64);
  expect((await transport.pdf(id, permit, undefined, selection)).ok).toBe(false);
});

it("allows history paging only on a translation read", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response("{}", { headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fetcher);
  const original = languageOriginal(), id = original.report.report_id;
  const selection = { language: "en" as const, before: languageRevision(1) };
  const guard = envelopeGuard(reportLanguageGuard(original, selection), HISTORY_ERRORS);
  await transport.request("reportTranslation", guard, permit, { id, selection });
  expect(fetcher.mock.calls[0][0]).toBe("/api/v1/reports/" + id + "/translation?language=en&before=" + selection.before);
  await expect(transport.request("translateReport", guard, permit, { id, selection })).rejects.toThrow();
  await expect(transport.request("detail", guard, permit, { id, selection: { language: "en" } })).rejects.toThrow();
  await expect(transport.pdf(id, permit, undefined, selection)).rejects.toThrow();
  expect(fetcher).toHaveBeenCalledTimes(1);
});

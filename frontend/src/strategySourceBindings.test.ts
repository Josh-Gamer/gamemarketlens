import { expect, it } from "vitest";
import { isStrategyPresentation } from "./strategyWire";
import type { SemanticPresentationV5 } from "./competitionWire";
import { analysisReadingNotes } from "./presentation/ReportReadingNotes";
import type { ReaderSourceBinding } from "./strategySourceBindings";
import source from "./test/semantic-reader.json";
import exclusions from "./test/semantic-reader-exclusions.json";

function fixture(): SemanticPresentationV5 {
  const input: unknown = { ...structuredClone(source.partial), version: "strategy-reader-v5",
    exclusions: structuredClone(exclusions.partial), source_bindings: [] };
  if (!isStrategyPresentation(input) || input.version !== "strategy-reader-v5")
    throw new Error("Invalid base reader fixture");
  const value = input, original = value.evidence[0];
  const specs = [
    { family: "steam_news", evidence_id: "e-news-" + "a".repeat(24), source_id: "s-news-123",
      source_url: "https://store.steampowered.com/news/app/123/view/1", locator: "/item/excerpt",
      section: "recent_developments", nature: "testimony" },
    { family: "official_web", evidence_id: "e-web-" + "b".repeat(24), source_id: "s-web-" + "d".repeat(24),
      source_url: "https://example.com/update", locator: "/pages/0/excerpt",
      section: "recent_developments", nature: "testimony" },
    { family: "gamalytic", evidence_id: "e-gamalytic-" + "c".repeat(24), source_id: "s-gamalytic-123",
      source_url: "https://api.gamalytic.com/game/123", locator: "/description",
      section: "product_positioning", nature: "source_fact" },
  ] as const;
  for (const { family, ...spec } of specs) {
    const row = { ...original, ...spec, reading_extent: "bounded_excerpt" as const,
      original_sha256: "e".repeat(64), content_sha256: "f".repeat(64) };
    value.evidence.push(row);
    const { evidence_id, subject_id, source_id, source_url, locator, retrieved_at, original_sha256, content_sha256 } = row;
    value.source_bindings.push({ family, evidence_id, subject_id, source_id, source_url, locator,
      retrieved_at, original_sha256, content_sha256 });
  }
  if (!isStrategyPresentation(value)) throw new Error("Invalid C reader fixture");
  return value;
}
it("accepts independent C snapshots without changing original hashes or exclusion semantics", () => {
  const value = fixture();
  expect(isStrategyPresentation(source.partial)).toBe(true);
  expect(value.evidence.slice(0, source.partial.evidence.length)).toEqual(source.partial.evidence);
  expect(analysisReadingNotes(value, "zh-CN")).toEqual(analysisReadingNotes({ ...value,
    version: "strategy-reader-v4" }, "zh-CN"));
});
it.each(["subject_id", "source_id", "source_url", "locator", "retrieved_at", "original_sha256", "content_sha256"] as const)(
  "rejects a changed %s binding", field => {
    const value = fixture();
    value.source_bindings[0][field] = field.endsWith("sha256") ? "0".repeat(64) :
      field === "retrieved_at" ? "2026-10-05T17:00:00Z" : "other";
    expect(isStrategyPresentation(value)).toBe(false);
  });
it.each(["missing", "duplicate", "extra", "old-version", "permission", "family", "base-hash", "base-override", "future"])(
  "rejects %s without relaxing the retained evidence boundary", kind => {
    const value = fixture();
    if (kind === "missing") value.source_bindings.pop();
    if (kind === "duplicate") value.source_bindings.push(value.source_bindings[0]);
    if (kind === "extra") value.source_bindings.push({ ...value.source_bindings[0], evidence_id: "unknown" });
    if (kind === "old-version") Object.assign(value, { version: "strategy-reader-v4" });
    if (kind === "permission") value.evidence.at(-1)!.pdf_allowed = false;
    if (kind === "family") value.source_bindings[0].family = "gamalytic";
    if (kind === "base-hash") value.evidence[0].original_sha256 = "9".repeat(64);
    if (kind === "base-override") value.source_bindings.push({ ...value.source_bindings[0],
      ...Object.fromEntries(Object.keys(value.source_bindings[0]).filter(k => k !== "family")
        .map(k => [k, value.evidence[0][k as keyof typeof value.evidence[0]]])) } as ReaderSourceBinding);
    if (kind === "future") {
      value.evidence.at(-1)!.retrieved_at = "2027-01-01T00:00:00Z";
      value.source_bindings.at(-1)!.retrieved_at = "2027-01-01T00:00:00Z";
    }
    expect(isStrategyPresentation(value)).toBe(false);
  });

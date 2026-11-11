import { expect, it } from "vitest";
import { pdfDownloadName, validPdfDisposition } from "./downloadName";

const id = "report-9b5ece12c1ff";
const generated = "2026-10-01T01:19:27.933024Z";
const fallback = `attachment; filename="GameMarketLens-${id}.pdf"`;
const disposition = (name: string) => fallback + "; filename*=UTF-8''" + encodeURIComponent(name);

it.each([
  ["007 First Light", "007 First Light"],
  ["黑神话：悟空", "黑神话悟空"],
  ["黑神話：悟空", "黑神話悟空"],
  ["  A   game  ", "A game"],
  ['../A\\B:<C>|D?*\r\n', "ABCD"],
  ["\u202eGame\u0000", "Game"],
  [". - ", "Untitled"],
  ["ＡＢＣ", "ABC"],
  ["遊".repeat(80), "遊".repeat(64)],
  ["😀".repeat(80), "😀".repeat(64)],
])("keeps a portable title for %s", (title, expected) => {
  const name = `GameMarketLens-${expected}-English-2026-10-01.pdf`;
  expect(pdfDownloadName(title, generated)).toBe(name);
  expect(validPdfDisposition(disposition(name), id)).toBe(true);
});

it("accepts the old deployed header during a staged rollout", () => {
  expect(validPdfDisposition(fallback, id)).toBe(true);
});

it.each([
  null,
  fallback + "; filename*=UTF-8''%ZZ",
  disposition("GameMarketLens-../escape-" + id + ".pdf"),
  disposition("GameMarketLens-\r\nheader-" + id + ".pdf"),
  disposition("GameMarketLens-title-report-aaaaaaaaaaaa.pdf"),
  disposition("GameMarketLens-" + "a".repeat(65) + "-" + id + ".pdf"),
  disposition("GameMarketLens-valid-" + id + ".pdf") + "; extra=bad",
])("rejects malformed or unsafe server names", (value) => {
  expect(validPdfDisposition(value, id)).toBe(false);
});

it("uses the actual edition and UTC generation date", () => {
  const original = "GameMarketLens-Game-Original-2026-10-01.pdf";
  expect(pdfDownloadName("Game", generated, "original")).toBe(original);
  expect(validPdfDisposition(disposition(original), id)).toBe(true);
  expect(pdfDownloadName("Game", "2026-10-01T00:30:00+02:00")).toBe("GameMarketLens-Game-English-2026-09-30.pdf");
  expect(pdfDownloadName("悟空", generated, "zh-CN")).toBe("GameMarketLens-悟空-简体中文-2026-10-01.pdf");
  expect(pdfDownloadName("悟空", generated, "zh-TW")).toBe("GameMarketLens-悟空-繁體中文-2026-10-01.pdf");
  expect(validPdfDisposition(disposition(pdfDownloadName("悟空", generated, "zh-TW")), id)).toBe(true);
  expect(validPdfDisposition(disposition(`GameMarketLens-Game-${id}.pdf`), id)).toBe(true);
});

it.each(["invalid", "2026-10-01", "2026-02-31T00:00:00Z"])("rejects invalid generation date %s", stamp => {
  expect(() => pdfDownloadName("Game", stamp)).toThrow();
});

it("rejects an invalid day or language in a dated response", () => {
  expect(validPdfDisposition(disposition("GameMarketLens-Game-English-2026-02-31.pdf"), id)).toBe(false);
  expect(validPdfDisposition(disposition("GameMarketLens-Game-Français-2026-10-01.pdf"), id)).toBe(false);
  expect(validPdfDisposition(disposition("GameMarketLens-Game-English-2026-10-01.pdf"), "report-aaaaaaaaaaaa")).toBe(false);
});

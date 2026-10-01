import { expect, it } from "vitest";
import { pdfDownloadName, validPdfDisposition } from "./downloadName";

const id = "report-9b5ece12c1ff";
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
  const name = `GameMarketLens-${expected}-${id}.pdf`;
  expect(pdfDownloadName(title, id)).toBe(name);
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

it("refuses a noncanonical report identifier", () => {
  expect(() => pdfDownloadName("Game", "../x")).toThrow();
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { StrategySection } from "./StrategyReader";
import { isStrategyPresentation } from "./strategyWire";
import type { SemanticPresentationV4 } from "./competitionWire";
import { analysisReadingNotes } from "./presentation/ReportReadingNotes";
import source from "./test/semantic-reader.json";
import exclusions from "./test/semantic-reader-exclusions.json";

function fixture(name: keyof typeof source): SemanticPresentationV4 {
  const value: unknown = { ...structuredClone(source[name]), version: "strategy-reader-v4",
    exclusions: structuredClone(exclusions[name]) };
  if (!isStrategyPresentation(value) || value.version !== "strategy-reader-v4")
    throw new Error("Invalid current backend projection");
  return value;
}
it.each(["complete", "partial", "no_findings"] as const)("accepts exact backend %s metadata alongside the historical projection", name => {
  expect(isStrategyPresentation(source[name])).toBe(true);
  expect(fixture(name).excluded_findings).toBe(exclusions[name].length);
});
it.each([
  ["unknown version", (v: any) => { v.version = "strategy-reader-v5"; }],
  ["missing metadata", (v: any) => { delete v.exclusions; }],
  ["missing known omission", (v: any) => { v.exclusions = []; }],
  ["wrong count", (v: any) => { v.excluded_findings = 0; }],
  ["false completion", (v: any) => { v.partial = false; }],
  ["duplicate omission", (v: any) => { v.exclusions.push(v.exclusions[0]); }],
  ["accepted finding marked omitted", (v: any) => { v.exclusions[0].unit_id = v.findings[0].finding.finding_id; }],
  ["unknown chapter", (v: any) => { v.exclusions[0].section = "invented"; }],
  ["raw rejected text", (v: any) => { v.exclusions[0].text = "Private rejected output"; }],
  ["unknown reason", (v: any) => { v.exclusions[0].reason = "invented"; }],
  ["summary counted as finding", (v: any) => { v.exclusions[0].reason = "summary_reference_invalid"; }],
  ["review notes with a finding identity", (v: any) => { v.exclusions[0].kind = "review_notes"; }],
])("rejects %s without weakening evidence protections", (_name, mutate) => {
  const value = fixture("partial"); mutate(value);
  expect(isStrategyPresentation(value)).toBe(false);
});
it.each([
  ["en", "Pricing and promotions", "specific explanation was not retained", "View explanation"],
  ["zh-CN", "价格与促销", "未保留具体审查解释", "查看说明"],
  ["zh-TW", "價格與促銷", "未保留具體審查解釋", "查看說明"],
] as const)("shows saved chapter and accurate reason in %s without new calls", (language, chapter, reason, action) => {
  const value = fixture("partial"), before = JSON.stringify(value), network = vi.fn();
  vi.stubGlobal("fetch", network);
  render(<StrategySection value={value} language={language} prefix="omissions"
    section="executive_summary" onInspect={vi.fn()} />);
  fireEvent.click(screen.getByText(action));
  expect(screen.getByText(chapter)).toBeVisible();
  expect(screen.getByText(reason, { exact: false })).toBeVisible();
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});
it("keeps unknown chapters explicit and does not count missing summary/review notes as findings", () => {
  const value = fixture("partial");
  value.exclusions[0].section = null;
  value.exclusions[0].reason = "numeric_wording_invalid";
  value.exclusions.push(
    { kind: "summary", unit_id: "summary-unavailable", section: "executive_summary", reason: "summary_reference_invalid" },
    { kind: "review_notes", unit_id: null, section: null, reason: "review_limitations_invalid" },
  );
  expect(isStrategyPresentation(value)).toBe(true);
  const notes = analysisReadingNotes(value, "en");
  expect(notes.map(note => note.summary)).toEqual([
    "1 analysis finding was not included.", "1 summary item was not included.", "Overall review notes were not included.",
  ]);
  expect(notes[0].sections).toEqual(["Chapter not retained in the saved record"]);
  expect(value.excluded_findings).toBe(1);
});
it("leaves old missing detail unknown and complete reports free of omission notices", () => {
  expect(analysisReadingNotes(fixture("complete"), "en")).toEqual([]);
  expect(isStrategyPresentation(source.partial)).toBe(true);
  if (!isStrategyPresentation(source.partial)) throw new Error("Invalid old fixture");
  expect(analysisReadingNotes(source.partial, "en")[0].explanation).toContain("does not give their chapters");
});

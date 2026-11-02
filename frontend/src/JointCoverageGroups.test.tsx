/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { JointReportResult } from "./JointReportResult";
import { coverageGroups } from "./presentation/JointCoverageGroups";
import { jointFixture } from "./test/jointFixture";
import { isStrategyPresentation } from "./strategyWire";
import strategy from "./test/strategy-http.json";

const note = "No usable review sample was retained. This does not mean players have no concerns.";
const keys = ["strengths", "weaknesses_and_player_pain_points", "player_feedback_themes"];
function sample() {
  const value = jointFixture();
  value.report.structured_facts = value.report.structured_facts.filter(f => f.kind !== "player_text");
  for (const section of value.report.sections) if (keys.includes(section.section_id)) {
    Object.assign(section, { status: "not_collected", summary: null, limitation: note,
      claim_ids: [], fact_ids: [], source_ids: [] });
  }
  return value;
}

it("shares one saved reason while preserving every topic, TOC focus and original bytes", () => {
  const value = sample(), before = JSON.stringify(value);
  vi.stubGlobal("fetch", vi.fn(() => Promise.reject(Error("Unexpected network"))));
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  render(<JointReportResult value={value} enabled={false} />);
  const group = screen.getByRole("region", { name: "Topics without report findings" });
  expect(within(group).getAllByText(note, { exact: false })).toHaveLength(1);
  const contents = screen.getByRole("navigation", { name: "Joint report contents" });
  expect(within(contents).getAllByRole("link")).toHaveLength(14);
  for (const key of keys) {
    const section = value.report.sections.find(s => s.section_id === key)!;
    fireEvent.click(within(contents).getByRole("link", { name: section.title }));
    const target = screen.getByRole("region", { name: section.title });
    expect(target).toHaveFocus();
    expect(target).toHaveAccessibleDescription(expect.stringContaining(note));
    expect(vi.mocked(HTMLElement.prototype.scrollIntoView).mock.contexts.at(-1)).toBe(group);
    expect(vi.mocked(HTMLElement.prototype.scrollIntoView)).toHaveBeenLastCalledWith({
      block: "start", behavior: "instant",
    });
  }
  fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
  fireEvent.click(screen.getByText("Saved limitations and next checks", { selector: "summary" }));
  for (const key of keys) {
    const section = value.report.sections.find(s => s.section_id === key)!;
    expect(within(screen.getByRole("region", { name: "Saved note: " + section.title })).getByText(note)).toBeVisible();
  }
  expect(JSON.stringify(value)).toBe(before);
  expect(fetch).not.toHaveBeenCalled();
});

it.each(["status", "reason", "claim", "fact", "source", "summary"] as const)(
  "does not hide a distinct %s or merge across it", change => {
    const value = sample(), middle = value.report.sections.find(s => s.section_id === keys[1])!;
    if (change === "status") middle.status = "insufficient_evidence";
    if (change === "reason") middle.limitation = "Different saved reason.";
    if (change === "claim") middle.claim_ids = ["retained-claim"];
    if (change === "fact") middle.fact_ids = ["retained-fact"];
    if (change === "source") middle.source_ids = ["retained-source"];
    if (change === "summary") middle.summary = "An existing observation.";
    expect(coverageGroups(value, value.report.sections, null, true).size).toBe(0);
  });

it("keeps unknown reads, strategic findings and figures separate", () => {
  const value = sample();
  expect(coverageGroups(value, value.report.sections, null, false).size).toBe(0);
  const analysis = structuredClone(strategy.data.analysis);
  if (!isStrategyPresentation(analysis)) throw Error("Invalid fixture");
  analysis.findings[0].finding.section = "weaknesses_and_player_pain_points";
  expect(coverageGroups(value, value.report.sections, analysis, true).has(keys[1])).toBe(false);
  analysis.findings = [];
  analysis.figures[0].section = "weaknesses_and_player_pain_points";
  expect(coverageGroups(value, value.report.sections, analysis, true).size).toBe(0);
});

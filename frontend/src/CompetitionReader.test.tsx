/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { StrategyEvidence, StrategySection } from "./StrategyReader";
import { isStrategyPresentation } from "./strategyWire";
import { historyFigure, type CompetitionPresentation } from "./competitionWire";
import receipt from "./test/competition-reader.json";

function fixture(): CompetitionPresentation {
  const copy: unknown = structuredClone(receipt);
  if (!isStrategyPresentation(copy) || copy.version !== "strategy-reader-v2")
    throw new Error("Invalid competition projection from the backend");
  return copy;
}

it("preserves the backend scientific Decimal wire format without rounding to zero", () => {
  const chart = fixture().history_figures[0];
  chart.points = [{ ...chart.points[0], value: "1E-12", y: 0, annotate: true }];
  chart.axis_max = "0.01";
  chart.observed_minimum = "1E-12";
  chart.observed_maximum = "0.000000000001";
  chart.missing_count = 0;
  expect(historyFigure(chart)).toBe(true);
  chart.points[0].value = "0";
  expect(historyFigure(chart)).toBe(false);
  for (const unsafe of ["NaN", "Infinity", "1E+99", "1E-99", "0E+99"]) {
    expect(historyFigure({ ...chart, axis_max: unsafe })).toBe(false);
  }
});

it("accepts the backend B projection without inventing saved competitor reports", () => {
  const value = fixture();
  expect(value.scope.subjects).toHaveLength(3);
  expect(value.scope.subjects[1]).not.toHaveProperty("original_report_id");
  expect(value.history_figures).toHaveLength(1);
  expect(value.conflicts).toHaveLength(1);
  expect(value.discovery?.decisions.some(row => row.role === null)).toBe(true);
});

it.each([
  ["unknown version", (v: any) => { v.version = "strategy-reader-v3"; }],
  ["silent extension", (v: any) => { v.omitted_history = true; }],
  ["invented saved report", (v: any) => { v.scope.subjects[1].original_report_id = "report-000000000000"; }],
  ["duplicate subject", (v: any) => { v.scope.subjects.push(v.scope.subjects[1]); }],
  ["wrong role", (v: any) => { v.scope.subjects[1].role = "target"; }],
  ["false coordinates", (v: any) => { v.history_figures[0].points[0].x += 1; }],
  ["missing filled with zero", (v: any) => { v.history_figures[0].points.find((p: any) => p.value === null).y = 0; }],
  ["duplicate observation", (v: any) => { v.history_figures[0].points[1] = v.history_figures[0].points[0]; }],
  ["invented extreme", (v: any) => { v.history_figures[0].observed_maximum = "999"; }],
  ["wrong history hash", (v: any) => { v.history_figures[0].snapshot_sha256 = "0".repeat(64); }],
  ["future history", (v: any) => { v.history_figures[0].window_end = "2099-01-01T00:00:00Z"; }],
  ["wrong history subject", (v: any) => { v.history_figures[0].subject_id = "absent"; }],
  ["false missing count", (v: any) => { v.history_figures[0].missing_count = 0; }],
  ["baseline in window", (v: any) => { v.history_figures[0].baseline_observed_at = v.history_figures[0].window_start; }],
  ["unsafe candidate URL", (v: any) => { v.discovery.candidates[0].url = "javascript:alert(1)"; }],
  ["missing decision", (v: any) => { v.discovery.decisions.pop(); }],
  ["wrong discovered count", (v: any) => { v.discovery.received_count++; }],
  ["wrong discovery identity", (v: any) => { v.scope.subjects[1].discovery_sha256 = "0".repeat(64); }],
  ["wrong profile hash", (v: any) => { v.discovery.assessments[0].source_sha256 = "0".repeat(64); }],
  ["future assessment", (v: any) => { v.discovery.assessments[0].retrieved_at = "2099-01-01T00:00:00Z"; }],
  ["false price conflict", (v: any) => { v.conflicts[0].history_value = v.conflicts[0].quote_value; }],
  ["wrong conflict row", (v: any) => { v.conflicts[0].history_locator = "/events/511"; }],
  ["wrong conflict instant", (v: any) => { v.conflicts[0].observed_at = "2026-10-05T18:00:00.000001Z"; }],
  ["duplicate conflict evidence", (v: any) => { v.conflicts[0].evidence_ids[1] = v.conflicts[0].evidence_ids[0]; }],
])("rejects %s", (_name, mutate) => {
  const value = structuredClone(receipt);
  mutate(value);
  expect(isStrategyPresentation(value)).toBe(false);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("renders complete %s data without requests or rewriting sources", language => {
  const value = fixture(), before = JSON.stringify(value), inspect = vi.fn(), navigate = vi.fn();
  const network = vi.fn(); vi.stubGlobal("fetch", network);
  const { container } = render(<>
    <StrategySection value={value} language={language} prefix="b" section="competitor_comparison" onInspect={inspect} />
    <StrategySection value={value} language={language} prefix="b" section="pricing_and_promotions" onInspect={inspect} />
    <StrategyEvidence value={value} language={language} prefix="b" onNavigate={navigate} />
  </>);
  const circles = [...container.querySelectorAll("circle[data-x]")];
  const points = value.history_figures[0].points.filter(p => p.y !== null);
  expect(circles).toHaveLength(points.length);
  circles.forEach((node, i) => {
    expect(node).toHaveAttribute("cx", String(20 + points[i].x * .96));
    expect(node).toHaveAttribute("cy", String(240 - points[i].y! * .22));
  });
  // The accessible table keeps the source row even when no point can be drawn.
  const summary = { en: "All observations and method", "zh-CN": "全部观察值与方法", "zh-TW": "全部觀察值與方法" }[language];
  fireEvent.click(screen.getByText(summary, { exact: false }));
  const caption = { en: "Retained price-change observations", "zh-CN": "保留的价格变化观察", "zh-TW": "保留的價格變化觀察" }[language];
  const rows = within(screen.getByRole("table", { name: caption, hidden: true })).getAllByRole("row", { hidden: true });
  expect(rows).toHaveLength(value.history_figures[0].points.length + 1);
  value.history_figures[0].points.forEach((point, i) => {
    expect(rows[i + 1]).toHaveTextContent(point.locator);
    expect(rows[i + 1]).toHaveTextContent(point.value ?? (language === "en" ? "Unknown" : "未知"));
  });
  const candidateTitle = { en: "Candidate decisions and source basis", "zh-CN": "候选去留与来源依据", "zh-TW": "候選去留與來源依據" }[language];
  expect(screen.getByRole("heading", { name: candidateTitle })).toBeVisible();
  for (const decision of value.discovery!.decisions) {
    expect(container).toHaveTextContent(decision.reason);
  }
  const inspectName = { en: "Inspect candidate decisions and source basis", "zh-CN": "查看候选去留与来源依据", "zh-TW": "查看候選去留與來源依據" }[language];
  fireEvent.click(screen.getByRole("button", { name: inspectName }));
  expect(inspect).toHaveBeenCalledWith("competition-discovery");
  const historyName = { en: "Return to price history", "zh-CN": "返回价格历史", "zh-TW": "返回價格歷史" }[language];
  fireEvent.click(screen.getByRole("button", { name: new RegExp(historyName) }));
  expect(navigate).toHaveBeenCalledWith("pricing_and_promotions");
  const returnName = { en: "Return to comparison scope", "zh-CN": "返回比较范围", "zh-TW": "返回比較範圍" }[language];
  fireEvent.click(screen.getAllByRole("button", { name: returnName })[0]);
  expect(navigate).toHaveBeenCalledWith("competitor_comparison");
  expect(container).toHaveTextContent(value.conflicts[0].quote_value + " USD");
  expect(container).toHaveTextContent(value.conflicts[0].history_value + " USD");
  expect(container.querySelector("form")).toBeNull();
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

it("retains an explicit unavailable-candidate explanation", () => {
  const value = fixture(); value.discovery = null;
  expect(isStrategyPresentation(value)).toBe(true);
  render(<StrategyEvidence value={value} language="en" prefix="b" onNavigate={vi.fn()} />);
  expect(screen.getByText("Discovery evidence is not available for display.")).toBeVisible();
});

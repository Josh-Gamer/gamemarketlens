/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { StrategySection, StrategyEvidence } from "./StrategyReader";
import { criticMetricText } from "./strategyReaderText";
import { isStrategyPresentation } from "./strategyWire";
import source from "./test/competition-reader.json";
import strategy from "./test/strategy-http.json";

it("rounds only known critic aggregates in analysis, retaining unrelated numbers", () => {
  const text = "平均89.45945945945945/100，推荐97.26027397260275%。 USD 7.49123; ID-89.45945945945945";
  const numbers = ["89.45945945945945", "97.26027397260275"];
  expect(criticMetricText(text, numbers)).toBe("平均89.46/100，推荐97.26%。 USD 7.49123; ID-89.45945945945945");
  expect(criticMetricText(text, [])).toBe(text);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("keeps the %s summary brief and every qualification reachable", language => {
  const value = structuredClone(strategy.data.analysis);
  if (!isStrategyPresentation(value)) throw new Error("Invalid saved fixture");
  const onNavigate = vi.fn(), onInspect = vi.fn();
  const field = language === "en" ? "en" : language === "zh-CN" ? "zh_cn" : "zh_tw";
  const row = value.findings.find(r => r.finding.condition)!;
  value.executive_finding_ids = [row.finding.finding_id];
  const expected = JSON.stringify(value);
  const view = render(<StrategySection value={value} language={language} prefix="test"
    section="executive_summary" onInspect={onInspect} onNavigate={onNavigate} />);
  expect(screen.getByText(row.finding.text[field])).toBeVisible();
  expect(screen.getByText(row.finding.text[field]).tagName).toBe("P");
  const priorityLabel = language === "en" ? "AI-suggested priority (not a ranking)" :
    language === "zh-CN" ? "AI 建议优先级（非事项排序）" : "AI 建議優先級（非事項排序）";
  expect(screen.queryByText(priorityLabel)).not.toBeInTheDocument();
  expect(screen.getByText(row.finding.condition![field])).toBeVisible();
  expect(screen.getByText(row.finding.limitations[field], {exact:false})).toBeVisible();
  expect(screen.queryByText(row.finding.rationale[field])).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("link"));
  expect(onNavigate).toHaveBeenCalledWith(row.finding.section);
  view.rerender(<StrategySection value={value} language={language} prefix="test"
    section={row.finding.section} onInspect={onInspect} />);
  expect(screen.getByText(row.finding.rationale[field])).toBeVisible();
  expect(screen.getByText(row.finding.validation_metric![field])).toBeVisible();
  expect(screen.getByText(row.finding.stop_condition![field])).toBeVisible();
  expect(screen.getByText(priorityLabel)).toBeVisible();
  const finding = screen.getByText(row.finding.text[field]).closest("article")!;
  const id = row.finding.supports[0], number = value.evidence.findIndex(e => e.evidence_id === id) + 1;
  fireEvent.click(within(finding).getByRole("button", {name:"[" + number + "]"}));
  expect(onInspect).toHaveBeenCalledWith(id);
  const review = finding.querySelector("details")!;
  expect(review).not.toHaveAttribute("open");
  fireEvent.click(review.querySelector("summary")!);
  expect(review).toHaveTextContent(row.review.reason[field]);
  view.rerender(<StrategyEvidence value={value} language={language} prefix="test" onNavigate={onNavigate} />);
  const evidence = view.container.querySelector('[id="test-strategy-' + id + '"]')!;
  expect(evidence.querySelector("h4")).toHaveTextContent("[" + number + "]");
  expect(evidence).toHaveTextContent(value.evidence[number-1].statement);
  expect(evidence.querySelector("details")).toHaveTextContent(id);
  expect(JSON.stringify(value)).toBe(expected);
});

it("draws only adjacent observed price segments and labels both axes", () => {
  const value = structuredClone(source);
  if (!isStrategyPresentation(value) || value.version !== "strategy-reader-v2") throw new Error("Invalid saved fixture");
  const before = JSON.stringify(value);
  const view = render(<StrategySection value={value} language="en" prefix="test"
    section="pricing_and_promotions" onInspect={vi.fn()} />);
  const points = value.history_figures[0].points;
  const segments = [...view.container.querySelectorAll("line[data-price-segment]")];
  const adjacent = points.slice(1).map((point, i) => [points[i], point])
    .filter(([a,b]) => a.y !== null && b.y !== null);
  expect(segments).toHaveLength(adjacent.length);
  segments.forEach((line, i) => {
    expect(line).toHaveAttribute("x1", String(20 + adjacent[i][0].x * .96));
    expect(line).toHaveAttribute("y2", String(240 - adjacent[i][1].y! * .22));
  });
  expect(screen.getByText("Price (USD)")).toBeVisible();
  expect(screen.getByText("Time (UTC)")).toBeVisible();
  expect(screen.getByRole("img", {name:/exact values/})).toBeVisible();
  expect(JSON.stringify(value)).toBe(before);
});

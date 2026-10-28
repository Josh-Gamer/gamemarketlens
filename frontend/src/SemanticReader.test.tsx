/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { StrategyEvidence, StrategySection } from "./StrategyReader";
import { isStrategyPresentation } from "./strategyWire";
import type { SemanticPresentation } from "./competitionWire";
import source from "./test/semantic-reader.json";

function fixture(name: keyof typeof source): SemanticPresentation {
  const value: unknown = structuredClone(source[name]);
  if (!isStrategyPresentation(value) || value.version !== "strategy-reader-v3")
    throw new Error("Invalid semantic projection from the backend");
  return value;
}

it("keeps compact prose with complete localized numeric context only in the new protocol", () => {
  const value = fixture("complete"), row = value.findings[0];
  expect(row.finding.text.en).toContain("observations: 4");
  expect(row.finding.text.zh_cn).not.toContain("2026年");
  const context = row.numeric_context[0].wording;
  expect(context.zh_cn.indexOf("2026年")).toBeLessThan(context.zh_cn.indexOf("观测数 4"));
  const historical = { ...value, version: "strategy-reader-v2" };
  Reflect.deleteProperty(historical, "partial");
  for (const item of historical.findings) {
    item.finding.text = context;
    Reflect.deleteProperty(item, "numeric_context");
  }
  expect(isStrategyPresentation(historical)).toBe(false);
});

it.each([
  ["unknown version", (v: any) => { v.version = "strategy-reader-v5"; }],
  ["missing completion state", (v: any) => { delete v.partial; }],
  ["false completion", (v: any) => { v.partial = false; }],
  ["missing numeric context", (v: any) => { delete v.findings[0].numeric_context; }],
  ["unbound context", (v: any) => { v.findings[0].numeric_context[0].evidence_id = "absent"; }],
  ["duplicate context", (v: any) => { v.findings[0].numeric_context.push(v.findings[0].numeric_context[0]); }],
  ["private proof", (v: any) => { v.findings[0].finding.text.proof = {}; }],
  ["unrendered marker", (v: any) => { v.findings[0].finding.text.en += " [[N:unbound]]"; }],
  ["unrendered subject name", (v: any) => { v.findings[0].finding.text.en += " [[S:unbound]]"; }],
  ["unrelated evidence", (v: any) => { v.findings[0].finding.supports = ["absent"]; }],
  ["unreviewed finding", (v: any) => { v.findings[0].review.finding_id = "absent"; }],
  ["unavailable summary", (v: any) => { v.executive_finding_ids = ["absent"]; }],
  ["permission expansion", (v: any) => { v.evidence[0].web_allowed = false; }],
  ["changed source identity", (v: any) => { v.scope.subjects[0].original_sha256 = "f".repeat(64); }],
])("rejects %s without weakening graph or permission checks", (_name, mutate) => {
  const value = structuredClone(source.partial);
  mutate(value);
  expect(isStrategyPresentation(value)).toBe(false);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("reads partial %s analysis with navigable evidence and no new calls", language => {
  const value = fixture("partial"), inspect = vi.fn(), navigate = vi.fn();
  const network = vi.fn(); vi.stubGlobal("fetch", network);
  const before = JSON.stringify(value);
  const field = language === "en" ? "en" : language === "zh-CN" ? "zh_cn" : "zh_tw";
  const row = value.findings[0], notices = {
    en: "The report is ready to read with the notes below.", "zh-CN": "可以阅读报告，请留意以下说明。", "zh-TW": "可以閱讀報告，請留意以下說明。",
  };
  const view = render(<StrategySection value={value} language={language} prefix="semantic"
    section="executive_summary" onInspect={inspect} onNavigate={navigate} />);
  expect(screen.getByText(notices[language], { exact: false })).toBeVisible();
  expect(screen.getByText(row.finding.text[field])).toBeVisible();
  view.rerender(<StrategySection value={value} language={language} prefix="semantic"
    section={row.finding.section} onInspect={inspect} />);
  const id = row.finding.supports[0], number = value.evidence.findIndex(e => e.evidence_id === id) + 1;
  const finding = screen.getByText(row.finding.text[field]).closest("article")!;
  const citations = within(finding).getAllByRole("button", { name: "[" + number + "]" })
    .filter(button => !button.closest("details"));
  expect(citations).toHaveLength(1);
  fireEvent.click(citations[0]);
  expect(inspect).toHaveBeenCalledWith(id);
  view.rerender(<StrategyEvidence value={value} language={language} prefix="semantic" onNavigate={navigate} />);
  expect(view.container.querySelector('[id="semantic-strategy-' + id + '"]')).toHaveTextContent(value.evidence[number - 1].statement);
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

it("keeps the partial notice and saved charts when no analysis finding survives", () => {
  const value = fixture("no_findings");
  expect(value.findings).toHaveLength(0);
  const view = render(<StrategySection value={value} language="en" prefix="semantic"
    section="executive_summary" onInspect={vi.fn()} />);
  expect(screen.getByText("The report is ready to read with the notes below.")).toBeVisible();
  view.rerender(<StrategySection value={value} language="en" prefix="semantic"
    section="pricing_and_promotions" onInspect={vi.fn()} />);
  expect(screen.getByText("Price (USD)")).toBeVisible();
  expect(view.container.querySelectorAll("circle[data-x]")).toHaveLength(
    value.history_figures[0].points.filter(p => p.y !== null).length,
  );
});

it.each(["en", "zh-CN", "zh-TW"] as const)("keeps %s numeric scope out of the summary and available beside its evidence", language => {
  const value = fixture("complete"), row = value.findings[0], inspect = vi.fn();
  const field = language === "en" ? "en" : language === "zh-CN" ? "zh_cn" : "zh_tw";
  const context = row.numeric_context[0], full = context.wording[field];
  const view = render(<StrategySection value={value} language={language} prefix="semantic"
    section="executive_summary" onInspect={inspect} />);
  expect(screen.queryByText(full)).not.toBeInTheDocument();
  view.rerender(<StrategySection value={value} language={language} prefix="semantic"
    section={row.finding.section} onInspect={inspect} />);
  const details = screen.getByText(full).closest("details")!;
  expect(details).not.toHaveAttribute("open");
  fireEvent.click(details.querySelector("summary")!);
  expect(screen.getByText(full)).toBeVisible();
  const number = value.evidence.findIndex(e => e.evidence_id === context.evidence_id) + 1;
  fireEvent.click(within(details).getByRole("button", { name: "[" + number + "]" }));
  expect(inspect).toHaveBeenCalledWith(context.evidence_id);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("shows %s partial summary without inventing rejected findings", language => {
  const value = fixture("complete");
  value.partial = true;
  value.executive_finding_ids = [];
  expect(value.excluded_findings).toBe(0);
  expect(isStrategyPresentation(value)).toBe(true);
  const view = render(<StrategySection value={value} language={language} prefix="summary-gap"
    section="executive_summary" onInspect={vi.fn()} />);
  const omitted = {
    en: "Some analysis notes were not included.",
    "zh-CN": "部分分析说明未收录。",
    "zh-TW": "部分分析說明未收錄。",
  };
  expect(screen.getAllByText(omitted[language])[0]).toBeVisible();
  const row = value.findings[0];
  view.rerender(<StrategySection value={value} language={language} prefix="summary-gap"
    section={row.finding.section} onInspect={vi.fn()} />);
  const field = language === "en" ? "en" : language === "zh-CN" ? "zh_cn" : "zh_tw";
  expect(screen.getByText(row.finding.text[field])).toBeVisible();
});

import { useEffect, useRef } from "react";
import { useLocation } from "react-router";
import type { StrategyData } from "./strategyWire";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";

// Only compare against the authenticated reader's validated report and saved run.
const priceFragment = /^#market-price\/([0-9a-f]{64})\/([0-9a-f-]{36})\/([0-9a-f]{64})(?:\/chart\/([0-9a-f]{64})|(\/events\/(?:0|[1-9]\d{0,2})))?$/;

export function ComparedPriceRoute({ reportId, data, confirmed, view, select, prefix, language }: {
  reportId: string; data: StrategyData | null; confirmed: boolean; view: string;
  select: (view: string) => void; prefix: string; language: ReportLanguage;
}) {
  const location = useLocation();
  const handled = useRef<string | null>(null);
  const pin = location.pathname === "/reports/" + reportId ? priceFragment.exec(location.hash) : null;
  const verified = confirmed && data?.report_id === reportId;
  const analysis = verified && pin && data.original_sha256 === pin[1] && data.saved_attempt_id === pin[2] ? data.analysis : null;
  const figure = pin && analysis && analysis.version !== "strategy-reader-v1" ? analysis.history_figures.find(f =>
    f.subject_id === analysis.scope.subjects[0].subject_id && f.snapshot_sha256 === pin[3] &&
    (!pin[4] || f.specification_sha256 === pin[4])) : undefined;
  const locator = pin?.[5];
  const targetView = locator ? "report" : "evidence";
  let targetId: string | null = null;
  if (figure) {
    if (!locator) targetId = prefix + "-strategy-" + figure.evidence_id;
    else if (figure.points.some(p => p.locator === locator)) targetId = prefix + "-" + figure.figure_id + locator;
  }
  useEffect(() => {
    if (!targetId || handled.current === location.key) return;
    if (view !== targetView) { select(targetView); return; }
    const target = document.getElementById(targetId);
    if (!target) return;
    const details = target.closest("details");
    if (details) details.open = true;
    target.focus();
    target.scrollIntoView({ block: "start" });
    handled.current = location.key;
  }, [location.key, view, select, targetView, targetId]);
  return pin && verified && !targetId ? <p role="status">{strategyText(language,
    "The price evidence cited in the comparison is unavailable in this report version.",
    "当前报告版本中无法查看比较时引用的价格证据。", "目前報告版本中無法查看比較時引用的價格證據。")}</p> : null;
}

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { RequestReference } from "./components/RequestReference";
import { useReportWorkflow } from "./reportWorkflow";
import { useSavedResultRefresh } from "./useSavedResultRevision";
import type { ReportLanguage } from "./reportLanguage";
import type { StrategyData } from "./strategyWire";
import { strategyText } from "./StrategyReader";

export function useStrategy(reportId: string, enabled: boolean) {
  const workflow = useReportWorkflow();
  const [data, setData] = useState<StrategyData | null>(null);
  const [failure, setFailure] = useState<{ requestId?: string; code?: string }>({});
  const [busy, setBusy] = useState(false), [unconfirmed, setUnconfirmed] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    if (!enabled || pending.current || !workflow.current()) return;
    const controller = new AbortController(); pending.current = controller; setBusy(true);
    try {
      const reply = await workflow.readStrategy(reportId, controller.signal);
      // A same-account check may overlap this read; its verified epoch still owns the content.
      if (!controller.signal.aborted && workflow.inFlight()) {
        if (reply.data) { setData(reply.data); setUnconfirmed(false); setFailure({}); }
        else { setUnconfirmed(true); setFailure({ requestId: reply.errors[0]?.request_id, code: reply.errors[0]?.category }); }
      }
    } catch {
      if (!controller.signal.aborted && workflow.inFlight()) { setUnconfirmed(true); setFailure({}); }
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }, [enabled, reportId, workflow]);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      setData(null); setBusy(false); setUnconfirmed(false); setFailure({});
    };
    const unregister = workflow.onInvalidation(clear);
    if (enabled && workflow.kind === "protected") void refresh();
    else clear();
    return () => { clear(); unregister(); };
  }, [enabled, workflow, refresh]);
  useSavedResultRefresh(reportId, enabled && !busy && workflow.current(), refresh);
  // Same-account checks suspend actions; only epoch invalidation removes saved reading.
  return { data: enabled && workflow.inFlight() && data?.report_id === reportId ? data : null,
    busy, unconfirmed: enabled && unconfirmed, requestId: enabled ? failure.requestId : undefined, failureCode: enabled ? failure.code : undefined, refresh };
}
export function SavedStrategyReadError({ state, language, enabled, area, recoveryFocusId, recoveryReady = true }: {
  state: ReturnType<typeof useStrategy>; language: ReportLanguage; enabled: boolean;
  area: "export" | "report" | "evidence"; recoveryFocusId: string; recoveryReady?: boolean;
}) {
  const workflow = useReportWorkflow(), { data, busy, unconfirmed, requestId, failureCode, refresh } = state;
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const status = useRef<HTMLDivElement>(null), focusAfterRead = useRef(false);
  useLayoutEffect(() => {
    if (busy || !focusAfterRead.current) return;
    if (!enabled) { focusAfterRead.current = false; return; }
    // Other saved reads may still disable PDF after analysis recovery.
    if (!unconfirmed && !recoveryReady) return;
    focusAfterRead.current = false;
    const active = document.activeElement;
    if (active === document.body || status.current?.contains(active)) {
      (unconfirmed ? status.current : document.getElementById(recoveryFocusId))?.focus();
    }
  }, [busy, data, unconfirmed, enabled, recoveryFocusId, recoveryReady]);
  if (!enabled || !unconfirmed) return null;
  return <div ref={status} tabIndex={-1} role={area === "export" ? "status" : undefined}
    aria-live={area === "export" ? "polite" : undefined} className="gml-report-read-error">
    <p>{failureCode === "response_timeout" ? t("Reading saved analysis timed out.",
      "读取已保存分析超时。", "讀取已儲存分析逾時。") :
      failureCode === "network_unavailable" ? t("The connection was interrupted while reading saved analysis.",
        "读取已保存分析时连接中断。", "讀取已儲存分析時連線中斷。") :
      failureCode === "invalid_response" ? t("The saved analysis response could not be validated.",
        "已保存分析的响应未通过校验。", "已儲存分析的回應未通過驗證。") :
      t("Saved analysis could not be read.", "无法读取已保存分析。", "無法讀取已儲存分析。")}
      {" "}{area === "export" ? t("PDF is unavailable until this read succeeds, so saved analysis is not omitted.",
        "读取成功后可下载 PDF，避免遗漏已保存分析。", "讀取成功後可下載 PDF，避免遺漏已儲存分析。") :
        area === "report" ? t("Strategic sections and figures could not be confirmed. Previously verified report content remains below.",
          "战略章节和图表尚无法确认。此前已验证的报告内容仍显示在下方。",
          "策略章節和圖表尚無法確認。先前已驗證的報告內容仍顯示於下方。") :
        t("Strategic evidence could not be confirmed. Previously verified evidence remains below.",
          "战略分析证据尚无法确认。此前已验证的证据仍显示在下方。",
          "策略分析證據尚無法確認。先前已驗證的證據仍顯示於下方。")}</p>
    <RequestReference id={requestId} />
    <Button disabled={busy || !workflow.current()} onClick={() => {
      focusAfterRead.current = true; void refresh();
    }}>{busy ? t("Retrying…", "正在重试…", "正在重試…") : t("Retry", "重试", "重試")}</Button>
    <p>{t("Retry only reads saved content; it does not start research or a model request.",
      "重试仅读取已保存内容，不会发起研究或模型请求。",
      "重試僅讀取已儲存內容，不會發起研究或模型請求。")}</p>
  </div>;
}
export function SavedStrategyAvailability({ data, language, evidence = false }: {
  data: StrategyData | null; language: ReportLanguage; evidence?: boolean;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  if (!data) return null;
  const message = data.state === "reserved" || data.state === "running" ?
    t("Analysis is still processing. Only already saved analysis is shown.",
      "分析仍在处理中。仅展示已经保存的分析。", "分析仍在處理中。僅顯示已儲存的分析。") :
    data.state === "uncertain" ? t("The latest analysis outcome is unresolved. Any previous saved analysis remains readable.",
      "最近一次分析的结果尚未确认。此前已保存的分析仍可阅读。",
      "最近一次分析的結果尚未確認。先前已儲存的分析仍可閱讀。") :
    data.state === "failed" ? t("The latest analysis was not completed. Any previous saved analysis remains readable.",
      "最近一次分析未完成。此前已保存的分析仍可阅读。",
      "最近一次分析未完成。先前已儲存的分析仍可閱讀。") :
    evidence && !data.analysis ? data.state === "closed" ?
      t("Strategic analysis is not enabled. This report retains its original evidence.",
        "战略分析能力未启用。这份报告保留原有证据。",
        "策略分析能力未啟用。這份報告保留原有證據。") :
      t("This report has no saved strategic analysis. Its original evidence is shown below.",
        "这份报告尚无已保存的战略分析。下方显示原有证据。",
        "這份報告尚無已儲存的策略分析。下方顯示原有證據。") : null;
  return message ? <p className="gml-report-status">{message}</p> : null;
}

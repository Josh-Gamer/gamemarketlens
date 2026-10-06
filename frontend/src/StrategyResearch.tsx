import { useEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { RequestReference } from "./components/RequestReference";
import { UiText } from "./i18n/InterfaceLanguage";
import { useReportWorkflow, type ReportSummaryPresentation } from "./reportWorkflow";
import type { ReportLanguage } from "./reportLanguage";
import type { StrategyData, StrategyRequest, StrategyRole } from "./strategyWire";
import { strategyText } from "./StrategyReader";
import styles from "./StrategyResearch.module.css";

export function useStrategy(reportId: string, enabled: boolean) {
  const workflow = useReportWorkflow();
  const [data, setData] = useState<StrategyData | null>(null);
  const [notice, setNotice] = useState<{ message: string; requestId?: string } | null>(null);
  const [busy, setBusy] = useState(false), [unconfirmed, setUnconfirmed] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    const clear = () => { pending.current?.abort(); pending.current = null; setData(null); setBusy(false); setUnconfirmed(false); setNotice(null); };
    const unregister = workflow.onInvalidation(clear);
    if (enabled && workflow.kind === "protected" && workflow.current()) {
      const controller = new AbortController(); pending.current = controller; setBusy(true);
      void workflow.readStrategy(reportId, controller.signal).then(reply => {
        if (!controller.signal.aborted && workflow.current()) { setData(reply.data); setUnconfirmed(!reply.data); }
      }).catch(() => { if (!controller.signal.aborted) setUnconfirmed(true); }).finally(() => {
        if (pending.current === controller) { pending.current = null; setBusy(false); }
      });
    } else clear();
    return () => { clear(); unregister(); };
  }, [reportId, enabled, workflow]);
  async function run(input?: StrategyRequest) {
    if (!enabled || busy || pending.current || !workflow.current()) return;
    if (input && (!data?.execution_available || unconfirmed)) return;
    const controller = new AbortController(); pending.current = controller; setBusy(true); setNotice(null);
    try {
      const reply = input ? await workflow.executeStrategy(reportId, input, data!.attempt_id, controller.signal) :
        await workflow.readStrategy(reportId, controller.signal);
      if (!controller.signal.aborted && workflow.current()) {
        if (reply.data) { setData(reply.data); setUnconfirmed(false); }
        else {
          setUnconfirmed(true);
          const error = reply.errors[0];
          if (error && ["research_owner_risk_pending", "research_risk_capacity",
            "research_queue_full", "research_queue_duplicate", "research_queue_expired"].includes(error.category)) {
            setNotice({ message: error.message, requestId: error.request_id });
          }
        }
      }
    } catch { if (!controller.signal.aborted) setUnconfirmed(true); }
    finally { if (pending.current === controller) { pending.current = null; setBusy(false); } }
  }
  return { data: enabled && workflow.current() && data?.report_id === reportId ? data : null,
    busy, unconfirmed: enabled && unconfirmed, notice: enabled ? notice : null, run };
}
export function StrategyResearch({ state, reportId, language, enabled }: {
  state: ReturnType<typeof useStrategy>; reportId: string; language: ReportLanguage; enabled: boolean;
}) {
  const workflow = useReportWorkflow(), { data, busy, unconfirmed, notice, run } = state;
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const [purpose, setPurpose] = useState(() => t("Evaluate product and publishing strategy", "评估产品与发行策略", "評估產品與發行策略"));
  const [cutoff, setCutoff] = useState(() => new Date().toISOString().slice(0, 19));
  const [recent, setRecent] = useState(90), [history, setHistory] = useState(365);
  const [reports, setReports] = useState<ReportSummaryPresentation[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [selection, setSelection] = useState<{ id: string; role: Exclude<StrategyRole, "target">; reason: string }[]>([]);
  const [preparing, setPreparing] = useState(false), [failed, setFailed] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    const clear = () => { pending.current?.abort(); pending.current = null; setReports([]); setCursor(null); setSelection([]); setPreparing(false); setFailed(false); };
    const unregister = workflow.onInvalidation(clear);
    if (!enabled) clear();
    return () => { clear(); unregister(); };
  }, [enabled, reportId, workflow]);
  async function loadMore() {
    if (!enabled || preparing || pending.current || !workflow.current()) return;
    const controller = new AbortController(); pending.current = controller; setPreparing(true); setFailed(false);
    try {
      const reply = await workflow.listReports(controller.signal, false, cursor ?? undefined);
      if (controller.signal.aborted || !workflow.current()) return;
      if (!reply.data) { setFailed(true); return; }
      const existing = cursor ? reports : [];
      setReports([...existing, ...reply.data.reports.filter(r => r.family === "joint_game_evidence" &&
        r.id !== reportId && !existing.some(e => e.id === r.id))]); setCursor(reply.data.nextCursor);
    } catch { if (!controller.signal.aborted) setFailed(true); }
    finally { if (pending.current === controller) { pending.current = null; setPreparing(false); } }
  }
  async function generate() {
    if (!data?.execution_available || preparing || pending.current || busy || unconfirmed || !enabled || !workflow.current()) return;
    const controller = new AbortController(); pending.current = controller; setPreparing(true); setFailed(false);
    try {
      const selections: StrategyRequest["selections"] = [{
        report_id: reportId, original_sha256: data.original_sha256, role: "target", selection_reason: purpose.trim()
      }];
      for (const item of selection) {
        const reply = await workflow.readReport(item.id, controller.signal);
        if (controller.signal.aborted || !workflow.current()) return;
        if (reply.data?.kind !== "protected" || reply.data.value.summary.report_family !== "joint_game_evidence") {
          setFailed(true); return;
        }
        selections.push({ report_id: item.id, original_sha256: reply.data.value.artifacts.json.sha256,
          role: item.role, selection_reason: item.reason.trim() });
      }
      const asOf = new Date(cutoff + "Z").toISOString();
      if (Date.parse(asOf) > Date.now()) { setFailed(true); return; }
      await run({ purpose: purpose.trim(), platform: "Windows", region: "US", as_of: asOf,
        recent_days: recent, history_days: history, selections });
    } catch { if (!controller.signal.aborted) setFailed(true); }
    finally { if (pending.current === controller) { pending.current = null; setPreparing(false); } }
  }
  if (!data && !unconfirmed) return null;
  if (data?.state === "closed" && !data.analysis) return null;
  const unavailable = !enabled || busy || preparing;
  const latest = data?.analysis;
  return <section className={styles.panel} aria-label={t("Strategic research", "战略研究", "策略研究")}>
    <h3>{t("Strategic research", "战略研究", "策略研究")}</h3>
    <p>{t("Analyze selected saved evidence with one synthesis and one independent review. This does not refresh sources. Changing language or reopening uses the saved analysis.",
      "以一次综合和一次独立审查分析所选已保存证据，不刷新来源。切换语言或重开均读取已保存分析。",
      "以一次綜合和一次獨立審查分析所選已儲存證據，不更新來源。切換語言或重開均讀取已儲存分析。")}</p>
    {latest && <><p>{latest.synthetic && <strong>{t("Synthetic verification · ", "合成验证数据 · ", "合成驗證資料 · ")}</strong>}
      {latest.generated_at} · {latest.scope.purpose}</p>
      <p>{t("Rejected or undisplayable findings", "已拒绝或不可展示的结论", "已拒絕或不可展示的結論")}: {latest.excluded_findings}</p>
      <details><summary>{t("Saved scope and version", "已保存范围与版本", "已儲存範圍與版本")}</summary>
        <p>{latest.scope.platform} / {latest.scope.region} / {latest.scope.as_of}</p>
        {latest.scope.subjects.map(s => <p key={s.subject_id}>{s.title} · {s.role} · {s.selection_reason}</p>)}
        <p>Analysis SHA-256: {latest.analysis_sha256}</p>
      </details></>}
    <p role="status">{busy || preparing ? t("Working…", "处理中…", "處理中…") : notice ?
      <><UiText text={notice.message} /><RequestReference id={notice.requestId} /></> : unconfirmed || failed ?
      t("The result could not be confirmed. Read saved status before another submission.", "结果尚未确认。再次提交前请读取保存状态。", "結果尚未確認。再次提交前請讀取儲存狀態。") :
      data?.state === "uncertain" ? t("Usage is unresolved; the reservation remains held. Operator review is required.",
        "用量结果未知，预留额度继续保留，需操作员核对。", "用量結果未知，預留額度繼續保留，需操作員核對。") :
      data?.state === "failed" ? t("The latest attempt failed. Any previous saved analysis remains readable.",
        "最近一次尝试失败，已有保存分析仍可阅读。", "最近一次嘗試失敗，已有儲存分析仍可閱讀。") : ""}</p>
    {data?.cost && <p>{data.cost.synthetic ? t("Synthetic accounting", "合成费用核算", "合成費用核算") : "USD"} ·
      {" "}{t("Recorded spend", "已记录用量费用", "已記錄用量費用")}: {((data.cost.synthesis_spent ?? 0) + (data.cost.review_spent ?? 0)) / 1e9}
      {" · "}{t("Role states", "角色状态", "角色狀態")}: {data.cost.synthesis_state} / {data.cost.review_state}
      {!data.cost.slot_released && " · " + t("Reservation held", "预留保留中", "預留保留中")}</p>}
    <Button disabled={unavailable} onClick={() => void run()}>{t("Read saved status", "读取保存状态", "讀取儲存狀態")}</Button>
    {data?.execution_available && <details><summary>{t("Create a strategic analysis", "创建战略分析", "建立策略分析")}</summary>
      <form onSubmit={e => { e.preventDefault(); void generate(); }}>
        <fieldset disabled={unavailable || unconfirmed}><legend>{t("Research scope", "研究范围", "研究範圍")}</legend>
          <label>{t("Purpose", "研究目的", "研究目的")}<input value={purpose} required maxLength={300} onChange={e => setPurpose(e.target.value)} /></label>
          <p>Windows · US</p>
          <label>{t("Evidence cutoff (UTC)", "证据截止时间（UTC）", "證據截止時間（UTC）")}<input type="datetime-local" step="1" required value={cutoff} onChange={e => setCutoff(e.target.value)} /></label>
          <label>{t("Recent window (days)", "近期窗口（天）", "近期視窗（天）")}<input type="number" min={1} max={365} required value={recent} onChange={e => setRecent(e.target.valueAsNumber)} /></label>
          <label>{t("Historical window (days)", "历史窗口（天）", "歷史視窗（天）")}<input type="number" min={1} max={730} required value={history} onChange={e => setHistory(e.target.valueAsNumber)} /></label>
          <p>{t("These windows describe the question; available saved observations determine actual coverage.",
            "窗口描述研究问题；实际覆盖以已保存的观察为准。", "視窗描述研究問題；實際涵蓋以已儲存的觀察為準。")}</p>
          <Button type="button" onClick={() => void loadMore()}>{cursor ? t("More saved reports", "更多已保存报告", "更多已儲存報告") : t("Choose saved comparators", "选择已保存竞品", "選擇已儲存競品")}</Button>
          {reports.length > 0 && <label>{t("Add a comparator (up to 5)", "添加比较对象（最多5个）", "新增比較對象（最多5個）")}
            <select value="" disabled={selection.length >= 5} onChange={e => {
              if (e.target.value) setSelection([...selection, { id: e.target.value, role: "direct_competitor", reason: "" }]);
            }}><option value="">{t("Select a saved report", "选择报告", "選擇報告")}</option>
              {reports.filter(r => !selection.some(s => s.id === r.id)).map(r => <option key={r.id} value={r.id}>{r.title} · {r.generatedAt}</option>)}
            </select></label>}
          {selection.map((s, i) => <fieldset key={s.id}><legend>{reports.find(r => r.id === s.id)?.title ?? s.id}</legend>
            <label>{t("Comparison role", "比较角色", "比較角色")}<select value={s.role} onChange={e =>
              setSelection(selection.map((r, j) => j === i ? { ...r, role: e.target.value as typeof s.role } : r))}>
              <option value="direct_competitor">{t("Direct competitor", "直接竞品", "直接競品")}</option>
              <option value="experience_reference">{t("Experience reference", "体验参考", "體驗參考")}</option>
              <option value="commercial_reference">{t("Commercial reference", "商业参考", "商業參考")}</option>
            </select></label>
            <label>{t("Selection reason", "选择理由", "選擇理由")}<textarea required maxLength={1600} value={s.reason}
              onChange={e => setSelection(selection.map((r, j) => j === i ? { ...r, reason: e.target.value } : r))} /></label>
            <Button type="button" onClick={() => setSelection(selection.filter((_, j) => j !== i))}>{t("Remove", "移除", "移除")}</Button>
          </fieldset>)}
          <div className={styles.actions}><Button type="submit" variant="contained" disabled={!purpose.trim() || selection.some(s => !s.reason.trim())}>
            {t("Analyze and save", "分析并保存", "分析並儲存")}</Button></div>
        </fieldset>
      </form>
    </details>}
  </section>;
}

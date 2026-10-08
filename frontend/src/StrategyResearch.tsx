import { useEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { RequestReference } from "./components/RequestReference";
import { ActivityStatus } from "./components/ActivityStatus";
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
            "research_owner_risk_cooldown",
            "research_owner_risk_rate_limit",
            "research_risk_cooldown",
            "research_risk_budget",
            "research_queue_full", "research_queue_duplicate", "research_queue_expired"].includes(error.category)) {
            setNotice({ message: error.message, requestId: error.request_id });
          }
        }
      }
    } catch { if (!controller.signal.aborted) setUnconfirmed(true); }
    finally { if (pending.current === controller) { pending.current = null; setBusy(false); } }
  }
  // Same-account checks suspend actions; only epoch invalidation removes saved reading.
  return { data: enabled && workflow.inFlight() && data?.report_id === reportId ? data : null,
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
  const status = useRef<HTMLDivElement>(null), focusAfterSubmission = useRef(false);
  useEffect(() => {
    if (busy || preparing || !focusAfterSubmission.current) return;
    focusAfterSubmission.current = false;
    const active = document.activeElement;
    if (enabled && (active === document.body || status.current?.closest("section")?.contains(active))) {
      status.current?.focus();
    }
  }, [busy, preparing, data, notice, unconfirmed, failed, enabled]);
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
    focusAfterSubmission.current = true;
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
  if (!data && !unconfirmed) return busy ? <ActivityStatus compact>{t(
    "Reading saved strategic analysis…", "正在读取已保存的战略分析…", "正在讀取已儲存的策略分析…")}</ActivityStatus> : null;
  if (data?.state === "closed" && !data.analysis) return null;
  const unavailable = !enabled || !workflow.current() || busy || preparing;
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
    {(busy || preparing || notice || unconfirmed || failed ||
      data?.state === "uncertain" || data?.state === "failed" || data?.state === "completed") && <ActivityStatus
      ref={status} compact busy={busy || preparing} tabIndex={-1}>{busy || preparing ? t(
      "Processing strategic research…", "正在处理战略研究…", "正在處理策略研究…") : notice ?
      <><UiText text={notice.message} /><RequestReference id={notice.requestId} /></> : unconfirmed || failed ?
      t("The result could not be confirmed. Read saved status before another submission.", "结果尚未确认。再次提交前请读取保存状态。", "結果尚未確認。再次提交前請讀取儲存狀態。") :
      data?.state === "uncertain" && data.execution_available ? t(
        "The previous analysis remains unresolved and its cost stays reserved. Isolation has ended. You may explicitly start a new analysis within the shared budget; no retry is automatic.",
        "上次分析仍未确认，费用预留继续保留。隔离期已结束，可在共享预算允许时主动发起新分析；系统不会自动重试。",
        "上次分析仍未確認，費用預留繼續保留。隔離期已結束，可在共用預算允許時主動發起新分析；系統不會自動重試。") :
      data?.state === "uncertain" ? t("Usage is unresolved and the reservation remains held. Read saved status to check whether a new analysis can start after isolation. Cost reconciliation is separate.",
        "用量尚未确认，费用预留继续保留。隔离结束后，请读取保存状态确认能否发起新分析；费用对账单独处理。",
        "用量尚未確認，費用預留繼續保留。隔離結束後，請讀取儲存狀態確認能否發起新分析；費用對帳另行處理。") :
      data?.state === "failed" ? t("The latest attempt failed. Any previous saved analysis remains readable.",
        "最近一次尝试失败，已有保存分析仍可阅读。", "最近一次嘗試失敗，已有儲存分析仍可閱讀。") :
      data?.state === "completed" ? t("Saved strategic analysis ready.", "已保存的战略分析已就绪。", "已儲存的策略分析已就緒。") : ""}</ActivityStatus>}
    {data?.cost && <div>
      <p>{data.cost.synthetic ? t("Synthetic accounting", "合成费用核算", "合成費用核算") : "USD"} ·
        {" "}{t("Initial maximum reservation", "初始最高预留", "初始最高預留")}: {data.cost.reserved / 1e9}</p>
      <p>{t("Synthesis confirmed cost", "综合已确认费用", "綜合已確認費用")}: {data.cost.synthesis_spent === null ?
        t("Not confirmed", "尚未确认", "尚未確認") : data.cost.synthesis_spent / 1e9}
        {" · "}{t("Review confirmed cost", "审查已确认费用", "審查已確認費用")}: {data.cost.review_spent === null ?
        t("Not confirmed", "尚未确认", "尚未確認") : data.cost.review_spent / 1e9}</p>
      <p>{data.cost.slot_released ? t("Execution slot released", "执行名额已释放", "執行名額已釋放") :
        t("Execution slot occupied", "执行名额占用中", "執行名額佔用中")}
        {" · "}{["reserved", "dispatched"].includes(data.cost.synthesis_state) ||
        ["reserved", "dispatched"].includes(data.cost.review_state) ?
          t("Some costs remain reserved; releasing execution capacity does not settle them.",
            "仍有费用预留；释放执行名额不代表费用已结算。", "仍有費用預留；釋放執行名額不代表費用已結算。") :
          t("No remaining cost reservation", "没有剩余费用预留", "沒有剩餘費用預留")}</p>
    </div>}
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

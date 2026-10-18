import type { ReportLanguage } from "./reportLanguage";
import { ReportTime } from "./presentation/ReportTime";
import { utcNoteTimestamps } from "./presentation/format";
import type { ReviewedFinding, StrategyFigure, StrategyPresentation, Wording } from "./strategyWire";
import styles from "./StrategyResearch.module.css";
import { CompetitionHistory, CompetitionDiscovery, CompetitionConflicts, CompetitionEvidence } from "./CompetitionReader";
import { References, StrategyCitations, criticMetricText, strategyRole, strategyText, strategyWord } from "./strategyReaderText";
export { strategyText, strategyWord } from "./strategyReaderText";
type ReaderProps = { value: StrategyPresentation; language: ReportLanguage; prefix: string };
type Inspect = (id: string) => void;
function Finding({ row, language, onInspect, brief, prefix, onNavigate, metrics }: {
  row: ReviewedFinding; language: ReportLanguage; onInspect: Inspect; brief: boolean;
  prefix: string; onNavigate?: (section: string) => void; metrics: readonly string[];
}) {
  const f = row.finding, w = (v: Wording) => criticMetricText(strategyWord(v, language), metrics);
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <article className={styles.finding} data-reading={brief ? "summary" : "detail"}>
    <p className={styles.eyebrow}>{f.kind === "recommendation" ? t("Recommendation", "建议", "建議") :
      f.kind === "scenario_assumption" ? t("Scenario assumption", "情景假设", "情境假設") : t("Analysis judgement", "分析判断", "分析判斷")}
      {" · "}{t("Evidence strength", "依据强度", "依據強度")}: {row.confidence === "limited" ? t("limited", "有限", "有限") :
        row.confidence === "moderate" ? t("moderate", "中等", "中等") : t("strong", "较强", "較強")}</p>
    <p className={styles.conclusion}>{w(f.text)}</p>{!brief && <p>{w(f.rationale)}</p>}
    <dl>{([[t("Condition", "适用条件", "適用條件"), f.condition],
      [t("Validation metric", "验证指标", "驗證指標"), f.validation_metric],
      [t("Stop condition", "停止条件", "停止條件"), f.stop_condition]] as const).map(([label, value]) =>
      value && (!brief || value === f.condition) && <div key={label}><dt>{label}</dt><dd>{w(value)}</dd></div>)}
      {f.priority && !brief && <div><dt>{t("AI-suggested priority (not a ranking)", "AI 建议优先级（非事项排序）", "AI 建議優先級（非事項排序）")}</dt><dd>{f.priority === "high" ? t("High", "高", "高") :
        f.priority === "medium" ? t("Medium", "中", "中") : t("Low", "低", "低")}<p className={styles.scope}>{t(
          "A model-assigned suggestion, not a comparison of tasks or a calculated urgency score. Decide using its conditions and evidence.",
          "这是模型给出的建议标签，未比较不同事项，也未计算紧迫性；请结合适用条件和证据决定是否采纳。",
          "這是模型給出的建議標籤，未比較不同事項，也未計算急迫性；請結合適用條件與證據決定是否採納。")}</p></dd></div>}
    </dl>
    <p className={styles.limit}><strong>{t("Reading limit: ", "解读边界：", "解讀邊界：")}</strong>{w(f.limitations)}</p>
    {brief ? <a href={"#" + prefix + "-" + f.section} onClick={event => {
      if (onNavigate) { event.preventDefault(); onNavigate(f.section); }
    }}>{t("Read the reasoning and evidence", "查看分析与证据", "查看分析與證據")}</a> : <>
      <p className={styles.citationRow}>{t("Supporting evidence:", "支持证据：", "支持證據：")}
        <References ids={f.supports} onInspect={onInspect} /></p>
      {!!f.counterevidence.length && <p className={styles.citationRow}>
        {t("Contrasting evidence:", "不同或相反的证据：", "不同或相反的證據：")}
        <References ids={f.counterevidence} onInspect={onInspect} /></p>}
      {!!row.numeric_context?.length && <details className={styles.review}>
        <summary>{t("Numeric context and timing", "数值范围与时间", "數值範圍與時間")}</summary>
        {row.numeric_context.map(context => <p key={context.reference}>
          {strategyWord(context.wording, language)} <References ids={[context.evidence_id]} onInspect={onInspect} />
        </p>)}
      </details>}
      <details className={styles.review}><summary>{t("AI review and evidence context", "AI 审查与证据说明", "AI 審查與證據說明")}</summary>
        <p>{t("(AI independent review: ", "（AI 独立审查：", "（AI 獨立審查：")}{w(row.review.reason)}{language === "en" ? ")" : "）"}</p>
        <p>{t("This is a separate AI check, not human verification. Contrasting evidence may qualify a finding without disproving it.",
          "这是独立 AI 阶段的检查，不代表人工核实。不同或相反的证据可能限制结论，并不一定推翻结论。",
          "這是獨立 AI 階段的檢查，不代表人工核實。不同或相反的證據可能限制結論，並不一定推翻結論。")}</p>
      </details>
    </>}
  </article>;
}
function Figure({ figure: f, language, onInspect, prefix }: { figure: StrategyFigure; language: ReportLanguage; onInspect: Inspect; prefix: string }) {
  const w = (v: Wording) => strategyWord(v, language);
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <figure className={styles.figure} aria-labelledby={prefix + "-" + f.figure_id}>
    <figcaption id={prefix + "-" + f.figure_id}><h4>{w(f.title)}</h4><p>{w(f.caption)}</p></figcaption>
    <p className={styles.scope}>{utcNoteTimestamps(f.scope)}</p>
    {f.kind === "price_bars" && <div>
      <p>{t("Zero-based axis", "零起点坐标轴", "零起點座標軸")}: 0–{f.axis_max} {f.unit}</p>
      {f.rows.map(r => <div key={r.subject_id} className={styles.barRow}><strong>{r.label}</strong>
        {r.extent === null ? <span>{t("Not comparable", "不可比较", "不可比較")}</span> :
          <><svg viewBox="0 0 1000 28" aria-hidden="true" preserveAspectRatio="none">
            <rect width="1000" height="28" fill="var(--gml-paper-muted)" /><rect width={r.extent} height="28" fill="var(--gml-cyan-deep)" />
          </svg><span>{r.value} {f.unit}</span></>}
      </div>)}
    </div>}
    <table className={styles.table}><caption>{t("Data and evidence", "数据与证据", "資料與證據")}</caption><thead><tr>
      <th scope="col">{t("Subject", "主体", "主體")}</th><th scope="col">{f.kind === "price_bars" ? f.unit :
        t("Retained original wording", "保留的来源原文", "保留的來源原文")}</th>
      <th scope="col">{t("Evidence", "证据", "證據")}</th></tr></thead>
      <tbody>{f.rows.map(r => <tr key={r.subject_id}><th scope="row">{r.label}</th><td>
        {r.text ?? r.value ?? t("Unknown / not comparable", "未知／不可比较", "未知／不可比較")}
        {r.relative_to_target_percent !== null && <p>{t("Difference from target", "相对目标差异", "相對目標差異")}: {r.relative_to_target_percent}%</p>}
      </td><td><References ids={r.evidence_ids} onInspect={onInspect} /></td></tr>)}</tbody>
    </table>
    <p className={styles.limit}>{w(f.limitations)}</p>
    <details><summary>{t("Method and reproducibility", "方法与可复算性", "方法與可複算性")}</summary>
      <p>{f.method}</p>{f.kind === "price_bars" && <p>{t(
        "Price bars use price ÷ maximum × 1000, rounded half up; difference = (price − target) ÷ target × 100. Missing values remain unknown. Prices share currency, shop, platform, region and observation time.",
        "柱长＝价格÷最大值×1000，四舍五入；相对差异＝（价格－目标价格）÷目标价格×100。缺失仍为未知。价格须同币种、商店、平台、地区与观察时间。",
        "柱長＝價格÷最大值×1000，四捨五入；相對差異＝（價格－目標價格）÷目標價格×100。缺失仍為未知。價格須同幣種、商店、平台、地區與觀察時間。")}</p>}
      <p>Dataset SHA-256: {f.dataset_sha256}</p><p>Specification SHA-256: {f.specification_sha256}</p>
    </details>
  </figure>;
}
export function StrategySection({ value, language, prefix, section, onInspect, onNavigate, criticMetrics = [] }: ReaderProps & {
  section: string; onInspect: Inspect; onNavigate?: (section: string) => void; criticMetrics?: readonly string[];
}) {
  const rows = value.findings.filter(r => r.finding.section === section ||
    section === "executive_summary" && value.executive_finding_ids.includes(r.finding.finding_id));
  const figures = value.figures.filter(f => f.section === section);
  const competition = value.version !== "strategy-reader-v1" ? value : null;
  const history = section === "pricing_and_promotions" ? competition?.history_figures ?? [] : [];
  const extra = competition && (section === "competitor_comparison" || section === "pricing_and_promotions");
  const partial = value.version === "strategy-reader-v3" && value.partial && section === "executive_summary";
  if (!rows.length && !figures.length && !extra && !partial) return null;
  return <StrategyCitations value={value}><div className={styles.section}>
    {partial && <p className={styles.scope}>{strategyText(language,
      "Analysis partially completed. Only validated findings are shown; affected findings and their summary entries were omitted. Valid saved evidence remains available.",
      "分析部分完成。仅展示已通过校验的结论；受影响的结论及摘要条目已省略，有效的已保存证据仍可查看。",
      "分析部分完成。僅展示已通過校驗的結論；受影響的結論及摘要條目已省略，有效的已儲存證據仍可查看。")}</p>}
    {rows.map(r =>
    <Finding key={r.finding.finding_id} row={r} language={language} onInspect={onInspect}
      prefix={prefix} brief={section === "executive_summary" && r.finding.section !== section}
      onNavigate={onNavigate} metrics={criticMetrics} />)}
    {figures.map(f => f.kind === "positioning_matrix" ? <details key={f.figure_id}>
      <summary>{strategyText(language, "Compare retained source descriptions", "核对各作品的来源描述", "核對各作品的來源描述")}</summary>
      <Figure figure={f} language={language} prefix={prefix} onInspect={onInspect} />
    </details> : <Figure key={f.figure_id} figure={f} language={language} prefix={prefix} onInspect={onInspect} />)}
    {history.map(f => <CompetitionHistory key={f.figure_id} figure={f} language={language} prefix={prefix} onInspect={onInspect} />)}
    {competition && section === "competitor_comparison" && <CompetitionDiscovery value={competition} language={language} prefix={prefix} onInspect={onInspect} />}
    {competition && section === "pricing_and_promotions" && <CompetitionConflicts value={competition} language={language} prefix={prefix} onInspect={onInspect} />}
  </div></StrategyCitations>;
}
export function SavedStrategyScope({ value, language }: Pick<ReaderProps, "value" | "language">) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <details><summary>{t("Saved scope and version", "已保存范围与版本", "已儲存範圍與版本")}</summary>
    <p>{value.synthetic && <strong>{t("Synthetic verification · ", "合成验证数据 · ", "合成驗證資料 · ")}</strong>}
      <ReportTime value={value.generated_at} /> · {value.scope.purpose}</p>
    <p>{value.scope.platform} / {value.scope.region} / <ReportTime value={value.scope.as_of} /></p>
    {value.scope.subjects.map(s => <p key={s.subject_id}>{s.title} · {strategyRole(s.role, language)} · {s.selection_reason}</p>)}
    <p>{t("Rejected or undisplayable findings", "已拒绝或不可展示的结论", "已拒絕或不可展示的結論")}: {value.excluded_findings}</p>
    <p>Analysis SHA-256: {value.analysis_sha256}</p>
  </details>;
}
export function StrategyEvidence({ value, language, prefix, onNavigate }: ReaderProps & { onNavigate: (section: string) => void }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <StrategyCitations value={value}><section className={styles.evidence}><h3>{t("Strategic evidence", "战略分析证据", "策略分析證據")}</h3>
    <SavedStrategyScope value={value} language={language} />
    <p>{t("Selected saved facts only; source wording is retained below. Retrieval time is not an event date.",
      "仅采用所选已保存事实；以下保留来源原文。抓取时间不等于事件发生时间。",
      "僅採用所選已儲存事實；以下保留來源原文。擷取時間不等於事件發生時間。")}</p>
    {value.version !== "strategy-reader-v1" && <CompetitionEvidence value={value} language={language} prefix={prefix} onNavigate={onNavigate} />}
    {value.evidence.map((e, index) => <article id={prefix + "-strategy-" + e.evidence_id} key={e.evidence_id} tabIndex={-1}>
      <h4>[{index + 1}] {value.scope.subjects.find(s => s.subject_id === e.subject_id)?.title}</h4>
      <p><a href={e.source_url} target="_blank" rel="noreferrer">{e.attribution}</a> · {e.nature}</p>
      <p>{t("Observed", "观察于", "觀察於")}: <ReportTime value={e.observed_at} /> · {e.time_basis}</p>
      <p>{t("Retrieved", "抓取于", "擷取於")}: <ReportTime value={e.retrieved_at} /> · {e.reading_extent}</p>
      <blockquote>{e.statement}</blockquote>
      <details><summary>{t("Exact provenance", "精确溯源", "精確溯源")}</summary>
        <p>{e.evidence_id} · {e.original_fact_id} · {e.locator}</p><p>{e.source_url}</p>
        <p>Original SHA-256: {e.original_sha256}</p><p>Content SHA-256: {e.content_sha256}</p>
      </details>
      <div className={styles.references}>{value.findings.filter(r =>
        [...r.finding.supports, ...r.finding.counterevidence].includes(e.evidence_id)).map(r =>
        <button key={r.finding.finding_id} type="button" onClick={() => onNavigate(r.finding.section)}>
          {t("Return to finding", "返回结论", "返回結論")}: {strategyWord(r.finding.text, language)}</button>)}
        {value.figures.filter(f => f.rows.some(r => r.evidence_ids.includes(e.evidence_id))).map(f =>
          <button key={f.figure_id} type="button" onClick={() => onNavigate(f.section)}>
            {t("Return to figure", "返回图表", "返回圖表")}: {strategyWord(f.title, language)}</button>)}
        {value.version !== "strategy-reader-v1" && value.history_figures.filter(f => f.evidence_id === e.evidence_id).map(f =>
          <button key={f.figure_id} type="button" onClick={() => onNavigate("pricing_and_promotions")}>
            {t("Return to price history", "返回价格历史", "返回價格歷史")}: {strategyWord(f.title, language)}</button>)}
        {value.version !== "strategy-reader-v1" && value.conflicts.filter(c => c.evidence_ids.includes(e.evidence_id)).map(c =>
          <button key={c.conflict_id} type="button" onClick={() => onNavigate("pricing_and_promotions")}>
            {t("Return to price disagreement", "返回价格差异", "返回價格差異")}</button>)}
        {value.version !== "strategy-reader-v1" && e.source_id === "s-profile-" + e.subject_id &&
          <button type="button" onClick={() => onNavigate("competitor_comparison")}>{t("Return to comparison scope", "返回比较范围", "返回比較範圍")}</button>}
      </div>
    </article>)}
  </section></StrategyCitations>;
}

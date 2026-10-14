/** B uses the same immutable chart coordinates and evidence as the formal PDF. */
import type { CompetitionPresentation, Discovery, HistoryFigure } from "./competitionWire";
import type { ReportLanguage } from "./reportLanguage";
import { ReportTime } from "./presentation/ReportTime";
import { References, strategyRole, strategyText, strategyWord } from "./strategyReaderText";
import styles from "./StrategyResearch.module.css";

type Props = { value: CompetitionPresentation; language: ReportLanguage; prefix: string; onInspect: (id: string) => void };
export function CompetitionHistory({ figure: f, language, prefix, onInspect }: Omit<Props, "value"> & { figure: HistoryFigure }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const unknown = t("Unknown", "未知", "未知");
  return <figure className={styles.figure} aria-labelledby={prefix + "-" + f.figure_id}>
    <figcaption id={prefix + "-" + f.figure_id}><h4>{strategyWord(f.title, language)}</h4></figcaption>
    <p className={styles.scope}>Windows / US / Steam / USD · <ReportTime value={f.window_start} /> – <ReportTime value={f.window_end} /></p>
    <p>{t("Observed price changes only. Points do not establish continuous availability.",
      "仅显示观察到的价格变化。离散点不能证明期间持续可购买。", "僅顯示觀察到的價格變化。離散點不能證明期間持續可購買。")}</p>
    <p>{t("Zero-based axis", "零起点坐标轴", "零起點座標軸")}: 0–{f.axis_max} USD</p>
    <svg className={styles.historyPlot} viewBox="0 0 1000 260" preserveAspectRatio="none" aria-hidden="true">
      <path d="M20 10 V240 H980" fill="none" stroke="#536a79" vectorEffect="non-scaling-stroke" />
      {f.points.filter(p => p.y !== null).map(p => <circle key={p.locator}
        data-x={p.x} data-y={p.y} cx={20 + p.x * .96} cy={240 - p.y! * .22}
        r={4} fill="#236179" stroke="#173c4b" strokeWidth={2} vectorEffect="non-scaling-stroke" />)}
    </svg>
    <div className={styles.historyEnds}><ReportTime value={f.window_start} /><ReportTime value={f.window_end} /></div>
    <p>{t("Observed range", "已观察价格范围", "已觀察價格範圍")}: {f.observed_minimum ?? unknown} – {f.observed_maximum ?? unknown} USD
      {" · "}{t("Missing observations", "缺失观察数", "缺失觀察數")}: {f.missing_count}</p>
    <p className={styles.limit}>{strategyWord(f.limitation, language)}</p>
    <References ids={[f.evidence_id]} onInspect={onInspect} />
    {f.baseline_observed_at !== null && <p>{t("Pre-window observation (not carried forward)", "窗口前观察（不向后填充）", "視窗前觀察（不向後填補）")}:
      {" "}<ReportTime value={f.baseline_observed_at} /> · {f.baseline_value ?? unknown} USD · {f.baseline_locator}</p>}
    <details><summary>{t("All observations and method", "全部观察值与方法", "全部觀察值與方法")} ({f.points.length})</summary>
      <table className={styles.table}><caption>{t("Retained price-change observations", "保留的价格变化观察", "保留的價格變化觀察")}</caption>
        <thead><tr><th scope="col">UTC</th><th scope="col">USD</th><th scope="col">{t("Source row", "来源行", "來源列")}</th></tr></thead>
        <tbody>{f.points.map(p => <tr key={p.locator}><th scope="row"><ReportTime value={p.observed_at} /></th>
          <td>{p.value ?? unknown}</td><td>{p.locator}</td></tr>)}</tbody>
      </table>
      <p>{f.method} · {t("No interpolation or zero filling.", "不插值，不将缺失填为零。", "不插值，不將缺失填為零。")}</p>
      <p>Dataset SHA-256: {f.dataset_sha256}</p><p>Specification SHA-256: {f.specification_sha256}</p>
    </details>
  </figure>;
}
function DiscoveryDetails({ discovery: d, language }: { discovery: Discovery; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <>
    <p><a href={d.source_url} target="_blank" rel="noreferrer">IGDB</a> · <ReportTime value={d.retrieved_at} /></p>
    <p>{t("Received", "收到", "收到")}: {d.received_count} · {t("Outside the retained candidate limit", "超出候选保留上限", "超出候選保留上限")}: {d.omitted_count}</p>
    {d.state === "not_returned" && <p>{t("The provider did not return a candidate list.", "来源未返回候选列表。", "來源未傳回候選清單。")}</p>}
    <ul className={styles.candidates}>{d.candidates.map(c => {
      const decision = d.decisions.find(row => row.igdb_id === c.igdb_id)!;
      const profile = d.assessments.find(row => row.igdb_id === c.igdb_id);
      return <li key={c.igdb_id}><h5><a href={c.url} target="_blank" rel="noreferrer">{c.title}</a></h5>
        <p>{strategyRole(decision.role, language)} · {decision.reason}</p>
        {profile ? <p>{[profile.platforms, profile.genres, profile.game_modes].map((list, i) =>
          <span key={i}>{i > 0 && " / "}{list.join(", ") || t("Not reported", "未报告", "未報告")}</span>)}</p> :
          <p>{t("No displayable exact-ID profile assessment.", "没有可展示的精确 ID 档案评估。", "沒有可展示的精確 ID 檔案評估。")}</p>}
        <details><summary>{t("Provenance", "来源依据", "來源依據")}</summary>
          <p>IGDB:{c.igdb_id} · {c.locator}</p><p>Discovery SHA-256: {d.source_sha256}</p>
          {profile && <><p><a href={profile.source_url} target="_blank" rel="noreferrer">{t("Profile source", "档案来源", "檔案來源")}</a> · <ReportTime value={profile.retrieved_at} /></p>
            <p>Profile SHA-256: {profile.source_sha256}</p></>}
        </details>
      </li>;
    })}</ul>
  </>;
}
export function CompetitionDiscovery({ value, language, prefix, onInspect }: Props) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <article className={styles.figure} id={prefix + "-competition-discovery"}>
    <h4>{t("Comparison scope and candidate selection", "比较范围与候选筛选", "比較範圍與候選篩選")}</h4>
    <p>{t("Provider similarity is a discovery hint, not proof of commercial competition. Profile similarity does not establish a matching purchase product or edition.",
      "来源推荐的相似性只用于发现候选，不能证明商业竞争关系。档案相似也不代表购买商品或版本相同。",
      "來源推薦的相似性只用於發現候選，不能證明商業競爭關係。檔案相似也不代表購買商品或版本相同。")}</p>
    <ul>{value.scope.subjects.map(s => <li key={s.subject_id}>{s.title} · {strategyRole(s.role, language)} · {s.selection_reason}
      <References ids={value.evidence.filter(e => e.subject_id === s.subject_id && e.source_id === "s-profile-" + s.subject_id).map(e => e.evidence_id)} onInspect={onInspect} />
    </li>)}</ul>
    <div className={styles.references}><button type="button" onClick={() => onInspect("competition-discovery")}>
      {t("Inspect candidate decisions and source basis", "查看候选去留与来源依据", "查看候選去留與來源依據")}</button></div>
  </article>;
}
export function CompetitionEvidence({ value, language, prefix, onNavigate }: Omit<Props, "onInspect"> & { onNavigate: (section: string) => void }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <article id={prefix + "-strategy-competition-discovery"} tabIndex={-1}>
    <h4>{t("Candidate decisions and source basis", "候选去留与来源依据", "候選去留與來源依據")}</h4>
    {value.discovery ? <DiscoveryDetails discovery={value.discovery} language={language} /> :
      <p>{t("Discovery evidence is not available for display.", "发现候选的证据当前不可展示。", "發現候選的證據目前不可展示。")}</p>}
    <div className={styles.references}><button type="button" onClick={() => onNavigate("competitor_comparison")}>
      {t("Return to comparison scope", "返回比较范围", "返回比較範圍")}</button></div>
  </article>;
}
export function CompetitionConflicts({
  value, language, prefix, onInspect
}: Props) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <>{value.conflicts.map(c => <article className={styles.figure} key={c.conflict_id} id={prefix + "-" + c.conflict_id}>
    <h4>{t("Unresolved price disagreement", "尚未解决的价格差异", "尚未解決的價格差異")} · {value.scope.subjects.find(s => s.subject_id === c.subject_id)?.title}</h4>
    <p>Windows / US / Steam / USD · <ReportTime value={c.observed_at} /></p>
    <dl><dt>{t("Saved quote", "已保存报价", "已儲存報價")}</dt><dd>{c.quote_value} USD</dd>
      <dt>{t("History observation", "历史观察", "歷史觀察")}</dt><dd>{c.history_value} USD · {c.history_locator}</dd></dl>
    <p>{strategyWord(c.note, language)}</p><References ids={c.evidence_ids} onInspect={onInspect} />
  </article>)}</>;
}

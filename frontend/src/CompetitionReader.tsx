/** B uses the same immutable chart coordinates and evidence as the formal PDF. */
import type { CompetitiveReader, Discovery, HistoryFigure } from "./competitionWire";
import type { ReportLanguage } from "./reportLanguage";
import { ReportTime } from "./presentation/ReportTime";
import { References, strategyRole, strategyText, strategyWord } from "./strategyReaderText";
import styles from "./StrategyResearch.module.css";

type Props = { value: CompetitiveReader; language: ReportLanguage; prefix: string; onInspect: (id: string) => void };
export function CompetitionHistory({ figure: f, language, prefix, onInspect }: Omit<Props, "value"> & { figure: HistoryFigure }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const unknown = t("Unknown", "未知", "未知");
  const start = Date.parse(f.window_start), end = Date.parse(f.window_end);
  const dates = [start, start + (end - start) / 2, end].map(time => new Date(time).toISOString());
  const ticks = [4, 3, 2, 1, 0].map(step => new Intl.NumberFormat(language, {
    minimumFractionDigits: 0, maximumFractionDigits: Math.min(20, Math.max(2, 1 - Math.floor(Math.log10(Number(f.axis_max)))))
  }).format(Number(f.axis_max) * step / 4));
  return <figure className={styles.figure} aria-labelledby={prefix + "-" + f.figure_id}>
    <figcaption id={prefix + "-" + f.figure_id}><h4>{strategyWord(f.title, language)}</h4></figcaption>
    <p className={styles.scope}>Windows / US / Steam / USD · <ReportTime value={f.window_start} /> – <ReportTime value={f.window_end} /></p>
    <p>{t("Dots are observed prices; lines only guide the eye, with breaks at missing observations. They do not estimate intervening prices or establish continuous availability.",
      "圆点为已观察价格；连线仅辅助阅读，缺失值处断开，不估算中间价格或证明持续可购。",
      "圓點為已觀察價格；連線僅輔助閱讀，缺失值處斷開，不估算中間價格或證明持續可購。")}</p>
    <p className={styles.scope}>{t("Price (USD)", "价格（USD）", "價格（USD）")}</p>
    <div className={styles.historyChart}>
      <div className={styles.historyTicks} aria-hidden="true">{ticks.map((tick, i) => <span key={i}>{tick}</span>)}</div>
      <div className={styles.historyCanvas}>
        <svg className={styles.historyPlot} viewBox="0 0 1000 260" preserveAspectRatio="none"
          role="img" aria-label={t("Observed prices over time; exact values are in the observations table below.",
            "已观察价格随时间变化；准确数值见下方观察值表。", "已觀察價格隨時間變化；準確數值見下方觀察值表。")}>
          {[0, 1, 2, 3, 4].map(i => <line key={i} x1="20" x2="980" y1={240 - i * 55} y2={240 - i * 55}
            stroke="var(--gml-line)" vectorEffect="non-scaling-stroke" />)}
          <path d="M20 20 V240 H980" fill="none" stroke="var(--gml-muted)" vectorEffect="non-scaling-stroke" />
          {f.points.map((p, i) => {
            const previous = f.points[i - 1];
            return p.y !== null && previous?.y != null ? <line key={p.locator} data-price-segment=""
              x1={20 + previous.x * .96} y1={240 - previous.y * .22}
              x2={20 + p.x * .96} y2={240 - p.y * .22} stroke="var(--gml-cyan-deep)" vectorEffect="non-scaling-stroke" /> : null;
          })}
          {f.points.filter(p => p.y !== null).map(p => <circle key={p.locator}
            data-x={p.x} data-y={p.y} cx={20 + p.x * .96} cy={240 - p.y! * .22}
            r={4} fill="var(--gml-cyan-deep)" stroke="var(--gml-ink)" strokeWidth={2} vectorEffect="non-scaling-stroke" />)}
        </svg>
        <div className={styles.historyDates}>{dates.map((date, i) => <span key={i}>
          {date.slice(0, 10)}{end - start < 86400000 && <><br />{date.slice(11, 19)}</>}
        </span>)}</div>
        <p className={styles.historyAxis}>{t("Time (UTC)", "时间（UTC）", "時間（UTC）")}</p>
      </div>
    </div>
    <p>{t("Observed range", "已观察价格范围", "已觀察價格範圍")}: {f.observed_minimum ?? unknown} – {f.observed_maximum ?? unknown} USD
      {" · "}{t("Missing observations", "缺失观察数", "缺失觀察數")}: {f.missing_count}</p>
    <p className={styles.limit}>{strategyWord(f.limitation, language)}</p>
    <References ids={[f.evidence_id]} onInspect={onInspect} />
    {f.baseline_observed_at !== null && <p>{t("Pre-window observation (not carried forward)", "窗口前观察（不向后填充）", "視窗前觀察（不向後填補）")}:
      {" "}<ReportTime value={f.baseline_observed_at} /> · {f.baseline_value ?? unknown} USD · {f.baseline_locator}</p>}
    <details><summary>{t("All observations and method", "全部观察值与方法", "全部觀察值與方法")} ({f.points.length})</summary>
      <table className={`${styles.table} ${styles.historyTable}`}><caption>{t("Retained price-change observations", "保留的价格变化观察", "保留的價格變化觀察")}</caption>
        <thead><tr><th scope="col">UTC</th><th scope="col">USD</th><th scope="col">{t("Source row", "来源行", "來源列")}</th></tr></thead>
        <tbody>{f.points.map(p => <tr key={p.locator} id={prefix + "-" + f.figure_id + p.locator} tabIndex={-1}>
          <th scope="row"><ReportTime value={p.observed_at} /></th>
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
    <ul className={styles.candidates}>{value.scope.subjects.map(s => {
      const profile = value.discovery?.assessments.find(p => s.identity === "IGDB:" + p.igdb_id);
      return <li key={s.subject_id}><h5>{s.title} · {strategyRole(s.role, language)}</h5>
        {profile ? <dl>{[
          [t("Platforms", "平台", "平台"), profile.platforms],
          [t("Genres", "类型", "類型"), profile.genres],
          [t("Play modes", "游玩方式", "遊玩方式"), profile.game_modes]
        ].map(([label, names]) => <div key={String(label)}><dt>{label}</dt>
          <dd>{(names as string[]).join(", ") || t("Not reported", "未报告", "未報告")}</dd></div>)}</dl> :
          <p>{t("Comparable profile fields are unavailable.", "可比较的档案字段尚不可用。", "可比較的檔案欄位尚不可用。")}</p>}
        <details><summary>{t("Selection basis", "选择依据", "選擇依據")}</summary><p>{s.selection_reason}</p></details>
        <References ids={value.evidence.filter(e => e.subject_id === s.subject_id && e.source_id === "s-profile-" + s.subject_id).map(e => e.evidence_id)} onInspect={onInspect} />
      </li>;
    })}</ul>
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

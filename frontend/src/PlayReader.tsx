import Button from "./components/ui/button";
import type { CommercialPresentation } from "./commercialWire";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";
import { playGroups, type PlayCoverage, type PlayRow, type PlayFeatures } from "./playWire";
import frame from "./ReportCard.module.css";
import styles from "./PlayReader.module.css";

export const playTitle = (l: ReportLanguage) => strategyText(l,
  "Play modes and player limits", "游玩方式与人数", "遊玩方式與人數");
export const playNote = (l: ReportLanguage) => strategyText(l,
  "IGDB listings describe each platform separately. Co-op limits and total player limits are different; missing or zero limits remain unknown. These records do not confirm current online service availability.",
  "IGDB 按平台记载游玩方式。合作人数上限与总人数上限不同；缺失或零值不代表可玩人数为零。这些记录不能确认当前联机服务是否可用。",
  "IGDB 按平台記載遊玩方式。合作人數上限與總人數上限不同；缺失或零值不代表可玩人數為零。這些紀錄不能確認目前連線服務是否可用。");
export function playPlatform(row: PlayRow, l: ReportLanguage) {
  return row.platform?.name ?? (row.platform ? strategyText(l, "Platform ID ", "平台来源编号 ", "平台來源編號 ") + row.platform.id :
    strategyText(l, "Platform unspecified · entry ", "未注明平台 · 记录 ", "未註明平台 · 紀錄 ") + (row.source_index + 1));
}
const flag = (v: boolean | null, l: ReportLanguage) => v === true ? strategyText(l, "Supported", "支持", "支援") :
  v === false ? strategyText(l, "Not supported", "不支持", "不支援") : strategyText(l, "Not supplied", "未提供", "未提供");
const players = (v: number | null, l: ReportLanguage) => v ? strategyText(l, v + " players", v + " 人", v + " 人") :
  strategyText(l, "Not supplied", "未提供", "未提供");
const extra: [keyof PlayFeatures, string, string, string][] = [
  ["campaigncoop", "Campaign co-op", "战役合作", "戰役合作"],
  ["dropin", "Drop-in play", "中途加入", "中途加入"],
  ["lancoop", "LAN co-op", "局域网合作", "區域網路合作"],
  ["splitscreen", "Split screen", "分屏", "分割畫面"],
  ["splitscreenonline", "Online split screen", "联机分屏", "連線分割畫面"]
];
export function PlayPlatformTable({ row, language }: { row: PlayRow; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const f = row.features;
  return <div className={styles.platform}><table>
    <caption>{playPlatform(row, language)}</caption>
    <thead><tr><th scope="col">{t("Setting", "场景", "情境")}</th>
      <th scope="col">{t("Co-op / player limit", "合作支持／人数上限", "合作支援／人數上限")}</th>
      <th scope="col">{t("Total player limit", "总人数上限", "總人數上限")}</th></tr></thead>
    <tbody>{([
      [t("Local / offline", "本地／离线", "本機／離線"), f.offlinecoop, f.offlinecoopmax, f.offlinemax],
      [t("Online", "联机", "連線"), f.onlinecoop, f.onlinecoopmax, f.onlinemax]
    ] as const).map(([label, supported, coop, total]) => <tr key={label}>
      <th scope="row">{label}</th><td>
        <span className={styles.mobileLabel} aria-hidden="true">{t("Co-op / player limit", "合作支持／人数上限", "合作支援／人數上限")}</span>
        <span>{flag(supported, language)}</span>
        {(supported === true || !!coop) && <span>{t("Limit: ", "上限：", "上限：")}{players(coop, language)}</span>}</td>
      <td><span className={styles.mobileLabel} aria-hidden="true">{t("Total player limit", "总人数上限", "總人數上限")}</span>
        {players(total, language)}</td></tr>)}</tbody>
  </table>
  <details><summary>{t("More play features", "更多游玩特征", "更多遊玩特徵")}</summary>
    <dl className={styles.details}>{extra.map(([key, en, cn, tw]) => <div key={key}>
      <dt>{t(en, cn, tw)}</dt><dd>{flag(f[key] as boolean | null, language)}</dd></div>)}</dl>
  </details></div>;
}
export function PlayCoverageView({ value, language, expanded = false }: {
  value: PlayCoverage; language: ReportLanguage; expanded?: boolean;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const rows = playGroups(value);
  return <>
    {!rows.length && <p>{t("No usable play-mode listing was saved. This does not establish single-player-only play.",
      "未保存可用的游玩方式资料，不能据此判断游戏只能单人游玩。", "未儲存可用的遊玩方式資料，不能據此判斷遊戲只能單人遊玩。")}</p>}
    {!!value.omissions.length && <p className={styles.note}>{t(
      value.omissions.length + " source entries were excluded; usable entries are shown below.",
      value.omissions.length + " 条来源记录未采用，下方保留可用记录。",
      value.omissions.length + " 條來源紀錄未採用，下方保留可用紀錄。")}</p>}
    {(expanded ? rows : rows.slice(0, 3)).map(row => <PlayPlatformTable key={row.id} row={row} language={language} />)}
    {!expanded && rows.length > 3 && <details><summary>{t("Other platforms (" + (rows.length - 3) + ")",
      "其他平台（" + (rows.length - 3) + "）", "其他平台（" + (rows.length - 3) + "）")}</summary>
      {rows.slice(3).map(row => <PlayPlatformTable key={row.id} row={row} language={language} />)}</details>}
  </>;
}
export function PlayEvidence({ value, language }: { value: PlayCoverage; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <section aria-label={playTitle(language)}><h5>{playTitle(language)}</h5>
    <p className={styles.note}>{playNote(language)}</p><PlayCoverageView value={value} language={language} expanded />
    <details><summary>{t("Exact saved play records", "确切保存的玩法记录", "確切儲存的玩法紀錄")}</summary>
      <p>{t("Field values below preserve the source. A zero player limit remains unknown.",
        "以下字段值保留来源原值，人数上限为 0 仍表示未知。", "以下欄位值保留來源原值，人數上限為 0 仍表示未知。")}</p>
      <ul className={styles.raw}>{value.rows.map(row => <li key={row.id}>
        <code>{"/multiplayer_modes/" + row.source_index}</code>{" · ID " + row.id + " · " + playPlatform(row, language)}
        <dl className={styles.details}>{Object.entries(row.features).map(([key, v]) =>
          <div key={key}><dt><code>{key}</code></dt><dd>{v === null ? t("Not supplied", "未提供", "未提供") : String(v)}</dd></div>)}</dl>
      </li>)}</ul>
      {value.omissions.map(o => <p key={o.source_index}><code>{"/multiplayer_modes/" + o.source_index}</code>{": "}{
        ({ invalid_row: t("Invalid entry", "记录无效", "紀錄無效"),
          foreign_game: t("Different game", "属于其他游戏", "屬於其他遊戲"),
          duplicate_id: t("Duplicate relation", "关系记录重复", "關係紀錄重複"),
          conflicting_platform: t("Conflicting platform records", "平台记录冲突", "平台紀錄衝突") })[o.reason]}</p>)}
    </details>
  </section>;
}

export function PlaySection({ value, language, names = {}, onInspect }: {
  value: CommercialPresentation; language: ReportLanguage; names?: Record<string, string>; onInspect: (subjectId: string) => void;
}) {
  const subjects = value.audience?.material?.subjects ?? [];
  if (!subjects.some(s => s.multiplayer)) return null;
  const numbers = new Map(subjects.filter(s => s.source).map((s, i) => [s.subject_id, i + 1]));
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <section className={styles.reader} aria-label={playTitle(language)}>
    <h4>{playTitle(language)}</h4><p className={styles.note}>{playNote(language)}</p>
    {subjects.map((s, i) => {
      const title = names[s.subject_id] ?? s.source?.title ?? t("Saved game ", "已保存游戏 ", "已儲存遊戲 ") + (i + 1);
      const content = <>{s.multiplayer ? <PlayCoverageView value={s.multiplayer} language={language} /> :
        <p>{t("No play material is available for this reading use.", "当前阅读没有可用的游玩方式资料。", "目前閱讀沒有可用的遊玩方式資料。")}</p>}
        {s.multiplayer && <Button onClick={() => onInspect(s.subject_id)}
          aria-label={t("Read play evidence ", "查看玩法证据 ", "查看玩法證據 ") + "[L" + numbers.get(s.subject_id) + "]"}>
          {t("Source details ", "来源详情 ", "來源詳情 ") + "[L" + numbers.get(s.subject_id) + "]"}</Button>}</>;
      return i === 0 ? <article key={s.subject_id} className={frame.card}><h5>{title}</h5>{content}</article> :
        <details key={s.subject_id} className={frame.card}><summary>{title}</summary>{content}</details>;
    })}
  </section>;
}
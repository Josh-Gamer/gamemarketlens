import Button from "./components/ui/button";
import type { AudienceSubject } from "./audienceWire";
import type { CommercialPresentation } from "./commercialWire";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";
import { ReportTime } from "./presentation/ReportTime";
import { AudienceLanguageTable, audienceTitle, languageGap } from "./AudienceLanguageTable";
import { PlayEvidence } from "./PlayReader";
import { CommercialCountryReader, countryTitle } from "./CommercialCountryReader";
import { commercialEvidence } from "./CommercialReader";
import frame from "./ReportCard.module.css";
import styles from "./AudienceReader.module.css";

export function audienceSubjects(value: CommercialPresentation) {
  const commercial = value.phases.flatMap(phase => phase.material?.subjects ?? []);
  const languages = value.audience?.material?.subjects ?? [];
  const ids = [...new Set([...languages.map(row => row.subject_id), ...commercial.map(row => row.subject_id)])];
  return ids.map(id => ({
    id, languages: languages.find(row => row.subject_id === id),
    commercial: commercial.find(row => row.subject_id === id)
  }));
}
function languageStatus(subject: AudienceSubject | undefined, language: ReportLanguage) {
  return subject?.state === "withheld" ? strategyText(language,
    "Language material is not available for this reading use or retention period.",
    "语言资料不适用于当前阅读用途或保管期限。", "語言資料不適用於目前閱讀用途或保管期限。") :
    languageGap(subject?.coverage ?? null, language);
}
export function AudienceSection({ value, language, names = {}, onInspect, onCountry }: {
  value: CommercialPresentation; language: ReportLanguage; names?: Record<string, string>;
  onInspect: (subjectId: string) => void; onCountry: (evidenceId: string) => void;
}) {
  if (!value.audience) return null;
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const subjects = audienceSubjects(value);
  const numbers = new Map(commercialEvidence(value).map((row, index) => [row.id, index + 1]));
  const languageNumbers = new Map((value.audience.material?.subjects ?? []).filter(row => row.source)
    .map((row, index) => [row.subject_id, index + 1]));
  return <div className={styles.reader}>
    <p>{t("Compare the saved geographic estimates and language listings for each game. These separate sources do not measure language demand or localization return.",
      "按游戏查看已保存的地域估计与语言列表。两类来源相互独立，不能据此判断语言需求或本地化回报。",
      "按遊戲查看已儲存的地域估計與語言清單。兩類來源相互獨立，不能據此判斷語言需求或在地化回報。")}</p>
    {!subjects.length && <p>{t("No audience or language material has been saved for this report.",
      "该报告尚未保存受众或语言资料。", "該報告尚未儲存受眾或語言資料。")}</p>}
    {subjects.map((row, index) => {
      const title = names[row.id] ?? row.languages?.source?.title ?? row.commercial?.source?.name ??
        t("Saved game ", "已保存游戏 ", "已儲存遊戲 ") + (index + 1);
      const content = <>
        {row.commercial?.countries ? <>
          <CommercialCountryReader value={row.commercial.countries} language={language} />
          <Button data-report-citation={row.commercial.countries.evidence_id}
            onClick={() => onCountry(row.commercial!.countries!.evidence_id)}
            aria-label={t("Read country evidence ", "查看国家分布证据 ", "查看國家分布證據 ") +
              "[G" + numbers.get(row.commercial.countries.evidence_id) + "]"}>
            {"[G" + numbers.get(row.commercial.countries.evidence_id) + "]"}</Button>
        </> : <p>{countryTitle(language)}{": "}{t("No usable saved distribution.", "没有可用的已保存分布。", "沒有可用的已儲存分布。")}</p>}
        {row.languages?.coverage ? <AudienceLanguageTable coverage={row.languages.coverage} language={language} /> :
          <p>{languageStatus(row.languages, language)}</p>}
        {row.languages?.source && <div className={styles.source}>
          <span>IGDB · {t("Retrieved: ", "采集时间：", "擷取時間：")}<ReportTime value={row.languages.source.retrieved_at} /></span>
          <Button onClick={() => onInspect(row.id)} aria-label={t("Read language evidence ", "查看语言证据 ", "查看語言證據 ") +
            "[L" + languageNumbers.get(row.id) + "]"}>{"[L" + languageNumbers.get(row.id) + "]"}</Button>
        </div>}
      </>;
      return index === 0 ? <article className={frame.card} key={row.id}><h4>{title}</h4>{content}</article> :
        <details className={frame.card} key={row.id}><summary>{title}</summary>{content}</details>;
    })}
  </div>;
}

export function AudienceEvidenceSection({ value, language, prefix, names = {}, onReturn, returnLabel }: {
  value: CommercialPresentation; language: ReportLanguage; prefix: string;
  names?: Record<string, string>; onReturn: () => void; returnLabel?: string;
}) {
  const subjects = value.audience?.material?.subjects.filter(row => row.source && row.coverage) ?? [];
  if (!subjects.length) return null;
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const reason = (key: NonNullable<AudienceSubject["coverage"]>["omissions"][number]["reason"]) => ({
    invalid_row: t("Invalid entry", "记录无效", "紀錄無效"),
    foreign_game: t("Different game", "属于其他游戏", "屬於其他遊戲"),
    duplicate_id: t("Duplicate relation", "关系记录重复", "關係紀錄重複"),
    conflicting_language: t("Conflicting language identity", "语言身份冲突", "語言身分衝突"),
    conflicting_support_type: t("Conflicting support type", "支持类型冲突", "支援類型衝突")
  })[key];
  return <section className={styles.reader} aria-label={audienceTitle(language)}>
    <h3>{subjects.some(s => s.multiplayer) ? t("Language and play source evidence", "语言与玩法来源证据", "語言與玩法來源證據") :
      t("Language source evidence", "语言来源证据", "語言來源證據")}</h3>
    {subjects.map((subject, index) => <article className={frame.card} key={subject.subject_id}
      id={prefix + "-audience-evidence-" + subject.subject_id} tabIndex={-1}>
      <h4>{"[L" + (index + 1) + "] " + (names[subject.subject_id] ?? subject.source!.title)}</h4>
      <p><a href={subject.source!.url} target="_blank" rel="noreferrer">IGDB · {subject.source!.title}</a>
        {" · "}{t("Retrieved: ", "采集时间：", "擷取時間：")}<ReportTime value={subject.source!.retrieved_at} /></p>
      {subject.multiplayer && <PlayEvidence value={subject.multiplayer} language={language} />}
      <AudienceLanguageTable coverage={subject.coverage!} language={language} />
      <details><summary>{subject.multiplayer ? t("Exact saved language relations and excluded entries", "确切保存的语言关系与排除记录", "確切儲存的語言關係與排除紀錄") :
          t("Exact saved relations and excluded entries", "确切保存的关系与排除记录", "確切儲存的關係與排除紀錄")}</summary>
        <p>{t("Game record: ", "游戏档案：", "遊戲檔案：")}{subject.source!.igdb_id}</p>
        <p className={styles.fingerprint}>{t("Snapshot fingerprint: ", "快照指纹：", "快照指紋：")}{subject.source!.content_sha256}</p>
        <ul className={styles.relations}>{subject.coverage!.rows.map(row => <li key={row.id}>
          <code>{"/language_supports/" + row.source_index}</code>{" · ID "}{row.id}
          <dl><dt>{t("Language", "语言", "語言")}</dt><dd>{row.language.name ?? "—"}{" · "}{row.language.native_name ?? "—"}{" · "}{row.language.locale ?? "—"}{" · ID "}{row.language.id}</dd>
            <dt>{t("Source support type", "来源支持类型", "來源支援類型")}</dt><dd>{row.language_support_type.name}{" · ID "}{row.language_support_type.id}</dd>
            <dt>{t("Source entry updated", "来源记录更新时间", "來源紀錄更新時間")}</dt><dd>{row.updated_at ? <ReportTime value={row.updated_at} /> : t("Not supplied", "未提供", "未提供")}</dd></dl>
        </li>)}</ul>
        {subject.coverage!.omissions.map(row => <p key={row.source_index}><code>{"/language_supports/" + row.source_index}</code>{": "}{reason(row.reason)}</p>)}
      </details>
      <Button onClick={onReturn}>{returnLabel ?? t("Return to audience and languages", "返回受众与语言", "返回受眾與語言")}</Button>
    </article>)}
  </section>;
}

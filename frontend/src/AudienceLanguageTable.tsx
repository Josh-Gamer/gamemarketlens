import type { AudienceCoverage, AudienceLanguage, AudienceLanguageRow } from "./audienceWire";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";
import styles from "./AudienceReader.module.css";

export const audienceTitle = (language: ReportLanguage) =>
  strategyText(language, "Audience geography and language support", "受众地域与语言支持", "受眾地域與語言支援");
export const languageTitle = (language: ReportLanguage) =>
  strategyText(language, "Listed language support", "已列出的语言支持", "已列出的語言支援");

export function languageGroups(rows: AudienceLanguageRow[]) {
  const groups = new Map<number, { language: AudienceLanguage; types: string[] }>();
  for (const row of rows) {
    const group = groups.get(row.language.id) ?? { language: row.language, types: [] };
    if (!group.types.includes(row.language_support_type.name)) group.types.push(row.language_support_type.name);
    groups.set(row.language.id, group);
  }
  return [...groups.values()];
}

export function languageGap(coverage: AudienceCoverage | null, language: ReportLanguage) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  if (!coverage) return t("No saved language coverage is available.", "没有可读取的已保存语言资料。", "沒有可讀取的已儲存語言資料。");
  if (coverage.reason === "too_many_relations" || coverage.reason === "projection_too_large")
    return t("The source language list exceeded the accepted size; no shortened list is presented.",
      "来源语言列表超过接受上限，未展示截短的列表。", "來源語言清單超過接受上限，未展示截短的清單。");
  if (coverage.reason === "not_returned" || coverage.reason === "null" || coverage.reason === "empty")
    return t("This source snapshot supplied no language list.", "该来源快照未提供语言列表。", "該來源快照未提供語言清單。");
  return t("No usable language entries were retained.", "未保留可用的语言记录。", "未保留可用的語言紀錄。");
}

export function AudienceLanguageTable({ coverage, language }: { coverage: AudienceCoverage; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const types = [
    { source: "Interface", label: t("Interface", "界面", "介面") },
    { source: "Subtitles", label: t("Subtitles", "字幕", "字幕") },
    { source: "Audio", label: t("Audio", "音频", "音訊") }
  ];
  const groups = languageGroups(coverage.rows);
  return <div className={styles.languages}>
    <p className="gml-report-note">{t(
      "IGDB lists support for this game record, without platform or edition coverage. “Not listed” means unknown, not unsupported. Source language names are retained.",
      "IGDB 列出的是该游戏档案的支持情况，未区分平台或版本。“未列出”表示未知，不代表不支持。语言名称保留来源用语。",
      "IGDB 列出的是該遊戲檔案的支援情況，未區分平台或版本。「未列出」表示未知，不代表不支援。語言名稱保留來源用語。")}</p>
    {groups.length ? <table>
      <caption>{languageTitle(language)}</caption>
      <thead><tr><th scope="col">{t("Language", "语言", "語言")}</th>
        {types.map(type => <th scope="col" key={type.source}>{type.label}</th>)}</tr></thead>
      <tbody>{groups.map(group => {
        const name = group.language.name ?? group.language.native_name ?? group.language.locale!;
        const extra = [group.language.native_name, group.language.locale].filter(
          (label, index, all) => label && label !== name && all.indexOf(label) === index);
        const listed = (source: string) => group.types.some(type => type.toLowerCase() === source.toLowerCase());
        const other = group.types.filter(type => !types.some(known => known.source.toLowerCase() === type.toLowerCase()));
        return <tr key={group.language.id}>
          <th scope="row">{name}{extra.length > 0 && <span className={styles.languageDetail}>{extra.join(" · ")}</span>}
            {other.length > 0 && <span className={styles.languageDetail}>{t("Other source types: ", "其他来源类型：", "其他來源類型：")}{other.join(" · ")}</span>}
          </th>
          {types.map(type => <td key={type.source}>{listed(type.source) ?
            t("Listed", "已列出", "已列出") : t("Not listed", "未列出", "未列出")}</td>)}
        </tr>;
      })}</tbody>
    </table> : <p>{languageGap(coverage, language)}</p>}
    {!!coverage.omissions.length && <p>{t(
      `Excluded source entries: ${coverage.omissions.length}. The usable entries remain above; reasons and original positions are in Evidence.`,
      `${coverage.omissions.length} 条来源记录未收录。上表保留可用记录；具体原因与原始位置见证据。`,
      `${coverage.omissions.length} 條來源紀錄未收錄。上表保留可用紀錄；具體原因與原始位置見證據。`)}</p>}
  </div>;
}

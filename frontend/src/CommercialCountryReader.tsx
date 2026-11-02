import type { CommercialCountries } from "./commercialCountries";
import type { ReportLanguage } from "./reportLanguage";
import { commercialNumber } from "./commercialReaderCopy";
import { strategyText } from "./strategyReaderText";
import styles from "./CommercialCountryReader.module.css";

export function countryTitle(language: ReportLanguage) {
  return strategyText(language, "Estimated players by country", "估计玩家国家分布", "估計玩家國家分布");
}
export function CommercialCountryReader({ value, language, exact = false }: {
  value: CommercialCountries; language: ReportLanguage; exact?: boolean;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const outcome = value.outcome;
  return <div className={styles.countries}>
    <p className="gml-report-note">{t(
      "Supplier estimates for the listed countries only. Percentages are not rescaled to 100%; unlisted countries are not zero. The sample denominator and measurement period were not supplied.",
      "仅列出供应商提供的国家估计。不重新换算为 100%，未列出的国家不代表零。来源未提供样本分母及统计期间。",
      "僅列出供應商提供的國家估計。不重新換算為 100%，未列出的國家不代表零。來源未提供樣本分母及統計期間。")}</p>
    {outcome.rows.length > 0 ? <table>
      <caption>{countryTitle(language)}{exact && t(" — exact saved values", " — 确切保存值", " — 確切儲存值")}</caption>
      <thead><tr><th scope="col">{t("Country code", "国家代码", "國家代碼")}</th>
        <th scope="col">{t("Estimated share", "估计占比", "估計占比")}</th></tr></thead>
      <tbody>{outcome.rows.map(row => <tr key={row.source_code}>
        <th scope="row">{row.source_code}</th>
        <td>{exact ? row.percentage : commercialNumber(row.percentage, language)}%
          {!exact && <meter min={0} max={100} value={Number(row.percentage)} aria-hidden="true" />}
        </td>
      </tr>)}</tbody>
    </table> : <p>{outcome.reason === "not_returned" || outcome.reason === "null" || outcome.reason === "empty" ?
      t("This snapshot contains no country distribution.", "该快照没有国家分布数据。", "該快照沒有國家分布資料。") :
      t("The supplied country distribution could not be used. Other retained estimates remain readable.",
        "来源返回的国家分布无法采用，其他已保存估计仍可阅读。", "來源回傳的國家分布無法採用，其他已儲存估計仍可閱讀。")}</p>}
    {outcome.omissions.length > 0 && <p>{t(
      `Excluded country entries: ${outcome.omissions.length} (invalid code or percentage).`,
      `${outcome.omissions.length} 条国家记录因代码或比例无效而未收录。`,
      `${outcome.omissions.length} 條國家記錄因代碼或比例無效而未收錄。`)}</p>}
    <p className="gml-report-note">{t(
      "Two-letter codes retain the supplier's wording. Country location does not establish language demand or the geographic coverage of sales and other metrics.",
      "两字母代码保留来源用语。国家分布不能证明语言需求，也不代表销量等其他指标的地域覆盖。",
      "兩字母代碼保留來源用語。國家分布不能證明語言需求，也不代表銷量等其他指標的地域涵蓋。")}</p>
  </div>;
}

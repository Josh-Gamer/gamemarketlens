import { useEffect, useRef } from "react";
import Button from "./components/ui/button";
import { CommercialCountryReader, countryTitle } from "./CommercialCountryReader";
import type { ReportLanguage } from "./reportLanguage";
import type { CommercialPresentation, CommercialSubject } from "./commercialWire";
import type { useSavedCommercial } from "./useSavedCommercial";
import { strategyText } from "./strategyReaderText";
import { ReportTime } from "./presentation/ReportTime";
import { commercialField, commercialNumber, commercialTitle, commercialUnit } from "./commercialReaderCopy";
import frame from "./ReportCard.module.css";
import styles from "./CommercialReader.module.css";

export function commercialEvidence(value: CommercialPresentation) {
  return value.phases.flatMap(p => p.material?.subjects.flatMap(s => [
    ...s.metrics.map(metric => ({ id: metric.evidence_id, subject: s, metric, description: null, countries: null })),
    ...(s.description ? [{ id: s.description.evidence_id, subject: s, metric: null, description: s.description, countries: null }] : []),
    ...(s.countries ? [{ id: s.countries.evidence_id, subject: s, metric: null, description: null, countries: s.countries }] : [])
  ]) ?? []);
}
function subjectName(subject: CommercialSubject, names: Record<string, string>, language: ReportLanguage, fallback?: string) {
  return names[subject.subject_id] ?? subject.source?.name ?? (subject.source ?
    "Steam app " + subject.source.steam_app_id : fallback ?? strategyText(language, "Saved subject", "已保存主体", "已儲存主體"));
}
function gapText(subject: CommercialSubject, language: ReportLanguage) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  if (subject.reason === "retention_expired") return t("The permitted retention period for this material has ended.",
    "这部分资料的获准保管期限已结束。", "這部分資料的獲准保管期限已結束。");
  if (subject.reason === "purpose_withheld") return t("This material is not permitted for this reading use.",
    "这部分资料未获准用于当前阅读用途。", "這部分資料未獲准用於目前閱讀用途。");
  if (subject.reason === "collection_result_unknown") return t("The source result could not be confirmed; no retained material is available.",
    "未能确认来源返回结果，没有可供阅读的已保存资料。", "未能確認來源回傳結果，沒有可供閱讀的已儲存資料。");
  if (subject.state === "failed") return t("This source could not be collected. Other saved evidence remains available.",
    "该来源未能完成采集，其他已保存证据仍可阅读。", "該來源未能完成採集，其他已儲存證據仍可閱讀。");
  return t("No usable commercial material was saved for this subject.",
    "该主体没有可用的已保存商业资料。", "該主體沒有可用的已儲存商業資料。");
}
export function CommercialSection({ state, language, names = {}, onInspect }: {
  state: ReturnType<typeof useSavedCommercial>; language: ReportLanguage; names?: Record<string, string>;
  onInspect: (id: string) => void;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const focus = useRef<HTMLDivElement>(null), retryFocus = useRef(false);
  useEffect(() => {
    if (state.busy || !retryFocus.current) return;
    retryFocus.current = false;
    if (document.activeElement === document.body || focus.current?.contains(document.activeElement)) focus.current?.focus();
  }, [state.busy, state.unconfirmed, state.data]);
  const value = state.data?.commercial;
  if (!state.busy && !state.unconfirmed && !value) return null;
  const numbers = new Map(value ? commercialEvidence(value).map((r, i) => [r.id, i + 1]) : []);
  const cite = (id: string) => <Button className={styles.citation} data-report-citation={id}
    onClick={() => onInspect(id)}
    aria-label={t("Read commercial source ", "查看商业数据来源 ", "查看商業資料來源 ") + "[G" + numbers.get(id) + "]"}>
    {"[G" + numbers.get(id) + "]"}</Button>;
  return <div ref={focus} tabIndex={-1} className={styles.reader}>
    <div role="status" aria-live="polite">
      {state.busy && <p>{t("Reading saved commercial material…", "正在读取已保存商业资料…", "正在讀取已儲存商業資料…")}</p>}
      {state.unconfirmed && <div className={frame.card}><p>{t(
        "Saved commercial material could not be confirmed. The rest of this report remains readable.",
        "暂时无法确认已保存的商业资料，报告其他内容仍可阅读。", "暫時無法確認已儲存的商業資料，報告其他內容仍可閱讀。")}</p>
        <Button disabled={!state.canRead || state.busy} onClick={() => { retryFocus.current = true; void state.refresh(); }}>
          {t("Read saved material again", "重新读取已保存资料", "重新讀取已儲存資料")}</Button></div>}
    </div>
    {value && <>
      <p>{t("Gamalytic estimates cover Steam. Sales count direct store purchases. Owners include people who activated a key. Players are owners who played at least once. Average playtime measures hours played. Completion time requires separate evidence.",
        "Gamalytic 估算 Steam 上的游戏表现。销量只计直接购买的份数。拥有者包括通过激活码取得游戏的人，玩家指至少玩过一次的拥有者。平均游玩时长按小时计，通关用时另需资料。",
        "Gamalytic 估算 Steam 上的遊戲表現。銷量只計直接購買的份數。擁有者包括透過序號啟用遊戲的人，玩家指至少玩過一次的擁有者。平均遊玩時數以小時計，通關時間另需資料。")}</p>
      <p className="gml-report-note">{t(
        "The supplier did not provide a common as-of date or geographic coverage. These snapshots do not establish growth, profit or a contemporaneous ranking. Display values are rounded to at most two decimals; exact saved values are in Evidence.",
        "供应商未提供统一统计截止日期及地区范围。这些快照不能证明增长、利润或同期排名。显示值最多保留两位小数，确切保存值见证据。",
        "供應商未提供統一統計截止日期及地區範圍。這些快照不能證明成長、利潤或同期排名。顯示值最多保留兩位小數，確切儲存值見證據。")}</p>
      {value.phases.map(slot => <div className={styles.subjects} key={slot.phase}>
        <h4>{slot.phase === "commercial_target" ? t("Selected game", "目标游戏", "目標遊戲") :
          t("Comparison context", "比较参考", "比較參考")}</h4>
        {slot.state === "not_saved" && <p>{t("No material from this planned part has been saved. Task status is available in the library.",
          "计划中的这部分资料尚未保存。任务状态可在资料库查看。", "計畫中的這部分資料尚未儲存。任務狀態可在資料庫查看。")}</p>}
        {slot.material?.discovery_unavailable && <p>{t("No verified comparison subjects were available.",
          "没有可用的已确认比较主体。", "沒有可用的已確認比較主體。")}</p>}
        {slot.material?.subjects.map((subject, index) => <article key={subject.subject_id} className={frame.card}>
          {(slot.phase !== "commercial_target" || names[subject.subject_id] || subject.source) &&
            <h5>{subjectName(subject, names, language,
              t("Reference game ", "参考游戏 ", "參考遊戲 ") + (index + 1))}</h5>}
          {subject.state !== "available" && <p>{gapText(subject, language)}</p>}
          {!!subject.metrics.length && <dl className={styles.metrics}>{subject.metrics.map(metric => <div key={metric.evidence_id}>
            <dt>{commercialField(metric.estimate.field, language)}</dt>
            <dd>{commercialNumber(metric.estimate.value, language)} {commercialUnit(metric.estimate.field, language)}{cite(metric.evidence_id)}</dd>
          </div>)}</dl>}
          {subject.countries && !value.audience && <details><summary>{countryTitle(language)}</summary>
            <CommercialCountryReader value={subject.countries} language={language} />
            {cite(subject.countries.evidence_id)}
          </details>}
          {subject.source && <p className="gml-report-note">{t("Retrieved: ", "采集时间：", "擷取時間：")}
            <ReportTime value={subject.source.retrieved_at} /></p>}
          {subject.description && <details><summary>{t("Supplier short description", "供应商短描述", "供應商短描述")}</summary>
            <p>{subject.description.text}{cite(subject.description.evidence_id)}</p>
            <p className="gml-report-note">{t("Saved original wording; not a complete store description or independent player testimony.",
              "保留来源原文，不是完整商店介绍或独立玩家证词。", "保留來源原文，不是完整商店介紹或獨立玩家證詞。")}</p>
          </details>}
          {!!subject.field_gaps.length && <details><summary>{t("Coverage notes", "覆盖说明", "涵蓋說明")}</summary>
            <ul>{subject.field_gaps.filter(gap => gap.field !== "totalRevenue" ||
              !subject.field_gaps.some(other => other.field === "revenue" && other.reason === gap.reason)).map(gap => <li key={gap.field}>
              {gap.field === "revenue" || gap.field === "totalRevenue" ? t("Revenue", "收入", "收入") :
                gap.field === "description" ? t("Short description", "短描述", "短描述") :
                  gap.field === "countryData" ? countryTitle(language) : commercialField(gap.field, language)}
              {": "}{gap.reason === "currency_unverified" ? t("currency unverified; no monetary value shown", "货币单位未确认，未展示金额", "貨幣單位未確認，未展示金額") :
                gap.reason === "purpose_withheld" ? t("not permitted for this use", "当前用途未获许可", "目前用途未獲許可") :
                  t("no usable value retained", "未保留可用数值或文字", "未保留可用數值或文字")}
            </li>)}</ul></details>}
        </article>)}
      </div>)}
    </>}
  </div>;
}
export function CommercialEvidenceSection({ value, language, names = {}, prefix, onReturn }: {
  value: CommercialPresentation; language: ReportLanguage; names?: Record<string, string>; prefix: string;
  onReturn: (section: string, citation: string) => void;
}) {
  const rows = commercialEvidence(value);
  if (!rows.length) return null;
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <section className={styles.reader} aria-label={commercialTitle(language)}>
    <h3>{t("Commercial source evidence", "商业数据来源证据", "商業資料來源證據")}</h3>
    {rows.map((row, index) => {
      const inAudience = !!row.countries && !!value.audience;
      return <article className={frame.card} key={row.id} id={prefix + "-commercial-evidence-" + row.id} tabIndex={-1}>
        <h4>{"[G" + (index + 1) + "] " + subjectName(row.subject, names, language)}
          {row.countries && " · " + countryTitle(language)}
          {row.metric && " · " + commercialField(row.metric.estimate.field, language)}</h4>
        {row.metric ? <p className={styles.exact}>{t("Exact saved estimate: ", "确切保存的估算值：", "確切儲存的估算值：")}
          {row.metric.estimate.value} {commercialUnit(row.metric.estimate.field, language)}</p> :
          row.countries ? <CommercialCountryReader value={row.countries} language={language} exact /> :
            <blockquote>{row.description!.text}</blockquote>}
        <dl className={styles.provenance}>
          <dt>{t("Source", "来源", "來源")}</dt><dd>Gamalytic · Steam app {row.subject.source!.steam_app_id}</dd>
          <dt>{t("Retrieved", "采集时间", "擷取時間")}</dt><dd><ReportTime value={row.subject.source!.retrieved_at} /></dd>
          <dt>{t("Provider as-of date", "供应商统计截止日期", "供應商統計截止日期")}</dt>
          <dd>{t("Not supplied", "未提供", "未提供")}</dd>
        </dl>
        <details><summary>{t("Saved source details", "保存的来源明细", "儲存的來源明細")}</summary>
          <p>{row.metric?.locator ?? row.countries?.locator ?? row.description!.locator}</p>
          <p>{t("Snapshot fingerprint: ", "快照指纹：", "快照指紋：")}{row.subject.source!.snapshot_sha256}</p>
        </details>
        <Button onClick={() => onReturn(inAudience ? "audience_context" : "commercial_context", row.id)}>
          {inAudience ? t("Return to audience and languages", "返回受众与语言", "返回受眾與語言") :
            t("Return to scale and play investment", "返回规模与游玩投入", "返回規模與遊玩投入")}</Button>
      </article>;
    })}
  </section>;
}
import { useState } from "react";
import Button from "./components/ui/button";
import { comparisonLabel } from "./marketComparisonCopy";
import type { EventCoverage, EventRef, MarketReply, PricePoint, PriceSource } from "./marketComparisonWire";
import { LibraryTime } from "./presentation/ReportTime";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText, strategyWord } from "./strategyReaderText";

function SourcePrice({ value, language }: { value: PricePoint["before"]; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  if (!value) return t("No observation", "无记录", "無紀錄");
  const deal = value.deal;
  if (!deal) return t("No offer recorded", "未记录报价", "未記錄報價");
  return <>{deal.price.currency} {deal.price.amount} · {t("Regular price", "原价", "原價")} {deal.regular.amount} · {t("Discount", "降价幅度", "降價幅度")} {deal.cut}%</>;
}

function PriceWindow({ source, id, label, language }: { source: PriceSource | null; id: string; label: string; language: ReportLanguage }) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  return <p><a href={"/reports/" + id + "#evidence"}>{label}</a>{source && <> · {source.country} · {source.currency} · {source.platform}
    {" · "}{source.shop === 61 ? "Steam" : t("Store ID ", "商店编号 ", "商店編號 ") + source.shop}<br />
    {t("Observation window", "观察时段", "觀察時段")} <LibraryTime value={source.window_start} /> – <LibraryTime value={source.window_end} /><br />
    {t("Retrieved", "采集时间", "採集時間")} <LibraryTime value={source.retrieved_at} /></>}</p>;
}

function StatementLink({ item, coverage, language }: { item: EventRef; coverage: EventCoverage; language: ReportLanguage }) {
  const version = coverage.version;
  const href = "/reports/" + version.report_id + "#market-event/" + version.original_sha256 + "/" + version.events_sha256 + "/" + item.event_id;
  return <><a href={href}>{strategyWord(item.title, language)}</a>{item.review_status === "limited" &&
    <> · {strategyText(language, "Limited evidence", "证据有限", "證據有限")}</>}</>;
}

export function MarketComparisonResults({ reply, language }: { reply: MarketReply; language: ReportLanguage }) {
  const [limit, setLimit] = useState(12);
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const baseline = t("Baseline", "基线报告", "基線報告"), update = t("Later report", "更新报告", "更新報告");
  if (reply.state !== "ready") return <p role="status">{comparisonLabel(language, reply.state)}</p>;
  const result = reply.comparison;
  if (result.method === "itad-observed-change-log-v1") return <>
    <p role="status">{comparisonLabel(language, result.status)}</p>
    <PriceWindow source={result.before} id={reply.baseline_id} label={baseline} language={language} />
    <PriceWindow source={result.after} id={reply.update_id} label={update} language={language} />
    {result.observations.length > 0 && <><ol>{result.observations.slice(0, limit).map(row => <li key={row.observed_at}>
      <strong>{comparisonLabel(language, row.status)}</strong> · <LibraryTime value={row.observed_at} />
      <div>{baseline} · <SourcePrice value={row.before} language={language} /></div>
      <div>{update} · <SourcePrice value={row.after} language={language} /></div>
      <details><summary>{t("Saved price references", "已保存的价格引用", "已儲存的價格引用")}</summary>
        {row.before && result.before && <p>{baseline} · <code>{result.before.snapshot_sha256}{row.before.locator}</code></p>}
        {row.after && result.after && <p>{update} · <code>{result.after.snapshot_sha256}{row.after.locator}</code></p>}
      </details>
    </li>)}</ol>
    {limit < result.observations.length && <Button type="button" onClick={() => setLimit(limit + 12)}>
      {t("Show more observations", "显示更多价格记录", "顯示更多價格紀錄")} ({Math.min(limit, result.observations.length)}/{result.observations.length})
    </Button>}</>}
  </>;
  const coverage = (label: string, row: EventCoverage) => <p><a href={"/reports/" + row.version.report_id}>{label}</a> · {comparisonLabel(language, row.state)}
    {" · "}<LibraryTime value={row.generated_at} />{row.review_coverage === "incomplete" && <> · {t("Review coverage is incomplete", "审查仅覆盖部分材料", "審查僅涵蓋部分材料")}</>}</p>;
  return <>
    <p role="status">{comparisonLabel(language, result.status)}</p>
    {coverage(baseline, result.baseline)}{coverage(update, result.update)}
    {result.revisions.length > 0 && <ul>{result.revisions.map(link => {
      const original = result.statements.find(row => row.before?.event_id === link.baseline_statement)?.before;
      const revised = result.statements.find(row => row.after?.event_id === link.update_revising_statement)?.after;
      return <li key={link.update_revising_statement}><strong>{comparisonLabel(language, link.kind)}</strong>
        {original && <div>{baseline} · <StatementLink item={original} coverage={result.baseline} language={language} /></div>}
        {revised && <div>{update} · <StatementLink item={revised} coverage={result.update} language={language} /></div>}
      </li>;
    })}</ul>}
    {result.status === "compared" && !result.statements.length && <p>{t("Neither review published an event about the selected game for this view.", "两次审查均无可在此展示的目标游戏事件。", "兩次審查均無可在此顯示的目標遊戲事件。")}</p>}
    {result.statements.length > 0 && <ol>{result.statements.map(row => <li key={(row.before?.event_id ?? "") + "/" + (row.after?.event_id ?? "")}>
      <strong>{comparisonLabel(language, row.status)}</strong>
      {row.before && <div>{baseline} · <StatementLink item={row.before} coverage={result.baseline} language={language} /></div>}
      {row.after && <div>{update} · <StatementLink item={row.after} coverage={result.update} language={language} /></div>}
    </li>)}</ol>}
  </>;
}

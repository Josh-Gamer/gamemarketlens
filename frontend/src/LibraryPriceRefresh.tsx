import { useEffect, useId, useRef, useState } from "react";
import { CompetitionHistory } from "./CompetitionReader";
import Button from "./components/ui/button";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { LibraryTime } from "./presentation/ReportTime";
import type { Reading, Refresh, RefreshScope } from "./priceRefreshWire";
import { useReportWorkflow } from "./reportWorkflow";
import { strategyText } from "./strategyReaderText";

const labels = {
  offered: ["A price update is available for this report.", "这份报告可更新一次价格。", "這份報告可更新一次價格。"],
  waiting: ["Waiting for IsThereAnyDeal. You can reopen this update from the library.", "正在等待 IsThereAnyDeal。你可以从资料库重开这次更新。", "正在等待 IsThereAnyDeal。你可以從資料庫重開這次更新。"],
  sent_unconfirmed: ["The request was dispatched. Its result has not been confirmed.", "价格请求已派发，结果尚未确认。", "價格請求已派發，結果尚未確認。"],
  received: ["New prices have been received. The saved version is being prepared.", "已收到新价格，正在准备可重开的版本。", "已收到新價格，正在準備可重開的版本。"],
  saved: ["Price update saved.", "价格更新已保存。", "價格更新已儲存。"],
  expired: ["The collection window ended before dispatch.", "本次采集期限已到，价格请求未派发。", "本次採集期限已到，價格請求未派發。"],
  cancelled: ["The price update was cancelled before dispatch.", "价格更新已在派发前取消。", "價格更新已在派發前取消。"],
  retired: ["This price update is no longer retained.", "这次价格更新的保留期已结束。", "這次價格更新的保留期已結束。"],
} as const;

function PriceReading({ reading }: { reading: Reading }) {
  const { language } = useInterfaceLanguage(), prefix = useId();
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const sources = useRef<HTMLDetailsElement>(null);
  function inspect() {
    if (sources.current) {
      sources.current.open = true;
      sources.current.querySelector("summary")?.focus();
    }
  }
  const chartChanges = "changes" in reading ? reading.changes : null;
  return <>
    {chartChanges && <p>{chartChanges.observations || chartChanges.preceding_observation
      ? t("The recorded dates or prices differ between the two observations.", "两次观察记录的日期或价格有变化。", "兩次觀察記錄的日期或價格有變化。")
      : t("Both snapshots contain the same dated price observations.", "两份快照记录了相同的价格和观察日期。", "兩份快照記錄了相同的價格和觀察日期。")}</p>}
    {(["updated", "baseline"] as const).map(side => {
      const source = side === "baseline" ? reading.before_source : reading.after_source;
      const title = side === "baseline" ? t("Original observation", "原报告的观察", "原報告的觀察") : t("Updated observation", "本次更新的观察", "本次更新的觀察");
      const value = reading[side];
      return <details key={side} open={side === "updated"}>
        <summary>{title} · <LibraryTime value={source.retrieved_at} /></summary>
        {"points" in value
          ? <CompetitionHistory figure={value} language={language} prefix={prefix + side} onInspect={inspect} />
          : <><p>{t("Observed price range", "已观察的价格范围", "已觀察的價格範圍")} · {value.minimum === null ? t("Unknown", "未知", "未知") : source.currency + " " + value.minimum + " – " + value.maximum}</p>
            <p>{t("Observations", "观察数", "觀察數")} · {value.observation_count} · {t("Missing prices", "缺失价格数", "缺失價格數")} · {value.missing_count}</p></>}
      </details>;
    })}
    <details ref={sources}><summary>{t("Sources for this update", "本次更新的来源", "本次更新的來源")}</summary>
      <p><a href={"/reports/" + reading.report_id + "#market-price/" + reading.original + "/" + reading.run_id + "/" + reading.before_source.snapshot_sha256}>
        {t("Open the original report", "查看原报告", "查看原報告")}</a></p>
      {[reading.before_source, reading.after_source].map(source => <p key={source.snapshot_sha256}>
        IsThereAnyDeal · Steam · {source.country} / {source.platform} / {source.currency} · <LibraryTime value={source.retrieved_at} /><br />
        <LibraryTime value={source.window_start} /> – <LibraryTime value={source.window_end} /><br /><code>{source.snapshot_sha256}</code>
      </p>)}
    </details>
  </>;
}

export function LibraryPriceRefresh({ baseline, scope }: { baseline: string; scope: RefreshScope }) {
  const workflow = useReportWorkflow(), { language } = useInterfaceLanguage();
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const pending = useRef<AbortController | null>(null);
  const queryButton = useRef<HTMLButtonElement>(null);
  const [status, setStatus] = useState<"idle" | "busy" | "read" | "unknown">("idle");
  const [row, setRow] = useState<Refresh | null>(null);
  useEffect(() => {
    const stop = () => { pending.current?.abort(); pending.current = null; };
    const unregister = workflow.onInvalidation(() => { stop(); setRow(null); setStatus("idle"); });
    return () => { unregister(); stop(); };
  }, [workflow]);
  async function perform(start: boolean) {
    if (pending.current || !workflow.current()) return;
    // A new status replaces the start button; keep keyboard focus on its read action.
    if (start) queryButton.current?.focus();
    const controller = new AbortController();
    pending.current = controller; setStatus("busy"); setRow(null);
    const active = () => pending.current === controller && workflow.current();
    try {
      const reply = await workflow.priceRefresh(baseline, scope, start, controller.signal);
      if (active()) { setRow(reply.data?.refresh ?? null); setStatus(reply.data ? "read" : "unknown"); }
    } catch {
      if (active()) setStatus("unknown");
    } finally {
      if (pending.current === controller) pending.current = null;
    }
  }
  const stateText: readonly [string, string, string] | null = row ? labels[row.state] : null;
  return <section>
    <Button ref={queryButton} type="button" aria-disabled={status === "busy"} onClick={() => void perform(false)}>
      {t("Check price update", "查看价格更新", "查看價格更新")}</Button>
    {status === "busy" && <p role="status">{t("Contacting the server…", "正在联系服务器…", "正在聯絡伺服器…")}</p>}
    {status === "unknown" && <p role="alert">{t("The update status is unknown. Check its status again.", "暂时无法确认更新状态。请再次查看。", "暫時無法確認更新狀態。請再次查看。")}</p>}
    {status === "read" && <p role="status">{stateText ? strategyText(language, ...stateText) :
      t("No price update is available for this selection.", "所选报告和范围目前没有可用的价格更新。", "所選報告和範圍目前沒有可用的價格更新。")}</p>}
    {row && ["offered", "waiting", "received"].includes(row.state) && <Button type="button" onClick={() => void perform(true)}>
      {row.state === "offered" ? t("Request one price update", "获取一次价格更新", "取得一次價格更新") :
        t("Continue this update", "继续本次更新", "繼續本次更新")}</Button>}
    {row?.state === "saved" && <PriceReading reading={row.reading} />}
  </section>;
}

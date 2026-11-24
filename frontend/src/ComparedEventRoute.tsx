import { useEffect, useRef } from "react";
import { useLocation } from "react-router";
import type { NewsData } from "./newsWire";
import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";

const eventFragment = /^#market-event\/([0-9a-f]{64})\/([0-9a-f]{64})\/([a-z][a-z0-9_-]{0,79})$/;

export function ComparedEventRoute({ reportId, data, enabled, view, select, prefix, language }: {
  reportId: string; data: NewsData | null; enabled: boolean; view: string;
  select: (view: string) => void; prefix: string; language: ReportLanguage;
}) {
  const location = useLocation(), handled = useRef<string | null>(null);
  const match = enabled && location.pathname === "/reports/" + reportId ? location.hash.match(eventFragment) : null;
  const loaded = data?.report_id === reportId;
  const eventId = loaded && match && match[1] === data.original_sha256 && match[2] === data.news?.saved_sha256 &&
    data.news.events.some(row => row.event.event_id === match[3]) ? match[3] : null;
  useEffect(() => {
    if (!eventId || handled.current === location.key) return;
    if (view !== "report") { select("report"); return; }
    const target = document.getElementById(prefix + "-news-event-" + eventId);
    if (target) { target.focus(); target.scrollIntoView({ block: "start" }); handled.current = location.key; }
  }, [eventId, location.key, view, select, prefix]);
  return match && loaded && !eventId ? <p role="status">{strategyText(language,
    "The cited event version is no longer available in this report.",
    "这份报告中已无法读取比较时引用的事件版本。", "這份報告中已無法讀取比較時引用的事件版本。")}</p> : null;
}

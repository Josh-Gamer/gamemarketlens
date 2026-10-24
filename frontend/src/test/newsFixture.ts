import raw from "./news-reader.json";
import { isNewsPresentation, type NewsPresentation } from "../newsWire";

// Native SC43 queued-worker output using simulated providers, 2026-10-24.
// The later strategy failed in this case; both independently saved C events survived.
export function newsFixture(): NewsPresentation {
  const value: unknown = structuredClone(raw);
  if (!isNewsPresentation(value)) throw new Error("Native synthetic news projection differs");
  return value;
}

// Presentation-only extension, not new source or model acceptance evidence.
export function datedNewsFixture(): NewsPresentation {
  const value = newsFixture(), row = value.events[0];
  const retained = value.evidence.find(r => row.evidence_ids.includes(r.evidence.evidence_id))!;
  const excerpt = "The fictional expansion is planned for November 2026. An exact launch day is not announced.";
  retained.evidence.statement = excerpt;
  row.event.title = { en: "Expansion planned for November", zh_cn: "计划于十一月推出扩展", zh_tw: "計畫於十一月推出擴充" };
  row.event.summary = { en: "The retained announcement describes a planned expansion; it does not confirm release.",
    zh_cn: "所留公告描述了一项扩展计划，并未证实已经发布。", zh_tw: "所留公告描述了一項擴充計畫，並未證實已經發布。" };
  row.event.quotes = [{ record_sha256: retained.evidence.original_sha256, text: excerpt }];
  row.event.state = "reported_plan";
  row.event.planned = { quote: row.event.quotes[0], expression: "November 2026",
    calendar: { year: 2026, month: 11, day: null, timezone_basis: "source_calendar_unspecified_zone" } };
  if (!isNewsPresentation(value)) throw new Error("Synthetic date presentation differs");
  return value;
}

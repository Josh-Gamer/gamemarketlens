import { datedNewsFixture } from "../src/test/newsFixture";
import { isNewsPresentation } from "../src/newsWire";

// Reading-only scenarios. These do not establish real model quality.
export function semanticReaderFixture(mode: string) {
  const news = datedNewsFixture(), first = news.events[0];
  const related = structuredClone(first);
  related.event.event_id = "synthetic-related-event";
  related.event.title = { en: "A separate retained update", zh_cn: "另一条已保存动态", zh_tw: "另一條已儲存動態" };
  related.event.relation = "duplicate_report";
  related.event.related_event_id = first.event.event_id;
  news.events = [first, related];
  if (mode !== "legacy") {
    for (const row of news.events) row.subject_review = "named_subject_and_relation";
  }
  if (mode === "relation_omitted") {
    related.event.relation = "none";
    related.event.related_event_id = null;
    related.relation_omitted = true;
  }
  if (mode === "subject_excluded") {
    news.events = [first];
    news.excluded_events = 1;
  }
  if (!isNewsPresentation(news)) throw new Error("Invalid semantic reading fixture");
  return news;
}

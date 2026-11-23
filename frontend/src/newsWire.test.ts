import { expect, it } from "vitest";
import { newsFixture, datedNewsFixture } from "./test/newsFixture";
import { isNewsPresentation, newsGuard, type NewsPresentation } from "./newsWire";
import { newsCalendarLabel } from "./NewsReader";

it("accepts independently saved C after strategy failed, binding root id and exact original hash", () => {
  const news = newsFixture(), report_id = "report-0123456789ab", original_sha256 = "a".repeat(64);
  const value = { report_id, original_sha256, news };
  expect(news.events).toHaveLength(2);
  expect(newsGuard(report_id, original_sha256)(value)).toBe(true);
  expect(newsGuard(report_id, "b".repeat(64))(value)).toBe(false);
  expect(newsGuard("report-1123456789ab")(value)).toBe(false);
  expect(newsGuard(report_id)({ ...value, news: null })).toBe(true);
  for (const review_status of ["available", "registered", "settled", "published", "closed"]) {
    expect(newsGuard(report_id, original_sha256)({ ...value, review_status })).toBe(true);
  }
  expect(newsGuard(report_id)({ ...value, review_status: "complete" })).toBe(false);
  expect(newsGuard(report_id)({ ...value, review_status: "available", grant: {} })).toBe(false);
});
it("preserves source-calendar precision and supports channel-specific evidence permission", () => {
  const value = datedNewsFixture(), e = value.events[0].event;
  expect(newsCalendarLabel(e.planned!.calendar!)).toBe("2026-11");
  expect(e.occurred).toBeNull();
  value.evidence[0].evidence.pdf_allowed = false;
  expect(isNewsPresentation(value)).toBe(true);
  value.evidence[0].evidence.web_allowed = false;
  expect(isNewsPresentation(value)).toBe(false);
});
it.each([
  (v: NewsPresentation) => { v.events[0].evidence_ids = ["missing"]; },
  (v: NewsPresentation) => { v.events[0].event.quotes[0].text = "Not present in the saved excerpt"; },
  (v: NewsPresentation) => { v.events[0].event.quotes[0].record_sha256 = "b".repeat(64); },
  (v: NewsPresentation) => { v.events[0].event.subject_id = "wrong-subject"; },
  (v: NewsPresentation) => { v.events[0].event.relation = "revision"; v.events[0].event.related_event_id = v.events[0].event.event_id; },
  (v: NewsPresentation) => { v.evidence[0].evidence.source_url = "javascript:alert(1)"; },
  (v: NewsPresentation) => { v.collection[0].visible_excerpt_count = 0; },
  (v: NewsPresentation) => { v.state = "no_usable_news_evidence"; },
])("rejects mismatched evidence, unsafe links or contradictory saved coverage %#", mutate => {
  const value = newsFixture(); mutate(value); expect(isNewsPresentation(value)).toBe(false);
});
it("allows finite source failure without discarding the independent event", () => {
  const value = newsFixture(), removed = value.collection[0].subject_id;
  value.collection[0] = { ...value.collection[0], state: "failed", reason: "news_timeout",
    permitted_excerpt_count: null, visible_excerpt_count: 0 };
  value.events = value.events.filter(r => r.event.subject_id !== removed);
  value.evidence = value.evidence.filter(r => r.evidence.subject_id !== removed);
  expect(isNewsPresentation(value)).toBe(true);
  expect(value.events).toHaveLength(1);
});
it("retains all-failed news as an absence record, never as proof of zero real events", () => {
  const value = newsFixture(); value.events = []; value.evidence = []; value.state = "no_usable_news_evidence";
  value.review_coverage = null;
  value.collection = value.collection.map(c => ({ ...c, state: "failed", reason: "news_timeout",
    permitted_excerpt_count: null, visible_excerpt_count: 0 }));
  expect(isNewsPresentation(value)).toBe(true);
});
it("does not normalize an impossible day or replace a relative date with retrieval time", () => {
  const value = datedNewsFixture(), time = value.events[0].event.planned!;
  time.calendar = { year: 2026, month: 2, day: 30, timezone_basis: "source_calendar_unspecified_zone" };
  expect(isNewsPresentation(value)).toBe(false);
  time.calendar = null;
  expect(isNewsPresentation(value)).toBe(true);
});

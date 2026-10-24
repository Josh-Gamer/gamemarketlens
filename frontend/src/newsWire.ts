import { keys, reportId, utc, type Guard } from "./bffWire";
import { hash, ids, integer, key, list, one, text } from "./strategyWirePrimitives";
import type { StrategyEvidence, Wording } from "./strategyWire";

export interface NewsCalendar {
  year: number; month: number | null; day: number | null;
  timezone_basis: "source_calendar_unspecified_zone";
}
export interface NewsQuote { record_sha256: string; text: string }
export interface NewsTime { quote: NewsQuote; expression: string; calendar: NewsCalendar | null }
export interface NewsEvent {
  event_id: string; subject_id: string; title: Wording; summary: Wording;
  state: "reported_occurrence" | "reported_plan" | "undetermined";
  quotes: NewsQuote[]; occurred: NewsTime | null; planned: NewsTime | null; updated: NewsTime | null;
  relation: "none" | "duplicate_report" | "revision"; related_event_id: string | null;
  semantic_review_required: true;
}
export interface NewsEventRow {
  event: NewsEvent; evidence_ids: string[]; review_status: "supported" | "limited"; review_reason: Wording;
  interpretation: "source_reported_event"; independent_fact_confirmation: false;
}
export interface NewsEvidence {
  evidence: StrategyEvidence; publication_id: string; source_title: string; source_author: string;
  feed_name: string; reported_url_kind: "internal" | "external"; publisher_verified: false;
  published_at: string; locally_truncated: boolean; capture_extent: "bounded_projection_only";
}
const failureReasons = ["news_timeout", "news_rate_limited", "news_unavailable", "news_upstream", "news_response_invalid"] as const;
const queueReasons = ["source_queue_busy", "source_wait_expired"] as const;
export interface NewsCoverage {
  subject_id: string; steam_app_id: number; publication_window_start: string; publication_window_end: string;
  requested_items: number; state: "received" | "failed" | "not_started";
  reason: typeof failureReasons[number] | typeof queueReasons[number] | null;
  permitted_excerpt_count: number | null; visible_excerpt_count: number;
}
export interface NewsPresentation {
  version: "news-reader-v1"; saved_sha256: string; completed_at: string;
  state: "reviewed" | "no_usable_news_evidence" | "no_verified_news_identity";
  collection: NewsCoverage[]; identity_gaps: { subject_id: string; reason: string }[];
  events: NewsEventRow[]; evidence: NewsEvidence[];
  review_coverage: "complete_for_retained_input" | "incomplete" | null;
  excluded_events: number; withheld_events: number;
}
export interface NewsData { report_id: string; original_sha256: string; news: NewsPresentation | null }
// The server validates translated meaning against retained evidence. Repeating the
// historical ordered-digit heuristic here would reject valid calendar wording.
const word = (v: unknown): v is Wording => keys(v, ["en", "zh_cn", "zh_tw"]) &&
  [v.en, v.zh_cn, v.zh_tw].every(s => text(s) && !s.includes("[["));
const quote = (v: unknown): v is NewsQuote => keys(v, ["record_sha256", "text"]) &&
  hash(v.record_sha256) && text(v.text, 1200) && !!v.text.trim();
function calendar(v: unknown): v is NewsCalendar {
  if (!keys(v, ["year", "month", "day", "timezone_basis"]) || !integer(v.year, 1, 9999) ||
    !(v.month === null || integer(v.month, 1, 12)) ||
    !(v.day === null || integer(v.day, 1, 31)) || v.month === null && v.day !== null ||
    v.timezone_basis !== "source_calendar_unspecified_zone") return false;
  const year = v.year, month = v.month as number | null, day = v.day as number | null;
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return day === null || day <= [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month! - 1];
}
const eventTime = (v: unknown): v is NewsTime => keys(v, ["quote", "expression", "calendar"]) &&
  quote(v.quote) && text(v.expression, 160) && v.quote.text.includes(v.expression) &&
  (v.calendar === null || calendar(v.calendar));
function event(v: unknown): v is NewsEvent {
  return keys(v, ["event_id", "subject_id", "title", "summary", "state", "quotes", "occurred", "planned",
    "updated", "relation", "related_event_id", "semantic_review_required"]) &&
    key(v.event_id) && key(v.subject_id) && word(v.title) && word(v.summary) &&
    one(v.state, ["reported_occurrence", "reported_plan", "undetermined"]) &&
    list(v.quotes, quote, 1, 8) && [v.occurred, v.planned, v.updated].every(t => t === null || eventTime(t)) &&
    (v.state === "reported_occurrence" || v.occurred === null) &&
    one(v.relation, ["none", "duplicate_report", "revision"]) &&
    (v.relation === "none" ? v.related_event_id === null : key(v.related_event_id) && v.related_event_id !== v.event_id) &&
    v.semantic_review_required === true;
}
const eventRow = (v: unknown): v is NewsEventRow => keys(v, ["event", "evidence_ids", "review_status",
  "review_reason", "interpretation", "independent_fact_confirmation"]) &&
  event(v.event) && ids(v.evidence_ids, 1, 20) && one(v.review_status, ["supported", "limited"]) &&
  word(v.review_reason) && v.interpretation === "source_reported_event" && v.independent_fact_confirmation === false;
function evidence(v: unknown): v is NewsEvidence {
  if (!keys(v, ["evidence", "publication_id", "source_title", "source_author", "feed_name", "reported_url_kind",
    "publisher_verified", "published_at", "locally_truncated", "capture_extent"]) ||
    !key(v.publication_id) || !text(v.source_title, 500) || typeof v.source_author !== "string" ||
    v.source_author.length > 300 || !text(v.feed_name, 160) || !one(v.reported_url_kind, ["internal", "external"]) ||
    v.publisher_verified !== false || !utc(v.published_at) || typeof v.locally_truncated !== "boolean" ||
    v.capture_extent !== "bounded_projection_only") return false;
  const e = v.evidence;
  if (!keys(e, ["evidence_id", "subject_id", "source_id", "source_url", "attribution", "original_fact_id", "locator",
    "section", "statement", "observed_at", "time_basis", "retrieved_at", "original_sha256", "content_sha256",
    "nature", "reading_extent", "model_allowed", "web_allowed", "pdf_allowed"]) ||
    ![e.evidence_id, e.subject_id, e.source_id, e.original_fact_id].every(key) ||
    !text(e.source_url, 2000) || !text(e.attribution, 300) || !text(e.locator, 500) ||
    e.section !== "recent_developments" || !text(e.statement, 6000) || !utc(e.observed_at) || !utc(e.retrieved_at) ||
    e.observed_at !== e.retrieved_at || e.time_basis !== "retrieved_snapshot" ||
    !hash(e.original_sha256) || !hash(e.content_sha256) || e.nature !== "testimony" ||
    e.reading_extent !== "bounded_excerpt" || e.web_allowed !== true ||
    typeof e.pdf_allowed !== "boolean" || typeof e.model_allowed !== "boolean") return false;
  try { const url = new URL(e.source_url); return url.protocol === "https:" && !url.username && !url.password; }
  catch { return false; }
}
const coverage = (v: unknown): v is NewsCoverage => keys(v, ["subject_id", "steam_app_id",
  "publication_window_start", "publication_window_end", "requested_items", "state", "reason",
  "permitted_excerpt_count", "visible_excerpt_count"]) &&
  key(v.subject_id) && integer(v.steam_app_id, 1, 2147483647) &&
  utc(v.publication_window_start) && utc(v.publication_window_end) &&
  Date.parse(v.publication_window_start) < Date.parse(v.publication_window_end) &&
  integer(v.requested_items, 1, 20) && integer(v.visible_excerpt_count, 0, v.requested_items) &&
  (v.state === "received" ? v.reason === null && integer(v.permitted_excerpt_count, 0, v.requested_items) &&
    v.visible_excerpt_count <= v.permitted_excerpt_count :
    v.permitted_excerpt_count === null && v.visible_excerpt_count === 0 &&
      (v.state === "failed" && one(v.reason, failureReasons) || v.state === "not_started" && one(v.reason, queueReasons)));
const unique = (values: string[]) => new Set(values).size === values.length;

export function isNewsPresentation(v: unknown): v is NewsPresentation {
  if (!keys(v, ["version", "saved_sha256", "completed_at", "state", "collection", "identity_gaps", "events", "evidence",
    "review_coverage", "excluded_events", "withheld_events"]) ||
    v.version !== "news-reader-v1" || !hash(v.saved_sha256) || !utc(v.completed_at) ||
    !one(v.state, ["reviewed", "no_usable_news_evidence", "no_verified_news_identity"]) ||
    !list(v.collection, coverage, 0, 6) ||
    !list(v.identity_gaps, (g): g is { subject_id: string; reason: string } =>
      keys(g, ["subject_id", "reason"]) && key(g.subject_id) && text(g.reason, 80), 0, 6) ||
    !list(v.events, eventRow, 0, 20) || !list(v.evidence, evidence, 0, 20) ||
    !one(v.review_coverage, ["complete_for_retained_input", "incomplete", null]) ||
    !integer(v.excluded_events, 0, 20) || !integer(v.withheld_events, 0, 20)) return false;
  if (!unique(v.collection.map(c => c.subject_id)) || !unique(v.identity_gaps.map(g => g.subject_id)) ||
    !unique(v.events.map(r => r.event.event_id)) || !unique(v.evidence.map(r => r.evidence.evidence_id)) ||
    v.state !== "reviewed" && (v.events.length > 0 || v.evidence.length > 0 || v.review_coverage !== null ||
      v.excluded_events !== 0 || v.withheld_events !== 0) ||
    v.state === "reviewed" && v.review_coverage === null) return false;
  const records = new Map(v.evidence.map(r => [r.evidence.evidence_id, r.evidence]));
  const events = new Map(v.events.map(r => [r.event.event_id, r.event]));
  for (const row of v.events) {
    const e = row.event;
    if (!row.evidence_ids.every(id => records.get(id)?.subject_id === e.subject_id)) return false;
    const bound = row.evidence_ids.map(id => records.get(id)!);
    const times = [e.occurred, e.planned, e.updated].filter((t): t is NewsTime => t !== null);
    if (![...e.quotes, ...times.map(t => t.quote)].every(q =>
      bound.some(b => b.original_sha256 === q.record_sha256 && b.statement.includes(q.text)))) return false;
    const visited = new Set([e.event_id]);
    let related = e.related_event_id;
    while (related !== null) {
      const prior = events.get(related);
      if (!prior || visited.has(related) || prior.subject_id !== e.subject_id) return false;
      visited.add(related); related = prior.related_event_id;
    }
  }
  const collection = v.collection, retained = v.evidence;
  return collection.every(c => retained.filter(r => r.evidence.subject_id === c.subject_id).length === c.visible_excerpt_count) &&
    retained.every(r => collection.some(c => c.subject_id === r.evidence.subject_id));
}
export function newsGuard(id: string, originalSha256?: string): Guard<NewsData> {
  return (v): v is NewsData => keys(v, ["report_id", "original_sha256", "news"]) &&
    reportId(v.report_id) && v.report_id === id && hash(v.original_sha256) &&
    (originalSha256 === undefined || v.original_sha256 === originalSha256) &&
    (v.news === null || isNewsPresentation(v.news));
}

import { keys, reportId, utc, uuid, type Guard } from "./bffWire";
import { eventWording } from "./newsWire";
import type { Wording } from "./strategyWire";
import { hash, ids, integer, key, list, one } from "./strategyWirePrimitives";

export type MarketScope = "prices" | "events";
const priceStates = ["compared", "same_snapshot", "no_observations", "missing_history", "incomparable"] as const;
const pointStates = ["added", "unchanged", "value_changed", "unknown", "outside_comparison_window"] as const;
const eventStates = ["compared", "incomparable_scope", "review_unavailable"] as const;
const statementStates = ["same_statement", "newly_included", "unresolved_match", "not_reobserved"] as const;

type Money = { amount: string; currency: string; amountInt: number };
type Observation = { locator: string; deal: { price: Money; regular: Money; cut: number } | null };
export type PricePoint = { observed_at: string; status: typeof pointStates[number]; before: Observation | null; after: Observation | null };
export type PriceSource = { snapshot_sha256: string; retrieved_at: string; window_start: string; window_end: string; currency: string; country: string; platform: string; shop: number };
type PriceResult = { method: "itad-observed-change-log-v1"; status: typeof priceStates[number]; before: PriceSource | null; after: PriceSource | null; observations: PricePoint[] };

export type EventRef = { event_id: string; title: Wording; evidence_ids: string[]; review_status: "supported" | "limited" };
export type ComparedStatement = { status: typeof statementStates[number]; before: EventRef | null; after: EventRef | null };
type Revision = { kind: "reported_revision" | "reported_plan_date_change"; baseline_statement: string; update_prior_statement: string; update_revising_statement: string };
export type EventCoverage = { version: { report_id: string; original_sha256: string; events_sha256: string | null }; generated_at: string; review_coverage: "incomplete" | "complete_for_retained_input" | null; state: "reviewed" | "no_usable_news_evidence" | "no_verified_news_identity" | "no_saved_review" };
type EventResult = { method: "reviewed-target-statements-v1"; status: typeof eventStates[number]; baseline: EventCoverage; update: EventCoverage; statements: ComparedStatement[]; revisions: Revision[] };
export type MarketReply = { baseline_id: string; update_id: string; scope: MarketScope } & (
  { state: "ready"; comparison: PriceResult | EventResult } |
  { state: "missing_analysis" | "update_not_later"; comparison: null }
);

const currency = (v: unknown): v is string => typeof v === "string" && /^[A-Z]{3}$/.test(v);
function money(v: unknown): v is Money {
  return keys(v, ["amount", "amountInt", "currency"]) && typeof v.amount === "string" &&
    /^\d{1,10}(?:\.\d{1,12})?$/.test(v.amount) && Number(v.amount) <= 1e9 &&
    integer(v.amountInt, 0, Number.MAX_SAFE_INTEGER) && currency(v.currency);
}
function observation(v: unknown): v is Observation {
  return keys(v, ["locator", "deal"]) && typeof v.locator === "string" &&
    /^\/events\/(0|[1-9]\d{0,2})$/.test(v.locator) && Number(v.locator.slice(8)) < 512 &&
    (v.deal === null || keys(v.deal, ["price", "regular", "cut"]) && money(v.deal.price) &&
      money(v.deal.regular) && v.deal.price.currency === v.deal.regular.currency && integer(v.deal.cut, 0, 100));
}
function pricePoint(v: unknown): v is PricePoint {
  return keys(v, ["observed_at", "status", "before", "after"]) && utc(v.observed_at) && one(v.status, pointStates) &&
    (v.before === null || observation(v.before)) && (v.after === null || observation(v.after)) &&
    (v.before !== null || v.after !== null);
}
function priceSource(v: unknown): v is PriceSource {
  return keys(v, ["snapshot_sha256", "response_sha256", "retrieved_at", "window_start", "window_end", "itad_id", "country", "currency", "platform", "shop"]) &&
    hash(v.snapshot_sha256) && hash(v.response_sha256) && utc(v.retrieved_at) && utc(v.window_start) && utc(v.window_end) &&
    uuid(v.itad_id) && typeof v.country === "string" && /^[A-Z]{2}$/.test(v.country) &&
    currency(v.currency) && v.platform === "Windows" && integer(v.shop, 0, 2147483647);
}
function analysisVersion(v: unknown, id: string): boolean {
  return keys(v, ["selection", "original_sha256", "artifact_sha256"]) && keys(v.selection, ["report_id", "run_id"]) &&
    v.selection.report_id === id && uuid(v.selection.run_id) && hash(v.original_sha256) && hash(v.artifact_sha256);
}
function prices(v: unknown, first: string, second: string): v is PriceResult {
  return keys(v, ["method", "baseline", "update", "before", "after", "status", "observations"]) &&
    v.method === "itad-observed-change-log-v1" && analysisVersion(v.baseline, first) && analysisVersion(v.update, second) &&
    (v.before === null || priceSource(v.before)) && (v.after === null || priceSource(v.after)) &&
    one(v.status, priceStates) && list(v.observations, pricePoint, 0, 1024) &&
    (v.status === "compared" || v.observations.length === 0);
}
function eventRef(v: unknown): v is EventRef {
  return keys(v, ["event_id", "title", "evidence_ids", "review_status"]) && key(v.event_id) && eventWording(v.title) &&
    ids(v.evidence_ids, 1, 23) && one(v.review_status, ["supported", "limited"]);
}
function statement(v: unknown): v is ComparedStatement {
  return keys(v, ["status", "before", "after"]) && one(v.status, statementStates) &&
    (v.before === null || eventRef(v.before)) && (v.after === null || eventRef(v.after)) &&
    (v.status === "same_statement" ? v.before !== null && v.after !== null :
      v.status === "newly_included" ? v.before === null && v.after !== null :
      v.status === "not_reobserved" ? v.before !== null && v.after === null : (v.before === null) !== (v.after === null));
}
function revision(v: unknown): v is Revision {
  return keys(v, ["kind", "baseline_statement", "update_prior_statement", "update_revising_statement"]) &&
    one(v.kind, ["reported_revision", "reported_plan_date_change"]) &&
    [v.baseline_statement, v.update_prior_statement, v.update_revising_statement].every(key);
}
function coverage(v: unknown, id: string): v is EventCoverage {
  return keys(v, ["version", "generated_at", "state", "review_coverage"]) &&
    keys(v.version, ["report_id", "original_sha256", "events_sha256"]) && v.version.report_id === id &&
    hash(v.version.original_sha256) && (v.version.events_sha256 === null || hash(v.version.events_sha256)) &&
    (v.version.events_sha256 === null) === (v.state === "no_saved_review") && utc(v.generated_at) &&
    one(v.state, ["reviewed", "no_usable_news_evidence", "no_verified_news_identity", "no_saved_review"]) &&
    one(v.review_coverage, [null, "incomplete", "complete_for_retained_input"]);
}
function events(v: unknown, first: string, second: string): v is EventResult {
  if (!keys(v, ["method", "baseline", "update", "channel", "status", "statements", "revisions"]) ||
    v.method !== "reviewed-target-statements-v1" || v.channel !== "web" || !one(v.status, eventStates) ||
    !coverage(v.baseline, first) || !coverage(v.update, second) ||
    !list(v.statements, statement, 0, 40) || !list(v.revisions, revision, 0, 20)) return false;
  if (v.status !== "compared") return !v.statements.length && !v.revisions.length;
  const oldIds = new Set(v.statements.map(row => row.before?.event_id));
  const newIds = new Set(v.statements.map(row => row.after?.event_id));
  return v.baseline.state === "reviewed" && v.update.state === "reviewed" && v.revisions.every(link =>
    oldIds.has(link.baseline_statement) && newIds.has(link.update_prior_statement) && newIds.has(link.update_revising_statement));
}
export function marketComparisonGuard(first: string, second: string, scope: MarketScope): Guard<MarketReply> {
  return (v): v is MarketReply => reportId(first) && reportId(second) && first !== second &&
    keys(v, ["baseline_id", "update_id", "scope", "state", "comparison"]) &&
    v.baseline_id === first && v.update_id === second && v.scope === scope &&
    (v.state === "ready" ? (scope === "prices" ? prices(v.comparison, first, second) : events(v.comparison, first, second)) :
      v.comparison === null && (v.state === "update_not_later" || scope === "prices" && v.state === "missing_analysis"));
}

import { keys, reportId, utc, uuid, type Guard } from "./bffWire";
import { historyFigure, type HistoryFigure } from "./competitionWire";
import { eventWording } from "./newsWire";
import type { Wording } from "./strategyWire";
import { hash, ids, integer, key, list, one } from "./strategyWirePrimitives";

export type MarketScope = "prices" | "events" | "price_chart";
const priceStates = ["compared", "same_snapshot", "no_observations", "missing_history", "incomparable"] as const;
const pointStates = ["added", "unchanged", "value_changed", "unknown", "outside_comparison_window"] as const;
const eventStates = ["compared", "incomparable_scope", "review_unavailable"] as const;
const statementStates = ["same_statement", "newly_included", "unresolved_match", "not_reobserved"] as const;

type Money = { amount: string; currency: string; amountInt: number };
type Observation = { locator: string; deal: { price: Money; regular: Money; cut: number } | null };
export type PricePoint = { observed_at: string; status: typeof pointStates[number]; before: Observation | null; after: Observation | null };
export type PriceSource = { snapshot_sha256: string; itad_id: string; retrieved_at: string; window_start: string; window_end: string; currency: string; country: string; platform: string; shop: number };
type PriceResult = { method: "itad-observed-change-log-v1"; status: typeof priceStates[number]; baseline: SavedVersion; update: SavedVersion; before: PriceSource | null; after: PriceSource | null; observations: PricePoint[] };

export type SavedVersion = {
  selection: { report_id: string; run_id: string }; original_sha256: string; artifact_sha256: string;
};
export type ChartResult = {
  method: "saved-price-chart-v1"; status: typeof priceStates[number]; baseline: SavedVersion; update: SavedVersion;
  before: PriceSource | null; after: PriceSource | null; baseline_specification_sha256: string | null; figure: HistoryFigure | null;
  changes: { geometry: boolean; observations: boolean; preceding_observation: boolean; source_rows: boolean } | null;
};

export type EventRef = { event_id: string; title: Wording; evidence_ids: string[]; review_status: "supported" | "limited" };
export type ComparedStatement = { status: typeof statementStates[number]; before: EventRef | null; after: EventRef | null };
type Revision = { kind: "reported_revision" | "reported_plan_date_change"; baseline_statement: string; update_prior_statement: string; update_revising_statement: string };
export type EventCoverage = { version: { report_id: string; original_sha256: string; events_sha256: string | null }; generated_at: string; review_coverage: "incomplete" | "complete_for_retained_input" | null; state: "reviewed" | "no_usable_news_evidence" | "no_verified_news_identity" | "no_saved_review" };
type EventResult = { method: "reviewed-target-statements-v1"; status: typeof eventStates[number]; baseline: EventCoverage; update: EventCoverage; statements: ComparedStatement[]; revisions: Revision[] };
export type MarketReply = { baseline_id: string; update_id: string; scope: MarketScope; version_sha256?: string | null } & (
  { state: "ready"; comparison: PriceResult | EventResult | ChartResult } |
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
export function isPriceSource(v: unknown): v is PriceSource {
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
    (v.before === null || isPriceSource(v.before)) && (v.after === null || isPriceSource(v.after)) &&
    one(v.status, priceStates) && list(v.observations, pricePoint, 0, 1024) &&
    (v.status === "compared" || v.observations.length === 0);
}
function chart(v: unknown, first: string, second: string): v is ChartResult {
  if (!keys(v, ["method", "baseline", "update", "status", "before", "after", "baseline_specification_sha256", "figure", "changes"]) ||
    v.method !== "saved-price-chart-v1" || !analysisVersion(v.baseline, first) || !analysisVersion(v.update, second) ||
    !one(v.status, priceStates) || !(v.before === null || isPriceSource(v.before)) || !(v.after === null || isPriceSource(v.after))) return false;
  if (v.status === "missing_history" || v.status === "incomparable") {
    return (v.status === "missing_history") === (v.before === null || v.after === null) &&
      v.figure === null && v.changes === null && v.baseline_specification_sha256 === null;
  }
  if (!v.before || !v.after || v.before.itad_id !== v.after.itad_id || v.before.country !== v.after.country ||
    v.before.currency !== v.after.currency || v.before.platform !== v.after.platform || v.before.shop !== v.after.shop) return false;
  const sameSnapshot = v.before.snapshot_sha256 === v.after.snapshot_sha256;
  if ((v.status === "same_snapshot") !== sameSnapshot) return false;
  return historyFigure(v.figure) && hash(v.baseline_specification_sha256) &&
    v.figure.snapshot_sha256 === v.after.snapshot_sha256 && v.figure.window_start === v.after.window_start &&
    v.figure.window_end === v.after.window_end && v.figure.shop === v.after.shop && v.figure.country === v.after.country &&
    v.figure.currency === v.after.currency && v.figure.platform === v.after.platform &&
    keys(v.changes, ["geometry", "observations", "preceding_observation", "source_rows"]) &&
    Object.values(v.changes).every(value => typeof value === "boolean");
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

export type SavedMarketVersion = {
  baseline_id: string; update_id: string; scope: MarketScope; version_sha256: string; saved_at: string;
};
export type MarketVersionPage = { available: boolean; versions: SavedMarketVersion[]; next_after: string | null };

export function savedVersionGuard(first: string, second?: string, scope?: MarketScope, digest?: string): Guard<SavedMarketVersion> {
  return (v): v is SavedMarketVersion => keys(v, ["baseline_id", "update_id", "scope", "version_sha256", "saved_at"]) &&
    v.baseline_id === first && reportId(first) && reportId(v.update_id) && v.update_id !== first &&
    (second === undefined || second === v.update_id) && one(v.scope, ["prices", "events", "price_chart"]) &&
    (scope === undefined || scope === v.scope) && hash(v.version_sha256) &&
    (digest === undefined || digest === v.version_sha256) && utc(v.saved_at);
}
export function marketPageGuard(first: string, after: string | null): Guard<MarketVersionPage> {
  return (v): v is MarketVersionPage => {
    if (!keys(v, ["available", "versions", "next_after"]) || typeof v.available !== "boolean" ||
      !list(v.versions, savedVersionGuard(first), 0, 12)) return false;
    const rows = v.versions;
    return (v.available || rows.length === 0) &&
      rows.every((row, i) => row.version_sha256 > (i ? rows[i - 1].version_sha256 : after ?? "")) &&
      (v.next_after === null || rows.length === 12 && rows[11].version_sha256 === v.next_after);
  };
}

export function marketComparisonGuard(first: string, second: string, scope: MarketScope): Guard<MarketReply> {
  const readers = { prices, price_chart: chart, events };
  return (v): v is MarketReply => reportId(first) && reportId(second) && first !== second &&
    (keys(v, ["baseline_id", "update_id", "scope", "state", "comparison"]) ||
      keys(v, ["baseline_id", "update_id", "scope", "state", "comparison", "version_sha256"]) &&
      (v.version_sha256 === null || v.state === "ready" && hash(v.version_sha256))) &&
    v.baseline_id === first && v.update_id === second && v.scope === scope &&
    (v.state === "ready" ? readers[scope](v.comparison, first, second) :
      v.comparison === null && (v.state === "update_not_later" || scope !== "events" && v.state === "missing_analysis"));
}

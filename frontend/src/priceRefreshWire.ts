import { instant, keys, record, reportId, utc, uuid, type Guard } from "./bffWire";
import { historyFigure, type HistoryFigure } from "./competitionWire";
import { isPriceSource, type PriceSource } from "./marketComparisonWire";
import { decimal, hash, integer, list, one } from "./strategyWirePrimitives";

export type RefreshScope = "chart" | "analysis";
const pendingStates = ["offered", "waiting", "sent_unconfirmed", "received", "expired", "cancelled", "retired"] as const;
type Pending = typeof pendingStates[number];
type Summary = { observation_count: number; missing_count: number; minimum: string | null; maximum: string | null };
type Sources = { before_source: PriceSource; after_source: PriceSource; original: string; run_id: string; analysis: string; report_id: string };
type Chart = { baseline: HistoryFigure; updated: HistoryFigure; changes: { geometry: boolean; observations: boolean; preceding_observation: boolean; source_rows: boolean } };
export type Reading = Sources & (Chart | { baseline: Summary; updated: Summary });
type Selection = { operation: string; original: string; scope: RefreshScope; snapshot: string | null; version: string | null };
export type Refresh = Selection & ({ state: Pending } | { state: "saved"; reading: Reading });
type PriceVersion = { operation: string; observed_at: string };
type Availability = "eligible" | "limited" | "disabled" | "unavailable" | "offer_expired";
export type PriceLibraryReply = { refresh: Refresh | null } & ({
  availability: Availability; retry_at: string | null; offer: string | null; versions: PriceVersion[];
} | { availability?: undefined });

function boundChart(v: unknown, source: PriceSource): v is HistoryFigure {
  return historyFigure(v) && v.snapshot_sha256 === source.snapshot_sha256 && v.window_start === source.window_start &&
    v.window_end === source.window_end && v.shop === source.shop && v.currency === source.currency &&
    v.country === source.country && v.platform === source.platform;
}

function summary(v: unknown, source: PriceSource): v is Summary {
  if (!keys(v, ["method", "window_start", "window_end", "currency", "shop", "country", "platform", "observation_count",
    "missing_count", "minimum", "maximum", "extrema_locators", "locator_limit", "coverage"])) return false;
  const locator = (v: unknown): v is string => typeof v === "string" && /^\/events\/(0|[1-9]\d{0,2})$/.test(v) && Number(v.slice(8)) < 512;
  if (v.method !== "observed-change-extrema-v1" || v.coverage !== "change_log_only" || v.locator_limit !== 12 ||
    !list(v.extrema_locators, locator, 0, 12) || !utc(v.window_start) || !utc(v.window_end) ||
    instant(v.window_start) !== instant(source.window_start) || instant(v.window_end) !== instant(source.window_end) ||
    v.currency !== source.currency || v.shop !== source.shop || v.country !== source.country || v.platform !== source.platform ||
    !integer(v.observation_count, 0, 512) || !integer(v.missing_count, 0, v.observation_count)) return false;
  return v.missing_count === v.observation_count ? v.minimum === null && v.maximum === null :
    decimal(v.minimum) && decimal(v.maximum) && Number(v.minimum) >= 0 && Number(v.maximum) >= Number(v.minimum);
}

export function priceRefreshGuard(report: string, scope: RefreshScope): Guard<PriceLibraryReply> {
  return (reply): reply is PriceLibraryReply => {
    if (!reportId(report) || !record(reply)) return false;
    if (Object.keys(reply).length !== 1 || !Object.hasOwn(reply, "refresh")) {
      if (!keys(reply, ["refresh", "availability", "retry_at", "offer", "versions"]) ||
        !one(reply.availability, ["eligible", "limited", "disabled", "unavailable", "offer_expired"] as const) ||
        (reply.availability === "eligible" ? !uuid(reply.offer) : reply.offer !== null) ||
        (reply.retry_at !== null && (!utc(reply.retry_at) || reply.availability !== "limited")) ||
        !list(reply.versions, (v): v is PriceVersion => keys(v, ["operation", "observed_at"]) &&
          uuid(v.operation) && utc(v.observed_at), 0, 9) ||
        new Set(reply.versions.map(v => v.operation)).size !== reply.versions.length) return false;
    }
    const row = reply.refresh;
    if (row === null) return true;
    if (!record(row)) return false;
    const fields = ["operation", "state", "scope", "original", "snapshot", "version"];
    if (!uuid(row.operation) || row.scope !== scope || !hash(row.original)) return false;
    if (row.state !== "saved") {
      if (!keys(row, fields) || !one(row.state, pendingStates)) return false;
      if (row.state === "retired") return (row.snapshot === null || hash(row.snapshot)) && (row.version === null || hash(row.version));
      return row.version === null && (row.state === "received" ? hash(row.snapshot) : row.snapshot === null);
    }
    if (!keys(row, [...fields, "reading"]) || !hash(row.snapshot) || !hash(row.version)) return false;
    const r = row.reading;
    const common = ["before_source", "after_source", "original", "analysis", "run_id", "report_id", "baseline", "updated"];
    if (!keys(r, scope === "chart" ? [...common, "changes"] : common) || r.report_id !== report ||
      r.original !== row.original || !hash(r.analysis) || !uuid(r.run_id) || !isPriceSource(r.before_source) || !isPriceSource(r.after_source)) return false;
    const before = r.before_source, after = r.after_source;
    if (after.snapshot_sha256 !== row.snapshot || before.itad_id !== after.itad_id ||
      before.country !== "US" || before.currency !== "USD" || before.shop !== 61 ||
      before.country !== after.country || before.currency !== after.currency || before.shop !== after.shop ||
      instant(before.window_end)! > instant(before.retrieved_at)! || instant(after.window_end)! > instant(after.retrieved_at)! ||
      instant(after.retrieved_at)! <= instant(before.retrieved_at)!) return false;
    if (scope === "analysis") return summary(r.baseline, before) && summary(r.updated, after);
    return keys(r.changes, ["geometry", "observations", "preceding_observation", "source_rows"]) &&
      Object.values(r.changes).every(v => typeof v === "boolean") && boundChart(r.baseline, before) &&
      boundChart(r.updated, after) && r.updated.specification_sha256 === row.version &&
      r.baseline.subject_id === r.updated.subject_id && r.baseline.evidence_id === r.updated.evidence_id;
  };
}

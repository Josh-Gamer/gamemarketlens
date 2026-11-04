/** Closed B projection; A retains its independent version and original bindings. */
import { instant, keys, utc, type Guard } from "./bffWire";
import { hash, ids, integer, key, list, one, text, wording } from "./strategyWirePrimitives";
import type { NumericContext, ReviewedFinding, StrategyPresentationV1, StrategyRole, StrategyScope, StrategySubject, Wording } from "./strategyWire";

export interface CollectedSubject {
  origin: "direct_source_collection"; subject_id: string; title: string;
  role: Exclude<StrategyRole, "target">; identity: string; selection_reason: string;
  discovery_sha256: string; discovery_locator: string;
}
export interface CompetitionScope extends Omit<StrategyScope, "subjects"> {
  subjects: [StrategySubject, ...(StrategySubject | CollectedSubject)[]];
}
export interface HistoryPoint {
  locator: string; observed_at: string; value: string | null;
  x: number; y: number | null; annotate: boolean;
}
export interface HistoryFigure {
  version: "strategy-history-figure-v1"; figure_id: string; subject_id: string; evidence_id: string;
  kind: "price_history"; method: "dated-change-log-points-v1"; snapshot_sha256: string;
  window_start: string; window_end: string; currency: "USD"; shop: 61; platform: "Windows"; country: "US";
  points: HistoryPoint[]; baseline_locator: string | null; baseline_observed_at: string | null;
  baseline_value: string | null; axis_max: string; observed_minimum: string | null;
  observed_maximum: string | null; missing_count: number; title: Wording; limitation: Wording;
  dataset_sha256: string; specification_sha256: string;
}
export interface Candidate {
  igdb_id: number; title: string; url: string; locator: string; basis: "provider_similar_games";
}
export interface CandidateDecision {
  igdb_id: number; role: Exclude<StrategyRole, "target"> | null; reason: string;
}
export interface ProfileAssessment {
  igdb_id: number; source_sha256: string; source_url: string; retrieved_at: string;
  platforms: string[]; genres: string[]; game_modes: string[];
}
export interface Discovery {
  assessments: ProfileAssessment[]; source_sha256: string; source_url: string; retrieved_at: string;
  state: "not_returned" | "returned"; received_count: number; omitted_count: number;
  candidates: Candidate[]; decisions: CandidateDecision[];
}
export interface PriceDisagreement {
  conflict_id: string; subject_id: string; observed_at: string; currency: "USD"; region: "US";
  platform: "Windows"; shop: "itad-shop-61"; quote_value: string; history_value: string;
  evidence_ids: [string, string]; history_locator: string; note: Wording;
}
export interface CompetitionPresentation extends Omit<StrategyPresentationV1, "version" | "scope"> {
  version: "strategy-reader-v2"; scope: CompetitionScope;
  history_figures: HistoryFigure[]; discovery: Discovery | null; conflicts: PriceDisagreement[];
}
export interface SemanticPresentationV3 extends Omit<CompetitionPresentation, "version" | "findings"> {
  version: "strategy-reader-v3"; partial: boolean;
  findings: (ReviewedFinding & { numeric_context: NumericContext[] })[];
}
export interface SemanticPresentationV4 extends Omit<SemanticPresentationV3, "version"> {
  version: "strategy-reader-v4";
  exclusions: import("./strategyExclusions").ReaderExclusion[];
}
export interface SemanticPresentationV5 extends Omit<SemanticPresentationV4, "version"> {
  version: "strategy-reader-v5";
  source_bindings: import("./strategySourceBindings").ReaderSourceBinding[];
}
export type SemanticPresentation = SemanticPresentationV3 | SemanticPresentationV4 | SemanticPresentationV5;
export type CompetitiveReader = CompetitionPresentation | SemanticPresentation;
const role = (v: unknown) => one(v, ["direct_competitor", "experience_reference", "commercial_reference"]);
const igdbId = (v: unknown) => integer(v, 1, 2147483647);
const event = (v: unknown): v is string => typeof v === "string" && /^\/events\/[0-9]{1,3}$/.test(v);
const igdbUrl = (v: unknown): v is string => text(v, 2000) &&
  /^https:\/\/www\.igdb\.com\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?\/?$/.test(v);
const priceParts = /^(\d{1,13})(?:\.(\d{1,20}))?(?:E([+-]?\d{1,2}))?$/;
const price = (v: unknown): v is string => {
  if (typeof v !== "string") return false;
  const parts = priceParts.exec(v);
  if (!parts) return false;
  const exponent = Number(parts[3] ?? 0);
  return exponent >= -20 && exponent <= 12 &&
    20 + exponent >= (parts[2]?.length ?? 0) && Number(v) <= 1e12;
};
const nullablePrice = (v: unknown): v is string | null => v === null || price(v);
const collected = (v: unknown): v is CollectedSubject => keys(v, ["origin", "subject_id", "title", "role",
  "identity", "selection_reason", "discovery_sha256", "discovery_locator"]) &&
  v.origin === "direct_source_collection" && key(v.subject_id) && text(v.title, 300) && role(v.role) &&
  typeof v.identity === "string" && /^IGDB:[1-9][0-9]{0,9}$/.test(v.identity) && text(v.selection_reason) &&
  hash(v.discovery_sha256) && typeof v.discovery_locator === "string" && /^\/similar_games\/[0-9]{1,2}$/.test(v.discovery_locator);
export function competitionScope(v: unknown, savedSubject: Guard<StrategySubject>): v is CompetitionScope {
  return keys(v, ["purpose", "platform", "region", "as_of", "recent_days", "history_days", "subjects"]) &&
    text(v.purpose, 300) && text(v.platform, 100) && text(v.region, 100) && utc(v.as_of) &&
    integer(v.recent_days, 1, 365) && integer(v.history_days, 1, 730) &&
    list(v.subjects, (s): s is StrategySubject | CollectedSubject => savedSubject(s) || collected(s), 1, 6) &&
    savedSubject(v.subjects[0]) && v.subjects[0].role === "target" &&
    v.subjects.slice(1).every(s => s.role !== "target") &&
    new Set(v.subjects.map(s => s.subject_id)).size === v.subjects.length &&
    new Set(v.subjects.map(s => s.identity)).size === v.subjects.length;
}
const point = (v: unknown): v is HistoryPoint => keys(v, ["locator", "observed_at", "value", "x", "y", "annotate"]) &&
  event(v.locator) && utc(v.observed_at) && nullablePrice(v.value) && integer(v.x, 0, 1000) &&
  (v.y === null || integer(v.y, 0, 1000)) && typeof v.annotate === "boolean";
const scaled = (s: string) => {
  // Pydantic Decimal may encode a retained sub-cent value as 1E-12.
  const parts = priceParts.exec(s)!;
  const fraction = parts[2] ?? "", exponent = Number(parts[3] ?? 0);
  return BigInt(parts[1] + fraction) * 10n ** BigInt(20 + exponent - fraction.length);
};
const position = (value: bigint, maximum: bigint) => Number((value * 2000n + maximum) / (maximum * 2n));
export const historyFigure = (v: unknown): v is HistoryFigure => {
  if (!keys(v, ["version", "figure_id", "subject_id", "evidence_id", "kind", "method", "snapshot_sha256",
    "window_start", "window_end", "currency", "shop", "platform", "country", "points", "baseline_locator",
    "baseline_observed_at", "baseline_value", "axis_max", "observed_minimum", "observed_maximum", "missing_count",
    "title", "limitation", "dataset_sha256", "specification_sha256"]) ||
    v.version !== "strategy-history-figure-v1" || v.kind !== "price_history" || v.method !== "dated-change-log-points-v1" ||
    !key(v.figure_id) || !key(v.subject_id) || !key(v.evidence_id) || !hash(v.snapshot_sha256) ||
    !utc(v.window_start) || !utc(v.window_end) || v.currency !== "USD" || v.shop !== 61 || v.platform !== "Windows" || v.country !== "US" ||
    !list(v.points, point, 0, 512) || !price(v.axis_max) || Number(v.axis_max) <= 0 ||
    !nullablePrice(v.observed_minimum) || !nullablePrice(v.observed_maximum) ||
    !integer(v.missing_count, 0, 512) || !wording(v.title) || !wording(v.limitation) ||
    !hash(v.dataset_sha256) || !hash(v.specification_sha256) ||
    !(v.baseline_locator === null || event(v.baseline_locator)) ||
    !(v.baseline_observed_at === null || utc(v.baseline_observed_at)) || !nullablePrice(v.baseline_value)) return false;
  const start = instant(v.window_start)!, end = instant(v.window_end)!, axis = scaled(v.axis_max);
  if (end <= start || new Set(v.points.map(p => p.locator)).size !== v.points.length ||
    v.points.filter(p => p.annotate).length > 12 || (v.baseline_locator === null) !== (v.baseline_observed_at === null) ||
    (v.baseline_observed_at !== null && instant(v.baseline_observed_at)! >= start) ||
    (v.baseline_locator === null && v.baseline_value !== null) ||
    (v.baseline_value !== null && Number(v.baseline_value) > 1e9)) return false;
  const values = v.points.flatMap(p => p.value === null ? [] : [scaled(p.value)]);
  const minimum = values.length ? values.reduce((a, b) => a < b ? a : b) : null;
  const maximum = values.length ? values.reduce((a, b) => a > b ? a : b) : null;
  return (v.observed_minimum === null ? null : scaled(v.observed_minimum)) === minimum &&
    (v.observed_maximum === null ? null : scaled(v.observed_maximum)) === maximum &&
    v.missing_count === v.points.filter(p => p.value === null).length && v.points.every((p, i, points) => {
      const time = instant(p.observed_at)!;
      return time >= start && time <= end && (!i || time > instant(points[i - 1].observed_at)!) &&
        p.x === position(time - start, end - start) && (p.value === null ? p.y === null && !p.annotate :
          scaled(p.value) <= axis && p.y === position(scaled(p.value), axis));
    });
};
const candidate = (v: unknown): v is Candidate => keys(v, ["igdb_id", "title", "url", "locator", "basis"]) &&
  igdbId(v.igdb_id) && text(v.title, 180) && igdbUrl(v.url) && typeof v.locator === "string" &&
  /^\/similar_games\/[0-9]{1,3}$/.test(v.locator) && v.basis === "provider_similar_games";
const decision = (v: unknown): v is CandidateDecision => keys(v, ["igdb_id", "role", "reason"]) &&
  igdbId(v.igdb_id) && (v.role === null || role(v.role)) && text(v.reason);
const assessment = (v: unknown): v is ProfileAssessment => keys(v, ["igdb_id", "source_sha256",
  "source_url", "retrieved_at", "platforms", "genres", "game_modes"]) && igdbId(v.igdb_id) &&
  hash(v.source_sha256) && igdbUrl(v.source_url) && utc(v.retrieved_at) &&
  [v.platforms, v.genres, v.game_modes].every(x => list(x, (s): s is string => text(s, 200), 0, 12));
const discovery = (v: unknown): v is Discovery => keys(v, ["assessments", "source_sha256", "source_url",
  "retrieved_at", "state", "received_count", "omitted_count", "candidates", "decisions"]) &&
  list(v.assessments, assessment, 0, 6) && hash(v.source_sha256) && igdbUrl(v.source_url) && utc(v.retrieved_at) &&
  one(v.state, ["not_returned", "returned"]) && integer(v.received_count, 0, 128) &&
  integer(v.omitted_count, 0, 108) && list(v.candidates, candidate, 0, 20) && list(v.decisions, decision, 0, 20) &&
  v.received_count === v.candidates.length + v.omitted_count &&
  (v.state !== "not_returned" || v.received_count === 0) &&
  new Set(v.candidates.map(c => c.igdb_id)).size === v.candidates.length &&
  new Set(v.candidates.map(c => c.locator)).size === v.candidates.length &&
  new Set(v.decisions.map(d => d.igdb_id)).size === v.decisions.length &&
  v.candidates.length === v.decisions.length && v.candidates.every(c => (v.decisions as CandidateDecision[]).some(d => d.igdb_id === c.igdb_id)) &&
  new Set(v.assessments.map(a => a.igdb_id)).size === v.assessments.length;
const conflict = (v: unknown): v is PriceDisagreement => keys(v, ["conflict_id", "subject_id", "observed_at",
  "currency", "region", "platform", "shop", "quote_value", "history_value", "evidence_ids", "history_locator", "note"]) &&
  key(v.conflict_id) && key(v.subject_id) && utc(v.observed_at) && v.currency === "USD" && v.region === "US" &&
  v.platform === "Windows" && v.shop === "itad-shop-61" && price(v.quote_value) && price(v.history_value) &&
  scaled(v.quote_value) !== scaled(v.history_value) && ids(v.evidence_ids, 2, 2) && event(v.history_locator) && wording(v.note);
export function competitionExtras(v: Record<string, unknown>): v is Record<string, unknown> &
  Pick<CompetitionPresentation, "history_figures" | "discovery" | "conflicts"> {
  return list(v.history_figures, historyFigure, 0, 6) && (v.discovery === null || discovery(v.discovery)) &&
    list(v.conflicts, conflict, 0, 30);
}
export function competitionRelations(v: Pick<CompetitionPresentation, "evidence" | "history_figures" | "discovery" | "conflicts"> &
  { scope: StrategyScope | CompetitionScope }): boolean {
  const facts = new Map(v.evidence.map(e => [e.evidence_id, e]));
  const subjects = new Map(v.scope.subjects.map(s => [s.subject_id, s]));
  const d = v.discovery, cutoff = instant(v.scope.as_of)!;
  return new Set(v.history_figures.map(f => f.figure_id)).size === v.history_figures.length &&
    new Set(v.history_figures.map(f => f.subject_id)).size === v.history_figures.length &&
    new Set(v.conflicts.map(c => c.conflict_id)).size === v.conflicts.length &&
    v.history_figures.every(f => {
      const e = facts.get(f.evidence_id);
      return e?.subject_id === f.subject_id && e.original_sha256 === f.snapshot_sha256 &&
        e.locator === "/events" && instant(f.window_end)! <= cutoff &&
        instant(f.window_end)! - instant(f.window_start)! <= BigInt(v.scope.history_days) * 86400000000n &&
        f.platform === v.scope.platform && f.country === v.scope.region;
    }) &&
    v.conflicts.every(c => c.evidence_ids.every(id => facts.get(id)?.subject_id === c.subject_id) &&
      v.history_figures.some(f => f.subject_id === c.subject_id && c.evidence_ids.includes(f.evidence_id) &&
        f.points.some(p => p.locator === c.history_locator && instant(p.observed_at) === instant(c.observed_at) &&
          p.value !== null && scaled(p.value) === scaled(c.history_value)))) &&
    (d === null || instant(d.retrieved_at)! <= cutoff && d.assessments.every(a =>
      instant(a.retrieved_at)! <= cutoff && ("IGDB:" + a.igdb_id === v.scope.subjects[0].identity ?
        a.source_sha256 === d.source_sha256 && a.source_url === d.source_url &&
          instant(a.retrieved_at) === instant(d.retrieved_at) : d.candidates.some(c => c.igdb_id === a.igdb_id))) &&
      v.scope.subjects.every(s => !("origin" in s) || s.discovery_sha256 === d.source_sha256 &&
        d.candidates.some(c => "IGDB:" + c.igdb_id === s.identity && c.locator === s.discovery_locator) &&
        d.decisions.some(c => "IGDB:" + c.igdb_id === s.identity && c.role === s.role))) &&
    v.evidence.every(e => {
      const s = subjects.get(e.subject_id);
      if (!s) return false;
      if (e.evidence_id === "e-history-" + s.subject_id)
        return v.history_figures.some(f => f.evidence_id === e.evidence_id && f.snapshot_sha256 === e.original_sha256);
      if (e.evidence_id.startsWith("e-profile-" + s.subject_id + "-"))
        return e.source_id === "s-profile-" + s.subject_id && e.locator.startsWith("/profile/") &&
          (d === null || d.assessments.some(a => "IGDB:" + a.igdb_id === s.identity &&
            a.source_sha256 === e.original_sha256 && a.source_url === e.source_url));
      return "original_sha256" in s && s.original_sha256 === e.original_sha256;
    });
}

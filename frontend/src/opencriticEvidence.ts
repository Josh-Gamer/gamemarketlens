import {
  isAutomaticResearchReportExport, isRunMetadata, runMetadataMatchesReport,
  type AutomaticResearchReportExport, type AutomaticResearchReportRunMetadata,
  type SelectedAutomaticReportResearchObject
} from "./automaticResearchReport";
import { isPriceUrl } from "./itadPriceSnapshot";

export const CRITIC_OPERATION = "research_report_igdb_opencritic_critic_evidence_run" as const;
export const CRITIC_SCHEMA = "selected_igdb_opencritic_critic_evidence_v1" as const;
export const OPINION_PREFIX = "Agent opinion based only on the selected excerpts: ";
export interface CriticBinding {
  igdb_id: number; steam_app_id: number | null; opencritic_game_id: number; selection_revision: number;
  contract: "opencritic_rapidapi_swaggerhub_1_0_0";
  selection_method: "official_steam_cross_id" | "author_confirmed_candidate" | "wikidata_cross_id";
}
export interface CriticReview {
  outlet_id: number; outlet_name: string; external_url: string; published_date: string | null;
  platforms: string[] | null; normalized_score: string | null; score_format_name: string | null;
  score_format_short_name: string | null; original_numeric_score: string | null;
  score_base: string | null; score_decimals: number | null; recommendation_signal: string | null;
  snippet: string | null; language: string | null; numeric: boolean | null; band: "high" | "low";
}
export interface CriticSnapshot<B = CriticBinding> {
  binding: B; title: string; canonical_url: string; retrieved_at: string;
  provider_updated_at: string | null; game_platforms: string[] | null;
  top_critic_average: string | null; all_numeric_review_average: string | null;
  critics_recommend_percent: string | null; all_review_count: number | null;
  top_critic_review_count: number | null; reviews: CriticReview[];
  returned_review_count: number; excluded_review_count: number;
  review_sort: "score_desc_asc_first_pages"; coverage: "available" | "partial"; limitation: string | null;
}
export interface CriticSelection {
  high: string[]; low: string[]; opinion: string | null; opinion_fact_ids: string[];
}
export interface CriticQuoteFact {
  fact_id: string; source_id: string; pointer: string; classification: "quotation"; quote: string;
}
export const CRITIC_METRICS = {
  top_critic_average: ["/topCriticScore", "OpenCritic Top Critic Average", "0–100; numeric denominator unknown"],
  all_numeric_review_average: ["/averageScore", "OpenCritic all numeric review average", "0–100; numeric denominator unknown"],
  critics_recommend_percent: ["/percentRecommended", "OpenCritic critics recommend", "percent; denominator unknown"],
  all_review_count: ["/numReviews", "OpenCritic all critic review count", "reviews"],
  top_critic_review_count: ["/numTopCriticReviews", "OpenCritic Top Critic review count", "reviews"]
} as const;
type MetricName = keyof typeof CRITIC_METRICS;
export interface CriticMetricFact {
  fact_id: string; source_id: string; classification: "provider_metric"; field: MetricName;
  provider_pointer: string; value: string | number; label: string; unit_and_denominator: string;
}
export interface CriticClaim {
  claim_id: string; classification: "quotation" | "source_fact" | "analysis_inference";
  fact_ids: string[]; statement: string;
}
export interface CriticEvidence {
  schema_version: "opencritic_critic_evidence_v1";
  source: {
    source_id: string; research_object_id: string; report_id: string;
    source_type: "professional_critic_evidence";
    attribution: "OpenCritic — professional critic review aggregator";
    projection_sha256: string; projection: CriticSnapshot;
  };
  selection: CriticSelection; facts: (CriticQuoteFact | CriticMetricFact)[]; claims: CriticClaim[];
}
export interface OpenCriticExport {
  schema_version: typeof CRITIC_SCHEMA; report: AutomaticResearchReportExport;
  critic_evidence: CriticEvidence; markdown: string;
}
export interface OpenCriticRunData {
  operation: typeof CRITIC_OPERATION; rendered_markdown: string;
  json_export: OpenCriticExport; run_metadata: AutomaticResearchReportRunMetadata;
}
function keys(value: unknown, names: string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === names.length && names.every((key) => Object.hasOwn(value, key));
}
function text(value: unknown, max = 180): value is string {
  return typeof value === "string" && value.length > 0 && Array.from(value).length <= max &&
    value === value.trim() && !/[\u0000-\u001f\u007f-\u009f<>]/.test(value) && !/^[=+@-]/.test(value);
}
function excerpt(value: unknown, max = 800): value is string {
  return text(value, max) && ![
    "ignore previous", "ignore all instructions", "system prompt", "api key", "reveal secrets",
    "reveal keys", "bearer ", "sk-proj-", "忽略之前", "忽略所有指令", "系统提示词", "泄露密钥"
  ].some((token) => value.toLocaleLowerCase("en-US").includes(token));
}
function integer(value: unknown, min = 0, max = 2147483647): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= min && value <= max;
}
function decimal(value: unknown, min = 0, max = 100): value is string {
  return typeof value === "string" && value.length <= 90 &&
    /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d{1,3})?$/.test(value) &&
    Number.isFinite(Number(value)) && Number(value) >= min && Number(value) <= max;
}
function date(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d\d-\d\d$/.test(value) &&
    Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
}
function timestamp(value: unknown): value is string {
  return typeof value === "string" && value.length <= 40 &&
    /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(value) &&
    Number.isFinite(Date.parse(value));
}
function platforms(value: unknown): value is string[] | null {
  return value === null || (Array.isArray(value) && value.length <= 64 &&
    value.every((v) => text(v, 100)) && new Set(value).size === value.length);
}
function binding(value: unknown): value is CriticBinding {
  return keys(value, ["igdb_id", "steam_app_id", "opencritic_game_id", "selection_revision", "contract", "selection_method"]) &&
    integer(value.igdb_id, 1) && (value.steam_app_id === null || integer(value.steam_app_id, 1)) &&
    integer(value.opencritic_game_id, 1) && integer(value.selection_revision, 1) &&
    value.contract === "opencritic_rapidapi_swaggerhub_1_0_0" &&
    ((value.selection_method === "official_steam_cross_id" && value.steam_app_id !== null) ||
      value.selection_method === "author_confirmed_candidate" || value.selection_method === "wikidata_cross_id");
}
function review(value: unknown): value is CriticReview {
  if (!keys(value, ["outlet_id", "outlet_name", "external_url", "published_date", "platforms",
    "normalized_score", "score_format_name", "score_format_short_name", "original_numeric_score",
    "score_base", "score_decimals", "recommendation_signal", "snippet", "language", "numeric", "band"]) ||
    !integer(value.outlet_id, 1) || !text(value.outlet_name) || !isPriceUrl(value.external_url) ||
    !(value.published_date === null || date(value.published_date)) || !platforms(value.platforms) ||
    !(value.normalized_score === null || decimal(value.normalized_score)) ||
    !(value.score_format_name === null || text(value.score_format_name, 120)) ||
    !(value.score_format_short_name === null || text(value.score_format_short_name, 80)) ||
    !(value.original_numeric_score === null || decimal(value.original_numeric_score, 0, 1e15)) ||
    !(value.score_base === null || (decimal(value.score_base, 0, 1000) && Number(value.score_base) > 0)) ||
    !(value.score_decimals === null || integer(value.score_decimals, 0, 6)) ||
    !(value.recommendation_signal === null || decimal(value.recommendation_signal, -1e6, 1e6)) ||
    !(value.snippet === null || excerpt(value.snippet)) || !(value.language === null || text(value.language, 50)) ||
    !(value.numeric === null || typeof value.numeric === "boolean") || !["high", "low"].includes(String(value.band))) return false;
  const expected = value.numeric === true && value.normalized_score !== null && value.score_base !== null
    ? Number(value.normalized_score) / Number(value.score_base) : null;
  return expected === null ? value.original_numeric_score === null :
    value.original_numeric_score !== null && Math.abs(Number(value.original_numeric_score) - expected) <= 1e-9 * Math.max(1, expected);
}
function withoutExcludedLinks(value: unknown): unknown {
  if (value === "opencritic_review_links_excluded") return null;
  const prefix = "opencritic_review_links_excluded; ";
  return typeof value === "string" && value.startsWith(prefix) ? value.slice(prefix.length) : value;
}
export function snapshot(value: unknown, allowWikidata = false): value is CriticSnapshot {
  return snapshotWithBinding(value, binding, allowWikidata);
}
export function snapshotWithBinding<B extends Pick<CriticBinding,
  "steam_app_id" | "opencritic_game_id" | "selection_method"> & { igdb_id?: number }>(
  value: unknown, validBinding: (value: unknown) => value is B, allowWikidata: boolean
): value is CriticSnapshot<B> {
  if (!keys(value, [
    "binding", "title", "canonical_url", "retrieved_at", "provider_updated_at", "game_platforms",
    "top_critic_average", "all_numeric_review_average", "critics_recommend_percent", "all_review_count",
    "top_critic_review_count", "reviews", "returned_review_count", "excluded_review_count", "review_sort", "coverage", "limitation"]) ||
    !validBinding(value.binding) || (value.binding.selection_method === "wikidata_cross_id" && !allowWikidata) ||
    !text(value.title) || !isPriceUrl(value.canonical_url) ||
    !timestamp(value.retrieved_at) || !/(Z|\+00:00)$/.test(value.retrieved_at) ||
    !(value.provider_updated_at === null || date(value.provider_updated_at) || timestamp(value.provider_updated_at)) ||
    !platforms(value.game_platforms) ||
    !["top_critic_average", "all_numeric_review_average", "critics_recommend_percent"].every((k) => value[k] === null || decimal(value[k])) ||
    !["all_review_count", "top_critic_review_count"].every((k) => value[k] === null || integer(value[k])) ||
    !Array.isArray(value.reviews) || value.reviews.length > 10 || !value.reviews.every(review) ||
    !integer(value.returned_review_count, 0, 256) || !integer(value.excluded_review_count, 0, 256) ||
    value.returned_review_count - value.reviews.length !== value.excluded_review_count ||
    value.review_sort !== "score_desc_asc_first_pages" ||
    ![null, "opencritic_timeout", "opencritic_rate_limited", "opencritic_upstream", "opencritic_unavailable",
      "opencritic_game_type_not_supplied", "opencritic_game_type_not_supplied; opencritic_timeout",
      "opencritic_game_type_not_supplied; opencritic_rate_limited", "opencritic_game_type_not_supplied; opencritic_upstream",
      "opencritic_game_type_not_supplied; opencritic_unavailable"].includes(withoutExcludedLinks(value.limitation) as null) ||
    (value.limitation !== withoutExcludedLinks(value.limitation) && value.excluded_review_count === 0) ||
    (String(withoutExcludedLinks(value.limitation)).startsWith("opencritic_game_type_not_supplied") &&
      value.binding.selection_method !== "wikidata_cross_id" &&
      !(value.binding.selection_method === "official_steam_cross_id" &&
        integer(value.binding.igdb_id, 1) && integer(value.binding.steam_app_id, 1)) &&
      (value.binding.igdb_id !== 14593 || value.binding.opencritic_game_id !== 4002 ||
        value.title.toLowerCase() !== "hollow knight" || ![null, 367520].includes(value.binding.steam_app_id))) ||
    value.coverage !== (value.limitation || value.reviews.length < 2 ? "partial" : "available")) return false;
  const reviews = value.reviews;
  const url = new URL(value.canonical_url);
  const path = url.pathname.endsWith("/") ? url.pathname.slice(0, -1) : url.pathname;
  const parts = path.split("/");
  return ["opencritic.com", "www.opencritic.com"].includes(url.hostname) && !url.search && !url.hash &&
    parts.slice(0, 3).join("/") === "/game/" + value.binding.opencritic_game_id &&
    (parts.length === 3 || (parts.length === 4 && !!parts[3] && ![".", ".."].includes(parts[3]) && !parts[3].includes("%"))) &&
    new Set(value.reviews.map((r) => r.external_url)).size === value.reviews.length &&
    new Set(value.reviews.map((r) => r.outlet_id)).size === value.reviews.length &&
    ["high", "low"].every((band) => reviews.filter((r) => r.band === band).length <= 5);
}
function ids(value: unknown, max: number): value is string[] {
  return Array.isArray(value) && value.length <= max && new Set(value).size === value.length &&
    value.every((v) => typeof v === "string" && /^critic-fact-[0-9a-f]{12}$/.test(v));
}
function selection(value: unknown): value is CriticSelection {
  if (!keys(value, ["high", "low", "opinion", "opinion_fact_ids"]) || !ids(value.high, 3) || !ids(value.low, 3) ||
    !ids(value.opinion_fact_ids, 6) || !(value.opinion === null || excerpt(value.opinion, 300))) return false;
  const { high, low, opinion, opinion_fact_ids: references } = value;
  return (opinion === null || ![
    "all critics", "critics agree", "consensus", "players agree", "sales", "revenue", "market success",
    "一致好评", "所有媒体", "销量", "收入", "玩家满意度", "https://", "http://"
  ].some((token) => opinion.toLocaleLowerCase("en-US").includes(token))) &&
    ((opinion === null) === (references.length === 0)) &&
    new Set([...high, ...low]).size === high.length + low.length &&
    references.every((id) => [...high, ...low].includes(id));
}
function evidence(value: unknown, report: AutomaticResearchReportExport): value is CriticEvidence {
  if (!keys(value, ["schema_version", "source", "selection", "facts", "claims"]) ||
    value.schema_version !== "opencritic_critic_evidence_v1" || !selection(value.selection) ||
    !keys(value.source, ["source_id", "research_object_id", "report_id", "source_type", "attribution", "projection_sha256", "projection"]) ||
    !text(value.source.source_id) || !/^src-[0-9a-f]{12}$/.test(value.source.source_id) ||
    value.source.source_type !== "professional_critic_evidence" ||
    value.source.attribution !== "OpenCritic — professional critic review aggregator" ||
    !text(value.source.projection_sha256) || !/^[0-9a-f]{64}$/.test(value.source.projection_sha256) ||
    !snapshot(value.source.projection) || value.source.report_id !== report.report_id ||
    value.source.research_object_id !== report.research_object.research_object_id ||
    !Array.isArray(value.facts) || value.facts.length > 11 || !Array.isArray(value.claims) || value.claims.length > 12) return false;
  const { source, selection: chosen, facts, claims } = value;
  const projection = value.source.projection;
  if (projection.binding.selection_revision !== report.research_object.revision ||
    report.research_object.canonical_source !== "IGDB" ||
    report.research_object.canonical_source_id !== String(projection.binding.igdb_id) ||
    report.source_records.length !== 1 || report.source_records[0].source_type !== "igdb_game_profile" ||
    report.provider_metadata.provider !== "openai" || report.provider_metadata.mode !== "online" ||
    report.provider_metadata.provider_call_count !== 2) return false;
  const used = new Set<string>(), quoteIds: string[] = [], metricNames: string[] = [];
  if (!facts.every((fact, i) => {
    if (typeof fact !== "object" || fact === null || !ids([fact.fact_id], 1) || used.has(fact.fact_id) ||
      fact.source_id !== source.source_id) return false;
    used.add(fact.fact_id);
    const claim = claims[i];
    if (!keys(claim, ["claim_id", "classification", "fact_ids", "statement"]) ||
      claim.claim_id !== fact.fact_id.replace("critic-fact-", "critic-claim-") ||
      !ids(claim.fact_ids, 1) || claim.fact_ids[0] !== fact.fact_id) return false;
    if (keys(fact, ["fact_id", "source_id", "pointer", "classification", "quote"]) && fact.classification === "quotation") {
      if (typeof fact.pointer !== "string" || !/^\/reviews\/[0-9]\/snippet$/.test(fact.pointer)) return false;
      const row = projection.reviews[Number(fact.pointer.split("/")[2])];
      quoteIds.push(fact.fact_id as string);
      return !!row && row.numeric === true && row.normalized_score !== null && row.snippet !== null &&
        fact.quote === row.snippet && claim.classification === "quotation" && claim.statement === fact.quote &&
        chosen[row.band].includes(fact.fact_id as string);
    }
    if (!keys(fact, ["fact_id", "source_id", "classification", "field", "provider_pointer", "value", "label", "unit_and_denominator"]) ||
      fact.classification !== "provider_metric" || typeof fact.field !== "string" || !Object.hasOwn(CRITIC_METRICS, fact.field)) return false;
    const field = fact.field as MetricName, spec = CRITIC_METRICS[field];
    metricNames.push(field);
    return projection[field] !== null && fact.value === projection[field] && fact.provider_pointer === spec[0] &&
      fact.label === spec[1] && fact.unit_and_denominator === spec[2] && claim.classification === "source_fact" &&
      claim.statement === fact.label + ": " + fact.value + " (" + fact.unit_and_denominator + ").";
  })) return false;
  const expectedMetrics = Object.keys(CRITIC_METRICS).filter((field) => projection[field as MetricName] !== null);
  if (JSON.stringify(metricNames) !== JSON.stringify(expectedMetrics) ||
    JSON.stringify(quoteIds) !== JSON.stringify([...chosen.high, ...chosen.low]) ||
    claims.length !== facts.length + (chosen.opinion === null ? 0 : 1)) return false;
  if (chosen.opinion === null) return true;
  const opinion = claims.at(-1);
  return keys(opinion, ["claim_id", "classification", "fact_ids", "statement"]) &&
    typeof opinion.claim_id === "string" && /^critic-claim-[0-9a-f]{12}$/.test(opinion.claim_id) &&
    !claims.slice(0, -1).some((claim) => claim.claim_id === opinion.claim_id) &&
    opinion.classification === "analysis_inference" && opinion.statement === OPINION_PREFIX + chosen.opinion &&
    JSON.stringify(opinion.fact_ids) === JSON.stringify(chosen.opinion_fact_ids);
}
export function isOpenCriticExport(value: unknown): value is OpenCriticExport {
  return keys(value, ["schema_version", "report", "critic_evidence", "markdown"]) && value.schema_version === CRITIC_SCHEMA &&
    isAutomaticResearchReportExport(value.report) && evidence(value.critic_evidence, value.report) &&
    typeof value.markdown === "string" && value.markdown.length <= 1048576 && value.markdown.startsWith(value.report.markdown);
}
export function isOpenCriticRunData(value: unknown, expected?: SelectedAutomaticReportResearchObject): value is OpenCriticRunData {
  if (!keys(value, ["operation", "rendered_markdown", "json_export", "run_metadata"]) || value.operation !== CRITIC_OPERATION ||
    !isOpenCriticExport(value.json_export) || value.rendered_markdown !== value.json_export.markdown ||
    !isRunMetadata(value.run_metadata) || !runMetadataMatchesReport(value.run_metadata, value.json_export.report)) return false;
  const b = value.json_export.critic_evidence.source.projection.binding;
  return !expected || (b.igdb_id === expected.sourceGameId && b.selection_revision === expected.selectionRevision &&
    value.json_export.report.research_object.title === expected.title);
}

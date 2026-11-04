import { instant, keys, reportId, utc, uuid, type Guard } from "./bffWire";
import { readerExclusion } from "./strategyExclusions";
import { baseReaderEvidence } from "./strategySourceBindings";
import { JOINT_SECTIONS } from "./jointReport";
import { competitionScope, competitionExtras, competitionRelations, type CompetitionPresentation, type SemanticPresentation } from "./competitionWire";
import { text, key, hash, integer, one, list, ids, decimal, wording } from "./strategyWirePrimitives";

export type Wording = { en: string; zh_cn: string; zh_tw: string };
export type StrategyRole = "target" | "direct_competitor" | "experience_reference" | "commercial_reference";
export interface StrategySubject {
  subject_id: string; title: string; role: StrategyRole; original_sha256: string;
  original_report_id: string; identity: string; selection_reason: string;
}
export interface StrategyScope {
  purpose: string; platform: string; region: string; as_of: string;
  recent_days: number; history_days: number; subjects: StrategySubject[];
}
export interface StrategyEvidence {
  evidence_id: string; subject_id: string; source_id: string; source_url: string;
  attribution: string; original_fact_id: string; locator: string; section: string;
  statement: string; observed_at: string; time_basis: "retrieved_snapshot" | "source_observation";
  retrieved_at: string; original_sha256: string; content_sha256: string;
  nature: "source_fact" | "supplier_estimate" | "testimony";
  reading_extent: "retained_fact" | "bounded_excerpt";
  model_allowed: boolean; web_allowed: boolean; pdf_allowed: boolean;
}
export interface StrategyFinding {
  finding_id: string; section: string; kind: "analysis_judgement" | "scenario_assumption" | "recommendation";
  text: Wording; rationale: Wording; subject_ids: string[]; supports: string[]; counterevidence: string[];
  confidence: "limited" | "moderate" | "strong"; limitations: Wording;
  condition: Wording | null; validation_metric: Wording | null; stop_condition: Wording | null;
  priority: "high" | "medium" | "low" | null;
}
export interface NumericContext {
  reference: string; evidence_id: string; wording: Wording;
}
export interface ReviewedFinding {
  numeric_context?: NumericContext[];
  finding: StrategyFinding; confidence: StrategyFinding["confidence"];
  review: { finding_id: string; status: "supported" | "limited"; reason: Wording; checked_evidence_ids: string[] };
}
export interface StrategyFigureRow {
  subject_id: string; label: string; evidence_ids: string[]; metric_id: string | null;
  value: string | null; text: string | null; missing_reason: string | null; extent: number | null;
  relative_to_target_percent: string | null;
}
export interface StrategyFigure {
  figure_id: string; kind: "price_bars" | "positioning_matrix"; section: string;
  title: Wording; caption: Wording; limitations: Wording; unit: string; scope: string;
  method: string; rows: StrategyFigureRow[]; axis_max: string | null;
  dataset_sha256: string; specification_sha256: string;
}
export interface StrategyPresentationV1 {
  version: "strategy-reader-v1"; analysis_id: string; analysis_sha256: string; generated_at: string;
  synthetic: boolean; scope: StrategyScope; findings: ReviewedFinding[]; executive_finding_ids: string[];
  figures: StrategyFigure[]; evidence: StrategyEvidence[]; excluded_findings: number;
  role_input_hashes: [string, string]; role_output_hashes: [string, string];
}
export type StrategyPresentation = StrategyPresentationV1 | CompetitionPresentation | SemanticPresentation;
export interface StrategyData {
  report_id: string;
  original_sha256: string;
  state: "closed" | "not_requested" | "reserved" | "running" | "completed" | "failed" | "uncertain";
  attempt_id: string | null; saved_attempt_id: string | null; execution_available: boolean;
  analysis: StrategyPresentation | null;
  cost: { unit: "usd_nano"; synthetic: boolean; reserved: number; synthesis_spent: number | null;
    review_spent: number | null; synthesis_state: string; review_state: string; slot_released: boolean } | null;
}
export interface StrategyRequest {
  purpose: string; platform: "Windows"; region: "US"; as_of: string; recent_days: number; history_days: number;
  selections: { report_id: string; original_sha256: string; role: StrategyRole; selection_reason: string }[];
}
const section = (v: unknown) => one(v, JOINT_SECTIONS);
const confidence = (v: unknown) => one(v, ["limited", "moderate", "strong"]);
const nullableText = (v: unknown, max = 1600) => v === null || text(v, max);
const subject = (v: unknown): v is StrategySubject => keys(v, ["subject_id", "title", "role",
  "original_sha256", "original_report_id", "identity", "selection_reason"]) && key(v.subject_id) &&
  text(v.title, 300) && one(v.role, ["target", "direct_competitor", "experience_reference", "commercial_reference"]) &&
  hash(v.original_sha256) && reportId(v.original_report_id) && text(v.identity, 300) && text(v.selection_reason);
const scope = (v: unknown): v is StrategyScope => keys(v, ["purpose", "platform", "region", "as_of",
  "recent_days", "history_days", "subjects"]) && text(v.purpose, 300) && text(v.platform, 100) &&
  text(v.region, 100) && utc(v.as_of) && integer(v.recent_days, 1, 365) && integer(v.history_days, 1, 730) &&
  list(v.subjects, subject, 1, 6) && v.subjects[0].role === "target" &&
  v.subjects.slice(1).every(s => s.role !== "target") &&
  ["subject_id", "identity", "original_report_id"].every(k =>
    new Set((v.subjects as StrategySubject[]).map(s => s[k as keyof StrategySubject])).size ===
      (v.subjects as StrategySubject[]).length);
const evidence = (v: unknown): v is StrategyEvidence => {
  if (!keys(v, ["evidence_id", "subject_id", "source_id", "source_url", "attribution", "original_fact_id",
    "locator", "section", "statement", "observed_at", "time_basis", "retrieved_at", "original_sha256",
    "content_sha256", "nature", "reading_extent", "model_allowed", "web_allowed", "pdf_allowed"]) ||
    !key(v.evidence_id) || !key(v.subject_id) || !key(v.source_id) || !text(v.source_url, 2000) ||
    !text(v.attribution, 300) || !key(v.original_fact_id) || !text(v.locator, 500) || !section(v.section) ||
    !text(v.statement, 6000) || !utc(v.observed_at) || !utc(v.retrieved_at) ||
    Date.parse(v.observed_at) > Date.parse(v.retrieved_at) ||
    !one(v.time_basis, ["retrieved_snapshot", "source_observation"]) ||
    !hash(v.original_sha256) || !hash(v.content_sha256) ||
    !one(v.nature, ["source_fact", "supplier_estimate", "testimony"]) ||
    !one(v.reading_extent, ["retained_fact", "bounded_excerpt"]) ||
    typeof v.model_allowed !== "boolean" || v.web_allowed !== true || v.pdf_allowed !== true) return false;
  try { const u = new URL(v.source_url); return one(u.protocol, ["https:", "http:"]) && !u.username && !u.password; }
  catch { return false; }
};
// V3 wording is rendered from source-bound numeric facts and validated before publication.
// Historical versions retain their original ordered-number contract.
const readerWording = (v: unknown): v is Wording => keys(v, ["en", "zh_cn", "zh_tw"]) &&
  text(v.en) && text(v.zh_cn) && text(v.zh_tw) &&
  [v.en, v.zh_cn, v.zh_tw].every(s => !s.includes("[["));
const finding = (v: unknown, word: Guard<Wording>): v is StrategyFinding => keys(v, ["finding_id", "section", "kind", "text",
  "rationale", "subject_ids", "supports", "counterevidence", "confidence", "limitations", "condition",
  "validation_metric", "stop_condition", "priority"]) && key(v.finding_id) && section(v.section) &&
  one(v.kind, ["analysis_judgement", "scenario_assumption", "recommendation"]) &&
  word(v.text) && word(v.rationale) && ids(v.subject_ids, 1, 6) && ids(v.supports, 1, 12) &&
  ids(v.counterevidence, 0, 12) && v.supports.every(id => !(v.counterevidence as string[]).includes(id)) &&
  confidence(v.confidence) && word(v.limitations) &&
  [v.condition, v.validation_metric, v.stop_condition].every(x => word(x) || x === null && v.kind !== "recommendation") &&
  one(v.priority, v.kind === "recommendation" ? ["high", "medium", "low"] : [null, "high", "medium", "low"]);
const numericContext = (v: unknown): v is NumericContext => keys(v, ["reference", "evidence_id", "wording"]) &&
  typeof v.reference === "string" && /^n-[a-f0-9]{24}$/.test(v.reference) && key(v.evidence_id) && readerWording(v.wording);
const reviewed = (v: unknown, word: Guard<Wording>, semantic: boolean): v is ReviewedFinding =>
  keys(v, ["finding", "review", "confidence", ...(semantic ? ["numeric_context"] : [])]) &&
  (!semantic || list(v.numeric_context, numericContext, 0, 192) &&
    new Set(v.numeric_context.map(c => c.reference)).size === v.numeric_context.length) &&
  finding(v.finding, word) && confidence(v.confidence) &&
  keys(v.review, ["finding_id", "status", "reason", "checked_evidence_ids"]) &&
  v.review.finding_id === v.finding.finding_id && one(v.review.status, ["supported", "limited"]) &&
  word(v.review.reason) && ids(v.review.checked_evidence_ids, 1, 24) &&
  (v.review.status === "limited" ? v.confidence === "limited" : v.confidence === v.finding.confidence) &&
  [...v.finding.supports, ...v.finding.counterevidence].sort().join("|") === [...v.review.checked_evidence_ids].sort().join("|");
const row = (v: unknown): v is StrategyFigureRow => keys(v, ["subject_id", "label", "evidence_ids",
  "metric_id", "value", "text", "missing_reason", "extent", "relative_to_target_percent"]) &&
  key(v.subject_id) && text(v.label, 300) && ids(v.evidence_ids) && (v.metric_id === null || key(v.metric_id)) &&
  (v.value === null || decimal(v.value) && Number(v.value) >= 0) && nullableText(v.text, 6000) &&
  nullableText(v.missing_reason, 300) && (v.extent === null || integer(v.extent, 0, 1000)) &&
  // Source bounds allow a 1E-12 target and a 1E9 peer; keep the full percentage.
  (v.relative_to_target_percent === null || decimal(v.relative_to_target_percent, 24));
const figure = (v: unknown): v is StrategyFigure => keys(v, ["figure_id", "kind", "section", "title",
  "caption", "limitations", "unit", "scope", "method", "rows", "axis_max", "dataset_sha256",
  "specification_sha256"]) && key(v.figure_id) && wording(v.title) && wording(v.caption) &&
  wording(v.limitations) && text(v.unit) && text(v.scope) && list(v.rows, row, 2, 6) &&
  hash(v.dataset_sha256) && hash(v.specification_sha256) &&
  (v.kind === "price_bars" ? v.section === "pricing_and_promotions" &&
    v.method === "same-scope-price-and-relative-difference-v1" && decimal(v.axis_max) && Number(v.axis_max) >= 0 &&
    v.rows.filter(r => r.value !== null).length >= 2 && v.rows.every(r => r.text === null &&
      (r.value === null ? r.extent === null && r.missing_reason !== null : r.extent !== null && r.missing_reason === null &&
        Math.abs(r.extent - (Number(v.axis_max) ? Number(r.value) / Number(v.axis_max) * 1000 : 0)) <= 0.500001))
    : v.kind === "positioning_matrix" && v.section === "competitor_comparison" &&
      v.method === "retained-positioning-matrix-v1" && v.axis_max === null &&
      v.rows.every(r => r.value === null && r.extent === null && (r.text === null) === (r.missing_reason !== null)));
export const isStrategyPresentation: Guard<StrategyPresentation> = (v): v is StrategyPresentation => {
  const version = typeof v === "object" && v !== null && "version" in v ? v.version : null;
  const supplemental = version === "strategy-reader-v5";
  const semantic = version === "strategy-reader-v3" || version === "strategy-reader-v4" || supplemental;
  if (!keys(v, ["version", "analysis_id", "analysis_sha256", "generated_at", "synthetic", "scope",
    "findings", "executive_finding_ids", "figures", "evidence", "excluded_findings", "role_input_hashes", "role_output_hashes",
    ...(version === "strategy-reader-v2" || semantic ? ["history_figures", "discovery", "conflicts"] : []),
    ...(semantic ? ["partial"] : []), ...(version === "strategy-reader-v4" || supplemental ? ["exclusions"] : []),
    ...(supplemental ? ["source_bindings"] : [])]) ||
    !one(v.version, ["strategy-reader-v1", "strategy-reader-v2", "strategy-reader-v3", "strategy-reader-v4", "strategy-reader-v5"]) ||
    semantic && (typeof v.partial !== "boolean" || v.excluded_findings !== 0 && v.partial !== true) ||
    !key(v.analysis_id) || !hash(v.analysis_sha256) ||
    !utc(v.generated_at) || typeof v.synthetic !== "boolean" ||
    !((v.version !== "strategy-reader-v1" && competitionScope(v.scope, subject)) ||
      (v.version === "strategy-reader-v1" && scope(v.scope))) ||
    !list(v.findings, (row): row is ReviewedFinding => reviewed(row, semantic ? readerWording : wording, semantic), 0, 16) ||
    !ids(v.executive_finding_ids, 0, 3) ||
    !list(v.figures, figure, 0, 2) || !list(v.evidence, evidence, 0, 192) ||
    !integer(v.excluded_findings, 0, 16) || !list(v.role_input_hashes, hash, 2, 2) ||
    !list(v.role_output_hashes, hash, 2, 2)) return false;
  if (v.version === "strategy-reader-v4" || v.version === "strategy-reader-v5") {
    const visibleFindingIds = new Set(v.findings.map(row => row.finding.finding_id));
    if (!list(v.exclusions, readerExclusion, 0, 20) ||
      v.exclusions.filter(note => note.kind === "finding").length !== v.excluded_findings ||
      new Set(v.exclusions.map(note => note.kind + ":" + note.unit_id)).size !== v.exclusions.length ||
      v.exclusions.length > 0 && v.partial !== true ||
      v.exclusions.some(note => note.kind === "finding" &&
        note.unit_id !== null && visibleFindingIds.has(note.unit_id))) return false;
  }
  const selectedScope = v.scope;
  const baseEvidence = supplemental ? baseReaderEvidence(v.source_bindings, v.evidence) : v.evidence;
  if (baseEvidence === null) return false;
  if (v.version !== "strategy-reader-v1" &&
    (!competitionExtras(v) || !competitionRelations({
    scope: selectedScope, evidence: baseEvidence, history_figures: v.history_figures, discovery: v.discovery, conflicts: v.conflicts
  }))) return false;
  const subjects = new Map<string, StrategySubject | import("./competitionWire").CollectedSubject>(selectedScope.subjects.map(s => [s.subject_id, s]));
  const facts = new Map(v.evidence.map(e => [e.evidence_id, e]));
  const findings = new Set(v.findings.map(f => f.finding.finding_id));
  return facts.size === v.evidence.length && findings.size === v.findings.length &&
    new Set(v.figures.map(f => f.figure_id)).size === v.figures.length &&
    v.executive_finding_ids.every(id => findings.has(id)) &&
    v.evidence.every(e => {
      const s = subjects.get(e.subject_id);
      return s && (v.version !== "strategy-reader-v1" || "original_sha256" in s && s.original_sha256 === e.original_sha256) &&
        instant(e.retrieved_at)! <= instant(selectedScope.as_of)!;
    }) &&
    v.findings.every(({ finding: f, numeric_context }) =>
      (numeric_context ?? []).every(c => [...f.supports, ...f.counterevidence].includes(c.evidence_id)) &&
      f.subject_ids.every(id => subjects.has(id)) &&
      [...f.supports, ...f.counterevidence].every(id => {
        const e = facts.get(id); return e?.model_allowed && f.subject_ids.includes(e.subject_id);
      })) && v.figures.every(f => f.rows.length === subjects.size &&
        f.rows.every((r, i) => r.subject_id === selectedScope.subjects[i].subject_id &&
          r.label === selectedScope.subjects[i].title && r.evidence_ids.every(id => facts.get(id)?.subject_id === r.subject_id)));
};
export function strategyGuard(id: string): Guard<StrategyData> {
  return (v): v is StrategyData => {
    if (!keys(v, ["report_id", "original_sha256", "state", "attempt_id", "saved_attempt_id",
      "execution_available", "analysis", "cost"]) || v.report_id !== id || !hash(v.original_sha256) ||
      !one(v.state, ["closed", "not_requested", "reserved", "running", "completed", "failed", "uncertain"]) ||
      !(v.attempt_id === null || uuid(v.attempt_id)) || !(v.saved_attempt_id === null || uuid(v.saved_attempt_id)) ||
      typeof v.execution_available !== "boolean" ||
      v.execution_available && !one(v.state, ["completed", "failed", "not_requested", "uncertain"]) ||
      !(v.analysis === null || isStrategyPresentation(v.analysis))) return false;
    if (v.analysis !== null && (v.saved_attempt_id === null || v.analysis.scope.subjects[0].original_report_id !== id ||
      v.analysis.scope.subjects[0].original_sha256 !== v.original_sha256)) return false;
    if (v.analysis === null && v.saved_attempt_id !== null) return false;
    if (v.cost === null) return v.attempt_id === null && v.state !== "uncertain";
    return v.attempt_id !== null && keys(v.cost, ["unit", "synthetic", "reserved", "synthesis_spent",
      "review_spent", "synthesis_state", "review_state", "slot_released"]) && v.cost.unit === "usd_nano" &&
      typeof v.cost.synthetic === "boolean" && typeof v.cost.slot_released === "boolean" &&
      !(v.execution_available && v.state === "uncertain" && !v.cost.slot_released) &&
      integer(v.cost.reserved, 0, Number.MAX_SAFE_INTEGER) &&
      [v.cost.synthesis_spent, v.cost.review_spent].every(x => x === null || integer(x, 0, Number.MAX_SAFE_INTEGER)) &&
      [v.cost.synthesis_state, v.cost.review_state].every(x => one(x, ["reserved", "dispatched", "settled", "released"]));
  };
}

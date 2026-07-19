export type EvidenceId = string;
export type AnalysisInferenceClassification = "analysis_inference" | "analysis/inference";

export interface ExecutiveSnapshotReviewItem {
  label: string;
  itemType: "opportunity_signal" | "risk_signal" | "recommendation_candidate_signal";
  summary: string;
  evidenceIds: EvidenceId[];
}

export interface ExecutiveSnapshotReview {
  classification: "analysis/inference";
  items: ExecutiveSnapshotReviewItem[];
  coverageNote: string;
}

export interface ScopeAndDatasetReview {
  projectName: string;
  targetMarket: string;
  platforms: string[];
  genre: string;
  audience: string;
  businessQuestion: string;
  competitorCount: number;
  feedbackCount: number;
  gameSourceLabel: string;
}

export interface CompetitorEvidenceReview {
  kind: "competitor";
  evidenceId: EvidenceId;
  name: string;
  genre: string;
  platforms: string[];
  positioning: string;
  differentiators: string[];
  sourceLabel: string;
  sourceUrl: string;
  sourceType: string | null;
}

export interface FeedbackEvidenceReview {
  kind: "feedback";
  evidenceId: EvidenceId;
  text: string;
  sourceLabel: string;
  sourceUrl: string | null;
  sourceType: string | null;
}

export type EvidenceReview = CompetitorEvidenceReview | FeedbackEvidenceReview;
export type EvidenceReviewIndex = Readonly<Record<EvidenceId, EvidenceReview | null>>;

export interface CompetitorSummaryClaimReview {
  text: string;
  evidenceIds: EvidenceId[];
}

export interface CompetitorSummaryReview {
  overview: string;
  claims: CompetitorSummaryClaimReview[];
  provider: "mock" | "openai";
  model: string;
  promptVersion: string;
}

export interface PlayerFeedbackThemeReview {
  title: string;
  sentiment: "positive" | "mixed" | "negative";
  analysis: string;
  evidenceIds: EvidenceId[];
  classification: "analysis_inference";
}

export interface OpportunityRiskReviewItem {
  title: string;
  analysis: string;
  evidenceIds: EvidenceId[];
  classification: "analysis_inference";
}

export interface RecommendationCandidateReview {
  title: string;
  recommendationType:
    | "positioning_candidate"
    | "product_focus_candidate"
    | "risk_mitigation_candidate"
    | "research_followup_candidate";
  rationale: string;
  caveat: string;
  supportingEvidenceIds: EvidenceId[];
  derivedFrom: string[];
  classification: "analysis/inference";
}

export interface StructuredResultReviewModel {
  executiveSnapshot: ExecutiveSnapshotReview;
  scope: ScopeAndDatasetReview;
  competitorSummary: CompetitorSummaryReview;
  playerFeedbackThemes: PlayerFeedbackThemeReview[];
  opportunities: OpportunityRiskReviewItem[];
  risks: OpportunityRiskReviewItem[];
  recommendationCandidates: RecommendationCandidateReview[];
  evidenceById: EvidenceReviewIndex;
}

export type StructuredResultReviewParseResult =
  | { status: "available"; review: StructuredResultReviewModel }
  | { status: "unavailable" };

type UnknownRecord = Record<string, unknown>;

const EVIDENCE_ID_PATTERN = /^(cmp|fb)-[0-9a-f]{12}$/;
const PROVIDERS = new Set(["mock", "openai"]);
const SENTIMENTS = new Set(["positive", "mixed", "negative"]);
const SNAPSHOT_ITEM_TYPES = new Set([
  "opportunity_signal",
  "risk_signal",
  "recommendation_candidate_signal"
]);
const RECOMMENDATION_TYPES = new Set([
  "positioning_candidate",
  "product_focus_candidate",
  "risk_mitigation_candidate",
  "research_followup_candidate"
]);

function exactRecord(value: unknown, keys: readonly string[]): UnknownRecord | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const record = value as UnknownRecord;
  const actualKeys = Object.keys(record);
  if (actualKeys.length !== keys.length) return null;
  if (!keys.every((key) => Object.prototype.hasOwnProperty.call(record, key))) return null;
  return record;
}

function nonEmptyString(value: unknown): string | null {
  if (typeof value !== "string" || value.trim().length === 0) return null;
  return value;
}

function optionalNonEmptyString(value: unknown): string | null | undefined {
  if (value === null) return null;
  return nonEmptyString(value) ?? undefined;
}

function literal<T extends string>(value: unknown, allowed: Set<string>): T | null {
  return typeof value === "string" && allowed.has(value) ? value as T : null;
}

function nonEmptyStringArray(value: unknown, allowEmpty = false): string[] | null {
  if (!Array.isArray(value) || (!allowEmpty && value.length === 0)) return null;
  const parsed: string[] = [];
  for (const item of value) {
    const text = nonEmptyString(item);
    if (text === null) return null;
    parsed.push(text);
  }
  return parsed;
}

function evidenceIds(value: unknown, allowEmpty = false): EvidenceId[] | null {
  return nonEmptyStringArray(value, allowEmpty);
}

function httpUrl(value: unknown): string | null {
  const text = nonEmptyString(value);
  if (text === null) return null;
  try {
    const parsed = new URL(text);
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.hostname
      ? text
      : null;
  } catch {
    return null;
  }
}

function parseGame(value: unknown): Omit<ScopeAndDatasetReview, "competitorCount" | "feedbackCount"> | null {
  const record = exactRecord(value, [
    "name", "genre", "platforms", "target_market", "audience", "business_question", "source_label"
  ]);
  if (!record) return null;
  const projectName = nonEmptyString(record.name);
  const genre = nonEmptyString(record.genre);
  const platforms = nonEmptyStringArray(record.platforms);
  const targetMarket = nonEmptyString(record.target_market);
  const audience = nonEmptyString(record.audience);
  const businessQuestion = nonEmptyString(record.business_question);
  const gameSourceLabel = nonEmptyString(record.source_label);
  if (!projectName || !genre || !platforms || !targetMarket || !audience || !businessQuestion || !gameSourceLabel) {
    return null;
  }
  return { projectName, genre, platforms, targetMarket, audience, businessQuestion, gameSourceLabel };
}

function parseNormalizedCompetitor(value: unknown): CompetitorEvidenceReview | null {
  const record = exactRecord(value, [
    "name", "genre", "platforms", "positioning", "differentiators", "source_label",
    "source_url", "source_type", "evidence_id"
  ]);
  if (!record) return null;
  const name = nonEmptyString(record.name);
  const genre = nonEmptyString(record.genre);
  const platforms = nonEmptyStringArray(record.platforms);
  const positioning = nonEmptyString(record.positioning);
  const differentiators = nonEmptyStringArray(record.differentiators);
  const sourceLabel = nonEmptyString(record.source_label);
  const sourceUrl = httpUrl(record.source_url);
  const sourceType = optionalNonEmptyString(record.source_type);
  const evidenceId = typeof record.evidence_id === "string" && /^cmp-[0-9a-f]{12}$/.test(record.evidence_id)
    ? record.evidence_id
    : null;
  if (!name || !genre || !platforms || !positioning || !differentiators || !sourceLabel ||
      !sourceUrl || sourceType === undefined || !evidenceId) return null;
  return {
    kind: "competitor",
    evidenceId,
    name,
    genre,
    platforms,
    positioning,
    differentiators,
    sourceLabel,
    sourceUrl,
    sourceType
  };
}

function parseNormalizedFeedback(value: unknown): FeedbackEvidenceReview | null {
  const record = exactRecord(value, ["text", "source_label", "source_url", "source_type", "evidence_id"]);
  if (!record) return null;
  const text = nonEmptyString(record.text);
  const sourceLabel = nonEmptyString(record.source_label);
  const sourceUrl = record.source_url === null ? null : httpUrl(record.source_url);
  const sourceType = optionalNonEmptyString(record.source_type);
  const evidenceId = typeof record.evidence_id === "string" && /^fb-[0-9a-f]{12}$/.test(record.evidence_id)
    ? record.evidence_id
    : null;
  if (!text || !sourceLabel || (record.source_url !== null && sourceUrl === null) ||
      sourceType === undefined || !evidenceId) return null;
  return { kind: "feedback", evidenceId, text, sourceLabel, sourceUrl, sourceType };
}

interface ParsedEvidenceRow {
  evidenceId: EvidenceId;
  evidence: EvidenceReview | null;
}

function cloneEvidenceReview(evidence: EvidenceReview): EvidenceReview {
  if (evidence.kind === "competitor") {
    return {
      ...evidence,
      platforms: [...evidence.platforms],
      differentiators: [...evidence.differentiators]
    };
  }
  return { ...evidence };
}

function buildEvidenceReviewIndexFromRows(rows: readonly ParsedEvidenceRow[]): EvidenceReviewIndex {
  const index = Object.create(null) as Record<EvidenceId, EvidenceReview | null>;
  for (const row of rows) {
    const detail = row.evidence ? cloneEvidenceReview(row.evidence) : null;
    index[row.evidenceId] = Object.prototype.hasOwnProperty.call(index, row.evidenceId) ? null : detail;
  }
  return index;
}

export function buildEvidenceReviewIndex(evidence: readonly EvidenceReview[]): EvidenceReviewIndex {
  return buildEvidenceReviewIndexFromRows(evidence.map((item) => ({
    evidenceId: item.evidenceId,
    evidence: item
  })));
}

export function lookupEvidenceReview(index: EvidenceReviewIndex, evidenceId: EvidenceId): EvidenceReview | null {
  if (!EVIDENCE_ID_PATTERN.test(evidenceId) ||
      !Object.prototype.hasOwnProperty.call(index, evidenceId)) return null;
  return index[evidenceId];
}

function parseEvidenceRow(
  value: unknown,
  parseDetail: (candidate: unknown) => EvidenceReview | null
): ParsedEvidenceRow | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const evidenceId = nonEmptyString((value as UnknownRecord).evidence_id);
  if (!evidenceId) return null;
  return { evidenceId, evidence: parseDetail(value) };
}

function parseNormalizedInputs(value: unknown): {
  scope: ScopeAndDatasetReview;
  evidenceById: EvidenceReviewIndex;
} | null {
  const record = exactRecord(value, ["game", "competitors", "player_feedback"]);
  if (!record || !Array.isArray(record.competitors) || record.competitors.length === 0 ||
      !Array.isArray(record.player_feedback) || record.player_feedback.length === 0) return null;
  const game = parseGame(record.game);
  if (!game) return null;
  const evidenceRows: ParsedEvidenceRow[] = [];
  for (const value of record.competitors) {
    const row = parseEvidenceRow(value, parseNormalizedCompetitor);
    if (row) evidenceRows.push(row);
  }
  for (const value of record.player_feedback) {
    const row = parseEvidenceRow(value, parseNormalizedFeedback);
    if (row) evidenceRows.push(row);
  }
  return {
    scope: {
      ...game,
      competitorCount: record.competitors.length,
      feedbackCount: record.player_feedback.length
    },
    evidenceById: buildEvidenceReviewIndexFromRows(evidenceRows)
  };
}

function parseCompetitorSummary(value: unknown): CompetitorSummaryReview | null {
  const record = exactRecord(value, ["overview", "claims", "provider", "model", "prompt_version"]);
  if (!record || !Array.isArray(record.claims) || record.claims.length === 0) return null;
  const overview = nonEmptyString(record.overview);
  const provider = literal<"mock" | "openai">(record.provider, PROVIDERS);
  const model = nonEmptyString(record.model);
  const promptVersion = nonEmptyString(record.prompt_version);
  if (!overview || !provider || !model || !promptVersion) return null;
  const claims: CompetitorSummaryClaimReview[] = [];
  for (const value of record.claims) {
    const claim = exactRecord(value, ["text", "evidence_ids"]);
    if (!claim) return null;
    const text = nonEmptyString(claim.text);
    const ids = evidenceIds(claim.evidence_ids);
    if (!text || !ids) return null;
    claims.push({ text, evidenceIds: ids });
  }
  return { overview, claims, provider, model, promptVersion };
}

function parseThemes(value: unknown): PlayerFeedbackThemeReview[] | null {
  if (!Array.isArray(value) || value.length === 0) return null;
  const themes: PlayerFeedbackThemeReview[] = [];
  for (const item of value) {
    const record = exactRecord(item, ["title", "sentiment", "analysis", "evidence_ids", "classification"]);
    if (!record || record.classification !== "analysis_inference") return null;
    const title = nonEmptyString(record.title);
    const sentiment = literal<"positive" | "mixed" | "negative">(record.sentiment, SENTIMENTS);
    const analysis = nonEmptyString(record.analysis);
    const ids = evidenceIds(record.evidence_ids);
    if (!title || !sentiment || !analysis || !ids) return null;
    themes.push({ title, sentiment, analysis, evidenceIds: ids, classification: "analysis_inference" });
  }
  return themes;
}

function parseOpportunitiesAndRisks(value: unknown): {
  opportunities: OpportunityRiskReviewItem[];
  risks: OpportunityRiskReviewItem[];
} | null {
  if (!Array.isArray(value)) return null;
  const opportunities: OpportunityRiskReviewItem[] = [];
  const risks: OpportunityRiskReviewItem[] = [];
  for (const item of value) {
    const record = exactRecord(item, ["kind", "title", "analysis", "evidence_ids", "classification"]);
    if (!record || (record.kind !== "opportunity" && record.kind !== "risk") ||
        record.classification !== "analysis_inference") return null;
    const title = nonEmptyString(record.title);
    const analysis = nonEmptyString(record.analysis);
    const ids = evidenceIds(record.evidence_ids);
    if (!title || !analysis || !ids) return null;
    const parsed = { title, analysis, evidenceIds: ids, classification: "analysis_inference" as const };
    if (record.kind === "opportunity") opportunities.push(parsed);
    else risks.push(parsed);
  }
  return { opportunities, risks };
}

function parseRecommendations(value: unknown): RecommendationCandidateReview[] | null {
  if (!Array.isArray(value)) return null;
  const candidates: RecommendationCandidateReview[] = [];
  for (const item of value) {
    const record = exactRecord(item, [
      "title", "classification", "recommendation_type", "rationale", "caveat",
      "supporting_evidence_ids", "derived_from"
    ]);
    if (!record || record.classification !== "analysis/inference") return null;
    const title = nonEmptyString(record.title);
    const recommendationType = literal<RecommendationCandidateReview["recommendationType"]>(
      record.recommendation_type,
      RECOMMENDATION_TYPES
    );
    const rationale = nonEmptyString(record.rationale);
    const caveat = nonEmptyString(record.caveat);
    const supportingEvidenceIds = evidenceIds(record.supporting_evidence_ids);
    const derivedFrom = nonEmptyStringArray(record.derived_from);
    if (!title || !recommendationType || !rationale || !caveat || !supportingEvidenceIds || !derivedFrom) {
      return null;
    }
    candidates.push({
      title,
      recommendationType,
      rationale,
      caveat,
      supportingEvidenceIds,
      derivedFrom,
      classification: "analysis/inference"
    });
  }
  return candidates;
}

function parseExecutiveSnapshot(value: unknown): ExecutiveSnapshotReview | null {
  const record = exactRecord(value, ["classification", "items", "coverage_note"]);
  if (!record || record.classification !== "analysis/inference" || !Array.isArray(record.items)) return null;
  const coverageNote = nonEmptyString(record.coverage_note);
  if (!coverageNote) return null;
  const items: ExecutiveSnapshotReviewItem[] = [];
  for (const item of record.items) {
    const itemRecord = exactRecord(item, ["label", "item_type", "summary", "evidence_ids"]);
    if (!itemRecord) return null;
    const label = nonEmptyString(itemRecord.label);
    const itemType = literal<ExecutiveSnapshotReviewItem["itemType"]>(itemRecord.item_type, SNAPSHOT_ITEM_TYPES);
    const summary = nonEmptyString(itemRecord.summary);
    const ids = evidenceIds(itemRecord.evidence_ids);
    if (!label || !itemType || !summary || !ids) return null;
    items.push({ label, itemType, summary, evidenceIds: ids });
  }
  return { classification: "analysis/inference", items, coverageNote };
}

function parseReview(input: unknown): StructuredResultReviewModel | null {
  if (typeof input !== "object" || input === null || Array.isArray(input)) return null;
  const record = input as UnknownRecord;
  if (record.schema_version !== "3c.3") return null;
  const normalizedInputs = parseNormalizedInputs(record.normalized_inputs);
  const competitorSummary = parseCompetitorSummary(record.competitor_summary);
  const playerFeedbackThemes = parseThemes(record.player_feedback_themes);
  const grouped = parseOpportunitiesAndRisks(record.opportunities_and_risks);
  const recommendationCandidates = parseRecommendations(record.recommendation_candidates);
  const executiveSnapshot = parseExecutiveSnapshot(record.executive_snapshot);
  if (!normalizedInputs || !competitorSummary || !playerFeedbackThemes || !grouped ||
      !recommendationCandidates || !executiveSnapshot) return null;
  return {
    executiveSnapshot,
    scope: normalizedInputs.scope,
    competitorSummary,
    playerFeedbackThemes,
    opportunities: grouped.opportunities,
    risks: grouped.risks,
    recommendationCandidates,
    evidenceById: normalizedInputs.evidenceById
  };
}

export function parseStructuredResultReview(input: unknown): StructuredResultReviewParseResult {
  try {
    const review = parseReview(input);
    return review ? { status: "available", review } : { status: "unavailable" };
  } catch {
    return { status: "unavailable" };
  }
}

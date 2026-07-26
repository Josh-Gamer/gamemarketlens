import { hasInvalidUtf16Sequence } from "./decisionContinuity";
import {
  RESULT_DECISION_DISPOSITION_LABELS,
  RESULT_DECISION_NOTE_MAX_LENGTH,
  groupResultDecisionTriage,
  isResultDecisionDisposition,
  type ResultDecisionDisposition,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import {
  lookupEvidenceReview,
  parseStructuredResultReview,
  type CompetitorEvidenceReview,
  type EvidenceReview,
  type FeedbackEvidenceReview,
  type RecommendationCandidateReview,
  type StructuredResultReviewModel
} from "./resultReview";
import { isResultShortlistKey, type ResultShortlistFamily } from "./resultShortlist";
import type { CompletedRunData } from "./types";

export const ANALYST_DECISION_BRIEF_CONTRACT = "decision_brief_v1";
export const ANALYST_DECISION_BRIEF_FILENAME = "analyst-decision-brief.md";
export const ANALYST_DECISION_BRIEF_MIME_TYPE = "text/markdown;charset=utf-8";

export type AnalystDecisionBriefUnavailableReason =
  | "review_unavailable"
  | "shortlist_empty"
  | "contract_invalid"
  | "response_replaced";

export type AnalystDecisionBriefAvailability =
  | { status: "available" }
  | { status: "unavailable"; reason: AnalystDecisionBriefUnavailableReason };

interface AnalystDecisionBriefMetadata {
  artifactContract: typeof ANALYST_DECISION_BRIEF_CONTRACT;
  sourcePublicSchema: "3c.3";
  analysisGeneratedAt: string;
  provider: "mock" | "openai";
  model: string;
  promptVersion: string;
  providerMode: "offline" | "online";
}

interface AnalystDecisionBriefScope {
  title: string;
  targetMarket: string;
  platforms: string[];
  genre: string;
  audience: string;
  businessQuestion: string;
  competitorCount: number;
  feedbackCount: number;
}

interface AnalystDecisionBriefDecisionBase {
  family: ResultShortlistFamily;
  itemKey: `${ResultShortlistFamily}:${number}`;
  originalIndex: number;
  title: string;
  disposition: ResultDecisionDisposition;
  analystNote: string;
  referencedEvidenceIds: string[];
}

interface AnalystDecisionBriefFindingDecision extends AnalystDecisionBriefDecisionBase {
  family: "opportunity" | "risk";
  generatedAnalysis: string;
}

interface AnalystDecisionBriefRecommendationDecision extends AnalystDecisionBriefDecisionBase {
  family: "recommendation";
  recommendationType: RecommendationCandidateReview["recommendationType"];
  generatedRationale: string;
  caveat: string;
  derivedFrom: string[];
}

type AnalystDecisionBriefDecision =
  | AnalystDecisionBriefFindingDecision
  | AnalystDecisionBriefRecommendationDecision;

interface AnalystDecisionBriefSummary {
  total: number;
  opportunities: number;
  risks: number;
  recommendations: number;
  dispositionCounts: Record<ResultDecisionDisposition, number>;
}

export interface AnalystDecisionBriefCapture {
  metadata: AnalystDecisionBriefMetadata;
  scope: AnalystDecisionBriefScope;
  summary: AnalystDecisionBriefSummary;
  decisions: AnalystDecisionBriefDecision[];
  referencedEvidence: EvidenceReview[];
}

export type AnalystDecisionBriefCaptureResult =
  | { status: "success"; capture: Readonly<AnalystDecisionBriefCapture> }
  | { status: "unavailable"; reason: AnalystDecisionBriefUnavailableReason };

export type AnalystDecisionBriefFormatResult =
  | { status: "success"; markdown: string }
  | { status: "unavailable"; reason: "contract_invalid" };

export type AnalystDecisionBriefArtifactResult =
  | {
      status: "success";
      filename: typeof ANALYST_DECISION_BRIEF_FILENAME;
      mimeType: typeof ANALYST_DECISION_BRIEF_MIME_TYPE;
      markdown: string;
    }
  | { status: "unavailable"; reason: AnalystDecisionBriefUnavailableReason };

type UnknownRecord = Record<string, unknown>;

const TRACE_FIELDS = [
  "generated_at",
  "provider",
  "model",
  "prompt_version",
  "feedback_analyzer_version",
  "opportunity_risk_analyzer_version",
  "recommendation_candidate_analyzer_version",
  "executive_snapshot_analyzer_version"
] as const;

function record(value: unknown): UnknownRecord | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as UnknownRecord
    : null;
}

function validString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0 && !hasInvalidUtf16Sequence(value);
}

function requiredLiteral<T extends string>(value: unknown, allowed: readonly T[]): T | null {
  return typeof value === "string" && allowed.includes(value as T) ? value as T : null;
}

function metadataFor(response: CompletedRunData, review: StructuredResultReviewModel): AnalystDecisionBriefMetadata | null {
  const run = response.run_metadata;
  const exported = record(response.json_export);
  const providerMetadata = record(exported?.provider_metadata);
  const exportedTrace = record(exported?.analysis_trace);
  const responseTrace = record(response.analysis_trace);
  const provider = requiredLiteral(run.provider, ["mock", "openai"] as const);
  const providerMode = requiredLiteral(run.provider_mode, ["offline", "online"] as const);
  if (!exported || !providerMetadata || !exportedTrace || !responseTrace ||
      run.schema_version !== "3c.3" || exported.schema_version !== "3c.3" ||
      !validString(run.generated_at) || exported.generated_at !== run.generated_at ||
      !provider || !providerMode || !validString(run.model) || !validString(run.prompt_version) ||
      (provider === "mock" && providerMode !== "offline") ||
      (provider === "openai" && providerMode !== "online") ||
      providerMetadata.provider !== provider || providerMetadata.model !== run.model ||
      providerMetadata.prompt_version !== run.prompt_version || providerMetadata.mode !== providerMode ||
      review.competitorSummary.provider !== provider || review.competitorSummary.model !== run.model ||
      review.competitorSummary.promptVersion !== run.prompt_version) {
    return null;
  }
  for (const field of TRACE_FIELDS) {
    if (!validString(responseTrace[field]) || !validString(exportedTrace[field]) ||
        responseTrace[field] !== exportedTrace[field]) return null;
  }
  if (responseTrace.generated_at !== run.generated_at || responseTrace.provider !== provider ||
      responseTrace.model !== run.model || responseTrace.prompt_version !== run.prompt_version) return null;
  return {
    artifactContract: ANALYST_DECISION_BRIEF_CONTRACT,
    sourcePublicSchema: "3c.3",
    analysisGeneratedAt: run.generated_at,
    provider,
    model: run.model,
    promptVersion: run.prompt_version,
    providerMode
  };
}

function includedStringsAreValid(review: StructuredResultReviewModel): boolean {
  const scopeValues = [
    review.scope.projectName,
    review.scope.targetMarket,
    ...review.scope.platforms,
    review.scope.genre,
    review.scope.audience,
    review.scope.businessQuestion
  ];
  return scopeValues.every(validString);
}

function cloneEvidence(evidence: EvidenceReview): EvidenceReview {
  return evidence.kind === "competitor"
    ? { ...evidence, platforms: [...evidence.platforms], differentiators: [...evidence.differentiators] }
    : { ...evidence };
}

function evidenceStringsAreValid(evidence: EvidenceReview): boolean {
  if (evidence.kind === "competitor") {
    return [
      evidence.evidenceId,
      evidence.name,
      evidence.genre,
      ...evidence.platforms,
      evidence.positioning,
      ...evidence.differentiators,
      evidence.sourceLabel,
      evidence.sourceUrl,
      ...(evidence.sourceType === null ? [] : [evidence.sourceType])
    ].every(validString);
  }
  return [
    evidence.evidenceId,
    evidence.text,
    evidence.sourceLabel,
    ...(evidence.sourceUrl === null ? [] : [evidence.sourceUrl]),
    ...(evidence.sourceType === null ? [] : [evidence.sourceType])
  ].every(validString);
}

function resolveEvidence(
  review: StructuredResultReviewModel,
  referenceLists: readonly (readonly string[])[],
  copyEvidence: boolean
): EvidenceReview[] | null {
  const seen = new Set<string>();
  const resolved: EvidenceReview[] = [];
  for (const evidenceIds of referenceLists) {
    for (const evidenceId of evidenceIds) {
      if (!validString(evidenceId)) return null;
      const evidence = lookupEvidenceReview(review.evidenceById, evidenceId);
      const correctKind = evidenceId.startsWith("cmp-")
        ? evidence?.kind === "competitor"
        : evidenceId.startsWith("fb-") && evidence?.kind === "feedback";
      if (!evidence || !correctKind || !evidenceStringsAreValid(evidence)) return null;
      if (!seen.has(evidenceId)) {
        seen.add(evidenceId);
        if (copyEvidence) resolved.push(cloneEvidence(evidence));
      }
    }
  }
  return resolved;
}

function evaluateAnalystDecisionBrief(
  response: CompletedRunData,
  triage: ResultDecisionTriageState,
  createCapture: false
): AnalystDecisionBriefAvailability;
function evaluateAnalystDecisionBrief(
  response: CompletedRunData,
  triage: ResultDecisionTriageState,
  createCapture: true
): AnalystDecisionBriefCaptureResult;
function evaluateAnalystDecisionBrief(
  response: CompletedRunData,
  triage: ResultDecisionTriageState,
  createCapture: boolean
): AnalystDecisionBriefAvailability | AnalystDecisionBriefCaptureResult {
  const parsed = parseStructuredResultReview(response.json_export);
  if (parsed.status !== "available") {
    return { status: "unavailable", reason: "review_unavailable" };
  }
  const review = parsed.review;
  if (triage.shortlistSelection.size === 0) {
    return { status: "unavailable", reason: "shortlist_empty" };
  }
  if (triage.shortlistSelection.size !== triage.decisionByKey.size || !includedStringsAreValid(review)) {
    return { status: "unavailable", reason: "contract_invalid" };
  }
  for (const key of triage.shortlistSelection) {
    if (!isResultShortlistKey(key) || !triage.decisionByKey.has(key)) {
      return { status: "unavailable", reason: "contract_invalid" };
    }
  }
  for (const [key, draft] of triage.decisionByKey) {
    if (!isResultShortlistKey(key) || !triage.shortlistSelection.has(key) ||
        !isResultDecisionDisposition(draft.disposition) ||
        typeof draft.note !== "string" || draft.note.length > RESULT_DECISION_NOTE_MAX_LENGTH ||
        hasInvalidUtf16Sequence(draft.note)) {
      return { status: "unavailable", reason: "contract_invalid" };
    }
  }
  const groups = groupResultDecisionTriage(review, triage);
  const groupedItems = groups.flatMap((group) => group.items);
  if (groupedItems.length !== triage.shortlistSelection.size) {
    return { status: "unavailable", reason: "contract_invalid" };
  }
  const decisions: AnalystDecisionBriefDecision[] = [];
  const referenceLists: string[][] = [];
  for (const item of groupedItems) {
    const draft = triage.decisionByKey.get(item.key);
    if (!draft || !validString(item.title)) {
      return { status: "unavailable", reason: "contract_invalid" };
    }
    if (item.family === "recommendation") {
      const source = review.recommendationCandidates[item.index];
      if (!source || !validString(source.title) || !validString(source.rationale) ||
          !validString(source.caveat) || !validString(source.recommendationType) ||
          source.derivedFrom.length === 0 || !source.derivedFrom.every(validString) ||
          source.supportingEvidenceIds.length === 0) {
        return { status: "unavailable", reason: "contract_invalid" };
      }
      referenceLists.push(source.supportingEvidenceIds);
      if (createCapture) decisions.push({
        family: "recommendation",
        itemKey: item.key,
        originalIndex: item.index,
        title: source.title,
        disposition: draft.disposition,
        analystNote: draft.note,
        recommendationType: source.recommendationType,
        generatedRationale: source.rationale,
        caveat: source.caveat,
        derivedFrom: [...source.derivedFrom],
        referencedEvidenceIds: [...source.supportingEvidenceIds]
      });
    } else {
      const source = item.family === "opportunity"
        ? review.opportunities[item.index]
        : review.risks[item.index];
      if (!source || !validString(source.title) || !validString(source.analysis) ||
          source.evidenceIds.length === 0) {
        return { status: "unavailable", reason: "contract_invalid" };
      }
      referenceLists.push(source.evidenceIds);
      if (createCapture) decisions.push({
        family: item.family,
        itemKey: item.key,
        originalIndex: item.index,
        title: source.title,
        disposition: draft.disposition,
        analystNote: draft.note,
        generatedAnalysis: source.analysis,
        referencedEvidenceIds: [...source.evidenceIds]
      });
    }
  }
  const referencedEvidence = resolveEvidence(review, referenceLists, createCapture);
  const metadata = metadataFor(response, review);
  if (!referencedEvidence || !metadata) {
    return { status: "unavailable", reason: "contract_invalid" };
  }
  if (!createCapture) return { status: "available" };
  const dispositionCounts: Record<ResultDecisionDisposition, number> = {
    not_assessed: 0,
    advance: 0,
    hold: 0,
    no_current_follow_up: 0
  };
  for (const decision of decisions) dispositionCounts[decision.disposition] += 1;
  const summary: AnalystDecisionBriefSummary = {
    total: decisions.length,
    opportunities: decisions.filter((item) => item.family === "opportunity").length,
    risks: decisions.filter((item) => item.family === "risk").length,
    recommendations: decisions.filter((item) => item.family === "recommendation").length,
    dispositionCounts
  };
  const capture: AnalystDecisionBriefCapture = {
    metadata,
    scope: {
      title: review.scope.projectName,
      targetMarket: review.scope.targetMarket,
      platforms: [...review.scope.platforms],
      genre: review.scope.genre,
      audience: review.scope.audience,
      businessQuestion: review.scope.businessQuestion,
      competitorCount: review.scope.competitorCount,
      feedbackCount: review.scope.feedbackCount
    },
    summary,
    decisions,
    referencedEvidence
  };
  return { status: "success", capture: deepFreeze(capture) };
}

function deepFreeze<T>(value: T): Readonly<T> {
  if (typeof value !== "object" || value === null || Object.isFrozen(value)) return value;
  for (const child of Object.values(value as UnknownRecord)) deepFreeze(child);
  return Object.freeze(value);
}

export function assessAnalystDecisionBriefAvailability(
  response: CompletedRunData,
  triage: ResultDecisionTriageState
): AnalystDecisionBriefAvailability {
  return evaluateAnalystDecisionBrief(response, triage, false);
}

export function captureAnalystDecisionBrief(
  response: CompletedRunData,
  triage: ResultDecisionTriageState,
  expectedResponse: CompletedRunData = response
): AnalystDecisionBriefCaptureResult {
  if (response !== expectedResponse) {
    return { status: "unavailable", reason: "response_replaced" };
  }
  return evaluateAnalystDecisionBrief(response, triage, true);
}

const MARKDOWN_PUNCTUATION = new Set(["\\", "`", "*", "_", "{", "}", "[", "]", "(", ")", "#", "+", "-", ".", "!", "|", "~"]);

function encodeScalar(value: string): string {
  let encoded = "";
  for (const character of value) {
    if (character === "&") encoded += "&amp;";
    else if (character === "<") encoded += "&lt;";
    else if (character === ">") encoded += "&gt;";
    else if (MARKDOWN_PUNCTUATION.has(character)) encoded += `\\${character}`;
    else encoded += character;
  }
  return encoded;
}

function needsLineValue(value: string): boolean {
  return value.trim() !== value || /[\n\r\t\u0000-\u001f\u007f]/u.test(value);
}

function addLineValue(lines: string[], value: string): void {
  value.split("\n").forEach((line, index) => {
    lines.push(`    ${index + 1}: ${JSON.stringify(line)}`);
  });
}

function addStringField(lines: string[], label: string, value: string, forceLineValue = false): void {
  if (forceLineValue || needsLineValue(value)) {
    lines.push(`${label}:`, "");
    addLineValue(lines, value);
  } else {
    lines.push(`${label}: ${encodeScalar(value)}`);
  }
}

function addStringArrayField(lines: string[], label: string, values: readonly string[]): void {
  lines.push(`${label}:`, "");
  values.forEach((value, index) => lines.push(`    ${index + 1}: ${JSON.stringify(value)}`));
}

function addNote(lines: string[], note: string): void {
  if (note === "") {
    lines.push("Analyst note: No analyst note supplied (empty string).");
    return;
  }
  const lineCount = note.split("\n").length;
  const classification = note.trim().length === 0
    ? "Whitespace-only analyst note preserved"
    : "Supplied analyst note";
  lines.push(
    `Analyst note: ${classification} (${note.length} UTF-16 code units, ${lineCount} logical lines).`,
    ""
  );
  addLineValue(lines, note);
}

function addDecision(lines: string[], decision: AnalystDecisionBriefDecision, ordinal: number): void {
  const headingFamily = decision.family === "opportunity"
    ? "Opportunity"
    : decision.family === "risk" ? "Risk" : "Recommendation";
  lines.push(`### ${headingFamily} decision ${ordinal}`, "");
  lines.push(`family: ${decision.family}`);
  lines.push(`item_key: ${decision.itemKey}`);
  lines.push(`original_index: ${decision.originalIndex}`);
  addStringField(lines, "title", decision.title);
  lines.push(
    `disposition: ${decision.disposition} (${RESULT_DECISION_DISPOSITION_LABELS[decision.disposition]})`
  );
  addNote(lines, decision.analystNote);
  if (decision.family === "recommendation") {
    addStringField(lines, "recommendation_type", decision.recommendationType);
    addStringField(lines, "generated_rationale (analysis/inference)", decision.generatedRationale);
    addStringField(lines, "caveat", decision.caveat);
    addStringArrayField(lines, "derived_from (generated context)", decision.derivedFrom);
  } else {
    addStringField(lines, "generated_analysis (analysis/inference)", decision.generatedAnalysis);
  }
  addStringArrayField(lines, "referenced_evidence_ids", decision.referencedEvidenceIds);
  lines.push("");
}

function addEvidence(lines: string[], evidence: EvidenceReview, ordinal: number): void {
  lines.push(`### Evidence appendix item ${ordinal}`, "");
  lines.push(`evidence_kind: ${evidence.kind}`);
  addStringField(lines, "evidence_id", evidence.evidenceId);
  if (evidence.kind === "competitor") {
    addCompetitorEvidence(lines, evidence);
  } else {
    addFeedbackEvidence(lines, evidence);
  }
  lines.push("");
}

function addCompetitorEvidence(lines: string[], evidence: CompetitorEvidenceReview): void {
  addStringField(lines, "name", evidence.name);
  addStringField(lines, "genre", evidence.genre);
  addStringArrayField(lines, "platforms", evidence.platforms);
  addStringField(lines, "positioning", evidence.positioning);
  addStringArrayField(lines, "differentiators", evidence.differentiators);
  addStringField(lines, "source_label (supplied metadata)", evidence.sourceLabel);
  addStringField(lines, "source_type (supplied metadata)", evidence.sourceType ?? "Not supplied");
  addStringField(lines, "source_url (supplied metadata; not verified)", evidence.sourceUrl, true);
}

function addFeedbackEvidence(lines: string[], evidence: FeedbackEvidenceReview): void {
  addStringField(lines, "feedback_text", evidence.text);
  addStringField(lines, "source_label (supplied metadata)", evidence.sourceLabel);
  addStringField(lines, "source_type (supplied metadata)", evidence.sourceType ?? "Not supplied");
  addStringField(lines, "source_url (supplied metadata; not verified)", evidence.sourceUrl ?? "Not supplied", true);
}

function captureStringsAreValid(capture: Readonly<AnalystDecisionBriefCapture>): boolean {
  const values: string[] = [
    capture.metadata.analysisGeneratedAt,
    capture.metadata.provider,
    capture.metadata.model,
    capture.metadata.promptVersion,
    capture.metadata.providerMode,
    capture.scope.title,
    capture.scope.targetMarket,
    ...capture.scope.platforms,
    capture.scope.genre,
    capture.scope.audience,
    capture.scope.businessQuestion
  ];
  for (const decision of capture.decisions) {
    values.push(
      decision.itemKey,
      decision.title,
      decision.disposition,
      decision.analystNote,
      ...decision.referencedEvidenceIds
    );
    if (decision.family === "recommendation") {
      values.push(
        decision.recommendationType,
        decision.generatedRationale,
        decision.caveat,
        ...decision.derivedFrom
      );
    } else values.push(decision.generatedAnalysis);
  }
  return values.every((value) => typeof value === "string" && !hasInvalidUtf16Sequence(value)) &&
    capture.referencedEvidence.every(evidenceStringsAreValid);
}

export function formatAnalystDecisionBrief(
  capture: Readonly<AnalystDecisionBriefCapture>
): AnalystDecisionBriefFormatResult {
  try {
    if (capture.metadata.artifactContract !== ANALYST_DECISION_BRIEF_CONTRACT ||
        capture.metadata.sourcePublicSchema !== "3c.3" || capture.summary.total <= 0 ||
        capture.decisions.length !== capture.summary.total || !captureStringsAreValid(capture)) {
      return { status: "unavailable", reason: "contract_invalid" };
    }
    const lines: string[] = [
      "# Analyst Decision Brief",
      "",
      "## Artifact and analysis metadata",
      "",
      `artifact_contract: ${ANALYST_DECISION_BRIEF_CONTRACT}`,
      "source_public_schema: 3c.3"
    ];
    addStringField(lines, "analysis_generated_at", capture.metadata.analysisGeneratedAt);
    addStringField(lines, "provider", capture.metadata.provider);
    addStringField(lines, "model", capture.metadata.model);
    addStringField(lines, "prompt_version", capture.metadata.promptVersion);
    addStringField(lines, "provider_mode", capture.metadata.providerMode);
    lines.push("", "## Supplied project scope", "");
    addStringField(lines, "title (user-supplied scope)", capture.scope.title);
    addStringField(lines, "target_market (user-supplied scope)", capture.scope.targetMarket);
    addStringArrayField(lines, "platforms (user-supplied scope)", capture.scope.platforms);
    addStringField(lines, "genre (user-supplied scope)", capture.scope.genre);
    addStringField(lines, "audience (user-supplied scope)", capture.scope.audience);
    addStringField(lines, "business_question (user-supplied scope)", capture.scope.businessQuestion);
    lines.push(`competitor_count: ${capture.scope.competitorCount}`);
    lines.push(`feedback_count: ${capture.scope.feedbackCount}`);
    lines.push("", "## Decision summary", "");
    lines.push(`total_shortlisted_items: ${capture.summary.total}`);
    lines.push(`shortlisted_opportunities: ${capture.summary.opportunities}`);
    lines.push(`shortlisted_risks: ${capture.summary.risks}`);
    lines.push(`shortlisted_recommendation_candidates: ${capture.summary.recommendations}`);
    lines.push(`not_assessed: ${capture.summary.dispositionCounts.not_assessed}`);
    lines.push(`advance: ${capture.summary.dispositionCounts.advance}`);
    lines.push(`hold: ${capture.summary.dispositionCounts.hold}`);
    lines.push(`no_current_follow_up: ${capture.summary.dispositionCounts.no_current_follow_up}`);
    const sections: Array<[ResultShortlistFamily, string, string]> = [
      ["opportunity", "Opportunity decisions", "No shortlisted opportunity decisions."],
      ["risk", "Risk decisions", "No shortlisted risk decisions."],
      ["recommendation", "Recommendation decisions", "No shortlisted recommendation decisions."]
    ];
    for (const [family, heading, emptySentence] of sections) {
      lines.push("", `## ${heading}`, "");
      const familyDecisions = capture.decisions.filter((decision) => decision.family === family);
      if (familyDecisions.length === 0) lines.push(emptySentence);
      else familyDecisions.forEach((decision, index) => addDecision(lines, decision, index + 1));
    }
    lines.push("", "## Referenced evidence appendix", "");
    capture.referencedEvidence.forEach((evidence, index) => addEvidence(lines, evidence, index + 1));
    lines.push(
      "## Trust, privacy, and limitations",
      "",
      `Included decision items: ${capture.summary.total}.`,
      `Included unique referenced evidence records: ${capture.referencedEvidence.length}.`,
      "",
      "This brief is an analyst-owned decision handoff derived from one validated schema 3c.3 response and current live triage.",
      "",
      "Generated analysis, rationale, caveat, and derived_from values remain analysis/inference, not verified market truth or final strategy.",
      "",
      "Project context is user-supplied scope, not observed evidence.",
      "",
      "Evidence is limited to normalized current-run records referenced by shortlisted items.",
      "",
      "Source metadata is supplied metadata, not validation, scoring, ranking, URL verification, or freshness assessment.",
      "",
      "The bounded dataset is small, manually supplied, and not representative market research.",
      "",
      "This file may contain sensitive analyst notes, feedback text, source labels, source URLs, and generated text.",
      "",
      "The application does not persist this brief, and generating the download causes no request.",
      "",
      "After download, the file is outside application control and has no application-layer encryption, automatic TTL, or secure-erase guarantee.",
      "",
      "Raw uploads, the complete normalized dataset, unshortlisted generated items, the complete report, raw provider response, paths, and secrets are excluded."
    );
    const markdown = `${lines.join("\n").replace(/\n{3,}/gu, "\n\n").replace(/[ \t]+$/gmu, "").replace(/\n*$/u, "")}\n`;
    return { status: "success", markdown };
  } catch {
    return { status: "unavailable", reason: "contract_invalid" };
  }
}

export function createAnalystDecisionBrief(
  response: CompletedRunData,
  triage: ResultDecisionTriageState,
  expectedResponse: CompletedRunData = response
): AnalystDecisionBriefArtifactResult {
  const captured = captureAnalystDecisionBrief(response, triage, expectedResponse);
  if (captured.status !== "success") return captured;
  const formatted = formatAnalystDecisionBrief(captured.capture);
  if (formatted.status !== "success") return formatted;
  return {
    status: "success",
    filename: ANALYST_DECISION_BRIEF_FILENAME,
    mimeType: ANALYST_DECISION_BRIEF_MIME_TYPE,
    markdown: formatted.markdown
  };
}

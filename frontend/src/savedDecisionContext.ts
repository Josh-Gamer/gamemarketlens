import { hasInvalidUtf16Sequence } from "./decisionContinuity";
import type {
  DecisionContinuityTriageItem,
  ProjectDecisionContextData,
  ProjectRunRecord,
  SafeAnalysisTraceMetadata,
  SavedCompetitorEvidence,
  SavedDecisionFinding,
  SavedDecisionRecommendation,
  SavedDecisionScopeSummary,
  SavedFeedbackEvidence,
  SavedResultSnapshot
} from "./types";

type UnknownRecord = Record<string, unknown>;
const ITEM_KEY = /^(opportunity|risk|recommendation):(0|[1-9][0-9]*)$/;
const EVIDENCE_ID = /^(cmp|fb)-[0-9a-f]{12}$/;
const DISPOSITIONS = new Set([
  "not_assessed",
  "advance",
  "hold",
  "no_current_follow_up"
]);

function exact(value: unknown, keys: readonly string[]): UnknownRecord | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const record = value as UnknownRecord;
  const actual = Object.keys(record);
  return actual.length === keys.length && keys.every((key) =>
    Object.prototype.hasOwnProperty.call(record, key)) ? record : null;
}

function strings(value: unknown, allowEmpty = true): value is string[] {
  return Array.isArray(value) && (allowEmpty || value.length > 0) &&
    value.every((item) => typeof item === "string" && item.length > 0);
}

function safeTrace(value: unknown): value is SafeAnalysisTraceMetadata {
  const record = exact(value, [
    "generated_at", "provider", "model", "prompt_version", "feedback_analyzer_version",
    "opportunity_risk_analyzer_version", "recommendation_candidate_analyzer_version",
    "executive_snapshot_analyzer_version"
  ]);
  return Boolean(record && typeof record.generated_at === "string" &&
    (record.provider === "mock" || record.provider === "openai") &&
    typeof record.model === "string" && typeof record.prompt_version === "string" &&
    typeof record.feedback_analyzer_version === "string" &&
    typeof record.opportunity_risk_analyzer_version === "string" &&
    typeof record.recommendation_candidate_analyzer_version === "string" &&
    typeof record.executive_snapshot_analyzer_version === "string");
}

function projectRun(value: unknown): value is ProjectRunRecord {
  const record = exact(value, [
    "run_id", "created_at", "provider_mode", "public_json_schema_version", "provider",
    "model", "prompt_version", "input_review_metadata", "decision_continuity_available"
  ]);
  return Boolean(record && typeof record.run_id === "string" &&
    typeof record.created_at === "string" && typeof record.provider_mode === "string" &&
    typeof record.public_json_schema_version === "string" && typeof record.provider === "string" &&
    typeof record.model === "string" && typeof record.prompt_version === "string" &&
    typeof record.decision_continuity_available === "boolean" &&
    (record.input_review_metadata === null || typeof record.input_review_metadata === "object"));
}

function scope(value: unknown): value is SavedDecisionScopeSummary {
  const record = exact(value, [
    "project_name", "target_market", "platforms", "genre", "audience", "business_question",
    "competitor_count", "feedback_count", "game_source_label"
  ]);
  return Boolean(record && typeof record.project_name === "string" &&
    typeof record.target_market === "string" && strings(record.platforms, false) &&
    typeof record.genre === "string" && typeof record.audience === "string" &&
    typeof record.business_question === "string" &&
    Number.isInteger(record.competitor_count) && Number(record.competitor_count) > 0 &&
    Number.isInteger(record.feedback_count) && Number(record.feedback_count) > 0 &&
    typeof record.game_source_label === "string");
}

function finding(value: unknown): value is SavedDecisionFinding {
  const record = exact(value, [
    "item_key", "family", "original_index", "title", "analysis", "evidence_ids"
  ]);
  return Boolean(record && typeof record.item_key === "string" && ITEM_KEY.test(record.item_key) &&
    (record.family === "opportunity" || record.family === "risk") &&
    Number.isInteger(record.original_index) && Number(record.original_index) >= 0 &&
    record.item_key === `${record.family}:${record.original_index}` &&
    typeof record.title === "string" && typeof record.analysis === "string" &&
    strings(record.evidence_ids, false));
}

function recommendation(value: unknown): value is SavedDecisionRecommendation {
  const record = exact(value, [
    "item_key", "family", "original_index", "title", "recommendation_type", "rationale",
    "caveat", "supporting_evidence_ids", "derived_from"
  ]);
  return Boolean(record && typeof record.item_key === "string" && record.family === "recommendation" &&
    Number.isInteger(record.original_index) && Number(record.original_index) >= 0 &&
    record.item_key === `recommendation:${record.original_index}` &&
    typeof record.title === "string" && typeof record.recommendation_type === "string" &&
    typeof record.rationale === "string" && typeof record.caveat === "string" &&
    strings(record.supporting_evidence_ids, false) && strings(record.derived_from, false));
}

function competitorEvidence(value: unknown): value is SavedCompetitorEvidence {
  const record = exact(value, [
    "evidence_id", "name", "genre", "platforms", "positioning", "differentiators",
    "source_label", "source_url", "source_type"
  ]);
  return Boolean(record && typeof record.evidence_id === "string" &&
    /^cmp-[0-9a-f]{12}$/.test(record.evidence_id) && typeof record.name === "string" &&
    typeof record.genre === "string" && strings(record.platforms, false) &&
    typeof record.positioning === "string" && strings(record.differentiators, false) &&
    typeof record.source_label === "string" && typeof record.source_url === "string" &&
    (record.source_type === null || typeof record.source_type === "string"));
}

function feedbackEvidence(value: unknown): value is SavedFeedbackEvidence {
  const record = exact(value, ["evidence_id", "text", "source_label", "source_url", "source_type"]);
  return Boolean(record && typeof record.evidence_id === "string" &&
    /^fb-[0-9a-f]{12}$/.test(record.evidence_id) && typeof record.text === "string" &&
    typeof record.source_label === "string" &&
    (record.source_url === null || typeof record.source_url === "string") &&
    (record.source_type === null || typeof record.source_type === "string"));
}

function canonicalKeys(snapshot: SavedResultSnapshot): string[] {
  return [
    ...snapshot.opportunities.map((item) => item.item_key),
    ...snapshot.risks.map((item) => item.item_key),
    ...snapshot.recommendations.map((item) => item.item_key)
  ];
}

function resultSnapshot(value: unknown): value is SavedResultSnapshot {
  const record = exact(value, [
    "snapshot_version", "snapshot_id", "project_id", "run_id", "projection_kind", "captured_at",
    "analysis_generated_at", "source_public_json_schema_version", "safe_analysis_trace", "scope_summary",
    "opportunities", "risks", "recommendations", "competitor_evidence", "feedback_evidence"
  ]);
  if (!record || record.snapshot_version !== 1 || typeof record.snapshot_id !== "string" ||
      typeof record.project_id !== "string" || typeof record.run_id !== "string" ||
      record.projection_kind !== "decision_context_v1" || typeof record.captured_at !== "string" ||
      typeof record.analysis_generated_at !== "string" || record.source_public_json_schema_version !== "3c.3" ||
      !safeTrace(record.safe_analysis_trace) || !scope(record.scope_summary) ||
      !Array.isArray(record.opportunities) || !record.opportunities.every(finding) ||
      !Array.isArray(record.risks) || !record.risks.every(finding) ||
      !Array.isArray(record.recommendations) || !record.recommendations.every(recommendation) ||
      !Array.isArray(record.competitor_evidence) || !record.competitor_evidence.every(competitorEvidence) ||
      !Array.isArray(record.feedback_evidence) || !record.feedback_evidence.every(feedbackEvidence)) return false;
  const snapshot = record as unknown as SavedResultSnapshot;
  if (snapshot.opportunities.some((item) => item.family !== "opportunity") ||
      snapshot.risks.some((item) => item.family !== "risk")) return false;
  const keys = canonicalKeys(snapshot);
  if (keys.length === 0 || new Set(keys).size !== keys.length) return false;
  const evidence = [...snapshot.competitor_evidence, ...snapshot.feedback_evidence];
  const evidenceIds = evidence.map((item) => item.evidence_id);
  if (new Set(evidenceIds).size !== evidenceIds.length) return false;
  const references = new Set([
    ...snapshot.opportunities.flatMap((item) => item.evidence_ids),
    ...snapshot.risks.flatMap((item) => item.evidence_ids),
    ...snapshot.recommendations.flatMap((item) => item.supporting_evidence_ids)
  ]);
  return evidenceIds.every((id) => EVIDENCE_ID.test(id) && references.has(id)) &&
    references.size === evidenceIds.length;
}

function decisionItem(value: unknown): value is DecisionContinuityTriageItem {
  const record = exact(value, ["item_key", "disposition", "note"]);
  return Boolean(record && typeof record.item_key === "string" && ITEM_KEY.test(record.item_key) &&
    typeof record.disposition === "string" && DISPOSITIONS.has(record.disposition) &&
    typeof record.note === "string" && record.note.length <= 500 &&
    !hasInvalidUtf16Sequence(record.note));
}

export function isProjectDecisionContextData(value: unknown): value is ProjectDecisionContextData {
  const record = exact(value, ["operation", "project", "run", "snapshot", "decision", "retention"]);
  if (!record || record.operation !== "project_run_decision_context" ||
      !exact(record.project, ["project_id", "title"]) || !projectRun(record.run) ||
      !resultSnapshot(record.snapshot)) return false;
  const project = record.project as UnknownRecord;
  const snapshot = record.snapshot as SavedResultSnapshot;
  const decision = exact(record.decision, ["decision_version", "decision_id", "snapshot_id", "revision", "items"]);
  const retention = exact(record.retention, [
    "storage_format", "application_layer_encryption", "sensitive_contents", "retained_until",
    "automatic_ttl", "backup_or_cloud_sync_outside_application_control", "secure_erase_guaranteed",
    "raw_upload_files_stored", "full_report_exports_stored"
  ]);
  if (typeof project.project_id !== "string" || typeof project.title !== "string" ||
      project.project_id !== snapshot.project_id || record.run.run_id !== snapshot.run_id ||
      !decision || decision.decision_version !== 1 || typeof decision.decision_id !== "string" ||
      decision.snapshot_id !== snapshot.snapshot_id || decision.revision !== 1 ||
      !Array.isArray(decision.items) || !decision.items.every(decisionItem) ||
      !retention || retention.storage_format !== "plaintext_json" ||
      retention.application_layer_encryption !== false || !strings(retention.sensitive_contents, false) ||
      retention.retained_until !== "explicit_project_or_internal_run_deletion" ||
      retention.automatic_ttl !== false ||
      retention.backup_or_cloud_sync_outside_application_control !== true ||
      retention.secure_erase_guaranteed !== false || retention.raw_upload_files_stored !== false ||
      retention.full_report_exports_stored !== false) return false;
  const keys = canonicalKeys(snapshot);
  return decision.items.length === keys.length &&
    decision.items.every((item, index) => item.item_key === keys[index]);
}

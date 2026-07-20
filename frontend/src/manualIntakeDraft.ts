import type {
  CompetitorMappingCandidate,
  FeedbackMappingCandidate,
  ManualIntakeReviewState
} from "./manualIntake";

export const MANUAL_INTAKE_DRAFT_STORAGE_KEY = "gmi.manual-intake-draft";
export const MANUAL_INTAKE_DRAFT_CONTRACT = "gmi.manual_intake_draft";
export const MANUAL_INTAKE_DRAFT_VERSION = 1;
export const MANUAL_INTAKE_DRAFT_MAX_BYTES = 524_288;

const TOP_LEVEL_KEYS = [
  "draft_contract",
  "draft_version",
  "draft_id",
  "revision",
  "created_at",
  "updated_at",
  "next_competitor_sequence",
  "next_feedback_sequence",
  "competitors",
  "feedback"
] as const;
const COMPETITOR_KEYS = [
  "id",
  "review_state",
  "name",
  "genre",
  "platforms",
  "positioning",
  "differentiators",
  "source_label",
  "source_url",
  "source_type",
  "provenance_note",
  "boundary_reuse_note",
  "review_note",
  "decision_reason"
] as const;
const FEEDBACK_KEYS = [
  "id",
  "review_state",
  "source_label",
  "source_url",
  "source_type",
  "feedback",
  "provenance_note",
  "boundary_reuse_note",
  "review_note",
  "decision_reason"
] as const;
const REVIEW_STATES = new Set<ManualIntakeReviewState>([
  "candidate",
  "approved_for_mapping",
  "deferred",
  "excluded"
]);
const CANONICAL_UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const COMPETITOR_ID = /^competitor-([1-9][0-9]*)$/;
const FEEDBACK_ID = /^feedback-([1-9][0-9]*)$/;

export interface ManualIntakeDraft {
  draft_contract: typeof MANUAL_INTAKE_DRAFT_CONTRACT;
  draft_version: typeof MANUAL_INTAKE_DRAFT_VERSION;
  draft_id: string;
  revision: number;
  created_at: string;
  updated_at: string;
  next_competitor_sequence: number;
  next_feedback_sequence: number;
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
}

export interface ManualIntakeDraftAuthority {
  draft_id: string;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface ManualIntakeDraftContent {
  next_competitor_sequence: number;
  next_feedback_sequence: number;
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
}

export type ManualIntakeDraftValidationCode =
  | "malformed_json"
  | "unsupported_contract"
  | "unsupported_version"
  | "invalid_shape"
  | "invalid_uuid"
  | "invalid_timestamp"
  | "invalid_integer"
  | "invalid_candidate"
  | "invalid_sequence"
  | "oversized";

export type ManualIntakeDraftValidationResult =
  | { ok: true; draft: ManualIntakeDraft; byteLength: number }
  | { ok: false; code: ManualIntakeDraftValidationCode; byteLength: number };

export type ManualIntakeDraftSerializationResult =
  | { ok: true; draft: ManualIntakeDraft; serialized: string; byteLength: number }
  | { ok: false; code: ManualIntakeDraftValidationCode; byteLength: number };

export type ManualIntakeDraftStorageReadResult =
  | { kind: "unavailable" }
  | { kind: "absent" }
  | { kind: "invalid"; raw: string; code: ManualIntakeDraftValidationCode; byteLength: number }
  | { kind: "valid"; draft: ManualIntakeDraft; byteLength: number };

export type ManualIntakeDraftStorageMutationResult =
  | { ok: true }
  | { ok: false; kind: "unavailable" | "invalid" };

export interface ManualIntakeDraftStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export interface ManualIntakeDraftFactories {
  now: () => string;
  randomUUID: () => string;
}

export interface ManualIntakeSequenceAllocation {
  first: number;
  last: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: unknown,
  keys: readonly string[]
): value is Record<string, unknown> {
  if (!isRecord(value)) return false;
  const actualKeys = Object.keys(value);
  return actualKeys.length === keys.length && keys.every((key) =>
    Object.prototype.hasOwnProperty.call(value, key)
  );
}

function isCanonicalTimestamp(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const parsed = Date.parse(value);
  return Number.isFinite(parsed) && new Date(parsed).toISOString() === value;
}

function isSafePositiveInteger(value: unknown): value is number {
  return Number.isSafeInteger(value) && typeof value === "number" && value >= 1;
}

function isReviewState(value: unknown): value is ManualIntakeReviewState {
  return typeof value === "string" && REVIEW_STATES.has(value as ManualIntakeReviewState);
}

function candidateSuffix(id: string, pattern: RegExp): number | null {
  const match = pattern.exec(id);
  if (!match) return null;
  const suffix = Number(match[1]);
  return Number.isSafeInteger(suffix) && suffix >= 1 ? suffix : null;
}

function parseCompetitorCandidate(value: unknown): CompetitorMappingCandidate | null {
  if (!hasExactKeys(value, COMPETITOR_KEYS)) return null;
  const stringKeys = COMPETITOR_KEYS.filter((key) => key !== "review_state");
  if (!stringKeys.every((key) => typeof value[key] === "string")) return null;
  if (!isReviewState(value.review_state)) return null;
  if (candidateSuffix(value.id as string, COMPETITOR_ID) === null) return null;
  return {
    id: value.id as string,
    review_state: value.review_state,
    name: value.name as string,
    genre: value.genre as string,
    platforms: value.platforms as string,
    positioning: value.positioning as string,
    differentiators: value.differentiators as string,
    source_label: value.source_label as string,
    source_url: value.source_url as string,
    source_type: value.source_type as string,
    provenance_note: value.provenance_note as string,
    boundary_reuse_note: value.boundary_reuse_note as string,
    review_note: value.review_note as string,
    decision_reason: value.decision_reason as string
  };
}

function parseFeedbackCandidate(value: unknown): FeedbackMappingCandidate | null {
  if (!hasExactKeys(value, FEEDBACK_KEYS)) return null;
  const stringKeys = FEEDBACK_KEYS.filter((key) => key !== "review_state");
  if (!stringKeys.every((key) => typeof value[key] === "string")) return null;
  if (!isReviewState(value.review_state)) return null;
  if (candidateSuffix(value.id as string, FEEDBACK_ID) === null) return null;
  return {
    id: value.id as string,
    review_state: value.review_state,
    source_label: value.source_label as string,
    source_url: value.source_url as string,
    source_type: value.source_type as string,
    feedback: value.feedback as string,
    provenance_note: value.provenance_note as string,
    boundary_reuse_note: value.boundary_reuse_note as string,
    review_note: value.review_note as string,
    decision_reason: value.decision_reason as string
  };
}

function validationFailure(
  code: ManualIntakeDraftValidationCode,
  byteLength: number
): ManualIntakeDraftValidationResult {
  return { ok: false, code, byteLength };
}

export function manualIntakeDraftUtf8ByteLength(value: string): number {
  return new TextEncoder().encode(value).byteLength;
}

export function parseManualIntakeDraft(serialized: string): ManualIntakeDraftValidationResult {
  const byteLength = manualIntakeDraftUtf8ByteLength(serialized);
  if (byteLength > MANUAL_INTAKE_DRAFT_MAX_BYTES) {
    return validationFailure("oversized", byteLength);
  }

  let value: unknown;
  try {
    value = JSON.parse(serialized);
  } catch {
    return validationFailure("malformed_json", byteLength);
  }
  if (!hasExactKeys(value, TOP_LEVEL_KEYS)) {
    return validationFailure("invalid_shape", byteLength);
  }
  if (value.draft_contract !== MANUAL_INTAKE_DRAFT_CONTRACT) {
    return validationFailure("unsupported_contract", byteLength);
  }
  if (value.draft_version !== MANUAL_INTAKE_DRAFT_VERSION) {
    return validationFailure("unsupported_version", byteLength);
  }
  if (typeof value.draft_id !== "string" || !CANONICAL_UUID.test(value.draft_id)) {
    return validationFailure("invalid_uuid", byteLength);
  }
  if (!isSafePositiveInteger(value.revision)) {
    return validationFailure("invalid_integer", byteLength);
  }
  if (!isCanonicalTimestamp(value.created_at) || !isCanonicalTimestamp(value.updated_at)) {
    return validationFailure("invalid_timestamp", byteLength);
  }
  if (Date.parse(value.updated_at) < Date.parse(value.created_at)) {
    return validationFailure("invalid_timestamp", byteLength);
  }
  if (!Array.isArray(value.competitors) || !Array.isArray(value.feedback)) {
    return validationFailure("invalid_shape", byteLength);
  }

  const competitors: CompetitorMappingCandidate[] = [];
  const feedback: FeedbackMappingCandidate[] = [];
  const ids = new Set<string>();
  let maxCompetitorSuffix = 0;
  let maxFeedbackSuffix = 0;
  for (const item of value.competitors) {
    const candidate = parseCompetitorCandidate(item);
    if (!candidate || ids.has(candidate.id)) {
      return validationFailure("invalid_candidate", byteLength);
    }
    const suffix = candidateSuffix(candidate.id, COMPETITOR_ID);
    if (suffix === null) return validationFailure("invalid_candidate", byteLength);
    ids.add(candidate.id);
    maxCompetitorSuffix = Math.max(maxCompetitorSuffix, suffix);
    competitors.push(candidate);
  }
  for (const item of value.feedback) {
    const candidate = parseFeedbackCandidate(item);
    if (!candidate || ids.has(candidate.id)) {
      return validationFailure("invalid_candidate", byteLength);
    }
    const suffix = candidateSuffix(candidate.id, FEEDBACK_ID);
    if (suffix === null) return validationFailure("invalid_candidate", byteLength);
    ids.add(candidate.id);
    maxFeedbackSuffix = Math.max(maxFeedbackSuffix, suffix);
    feedback.push(candidate);
  }
  if (
    !isSafePositiveInteger(value.next_competitor_sequence) ||
    !isSafePositiveInteger(value.next_feedback_sequence)
  ) {
    return validationFailure("invalid_integer", byteLength);
  }
  if (
    value.next_competitor_sequence <= maxCompetitorSuffix ||
    value.next_feedback_sequence <= maxFeedbackSuffix
  ) {
    return validationFailure("invalid_sequence", byteLength);
  }

  return {
    ok: true,
    byteLength,
    draft: {
      draft_contract: MANUAL_INTAKE_DRAFT_CONTRACT,
      draft_version: MANUAL_INTAKE_DRAFT_VERSION,
      draft_id: value.draft_id,
      revision: value.revision,
      created_at: value.created_at,
      updated_at: value.updated_at,
      next_competitor_sequence: value.next_competitor_sequence,
      next_feedback_sequence: value.next_feedback_sequence,
      competitors,
      feedback
    }
  };
}

function persistedCompetitor(candidate: CompetitorMappingCandidate): CompetitorMappingCandidate {
  return {
    id: candidate.id,
    review_state: candidate.review_state,
    name: candidate.name,
    genre: candidate.genre,
    platforms: candidate.platforms,
    positioning: candidate.positioning,
    differentiators: candidate.differentiators,
    source_label: candidate.source_label,
    source_url: candidate.source_url,
    source_type: candidate.source_type,
    provenance_note: candidate.provenance_note,
    boundary_reuse_note: candidate.boundary_reuse_note,
    review_note: candidate.review_note,
    decision_reason: candidate.decision_reason
  };
}

function persistedFeedback(candidate: FeedbackMappingCandidate): FeedbackMappingCandidate {
  return {
    id: candidate.id,
    review_state: candidate.review_state,
    source_label: candidate.source_label,
    source_url: candidate.source_url,
    source_type: candidate.source_type,
    feedback: candidate.feedback,
    provenance_note: candidate.provenance_note,
    boundary_reuse_note: candidate.boundary_reuse_note,
    review_note: candidate.review_note,
    decision_reason: candidate.decision_reason
  };
}

export function serializeManualIntakeDraft(
  draft: ManualIntakeDraft
): ManualIntakeDraftSerializationResult {
  let serialized: string;
  try {
    serialized = JSON.stringify({
      draft_contract: draft.draft_contract,
      draft_version: draft.draft_version,
      draft_id: draft.draft_id,
      revision: draft.revision,
      created_at: draft.created_at,
      updated_at: draft.updated_at,
      next_competitor_sequence: draft.next_competitor_sequence,
      next_feedback_sequence: draft.next_feedback_sequence,
      competitors: draft.competitors.map(persistedCompetitor),
      feedback: draft.feedback.map(persistedFeedback)
    });
  } catch {
    return { ok: false, code: "invalid_shape", byteLength: 0 };
  }
  const parsed = parseManualIntakeDraft(serialized);
  if (!parsed.ok) return parsed;
  return {
    ok: true,
    draft: parsed.draft,
    serialized,
    byteLength: parsed.byteLength
  };
}

export function manualIntakeDraftContentFromLastIssued(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[],
  lastIssuedCompetitor: number,
  lastIssuedFeedback: number
): ManualIntakeDraftContent | null {
  if (
    !Number.isSafeInteger(lastIssuedCompetitor) || lastIssuedCompetitor < 0 ||
    !Number.isSafeInteger(lastIssuedFeedback) || lastIssuedFeedback < 0 ||
    lastIssuedCompetitor === Number.MAX_SAFE_INTEGER ||
    lastIssuedFeedback === Number.MAX_SAFE_INTEGER
  ) {
    return null;
  }
  return {
    next_competitor_sequence: lastIssuedCompetitor + 1,
    next_feedback_sequence: lastIssuedFeedback + 1,
    competitors,
    feedback
  };
}

export function manualIntakeLastIssuedFromNextSequence(nextSequence: number): number | null {
  if (!isSafePositiveInteger(nextSequence)) return null;
  return nextSequence - 1;
}

export function planManualIntakeSequenceAllocation(
  lastIssued: number,
  count: number
): ManualIntakeSequenceAllocation | null {
  if (
    !Number.isSafeInteger(lastIssued) || lastIssued < 0 ||
    !Number.isSafeInteger(count) || count < 1
  ) {
    return null;
  }
  const first = lastIssued + 1;
  const last = lastIssued + count;
  if (!Number.isSafeInteger(first) || !Number.isSafeInteger(last)) return null;
  return { first, last };
}

export function manualIntakeDraftAuthority(
  draft: ManualIntakeDraft
): ManualIntakeDraftAuthority {
  return {
    draft_id: draft.draft_id,
    revision: draft.revision,
    created_at: draft.created_at,
    updated_at: draft.updated_at
  };
}

export function manualIntakeDraftMatchesAuthority(
  draft: ManualIntakeDraft,
  authority: ManualIntakeDraftAuthority
): boolean {
  return (
    draft.draft_id === authority.draft_id &&
    draft.revision === authority.revision &&
    draft.created_at === authority.created_at
  );
}

export function createFirstManualIntakeDraft(
  content: ManualIntakeDraftContent,
  factories: ManualIntakeDraftFactories = {
    now: () => new Date().toISOString(),
    randomUUID: () => crypto.randomUUID()
  }
): ManualIntakeDraftSerializationResult {
  const timestamp = factories.now();
  return serializeManualIntakeDraft({
    draft_contract: MANUAL_INTAKE_DRAFT_CONTRACT,
    draft_version: MANUAL_INTAKE_DRAFT_VERSION,
    draft_id: factories.randomUUID(),
    revision: 1,
    created_at: timestamp,
    updated_at: timestamp,
    ...content
  });
}

export function createUpdatedManualIntakeDraft(
  stored: ManualIntakeDraft,
  content: ManualIntakeDraftContent,
  now: () => string = () => new Date().toISOString()
): ManualIntakeDraftSerializationResult {
  if (stored.revision === Number.MAX_SAFE_INTEGER) {
    return { ok: false, code: "invalid_integer", byteLength: 0 };
  }
  return serializeManualIntakeDraft({
    draft_contract: MANUAL_INTAKE_DRAFT_CONTRACT,
    draft_version: MANUAL_INTAKE_DRAFT_VERSION,
    draft_id: stored.draft_id,
    revision: stored.revision + 1,
    created_at: stored.created_at,
    updated_at: now(),
    ...content
  });
}

export function readManualIntakeDraft(
  storage: ManualIntakeDraftStorage
): ManualIntakeDraftStorageReadResult {
  let raw: string | null;
  try {
    raw = storage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  } catch {
    return { kind: "unavailable" };
  }
  if (raw === null) return { kind: "absent" };
  const parsed = parseManualIntakeDraft(raw);
  if (!parsed.ok) {
    return {
      kind: "invalid",
      raw,
      code: parsed.code,
      byteLength: parsed.byteLength
    };
  }
  return { kind: "valid", draft: parsed.draft, byteLength: parsed.byteLength };
}

export function writeManualIntakeDraft(
  storage: ManualIntakeDraftStorage,
  serialized: string
): ManualIntakeDraftStorageMutationResult {
  if (!parseManualIntakeDraft(serialized).ok) return { ok: false, kind: "invalid" };
  try {
    storage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, serialized);
  } catch {
    return { ok: false, kind: "unavailable" };
  }
  return { ok: true };
}

export function removeManualIntakeDraft(
  storage: ManualIntakeDraftStorage
): ManualIntakeDraftStorageMutationResult {
  try {
    storage.removeItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  } catch {
    return { ok: false, kind: "unavailable" };
  }
  return { ok: true };
}

export function browserManualIntakeDraftStorage(): ManualIntakeDraftStorage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

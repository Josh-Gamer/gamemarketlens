export const COMPETITOR_CSV_HEADER =
  "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type";
export const FEEDBACK_CSV_HEADER = "source_label,source_url,source_type,feedback";

export type ManualIntakeReviewState =
  | "candidate"
  | "approved_for_mapping"
  | "deferred"
  | "excluded";

export type ManualIntakeCandidateFilter =
  | "all"
  | "candidate"
  | "approved_for_mapping"
  | "approved_with_blockers"
  | "deferred"
  | "excluded";

export interface ManualIntakeFilterOption {
  key: ManualIntakeCandidateFilter;
  label: string;
}

export const MANUAL_INTAKE_FILTER_OPTIONS: ReadonlyArray<ManualIntakeFilterOption> = [
  { key: "all", label: "All" },
  { key: "candidate", label: "Candidate" },
  { key: "approved_for_mapping", label: "Approved for mapping" },
  { key: "approved_with_blockers", label: "Approved with blockers" },
  { key: "deferred", label: "Deferred" },
  { key: "excluded", label: "Excluded" }
];

export type ManualIntakeFilterCounts = Record<ManualIntakeCandidateFilter, number>;

interface ManualCandidateNotes {
  provenance_note: string;
  boundary_reuse_note: string;
  review_note: string;
  decision_reason: string;
}

export interface CompetitorMappingCandidate extends ManualCandidateNotes {
  id: string;
  review_state: ManualIntakeReviewState;
  name: string;
  genre: string;
  platforms: string;
  positioning: string;
  differentiators: string;
  source_label: string;
  source_url: string;
  source_type: string;
}

export interface FeedbackMappingCandidate extends ManualCandidateNotes {
  id: string;
  review_state: ManualIntakeReviewState;
  source_label: string;
  source_url: string;
  source_type: string;
  feedback: string;
}

export interface ManualIntakeFiles {
  competitorFile: File;
  feedbackFile: File;
  competitorCount: number;
  feedbackCount: number;
}

export interface ManualIntakeHandoffRequest extends ManualIntakeFiles {
  title: string;
  businessQuestion: string;
}

export type CompetitorMappingFieldLabel =
  | "Name"
  | "Genre"
  | "Platforms"
  | "Positioning"
  | "Differentiators"
  | "Source label"
  | "Source URL";

export type FeedbackMappingFieldLabel = "Source label" | "Feedback";

export interface ManualIntakeMappingBlocker {
  candidateType: "Competitor" | "Feedback";
  candidateNumber: number;
  missingFields: Array<CompetitorMappingFieldLabel | FeedbackMappingFieldLabel>;
}

export interface ManualIntakeHandoffBlocker extends ManualIntakeMappingBlocker {
  candidateId: string;
}

export interface ManualIntakeReadiness {
  approvedCompetitorCount: number;
  approvedFeedbackCount: number;
  approvedMappingBlockers: ManualIntakeHandoffBlocker[];
  allApprovedRowsComplete: boolean;
  ready: boolean;
}

export interface ManualIntakeSelectedCandidateCounts {
  selectedCompetitorCount: number;
  selectedFeedbackCount: number;
  totalSelectedCount: number;
}

export interface ManualIntakeSelectedReviewActionPlan
  extends ManualIntakeSelectedCandidateCounts {
  targetState: ManualIntakeReviewState;
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
}

export type ManualIntakeSelectedReviewActionResult =
  | { success: true; plan: ManualIntakeSelectedReviewActionPlan }
  | {
    success: false;
    reason: "empty_selection" | "unknown_selection" | "approved_blocked";
    counts: ManualIntakeSelectedCandidateCounts;
    blockers: ManualIntakeMappingBlocker[];
    unknownSelectedIds: string[];
  };

export interface CompetitorBatchRecord {
  name: string;
  genre: string;
  platforms: string[];
  positioning: string;
  differentiators: string[];
  source_label: string;
  source_url: string;
  source_type: string;
}

export type CompetitorBatchField =
  | "name"
  | "genre"
  | "platforms"
  | "positioning"
  | "differentiators"
  | "source_label"
  | "source_url";

export type CompetitorBatchErrorCode =
  | "empty_batch"
  | "header_not_supported"
  | "field_count"
  | "empty_required_field"
  | "empty_multi_value"
  | "record_limit";

export interface CompetitorBatchParseError {
  code: CompetitorBatchErrorCode;
  lineNumber: number | null;
  message: string;
  field?: CompetitorBatchField;
  actualFieldCount?: number;
}

export type CompetitorBatchParseResult =
  | { success: true; records: CompetitorBatchRecord[] }
  | { success: false; errors: CompetitorBatchParseError[] };

export const MAX_COMPETITOR_BATCH_RECORDS = 25;

const COMPETITOR_BATCH_HEADER_7 =
  "name\tgenre\tplatforms\tpositioning\tdifferentiators\tsource_label\tsource_url";
const COMPETITOR_BATCH_HEADER_8 =
  `${COMPETITOR_BATCH_HEADER_7}\tsource_type`;
const COMPETITOR_BATCH_REQUIRED_TEXT_FIELDS: ReadonlyArray<
  readonly [CompetitorBatchField, string, number]
> = [
  ["name", "Name", 0],
  ["genre", "Genre", 1],
  ["positioning", "Positioning", 3],
  ["source_label", "Source label", 5],
  ["source_url", "Source URL", 6]
];

function competitorBatchMultiValue(value: string): string[] {
  return value
    .split(";")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function parseCompetitorBatch(text: string): CompetitorBatchParseResult {
  const lines = text
    .split(/\r\n|\n|\r/)
    .map((rawLine, index) => ({ rawLine, lineNumber: index + 1 }))
    .filter(({ rawLine }) => rawLine.trim() !== "");
  if (lines.length === 0) {
    return {
      success: false,
      errors: [{
        code: "empty_batch",
        lineNumber: null,
        message: "Enter at least one non-empty competitor record."
      }]
    };
  }

  const records: CompetitorBatchRecord[] = [];
  const errors: CompetitorBatchParseError[] = [];

  lines.forEach(({ rawLine, lineNumber }, recordIndex) => {
    const lineErrorStart = errors.length;
    if (recordIndex === MAX_COMPETITOR_BATCH_RECORDS) {
      errors.push({
        code: "record_limit",
        lineNumber,
        message: `A competitor batch may contain at most ${MAX_COMPETITOR_BATCH_RECORDS} non-empty records.`
      });
    }

    const cells = rawLine.split("\t").map((cell) => cell.trim());
    const normalizedLine = cells.map((cell) => cell.toLowerCase()).join("\t");
    if (
      recordIndex === 0 &&
      (normalizedLine === COMPETITOR_BATCH_HEADER_7 || normalizedLine === COMPETITOR_BATCH_HEADER_8)
    ) {
      errors.push({
        code: "header_not_supported",
        lineNumber,
        message: "Header rows are not supported. Remove the header and submit the complete batch again."
      });
    }

    if (cells.length !== 7 && cells.length !== 8) {
      errors.push({
        code: "field_count",
        lineNumber,
        actualFieldCount: cells.length,
        message: `Expected 7 or 8 tab-separated fields but found ${cells.length}.`
      });
      return;
    }

    for (const [field, label, index] of COMPETITOR_BATCH_REQUIRED_TEXT_FIELDS) {
      if (!cells[index]) {
        errors.push({
          code: "empty_required_field",
          lineNumber,
          field,
          message: `${label} cannot be empty.`
        });
      }
    }

    const platforms = competitorBatchMultiValue(cells[2]);
    if (platforms.length === 0) {
      errors.push({
        code: "empty_multi_value",
        lineNumber,
        field: "platforms",
        message: "Platforms must contain at least one value after splitting on semicolons."
      });
    }
    const differentiators = competitorBatchMultiValue(cells[4]);
    if (differentiators.length === 0) {
      errors.push({
        code: "empty_multi_value",
        lineNumber,
        field: "differentiators",
        message: "Differentiators must contain at least one value after splitting on semicolons."
      });
    }

    if (errors.length === lineErrorStart) {
      records.push({
        name: cells[0],
        genre: cells[1],
        platforms,
        positioning: cells[3],
        differentiators,
        source_label: cells[5],
        source_url: cells[6],
        source_type: cells[7] ?? ""
      });
    }
  });

  return errors.length ? { success: false, errors } : { success: true, records };
}

export interface FeedbackBatchRecord {
  source_label: string;
  feedback: string;
}

export type FeedbackBatchErrorCode =
  | "missing_tab"
  | "empty_source_label"
  | "empty_feedback"
  | "record_limit";

export interface FeedbackBatchParseError {
  code: FeedbackBatchErrorCode;
  lineNumber: number;
  message: string;
}

export type FeedbackBatchParseResult =
  | { success: true; records: FeedbackBatchRecord[] }
  | { success: false; errors: FeedbackBatchParseError[] };

export const MAX_FEEDBACK_BATCH_RECORDS = 50;

export function parseFeedbackBatch(text: string): FeedbackBatchParseResult {
  const records: FeedbackBatchRecord[] = [];
  const errors: FeedbackBatchParseError[] = [];
  let nonEmptyRecordCount = 0;

  for (const [index, rawLine] of text.split(/\r\n|\n|\r/).entries()) {
    if (rawLine.trim() === "") continue;
    nonEmptyRecordCount += 1;
    if (nonEmptyRecordCount === MAX_FEEDBACK_BATCH_RECORDS + 1) {
      errors.push({
        code: "record_limit",
        lineNumber: index + 1,
        message: `A feedback batch may contain at most ${MAX_FEEDBACK_BATCH_RECORDS} non-empty records.`
      });
    }

    const tabIndex = rawLine.indexOf("\t");
    if (tabIndex < 0) {
      errors.push({
        code: "missing_tab",
        lineNumber: index + 1,
        message: "Use one tab between the source label and feedback."
      });
      continue;
    }

    const source_label = rawLine.slice(0, tabIndex).trim();
    const feedback = rawLine.slice(tabIndex + 1).trim();
    if (!source_label) {
      errors.push({
        code: "empty_source_label",
        lineNumber: index + 1,
        message: "Source label cannot be empty."
      });
    }
    if (!feedback) {
      errors.push({
        code: "empty_feedback",
        lineNumber: index + 1,
        message: "Feedback cannot be empty."
      });
    }
    if (source_label && feedback) records.push({ source_label, feedback });
  }

  return errors.length ? { success: false, errors } : { success: true, records };
}

const EMPTY_NOTES: ManualCandidateNotes = {
  provenance_note: "",
  boundary_reuse_note: "",
  review_note: "",
  decision_reason: ""
};

export function createCompetitorCandidate(id: string): CompetitorMappingCandidate {
  return {
    id,
    review_state: "candidate",
    name: "",
    genre: "",
    platforms: "",
    positioning: "",
    differentiators: "",
    source_label: "",
    source_url: "",
    source_type: "",
    ...EMPTY_NOTES
  };
}

export function createCompetitorCandidateFromBatchRecord(
  record: CompetitorBatchRecord,
  id: string
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    name: record.name,
    genre: record.genre,
    platforms: record.platforms.join("\n"),
    positioning: record.positioning,
    differentiators: record.differentiators.join("\n"),
    source_label: record.source_label,
    source_url: record.source_url,
    source_type: record.source_type
  };
}

export function createFeedbackCandidate(id: string): FeedbackMappingCandidate {
  return {
    id,
    review_state: "candidate",
    source_label: "",
    source_url: "",
    source_type: "",
    feedback: "",
    ...EMPTY_NOTES
  };
}

function csvCell(value: string): string {
  const escaped = value.replaceAll('"', '""');
  return /[",\r\n]/.test(value) ? `"${escaped}"` : escaped;
}

function semicolonValues(value: string): string {
  return value
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean)
    .join(";");
}

function csvDocument(header: string, rows: string[][]): string {
  return [header, ...rows.map((row) => row.map(csvCell).join(","))].join("\r\n") + "\r\n";
}

export function approvedCompetitorCandidates(
  candidates: CompetitorMappingCandidate[]
): CompetitorMappingCandidate[] {
  return candidates.filter((candidate) => candidate.review_state === "approved_for_mapping");
}

export function approvedFeedbackCandidates(
  candidates: FeedbackMappingCandidate[]
): FeedbackMappingCandidate[] {
  return candidates.filter((candidate) => candidate.review_state === "approved_for_mapping");
}

export function missingCompetitorMappingFields(
  candidate: CompetitorMappingCandidate
): CompetitorMappingFieldLabel[] {
  const fields: ReadonlyArray<readonly [CompetitorMappingFieldLabel, string]> = [
    ["Name", candidate.name],
    ["Genre", candidate.genre],
    ["Platforms", semicolonValues(candidate.platforms)],
    ["Positioning", candidate.positioning],
    ["Differentiators", semicolonValues(candidate.differentiators)],
    ["Source label", candidate.source_label],
    ["Source URL", candidate.source_url]
  ];
  return fields.filter(([, value]) => value.trim() === "").map(([label]) => label);
}

export function missingFeedbackMappingFields(
  candidate: FeedbackMappingCandidate
): FeedbackMappingFieldLabel[] {
  const fields: ReadonlyArray<readonly [FeedbackMappingFieldLabel, string]> = [
    ["Source label", candidate.source_label],
    ["Feedback", candidate.feedback]
  ];
  return fields.filter(([, value]) => value.trim() === "").map(([label]) => label);
}

export function normalizeManualIntakeFindQuery(value: string): string {
  return value.trim().toLowerCase();
}

function matchesNormalizedCandidateFields(fields: readonly string[], query: string): boolean {
  const normalizedQuery = normalizeManualIntakeFindQuery(query);
  if (normalizedQuery === "") return true;
  return fields.some((field) =>
    normalizeManualIntakeFindQuery(field).includes(normalizedQuery)
  );
}

export function competitorCandidateMatchesFind(
  candidate: CompetitorMappingCandidate,
  query: string
): boolean {
  return matchesNormalizedCandidateFields([
    candidate.name,
    candidate.source_label,
    candidate.source_url,
    candidate.source_type
  ], query);
}

export function feedbackCandidateMatchesFind(
  candidate: FeedbackMappingCandidate,
  query: string
): boolean {
  return matchesNormalizedCandidateFields([
    candidate.source_label,
    candidate.source_url,
    candidate.source_type,
    candidate.feedback
  ], query);
}

export function competitorCandidateMatchesFilter(
  candidate: CompetitorMappingCandidate,
  filter: ManualIntakeCandidateFilter
): boolean {
  if (filter === "all") return true;
  if (filter === "approved_with_blockers") {
    return (
      candidate.review_state === "approved_for_mapping" &&
      missingCompetitorMappingFields(candidate).length > 0
    );
  }
  return candidate.review_state === filter;
}

export function feedbackCandidateMatchesFilter(
  candidate: FeedbackMappingCandidate,
  filter: ManualIntakeCandidateFilter
): boolean {
  if (filter === "all") return true;
  if (filter === "approved_with_blockers") {
    return (
      candidate.review_state === "approved_for_mapping" &&
      missingFeedbackMappingFields(candidate).length > 0
    );
  }
  return candidate.review_state === filter;
}

export function manualIntakeFilterCounts(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): ManualIntakeFilterCounts {
  const count = (filter: ManualIntakeCandidateFilter): number =>
    competitors.filter((candidate) => competitorCandidateMatchesFilter(candidate, filter)).length +
    feedback.filter((candidate) => feedbackCandidateMatchesFilter(candidate, filter)).length;

  return {
    all: count("all"),
    candidate: count("candidate"),
    approved_for_mapping: count("approved_for_mapping"),
    approved_with_blockers: count("approved_with_blockers"),
    deferred: count("deferred"),
    excluded: count("excluded")
  };
}

export function competitorCandidateIsComplete(candidate: CompetitorMappingCandidate): boolean {
  return missingCompetitorMappingFields(candidate).length === 0;
}

export function feedbackCandidateIsComplete(candidate: FeedbackMappingCandidate): boolean {
  return missingFeedbackMappingFields(candidate).length === 0;
}

export function manualIntakeReadiness(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): ManualIntakeReadiness {
  const approvedCompetitors = approvedCompetitorCandidates(competitors);
  const approvedFeedback = approvedFeedbackCandidates(feedback);
  const approvedMappingBlockers: ManualIntakeHandoffBlocker[] = [];
  competitors.forEach((candidate, index) => {
    if (candidate.review_state !== "approved_for_mapping") return;
    const missingFields = missingCompetitorMappingFields(candidate);
    if (missingFields.length) {
      approvedMappingBlockers.push({
        candidateId: candidate.id,
        candidateType: "Competitor",
        candidateNumber: index + 1,
        missingFields
      });
    }
  });
  feedback.forEach((candidate, index) => {
    if (candidate.review_state !== "approved_for_mapping") return;
    const missingFields = missingFeedbackMappingFields(candidate);
    if (missingFields.length) {
      approvedMappingBlockers.push({
        candidateId: candidate.id,
        candidateType: "Feedback",
        candidateNumber: index + 1,
        missingFields
      });
    }
  });
  const allApprovedRowsComplete = approvedMappingBlockers.length === 0;
  return {
    approvedCompetitorCount: approvedCompetitors.length,
    approvedFeedbackCount: approvedFeedback.length,
    approvedMappingBlockers,
    allApprovedRowsComplete,
    ready: approvedCompetitors.length > 0 && approvedFeedback.length > 0 && allApprovedRowsComplete
  };
}

export function planSelectedReviewAction(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[],
  selectedCandidateIds: ReadonlySet<string>,
  targetState: ManualIntakeReviewState
): ManualIntakeSelectedReviewActionResult {
  const selectedIds = new Set(selectedCandidateIds);
  if (selectedIds.size === 0) {
    return {
      success: false,
      reason: "empty_selection",
      counts: {
        selectedCompetitorCount: 0,
        selectedFeedbackCount: 0,
        totalSelectedCount: 0
      },
      blockers: [],
      unknownSelectedIds: []
    };
  }

  const unresolvedIds = new Set(selectedIds);
  const blockers: ManualIntakeMappingBlocker[] = [];
  let selectedCompetitorCount = 0;
  let selectedFeedbackCount = 0;
  const nextCompetitors = competitors.map((candidate, index) => {
    if (!selectedIds.has(candidate.id)) return candidate;
    unresolvedIds.delete(candidate.id);
    selectedCompetitorCount += 1;
    if (targetState === "approved_for_mapping") {
      const missingFields = missingCompetitorMappingFields(candidate);
      if (missingFields.length) {
        blockers.push({
          candidateType: "Competitor",
          candidateNumber: index + 1,
          missingFields
        });
      }
    }
    return candidate.review_state === targetState
      ? candidate
      : { ...candidate, review_state: targetState };
  });
  const nextFeedback = feedback.map((candidate, index) => {
    if (!selectedIds.has(candidate.id)) return candidate;
    unresolvedIds.delete(candidate.id);
    selectedFeedbackCount += 1;
    if (targetState === "approved_for_mapping") {
      const missingFields = missingFeedbackMappingFields(candidate);
      if (missingFields.length) {
        blockers.push({
          candidateType: "Feedback",
          candidateNumber: index + 1,
          missingFields
        });
      }
    }
    return candidate.review_state === targetState
      ? candidate
      : { ...candidate, review_state: targetState };
  });
  const counts = {
    selectedCompetitorCount,
    selectedFeedbackCount,
    totalSelectedCount: selectedCompetitorCount + selectedFeedbackCount
  };
  const unknownSelectedIds = [...unresolvedIds];

  if (unknownSelectedIds.length) {
    return {
      success: false,
      reason: "unknown_selection",
      counts,
      blockers,
      unknownSelectedIds
    };
  }
  if (blockers.length) {
    return {
      success: false,
      reason: "approved_blocked",
      counts,
      blockers,
      unknownSelectedIds: []
    };
  }
  return {
    success: true,
    plan: {
      ...counts,
      targetState,
      competitors: nextCompetitors,
      feedback: nextFeedback
    }
  };
}

export function serializeApprovedCompetitors(candidates: CompetitorMappingCandidate[]): string {
  const rows = approvedCompetitorCandidates(candidates).map((candidate) => [
    candidate.name.trim(),
    candidate.genre.trim(),
    semicolonValues(candidate.platforms),
    candidate.positioning.trim(),
    semicolonValues(candidate.differentiators),
    candidate.source_label.trim(),
    candidate.source_url.trim(),
    candidate.source_type.trim()
  ]);
  return csvDocument(COMPETITOR_CSV_HEADER, rows);
}

export function serializeApprovedFeedback(candidates: FeedbackMappingCandidate[]): string {
  const rows = approvedFeedbackCandidates(candidates).map((candidate) => [
    candidate.source_label.trim(),
    candidate.source_url.trim(),
    candidate.source_type.trim(),
    candidate.feedback.trim()
  ]);
  return csvDocument(FEEDBACK_CSV_HEADER, rows);
}

export function buildManualIntakeFiles(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): ManualIntakeFiles {
  const readiness = manualIntakeReadiness(competitors, feedback);
  if (!readiness.ready) {
    throw new Error("Manual Intake requires at least one complete approved candidate of each type.");
  }
  const options = { type: "text/csv;charset=utf-8", lastModified: 0 };
  return {
    competitorFile: new File([serializeApprovedCompetitors(competitors)], "competitors.csv", options),
    feedbackFile: new File([serializeApprovedFeedback(feedback)], "player_feedback.csv", options),
    competitorCount: readiness.approvedCompetitorCount,
    feedbackCount: readiness.approvedFeedbackCount
  };
}

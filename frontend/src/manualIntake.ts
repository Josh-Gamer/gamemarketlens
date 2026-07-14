export const COMPETITOR_CSV_HEADER =
  "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type";
export const FEEDBACK_CSV_HEADER = "source_label,source_url,source_type,feedback";

export type ManualIntakeReviewState =
  | "candidate"
  | "approved_for_mapping"
  | "deferred"
  | "excluded";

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

export interface ManualIntakeReadiness {
  approvedCompetitorCount: number;
  approvedFeedbackCount: number;
  allApprovedRowsComplete: boolean;
  ready: boolean;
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

export function competitorCandidateIsComplete(candidate: CompetitorMappingCandidate): boolean {
  return [
    candidate.name,
    candidate.genre,
    semicolonValues(candidate.platforms),
    candidate.positioning,
    semicolonValues(candidate.differentiators),
    candidate.source_label,
    candidate.source_url
  ].every((value) => value.trim() !== "");
}

export function feedbackCandidateIsComplete(candidate: FeedbackMappingCandidate): boolean {
  return candidate.source_label.trim() !== "" && candidate.feedback.trim() !== "";
}

export function manualIntakeReadiness(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): ManualIntakeReadiness {
  const approvedCompetitors = approvedCompetitorCandidates(competitors);
  const approvedFeedback = approvedFeedbackCandidates(feedback);
  const allApprovedRowsComplete =
    approvedCompetitors.every(competitorCandidateIsComplete) &&
    approvedFeedback.every(feedbackCandidateIsComplete);
  return {
    approvedCompetitorCount: approvedCompetitors.length,
    approvedFeedbackCount: approvedFeedback.length,
    allApprovedRowsComplete,
    ready: approvedCompetitors.length > 0 && approvedFeedback.length > 0 && allApprovedRowsComplete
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

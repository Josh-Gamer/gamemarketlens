import {
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

export type ManualIntakeSortMode =
  | "original"
  | "review_state"
  | "mapping_readiness"
  | "primary_label";

export interface ManualIntakeSortOption {
  value: ManualIntakeSortMode;
  label: string;
}

export interface ManualIntakeCandidateRow<T> {
  candidate: T;
  index: number;
}

export const MANUAL_INTAKE_SORT_OPTIONS: ReadonlyArray<ManualIntakeSortOption> = [
  { value: "original", label: "Original order" },
  { value: "review_state", label: "Review state" },
  { value: "mapping_readiness", label: "Mapping readiness" },
  { value: "primary_label", label: "Primary label A–Z" }
];

const REVIEW_STATE_RANK: Record<ManualIntakeReviewState, number> = {
  candidate: 0,
  approved_for_mapping: 1,
  deferred: 2,
  excluded: 3
};
const PRIMARY_LABEL_COLLATOR = new Intl.Collator("en-US", {
  sensitivity: "base",
  numeric: false
});
const COMPETITOR_REQUIRED_FIELD_TOTAL = 7;
const FEEDBACK_REQUIRED_FIELD_TOTAL = 2;

function mappingReadinessRank(missingCount: number, requiredFieldTotal: number): number {
  if (missingCount === 0) return 0;
  if (missingCount === requiredFieldTotal) return 2;
  return 1;
}

function compareCandidateRows<T extends { review_state: ManualIntakeReviewState }>(
  left: ManualIntakeCandidateRow<T>,
  right: ManualIntakeCandidateRow<T>,
  mode: ManualIntakeSortMode,
  missingFieldCount: (candidate: T) => number,
  requiredFieldTotal: number,
  primaryLabel: (candidate: T) => string
): number {
  let comparison = 0;
  if (mode === "review_state") {
    comparison = REVIEW_STATE_RANK[left.candidate.review_state] -
      REVIEW_STATE_RANK[right.candidate.review_state];
  } else if (mode === "mapping_readiness") {
    comparison = mappingReadinessRank(
      missingFieldCount(left.candidate),
      requiredFieldTotal
    ) - mappingReadinessRank(
      missingFieldCount(right.candidate),
      requiredFieldTotal
    );
  } else if (mode === "primary_label") {
    const leftLabel = primaryLabel(left.candidate).trim();
    const rightLabel = primaryLabel(right.candidate).trim();
    if (leftLabel === "" || rightLabel === "") {
      comparison = leftLabel === rightLabel ? 0 : leftLabel === "" ? 1 : -1;
    } else {
      comparison = PRIMARY_LABEL_COLLATOR.compare(leftLabel, rightLabel);
    }
  }
  return comparison || left.index - right.index;
}

export function sortCompetitorCandidateRows(
  rows: ReadonlyArray<ManualIntakeCandidateRow<CompetitorMappingCandidate>>,
  mode: ManualIntakeSortMode
): Array<ManualIntakeCandidateRow<CompetitorMappingCandidate>> {
  return [...rows].sort((left, right) => compareCandidateRows(
    left,
    right,
    mode,
    (candidate) => missingCompetitorMappingFields(candidate).length,
    COMPETITOR_REQUIRED_FIELD_TOTAL,
    (candidate) => candidate.name
  ));
}

export function sortFeedbackCandidateRows(
  rows: ReadonlyArray<ManualIntakeCandidateRow<FeedbackMappingCandidate>>,
  mode: ManualIntakeSortMode
): Array<ManualIntakeCandidateRow<FeedbackMappingCandidate>> {
  return [...rows].sort((left, right) => compareCandidateRows(
    left,
    right,
    mode,
    (candidate) => missingFeedbackMappingFields(candidate).length,
    FEEDBACK_REQUIRED_FIELD_TOTAL,
    (candidate) => candidate.source_label
  ));
}

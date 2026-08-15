export type ManualIntakeReviewState =
  | "candidate"
  | "approved_for_mapping"
  | "deferred"
  | "excluded";

export interface CompetitorMappingCandidate {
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
  provenance_note: string;
  boundary_reuse_note: string;
  review_note: string;
  decision_reason: string;
}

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
    provenance_note: "",
    boundary_reuse_note: "",
    review_note: "",
    decision_reason: ""
  };
}

import {
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  type CompetitorMappingCandidate,
  type CompetitorMappingFieldLabel,
  type FeedbackMappingCandidate,
  type FeedbackMappingFieldLabel,
  type ManualIntakeHandoffBlocker
} from "./manualIntake";

export type ManualIntakeBlockerNavigationFailureReason =
  | "candidate_not_found"
  | "wrong_candidate_type"
  | "candidate_not_approved"
  | "candidate_complete"
  | "field_target_unavailable";

export type ManualIntakeBlockerNavigationTarget =
  | {
    candidate: CompetitorMappingCandidate;
    candidateId: string;
    candidateNumber: number;
    candidateType: "Competitor";
    firstMissingField: CompetitorMappingFieldLabel;
    targetControlId: string;
  }
  | {
    candidate: FeedbackMappingCandidate;
    candidateId: string;
    candidateNumber: number;
    candidateType: "Feedback";
    firstMissingField: FeedbackMappingFieldLabel;
    targetControlId: string;
  };

export type ManualIntakeBlockerNavigationResolution =
  | { ok: true; target: ManualIntakeBlockerNavigationTarget }
  | { ok: false; reason: ManualIntakeBlockerNavigationFailureReason };

export function manualIntakeMappingControlId(
  candidateType: "Competitor" | "Feedback",
  candidateId: string,
  field: string
): string | null {
  if (candidateType === "Competitor") {
    switch (field) {
      case "Name": return `${candidateId}-name`;
      case "Genre": return `${candidateId}-genre`;
      case "Platforms": return `${candidateId}-platforms`;
      case "Positioning": return `${candidateId}-positioning`;
      case "Differentiators": return `${candidateId}-differentiators`;
      case "Source label": return `${candidateId}-source-label`;
      case "Source URL": return `${candidateId}-source-url`;
      default: return null;
    }
  }
  switch (field) {
    case "Source label": return `${candidateId}-source-label`;
    case "Feedback": return `${candidateId}-feedback`;
    default: return null;
  }
}

export function resolveManualIntakeHandoffBlocker(
  blocker: ManualIntakeHandoffBlocker,
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): ManualIntakeBlockerNavigationResolution {
  const competitorIndex = competitors.findIndex((candidate) => candidate.id === blocker.candidateId);
  const feedbackIndex = feedback.findIndex((candidate) => candidate.id === blocker.candidateId);

  if (blocker.candidateType === "Competitor") {
    if (competitorIndex < 0) {
      return {
        ok: false,
        reason: feedbackIndex >= 0 ? "wrong_candidate_type" : "candidate_not_found"
      };
    }
    const candidate = competitors[competitorIndex];
    if (candidate.review_state !== "approved_for_mapping") {
      return { ok: false, reason: "candidate_not_approved" };
    }
    const firstMissingField = missingCompetitorMappingFields(candidate)[0];
    if (!firstMissingField) return { ok: false, reason: "candidate_complete" };
    const targetControlId = manualIntakeMappingControlId(
      "Competitor",
      candidate.id,
      firstMissingField
    );
    if (!targetControlId) return { ok: false, reason: "field_target_unavailable" };
    return {
      ok: true,
      target: {
        candidate,
        candidateId: candidate.id,
        candidateNumber: competitorIndex + 1,
        candidateType: "Competitor",
        firstMissingField,
        targetControlId
      }
    };
  }

  if (blocker.candidateType === "Feedback") {
    if (feedbackIndex < 0) {
      return {
        ok: false,
        reason: competitorIndex >= 0 ? "wrong_candidate_type" : "candidate_not_found"
      };
    }
    const candidate = feedback[feedbackIndex];
    if (candidate.review_state !== "approved_for_mapping") {
      return { ok: false, reason: "candidate_not_approved" };
    }
    const firstMissingField = missingFeedbackMappingFields(candidate)[0];
    if (!firstMissingField) return { ok: false, reason: "candidate_complete" };
    const targetControlId = manualIntakeMappingControlId(
      "Feedback",
      candidate.id,
      firstMissingField
    );
    if (!targetControlId) return { ok: false, reason: "field_target_unavailable" };
    return {
      ok: true,
      target: {
        candidate,
        candidateId: candidate.id,
        candidateNumber: feedbackIndex + 1,
        candidateType: "Feedback",
        firstMissingField,
        targetControlId
      }
    };
  }

  return { ok: false, reason: "wrong_candidate_type" };
}

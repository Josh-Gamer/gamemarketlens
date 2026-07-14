import { describe, expect, it } from "vitest";

import {
  COMPETITOR_CSV_HEADER,
  FEEDBACK_CSV_HEADER,
  buildManualIntakeFiles,
  createCompetitorCandidate,
  createFeedbackCandidate,
  manualIntakeReadiness,
  serializeApprovedCompetitors,
  serializeApprovedFeedback,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

function competitor(
  id: string,
  review_state: ManualIntakeReviewState = "approved_for_mapping"
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    review_state,
    name: "Quoted, Rival",
    genre: "Action",
    platforms: "PC\nNintendo Switch",
    positioning: "A \"fast\" rival\nwith repeat runs",
    differentiators: "Responsive combat\nRoute variety",
    source_label: "Synthetic source",
    source_url: "https://example.com/rival",
    source_type: "store page",
    provenance_note: "PRIVATE_PROVENANCE_NOTE",
    boundary_reuse_note: "PRIVATE_BOUNDARY_NOTE",
    review_note: "PRIVATE_REVIEW_NOTE",
    decision_reason: "PRIVATE_DECISION_REASON"
  };
}

function feedback(
  id: string,
  review_state: ManualIntakeReviewState = "approved_for_mapping"
): FeedbackMappingCandidate {
  return {
    ...createFeedbackCandidate(id),
    review_state,
    source_label: "Synthetic feedback",
    source_url: "https://example.com/review",
    source_type: "store review",
    feedback: "Combat is \"fast\", readable,\nand varied.",
    provenance_note: "PRIVATE_FEEDBACK_PROVENANCE",
    boundary_reuse_note: "PRIVATE_FEEDBACK_BOUNDARY",
    review_note: "PRIVATE_FEEDBACK_REVIEW",
    decision_reason: "PRIVATE_FEEDBACK_REASON"
  };
}

describe("Manual Intake CSV mapping", () => {
  it("uses the exact current competitor and feedback CSV headers", () => {
    expect(serializeApprovedCompetitors([competitor("c1")]).split("\r\n")[0]).toBe(COMPETITOR_CSV_HEADER);
    expect(COMPETITOR_CSV_HEADER).toBe(
      "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type"
    );
    expect(serializeApprovedFeedback([feedback("f1")]).split("\r\n")[0]).toBe(FEEDBACK_CSV_HEADER);
    expect(FEEDBACK_CSV_HEADER).toBe("source_label,source_url,source_type,feedback");
  });

  it("quotes commas, doubles quotes, and preserves embedded newlines", () => {
    const competitorCsv = serializeApprovedCompetitors([competitor("c1")]);
    const feedbackCsv = serializeApprovedFeedback([feedback("f1")]);
    expect(competitorCsv).toContain('"Quoted, Rival"');
    expect(competitorCsv).toContain('"A ""fast"" rival\nwith repeat runs"');
    expect(feedbackCsv).toContain('"Combat is ""fast"", readable,\nand varied."');
  });

  it("serializes platforms and differentiators as semicolon-separated cell values", () => {
    const csv = serializeApprovedCompetitors([competitor("c1")]);
    expect(csv).toContain("PC;Nintendo Switch");
    expect(csv).toContain("Responsive combat;Route variety");
  });

  it("retains optional feedback source metadata and deterministic empty cells", () => {
    const withMetadata = feedback("f1");
    const withoutMetadata = { ...feedback("f2"), source_url: "", source_type: "", feedback: "Readable combat." };
    const csv = serializeApprovedFeedback([withMetadata, withoutMetadata]);
    expect(csv).toContain("Synthetic feedback,https://example.com/review,store review,");
    expect(csv).toContain("Synthetic feedback,,,Readable combat.");
  });

  it("starts candidates unapproved and never approves automatically", () => {
    const competitors = [createCompetitorCandidate("c1")];
    const feedbackRows = [createFeedbackCandidate("f1")];
    expect(competitors[0].review_state).toBe("candidate");
    expect(feedbackRows[0].review_state).toBe("candidate");
    expect(manualIntakeReadiness(competitors, feedbackRows)).toEqual({
      approvedCompetitorCount: 0,
      approvedFeedbackCount: 0,
      allApprovedRowsComplete: true,
      ready: false
    });
  });

  it("omits candidate, deferred, and excluded rows plus every analyst-only note", () => {
    const competitorCsv = serializeApprovedCompetitors([
      competitor("approved"),
      { ...competitor("candidate", "candidate"), name: "UNAPPROVED_COMPETITOR" },
      { ...competitor("deferred", "deferred"), name: "DEFERRED_COMPETITOR" },
      { ...competitor("excluded", "excluded"), name: "EXCLUDED_COMPETITOR" }
    ]);
    const feedbackCsv = serializeApprovedFeedback([
      feedback("approved"),
      { ...feedback("candidate", "candidate"), feedback: "UNAPPROVED_FEEDBACK" },
      { ...feedback("deferred", "deferred"), feedback: "DEFERRED_FEEDBACK" },
      { ...feedback("excluded", "excluded"), feedback: "EXCLUDED_FEEDBACK" }
    ]);
    expect(`${competitorCsv}\n${feedbackCsv}`).not.toMatch(
      /UNAPPROVED_|DEFERRED_|EXCLUDED_|PRIVATE_/
    );
  });

  it("requires complete approved rows of both types", () => {
    expect(manualIntakeReadiness([competitor("c1")], [])).toMatchObject({ ready: false });
    expect(manualIntakeReadiness([competitor("c1")], [feedback("f1")])).toMatchObject({ ready: true });
    expect(manualIntakeReadiness([{ ...competitor("c1"), source_url: "" }], [feedback("f1")])).toMatchObject({
      allApprovedRowsComplete: false,
      ready: false
    });
  });

  it("creates deterministic in-memory UTF-8 CSV File identities without disk output", () => {
    const files = buildManualIntakeFiles([competitor("c1")], [feedback("f1")]);
    expect(files.competitorFile.name).toBe("competitors.csv");
    expect(files.feedbackFile.name).toBe("player_feedback.csv");
    expect(files.competitorFile.type).toBe("text/csv;charset=utf-8");
    expect(files.feedbackFile.type).toBe("text/csv;charset=utf-8");
    expect(files.competitorFile.lastModified).toBe(0);
    expect(files.feedbackFile.lastModified).toBe(0);
    expect(files).toMatchObject({ competitorCount: 1, feedbackCount: 1 });
  });
});

import { describe, expect, it, vi } from "vitest";

import {
  COMPETITOR_CSV_HEADER,
  FEEDBACK_CSV_HEADER,
  MANUAL_INTAKE_FILTER_OPTIONS,
  MAX_FEEDBACK_BATCH_RECORDS,
  buildManualIntakeFiles,
  competitorCandidateIsComplete,
  competitorCandidateMatchesFilter,
  createCompetitorCandidate,
  createFeedbackCandidate,
  feedbackCandidateIsComplete,
  feedbackCandidateMatchesFilter,
  manualIntakeFilterCounts,
  manualIntakeReadiness,
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  parseFeedbackBatch,
  serializeApprovedCompetitors,
  serializeApprovedFeedback,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

function parsedRecords(text: string) {
  const result = parseFeedbackBatch(text);
  expect(result.success).toBe(true);
  if (!result.success) throw new Error("Expected a successful feedback batch parse.");
  return result.records;
}

describe("Manual Intake feedback batch parser", () => {
  it("parses one LF record and multiple records in input order", () => {
    expect(parsedRecords("Source 1\tFirst feedback.")).toEqual([
      { source_label: "Source 1", feedback: "First feedback." }
    ]);
    expect(parsedRecords("Source 1\tFirst feedback.\nSource 2\tSecond feedback.")).toEqual([
      { source_label: "Source 1", feedback: "First feedback." },
      { source_label: "Source 2", feedback: "Second feedback." }
    ]);
  });

  it("supports CRLF, ignores blank lines, and trims record edges", () => {
    expect(parsedRecords("  Source 1  \t  First feedback.  \r\n\r\n  \t  \r\nSource 2\tSecond feedback.\r\n"))
      .toEqual([
        { source_label: "Source 1", feedback: "First feedback." },
        { source_label: "Source 2", feedback: "Second feedback." }
      ]);
  });

  it("splits only on the first tab and preserves later tabs in feedback", () => {
    expect(parsedRecords("Source\tFirst segment\tsecond segment\tthird segment")).toEqual([
      { source_label: "Source", feedback: "First segment\tsecond segment\tthird segment" }
    ]);
  });

  it("preserves duplicate records without deduplication", () => {
    const row = "Duplicate source\tDuplicate feedback.";
    expect(parsedRecords(`${row}\n${row}`)).toEqual([
      { source_label: "Duplicate source", feedback: "Duplicate feedback." },
      { source_label: "Duplicate source", feedback: "Duplicate feedback." }
    ]);
  });

  it("requires a real tab and returns every malformed line with original line numbers", () => {
    const result = parseFeedbackBatch([
      "Comma source,Comma feedback",
      "Colon source: Colon feedback",
      "Space source    Space feedback",
      "Missing tab",
      "\tFeedback without label",
      "Label without feedback\t"
    ].join("\n"));
    expect(result.success).toBe(false);
    if (result.success) throw new Error("Expected a failed feedback batch parse.");
    expect(result.errors.map((error) => [error.code, error.lineNumber])).toEqual([
      ["missing_tab", 1],
      ["missing_tab", 2],
      ["missing_tab", 3],
      ["missing_tab", 4],
      ["empty_source_label", 5],
      ["empty_feedback", 6]
    ]);
    expect(result).not.toHaveProperty("records");
  });

  it("accepts exactly 50 non-empty records", () => {
    const text = Array.from(
      { length: MAX_FEEDBACK_BATCH_RECORDS },
      (_, index) => `Source ${index + 1}\tFeedback ${index + 1}.`
    ).join("\n");
    expect(parsedRecords(text)).toHaveLength(50);
  });

  it("fails atomically at record 51 while retaining later line validation", () => {
    const text = [
      ...Array.from(
        { length: MAX_FEEDBACK_BATCH_RECORDS + 1 },
        (_, index) => `Source ${index + 1}\tFeedback ${index + 1}.`
      ),
      "Later malformed line"
    ].join("\n");
    const result = parseFeedbackBatch(text);
    expect(result.success).toBe(false);
    if (result.success) throw new Error("Expected an over-limit feedback batch failure.");
    expect(result.errors.map((error) => [error.code, error.lineNumber])).toEqual([
      ["record_limit", 51],
      ["missing_tab", 52]
    ]);
    expect(result).not.toHaveProperty("records");
  });

  it("does not mutate input or use network and browser storage side effects", () => {
    const input = "Source\tFeedback.";
    const original = input.slice();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const indexedOpen = vi.fn();
    vi.stubGlobal("indexedDB", { open: indexedOpen });

    expect(parsedRecords(input)).toEqual([{ source_label: "Source", feedback: "Feedback." }]);
    expect(input).toBe(original);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
  });
});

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

describe("Manual Intake candidate filtering", () => {
  it("exposes the exact shared filter options without adding a review state", () => {
    expect(MANUAL_INTAKE_FILTER_OPTIONS).toEqual([
      { key: "all", label: "All" },
      { key: "candidate", label: "Candidate" },
      { key: "approved_for_mapping", label: "Approved for mapping" },
      { key: "approved_with_blockers", label: "Approved with blockers" },
      { key: "deferred", label: "Deferred" },
      { key: "excluded", label: "Excluded" }
    ]);
  });

  it("counts both candidate types and derives blockers only from incomplete approved rows", () => {
    const competitors = [
      { ...competitor("c1", "candidate"), name: "" },
      competitor("c2"),
      { ...competitor("c3"), source_url: "" },
      competitor("c4", "deferred"),
      competitor("c5", "excluded")
    ];
    const feedbackRows = [
      { ...feedback("f1", "candidate"), feedback: "" },
      feedback("f2"),
      { ...feedback("f3"), source_label: "" },
      feedback("f4", "deferred"),
      feedback("f5", "excluded")
    ];
    const before = JSON.stringify({ competitors, feedbackRows });

    expect(manualIntakeFilterCounts(competitors, feedbackRows)).toEqual({
      all: 10,
      candidate: 2,
      approved_for_mapping: 4,
      approved_with_blockers: 2,
      deferred: 2,
      excluded: 2
    });
    expect(competitorCandidateMatchesFilter(competitors[0], "approved_with_blockers")).toBe(false);
    expect(competitorCandidateMatchesFilter(competitors[1], "approved_with_blockers")).toBe(false);
    expect(competitorCandidateMatchesFilter(competitors[2], "approved_with_blockers")).toBe(true);
    expect(feedbackCandidateMatchesFilter(feedbackRows[2], "approved_with_blockers")).toBe(true);
    expect(JSON.stringify({ competitors, feedbackRows })).toBe(before);
  });
});

describe("Manual Intake CSV mapping", () => {
  it("returns exact competitor missing labels with existing trim and multi-value semantics", () => {
    const empty = {
      ...createCompetitorCandidate("empty"),
      review_state: "approved_for_mapping" as const,
      source_type: "optional metadata"
    };
    expect(missingCompetitorMappingFields(empty)).toEqual([
      "Name",
      "Genre",
      "Platforms",
      "Positioning",
      "Differentiators",
      "Source label",
      "Source URL"
    ]);
    expect(competitorCandidateIsComplete(empty)).toBe(false);

    const complete = {
      ...empty,
      name: "  Rival  ",
      genre: " Action ",
      platforms: "  \n PC \n Nintendo Switch \n ",
      positioning: " Clear positioning ",
      differentiators: "\n Responsive combat \n Route variety \n",
      source_label: " Source ",
      source_url: " https://example.com/rival ",
      source_type: ""
    };
    expect(missingCompetitorMappingFields(complete)).toEqual([]);
    expect(competitorCandidateIsComplete(complete)).toBe(true);

    const emptyMultiValue = { ...complete, platforms: " \n \n " };
    expect(missingCompetitorMappingFields(emptyMultiValue)).toEqual(["Platforms"]);
    expect(competitorCandidateIsComplete(emptyMultiValue)).toBe(false);
  });

  it("returns exact feedback missing labels and excludes optional metadata", () => {
    const empty = {
      ...createFeedbackCandidate("empty"),
      review_state: "approved_for_mapping" as const,
      source_url: "https://example.com/optional",
      source_type: "optional metadata"
    };
    expect(missingFeedbackMappingFields(empty)).toEqual(["Source label", "Feedback"]);
    expect(feedbackCandidateIsComplete(empty)).toBe(false);

    const complete = {
      ...empty,
      source_label: "  Feedback source  ",
      feedback: "  Useful feedback.  ",
      source_url: "",
      source_type: ""
    };
    expect(missingFeedbackMappingFields(complete)).toEqual([]);
    expect(feedbackCandidateIsComplete(complete)).toBe(true);
  });

  it("identifies only incomplete approved card numbers and exact aggregate fields", () => {
    const readiness = manualIntakeReadiness(
      [
        { ...competitor("c1"), name: "", source_url: "" },
        competitor("c2", "candidate"),
        { ...competitor("c3", "deferred"), genre: "" },
        competitor("c4")
      ],
      [
        feedback("f1", "candidate"),
        { ...feedback("f2", "excluded"), source_label: "" },
        { ...feedback("f3", "deferred"), feedback: "" },
        { ...feedback("f4"), feedback: "" },
        feedback("f5")
      ]
    );

    expect(readiness).toEqual({
      approvedCompetitorCount: 2,
      approvedFeedbackCount: 2,
      approvedMappingBlockers: [
        {
          candidateType: "Competitor",
          candidateNumber: 1,
          missingFields: ["Name", "Source URL"]
        },
        {
          candidateType: "Feedback",
          candidateNumber: 4,
          missingFields: ["Feedback"]
        }
      ],
      allApprovedRowsComplete: false,
      ready: false
    });
  });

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
      approvedMappingBlockers: [],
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

import { describe, expect, it, vi } from "vitest";

import {
  COMPETITOR_CSV_HEADER,
  FEEDBACK_CSV_HEADER,
  MANUAL_INTAKE_FILTER_OPTIONS,
  MAX_COMPETITOR_BATCH_RECORDS,
  MAX_FEEDBACK_BATCH_RECORDS,
  buildManualIntakeFiles,
  competitorCandidateIsComplete,
  competitorCandidateMatchesFilter,
  competitorCandidateMatchesFind,
  createCompetitorCandidate,
  createCompetitorCandidateFromBatchRecord,
  createFeedbackCandidate,
  feedbackCandidateIsComplete,
  feedbackCandidateMatchesFilter,
  feedbackCandidateMatchesFind,
  manualIntakeFilterCounts,
  normalizeManualIntakeFindQuery,
  manualIntakeReadiness,
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  parseCompetitorBatch,
  parseFeedbackBatch,
  planSelectedReviewAction,
  serializeApprovedCompetitors,
  serializeApprovedFeedback,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

const COMPETITOR_BATCH_BASE_CELLS = [
  "Rival One",
  "Action roguelike",
  "PC; Nintendo Switch",
  "Fast runs with clear choices",
  "Responsive combat; Route variety",
  "Synthetic competitor source",
  "https://example.com/rival"
];

function competitorBatchRow(
  cells: string[] = COMPETITOR_BATCH_BASE_CELLS,
  sourceType?: string
): string {
  return sourceType === undefined ? cells.join("\t") : [...cells, sourceType].join("\t");
}

function parsedCompetitorRecords(text: string) {
  const result = parseCompetitorBatch(text);
  expect(result.success).toBe(true);
  if (!result.success) throw new Error("Expected a successful competitor batch parse.");
  return result.records;
}

function failedCompetitorBatch(text: string) {
  const result = parseCompetitorBatch(text);
  expect(result.success).toBe(false);
  if (result.success) throw new Error("Expected a failed competitor batch parse.");
  expect(result).not.toHaveProperty("records");
  return result;
}

describe("Manual Intake competitor batch parser", () => {
  it("parses valid 7-field and 8-field rows with deterministic optional source type", () => {
    expect(parsedCompetitorRecords(competitorBatchRow())).toEqual([{
      name: "Rival One",
      genre: "Action roguelike",
      platforms: ["PC", "Nintendo Switch"],
      positioning: "Fast runs with clear choices",
      differentiators: ["Responsive combat", "Route variety"],
      source_label: "Synthetic competitor source",
      source_url: "https://example.com/rival",
      source_type: ""
    }]);
    expect(parsedCompetitorRecords(competitorBatchRow(COMPETITOR_BATCH_BASE_CELLS, "store page"))[0]
      .source_type).toBe("store page");
    expect(parsedCompetitorRecords(competitorBatchRow(COMPETITOR_BATCH_BASE_CELLS, ""))[0]
      .source_type).toBe("");
  });

  it("supports LF, CRLF, and CR, ignores blank lines, trims cells, and preserves record order", () => {
    const first = competitorBatchRow(COMPETITOR_BATCH_BASE_CELLS.map((cell) => `  ${cell}  `));
    const secondCells = [...COMPETITOR_BATCH_BASE_CELLS];
    secondCells[0] = "Rival Two";
    const second = competitorBatchRow(secondCells);
    const thirdCells = [...COMPETITOR_BATCH_BASE_CELLS];
    thirdCells[0] = "Rival Three";
    const third = competitorBatchRow(thirdCells);
    expect(parsedCompetitorRecords(`\r\n${first}\r\n\r${second}\n${third}\r`)
      .map((record) => record.name)).toEqual(["Rival One", "Rival Two", "Rival Three"]);
  });

  it("cleans semicolon values while preserving item order, item duplicates, and duplicate records", () => {
    const cells = [...COMPETITOR_BATCH_BASE_CELLS];
    cells[2] = " PC ; ; Nintendo Switch ; PC ; ";
    cells[4] = " Route variety ; Responsive combat ; ; Route variety ";
    const row = competitorBatchRow(cells);
    const records = parsedCompetitorRecords(`${row}\n${row}`);
    expect(records).toHaveLength(2);
    expect(records[0].platforms).toEqual(["PC", "Nintendo Switch", "PC"]);
    expect(records[0].differentiators).toEqual([
      "Route variety",
      "Responsive combat",
      "Route variety"
    ]);
    expect(records[1]).toEqual(records[0]);
  });

  it("rejects 6-field and 9-field rows without positional validation on those lines", () => {
    const six = COMPETITOR_BATCH_BASE_CELLS.slice(0, 6).join("\t");
    const nine = [...COMPETITOR_BATCH_BASE_CELLS, "store page", "extra"].join("\t");
    const result = failedCompetitorBatch(`${six}\n${nine}`);
    expect(result.errors).toEqual([
      expect.objectContaining({ code: "field_count", lineNumber: 1, actualFieldCount: 6 }),
      expect.objectContaining({ code: "field_count", lineNumber: 2, actualFieldCount: 9 })
    ]);
  });

  it("rejects exact 7-field and 8-field headers case-insensitively instead of skipping them", () => {
    const header7 =
      "name\tgenre\tplatforms\tpositioning\tdifferentiators\tsource_label\tsource_url";
    const header8 = `${header7}\tsource_type`;
    expect(failedCompetitorBatch(header7).errors).toEqual([
      expect.objectContaining({ code: "header_not_supported", lineNumber: 1 })
    ]);
    expect(failedCompetitorBatch(
      header8.toUpperCase().split("\t").map((cell) => ` ${cell} `).join("\t")
    ).errors).toEqual([
      expect.objectContaining({ code: "header_not_supported", lineNumber: 1 })
    ]);
  });

  it("reports every empty required field with field-specific multi-value errors", () => {
    const cases = [
      [0, "name", "empty_required_field"],
      [1, "genre", "empty_required_field"],
      [2, "platforms", "empty_multi_value"],
      [3, "positioning", "empty_required_field"],
      [4, "differentiators", "empty_multi_value"],
      [5, "source_label", "empty_required_field"],
      [6, "source_url", "empty_required_field"]
    ] as const;
    for (const [index, field, code] of cases) {
      const cells = [...COMPETITOR_BATCH_BASE_CELLS];
      cells[index] = "   ";
      expect(failedCompetitorBatch(competitorBatchRow(cells)).errors).toEqual([
        expect.objectContaining({ code, field, lineNumber: 1 })
      ]);
    }

    const allRequiredEmpty = Array.from({ length: 7 }, () => " ");
    const errors = failedCompetitorBatch(
      competitorBatchRow(allRequiredEmpty, "optional source type")
    ).errors;
    expect(errors.map((error) => [error.code, error.field])).toEqual([
      ["empty_required_field", "name"],
      ["empty_required_field", "genre"],
      ["empty_required_field", "positioning"],
      ["empty_required_field", "source_label"],
      ["empty_required_field", "source_url"],
      ["empty_multi_value", "platforms"],
      ["empty_multi_value", "differentiators"]
    ]);
  });

  it("rejects semicolon-only Platforms and Differentiators without duplicate generic errors", () => {
    const cells = [...COMPETITOR_BATCH_BASE_CELLS];
    cells[2] = " ; ; ";
    cells[4] = "; ;";
    const errors = failedCompetitorBatch(competitorBatchRow(cells)).errors;
    expect(errors.map((error) => [error.code, error.field])).toEqual([
      ["empty_multi_value", "platforms"],
      ["empty_multi_value", "differentiators"]
    ]);
  });

  it("accepts exactly 25 non-empty records and rejects the 26th while blank lines stay excluded", () => {
    const accepted = Array.from(
      { length: MAX_COMPETITOR_BATCH_RECORDS },
      (_, index) => `${index % 2 ? "\n" : ""}${competitorBatchRow()}`
    ).join("\n");
    expect(parsedCompetitorRecords(accepted)).toHaveLength(25);

    const overLimit = [
      "",
      ...Array.from(
        { length: MAX_COMPETITOR_BATCH_RECORDS + 1 },
        () => competitorBatchRow()
      )
    ].join("\n");
    expect(failedCompetitorBatch(overLimit).errors).toEqual([
      expect.objectContaining({ code: "record_limit", lineNumber: 27 })
    ]);
  });

  it("keeps mixed valid and invalid batches atomic with no appendable records", () => {
    const invalid = [...COMPETITOR_BATCH_BASE_CELLS];
    invalid[0] = "";
    const result = failedCompetitorBatch([
      competitorBatchRow(),
      competitorBatchRow(invalid),
      competitorBatchRow(COMPETITOR_BATCH_BASE_CELLS, "store page")
    ].join("\n"));
    expect(result.errors).toEqual([
      expect.objectContaining({ code: "empty_required_field", field: "name", lineNumber: 2 })
    ]);
  });

  it("accepts any non-empty Source URL text and does not interpret quoted tabs or alternate delimiters", () => {
    const nonUrlCells = [...COMPETITOR_BATCH_BASE_CELLS];
    nonUrlCells[6] = "not a URL";
    expect(parsedCompetitorRecords(competitorBatchRow(nonUrlCells))[0].source_url).toBe("not a URL");

    const quotedTab = [...COMPETITOR_BATCH_BASE_CELLS, "store page"];
    quotedTab[0] = '"Rival\tOne"';
    expect(failedCompetitorBatch(quotedTab.join("\t")).errors).toEqual([
      expect.objectContaining({ code: "field_count", actualFieldCount: 9 })
    ]);
    for (const text of [COMPETITOR_BATCH_BASE_CELLS.join(","), COMPETITOR_BATCH_BASE_CELLS.join("|")]) {
      expect(failedCompetitorBatch(text).errors).toEqual([
        expect.objectContaining({ code: "field_count", actualFieldCount: 1 })
      ]);
    }
  });

  it("defensively rejects empty and whitespace-only batches", () => {
    for (const text of ["", "  \r\n\t  "]) {
      expect(failedCompetitorBatch(text).errors).toEqual([{
        code: "empty_batch",
        lineNumber: null,
        message: "Enter at least one non-empty competitor record."
      }]);
    }
  });

  it("maps records onto expanded-ready Candidate defaults without approval or side effects", () => {
    const record = parsedCompetitorRecords(competitorBatchRow(
      COMPETITOR_BATCH_BASE_CELLS,
      "store page"
    ))[0];
    expect(createCompetitorCandidateFromBatchRecord(record, "competitor-7")).toEqual({
      id: "competitor-7",
      review_state: "candidate",
      name: "Rival One",
      genre: "Action roguelike",
      platforms: "PC\nNintendo Switch",
      positioning: "Fast runs with clear choices",
      differentiators: "Responsive combat\nRoute variety",
      source_label: "Synthetic competitor source",
      source_url: "https://example.com/rival",
      source_type: "store page",
      provenance_note: "",
      boundary_reuse_note: "",
      review_note: "",
      decision_reason: ""
    });
  });
});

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

describe("Manual Intake bounded candidate find", () => {
  it("normalizes only the query and treats empty or whitespace-only values as inactive", () => {
    expect(normalizeManualIntakeFindQuery("")).toBe("");
    expect(normalizeManualIntakeFindQuery("   ")).toBe("");
    expect(normalizeManualIntakeFindQuery("  MiXeD Case  ")).toBe("mixed case");
    expect(normalizeManualIntakeFindQuery("  航迹 ÉLITE  ")).toBe("航迹 élite");
    expect(competitorCandidateMatchesFind(competitor("c-empty"), "   ")).toBe(true);
    expect(feedbackCandidateMatchesFind(feedback("f-empty"), "")).toBe(true);
  });

  it("matches only the four approved competitor fields with deterministic substrings", () => {
    const candidate = {
      ...competitor("competitor-card-27", "deferred"),
      name: "Aurora Blade",
      genre: "GENRE_ONLY",
      platforms: "PLATFORM_ONLY",
      positioning: "POSITIONING_ONLY",
      differentiators: "DIFFERENTIATOR_ONLY",
      source_label: "Research Ledger",
      source_url: "https://example.com/KNOWN-PATH",
      source_type: "Store Page",
      provenance_note: "PROVENANCE_ONLY",
      boundary_reuse_note: "BOUNDARY_ONLY",
      review_note: "ANALYST_NOTE_ONLY",
      decision_reason: "DECISION_ONLY"
    };
    const before = JSON.stringify(candidate);

    for (const query of ["  AURORA  ", "ledger", "known-path", "store pa"]) {
      expect(competitorCandidateMatchesFind(candidate, query)).toBe(true);
    }
    for (const query of [
      "GENRE_ONLY",
      "PLATFORM_ONLY",
      "POSITIONING_ONLY",
      "DIFFERENTIATOR_ONLY",
      "PROVENANCE_ONLY",
      "BOUNDARY_ONLY",
      "ANALYST_NOTE_ONLY",
      "DECISION_ONLY",
      "approved_for_mapping",
      "competitor-card-27"
    ]) {
      expect(competitorCandidateMatchesFind(candidate, query)).toBe(false);
    }
    expect(JSON.stringify(candidate)).toBe(before);
  });

  it("matches only the four approved feedback fields and keeps Unicode text intact", () => {
    const candidate = {
      ...feedback("feedback-card-14", "excluded"),
      source_label: "航迹 Player Notes",
      source_url: "https://example.com/FEEDBACK-PATH",
      source_type: "Community Post",
      feedback: "ÉLITE combat feels readable.",
      provenance_note: "FEEDBACK_PROVENANCE_ONLY",
      boundary_reuse_note: "FEEDBACK_BOUNDARY_ONLY",
      review_note: "FEEDBACK_ANALYST_ONLY",
      decision_reason: "FEEDBACK_DECISION_ONLY"
    };
    const before = JSON.stringify(candidate);

    for (const query of ["航迹", "feedback-path", "COMMUNITY", "  élite combat  "]) {
      expect(feedbackCandidateMatchesFind(candidate, query)).toBe(true);
    }
    for (const query of [
      "FEEDBACK_PROVENANCE_ONLY",
      "FEEDBACK_BOUNDARY_ONLY",
      "FEEDBACK_ANALYST_ONLY",
      "FEEDBACK_DECISION_ONLY",
      "excluded",
      "feedback-card-14",
      "missing value"
    ]) {
      expect(feedbackCandidateMatchesFind(candidate, query)).toBe(false);
    }
    expect(JSON.stringify(candidate)).toBe(before);
  });

  it("matches duplicate candidates independently without network or storage side effects", () => {
    const fetchMock = vi.fn();
    const indexedOpen = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("indexedDB", { open: indexedOpen });
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const first = { ...competitor("duplicate-1"), name: "Shared Needle" };
    const second = { ...competitor("duplicate-2"), name: "Shared Needle" };

    expect([first, second].map((candidate) =>
      competitorCandidateMatchesFind(candidate, "needle")
    )).toEqual([true, true]);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
  });
});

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

describe("Manual Intake selected review action planning", () => {
  it.each([
    "candidate",
    "deferred",
    "excluded"
  ] as const)("plans a competitor-only transition to %s without changing candidate content", (targetState) => {
    const competitors = [competitor("c1", "candidate"), competitor("c2", "excluded")];
    const feedbackRows = [feedback("f1", "deferred")];
    const before = JSON.stringify({ competitors, feedbackRows });

    const result = planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(["c1"]),
      targetState
    );

    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected a successful selected review action plan.");
    expect(result.plan).toMatchObject({
      targetState,
      selectedCompetitorCount: 1,
      selectedFeedbackCount: 0,
      totalSelectedCount: 1
    });
    expect(result.plan.competitors[0]).toEqual({ ...competitors[0], review_state: targetState });
    expect(result.plan.competitors[1]).toBe(competitors[1]);
    expect(result.plan.feedback[0]).toBe(feedbackRows[0]);
    expect(JSON.stringify({ competitors, feedbackRows })).toBe(before);
  });

  it("plans feedback-only and mixed transitions while preserving IDs, notes, order, and fields", () => {
    const competitors = [competitor("c1", "candidate"), competitor("c2", "deferred")];
    const feedbackRows = [feedback("f1", "candidate"), feedback("f2", "excluded")];
    const before = structuredClone({ competitors, feedbackRows });

    const result = planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(["c2", "f1", "f2"]),
      "deferred"
    );

    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected a successful selected review action plan.");
    expect(result.plan).toMatchObject({
      selectedCompetitorCount: 1,
      selectedFeedbackCount: 2,
      totalSelectedCount: 3,
      targetState: "deferred"
    });
    expect(result.plan.competitors[0]).toBe(competitors[0]);
    expect(result.plan.competitors[1]).toEqual({ ...competitors[1], review_state: "deferred" });
    expect(result.plan.feedback).toEqual(feedbackRows.map((candidate) => ({
      ...candidate,
      review_state: "deferred"
    })));
    expect({ competitors, feedbackRows }).toEqual(before);
  });

  it("plans complete mixed approval and leaves readiness and serialization derived downstream", () => {
    const competitors = [competitor("c1", "candidate"), competitor("c2", "excluded")];
    const feedbackRows = [feedback("f1", "deferred"), feedback("f2", "excluded")];

    const result = planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(["c1", "f1"]),
      "approved_for_mapping"
    );

    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected a successful selected review action plan.");
    expect(result.plan.competitors[0]).toEqual({
      ...competitors[0],
      review_state: "approved_for_mapping"
    });
    expect(result.plan.feedback[0]).toEqual({
      ...feedbackRows[0],
      review_state: "approved_for_mapping"
    });
    expect(result.plan.competitors[1]).toBe(competitors[1]);
    expect(result.plan.feedback[1]).toBe(feedbackRows[1]);
    expect(manualIntakeReadiness(result.plan.competitors, result.plan.feedback)).toMatchObject({
      approvedCompetitorCount: 1,
      approvedFeedbackCount: 1,
      approvedMappingBlockers: [],
      ready: true
    });
    expect(serializeApprovedCompetitors(result.plan.competitors)).not.toContain("c2");
    expect(serializeApprovedFeedback(result.plan.feedback)).not.toContain("f2");
  });

  it("fails a mixed approval closed with every exact blocker and no partial mutation", () => {
    const competitors = [
      { ...competitor("c1", "candidate"), name: "", platforms: "\n" },
      competitor("c2", "candidate")
    ];
    const feedbackRows = [
      { ...feedback("f1", "deferred"), source_label: "", feedback: "" },
      feedback("f2", "excluded")
    ];
    const before = structuredClone({ competitors, feedbackRows });

    const result = planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(["c1", "c2", "f1", "f2"]),
      "approved_for_mapping"
    );

    expect(result).toEqual({
      success: false,
      reason: "approved_blocked",
      counts: {
        selectedCompetitorCount: 2,
        selectedFeedbackCount: 2,
        totalSelectedCount: 4
      },
      blockers: [
        {
          candidateType: "Competitor",
          candidateNumber: 1,
          missingFields: ["Name", "Platforms"]
        },
        {
          candidateType: "Feedback",
          candidateNumber: 1,
          missingFields: ["Source label", "Feedback"]
        }
      ],
      unknownSelectedIds: []
    });
    expect({ competitors, feedbackRows }).toEqual(before);
  });

  it("plans the full 25-competitor and 50-feedback boundary in one deterministic pass", () => {
    const competitors = Array.from(
      { length: MAX_COMPETITOR_BATCH_RECORDS },
      (_, index) => competitor(`c${index + 1}`, "candidate")
    );
    const feedbackRows = Array.from(
      { length: MAX_FEEDBACK_BATCH_RECORDS },
      (_, index) => feedback(`f${index + 1}`, "candidate")
    );
    const selectedIds = new Set([
      ...competitors.map((candidate) => candidate.id),
      ...feedbackRows.map((candidate) => candidate.id)
    ]);

    const result = planSelectedReviewAction(
      competitors,
      feedbackRows,
      selectedIds,
      "excluded"
    );

    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected a successful boundary review action plan.");
    expect(result.plan).toMatchObject({
      selectedCompetitorCount: MAX_COMPETITOR_BATCH_RECORDS,
      selectedFeedbackCount: MAX_FEEDBACK_BATCH_RECORDS,
      totalSelectedCount: MAX_COMPETITOR_BATCH_RECORDS + MAX_FEEDBACK_BATCH_RECORDS,
      targetState: "excluded"
    });
    expect(result.plan.competitors.every(
      (candidate) => candidate.review_state === "excluded"
    )).toBe(true);
    expect(result.plan.feedback.every(
      (candidate) => candidate.review_state === "excluded"
    )).toBe(true);
    expect(competitors.every((candidate) => candidate.review_state === "candidate")).toBe(true);
    expect(feedbackRows.every((candidate) => candidate.review_state === "candidate")).toBe(true);
  });

  it("rejects empty and stale selections without producing a transition plan", () => {
    const competitors = [competitor("c1", "candidate")];
    const feedbackRows = [feedback("f1", "candidate")];

    expect(planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(),
      "excluded"
    )).toEqual({
      success: false,
      reason: "empty_selection",
      counts: {
        selectedCompetitorCount: 0,
        selectedFeedbackCount: 0,
        totalSelectedCount: 0
      },
      blockers: [],
      unknownSelectedIds: []
    });
    expect(planSelectedReviewAction(
      competitors,
      feedbackRows,
      new Set(["missing-id"]),
      "deferred"
    )).toEqual({
      success: false,
      reason: "unknown_selection",
      counts: {
        selectedCompetitorCount: 0,
        selectedFeedbackCount: 0,
        totalSelectedCount: 0
      },
      blockers: [],
      unknownSelectedIds: ["missing-id"]
    });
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
          candidateId: "c1",
          candidateType: "Competitor",
          candidateNumber: 1,
          missingFields: ["Name", "Source URL"]
        },
        {
          candidateId: "f4",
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

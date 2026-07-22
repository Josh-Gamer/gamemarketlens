import { afterEach, describe, expect, it, vi } from "vitest";

import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate
} from "./manualIntake";
import {
  MANUAL_INTAKE_SORT_OPTIONS,
  sortCompetitorCandidateRows,
  sortFeedbackCandidateRows,
  type ManualIntakeCandidateRow,
  type ManualIntakeSortMode
} from "./manualIntakeSorting";

function completeCompetitor(
  id: string,
  update: Partial<CompetitorMappingCandidate> = {}
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    name: "Synthetic Rival",
    genre: "Action roguelike",
    platforms: "PC\nNintendo Switch",
    positioning: "Fast runs with clear choices",
    differentiators: "Responsive combat\nRoute variety",
    source_label: "Synthetic competitor source",
    source_url: "https://example.com/rival",
    source_type: "store page",
    ...update
  };
}

function completeFeedback(
  id: string,
  update: Partial<FeedbackMappingCandidate> = {}
): FeedbackMappingCandidate {
  return {
    ...createFeedbackCandidate(id),
    source_label: "Synthetic feedback source",
    source_url: "https://example.com/review",
    source_type: "community",
    feedback: "Combat feels responsive and varied.",
    ...update
  };
}

function competitorRow(
  index: number,
  update: Partial<CompetitorMappingCandidate> = {}
): ManualIntakeCandidateRow<CompetitorMappingCandidate> {
  return { candidate: completeCompetitor(`competitor-${index + 1}`, update), index };
}

function feedbackRow(
  index: number,
  update: Partial<FeedbackMappingCandidate> = {}
): ManualIntakeCandidateRow<FeedbackMappingCandidate> {
  return { candidate: completeFeedback(`feedback-${index + 1}`, update), index };
}

function ids<T extends { id: string }>(rows: ReadonlyArray<ManualIntakeCandidateRow<T>>): string[] {
  return rows.map(({ candidate }) => candidate.id);
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Manual Intake bounded candidate sorting", () => {
  it("exposes only the four approved modes in their exact UI order", () => {
    expect(MANUAL_INTAKE_SORT_OPTIONS).toEqual([
      { value: "original", label: "Original order" },
      { value: "review_state", label: "Review state" },
      { value: "mapping_readiness", label: "Mapping readiness" },
      { value: "primary_label", label: "Primary label A–Z" }
    ]);
  });

  it("restores authoritative original-index order and falls back to it for an unknown mode", () => {
    const rows = [competitorRow(8), competitorRow(2), competitorRow(5)];
    const original = sortCompetitorCandidateRows(rows, "original");
    const fallback = sortCompetitorCandidateRows(rows, "unexpected" as ManualIntakeSortMode);

    expect(original.map(({ index }) => index)).toEqual([2, 5, 8]);
    expect(fallback.map(({ index }) => index)).toEqual([2, 5, 8]);
    expect(original).not.toBe(rows);
  });

  it("uses the exact review-state rank with original index as the only tie-breaker", () => {
    const rows = [
      competitorRow(8, { review_state: "candidate", name: "Zulu" }),
      competitorRow(1, { review_state: "excluded", name: "Alpha" }),
      competitorRow(6, { review_state: "approved_for_mapping", genre: "" }),
      competitorRow(3, { review_state: "deferred", name: "Beta" }),
      competitorRow(2, { review_state: "candidate", name: "Omega" })
    ];

    expect(ids(sortCompetitorCandidateRows(rows, "review_state"))).toEqual([
      "competitor-3",
      "competitor-9",
      "competitor-7",
      "competitor-4",
      "competitor-2"
    ]);
  });

  it("classifies competitor readiness as Ready, Partial, Missing across all seven required fields", () => {
    const ready = competitorRow(7, { review_state: "excluded" });
    const partial = competitorRow(4, {
      review_state: "approved_for_mapping",
      genre: "",
      source_url: ""
    });
    const missing = {
      candidate: createCompetitorCandidate("competitor-3"),
      index: 2
    };

    expect(ids(sortCompetitorCandidateRows(
      [missing, partial, ready],
      "mapping_readiness"
    ))).toEqual(["competitor-8", "competitor-5", "competitor-3"]);
  });

  it("classifies feedback readiness as Ready, Partial, Missing across both required fields", () => {
    const ready = feedbackRow(8, { review_state: "deferred" });
    const partial = feedbackRow(5, {
      review_state: "excluded",
      feedback: ""
    });
    const missing = {
      candidate: createFeedbackCandidate("feedback-3"),
      index: 2
    };

    expect(ids(sortFeedbackCandidateRows(
      [missing, partial, ready],
      "mapping_readiness"
    ))).toEqual(["feedback-9", "feedback-6", "feedback-3"]);
  });

  it("sorts competitor labels with trimmed fixed en-US case-insensitive collation and empties last", () => {
    const rows = [
      competitorRow(7, { name: "  bravo  " }),
      competitorRow(5, { name: "ALPHA" }),
      competitorRow(2, { name: "alpha" }),
      competitorRow(1, { name: "   " }),
      competitorRow(0, { name: "Charlie" })
    ];

    expect(ids(sortCompetitorCandidateRows(rows, "primary_label"))).toEqual([
      "competitor-3",
      "competitor-6",
      "competitor-8",
      "competitor-1",
      "competitor-2"
    ]);
  });

  it("sorts feedback labels independently with equal and empty labels tied by original index", () => {
    const rows = [
      feedbackRow(8, { source_label: " beta " }),
      feedbackRow(6, { source_label: "ALPHA" }),
      feedbackRow(3, { source_label: "alpha" }),
      feedbackRow(1, { source_label: "" })
    ];

    expect(ids(sortFeedbackCandidateRows(rows, "primary_label"))).toEqual([
      "feedback-4",
      "feedback-7",
      "feedback-9",
      "feedback-2"
    ]);
  });

  it("preserves duplicate rows, source arrays, and source objects while returning derived arrays", () => {
    const duplicate = completeCompetitor("competitor-20", { name: "Duplicate" });
    const rows = Object.freeze([
      Object.freeze({ candidate: duplicate, index: 19 }),
      Object.freeze({ candidate: duplicate, index: 4 })
    ]);
    const feedbackRows = Object.freeze([
      Object.freeze(feedbackRow(3, { source_label: "Zulu" })),
      Object.freeze(feedbackRow(1, { source_label: "Alpha" }))
    ]);
    const competitorSnapshot = [...rows];
    const feedbackSnapshot = [...feedbackRows];

    const sortedCompetitors = sortCompetitorCandidateRows(rows, "primary_label");
    const sortedFeedback = sortFeedbackCandidateRows(feedbackRows, "primary_label");

    expect(sortedCompetitors).toHaveLength(2);
    expect(sortedCompetitors.map(({ index }) => index)).toEqual([4, 19]);
    expect(sortedCompetitors[0].candidate).toBe(duplicate);
    expect(sortedCompetitors[1].candidate).toBe(duplicate);
    expect(sortedCompetitors).not.toBe(rows);
    expect(sortedFeedback).not.toBe(feedbackRows);
    expect([...rows]).toEqual(competitorSnapshot);
    expect([...feedbackRows]).toEqual(feedbackSnapshot);
    expect(ids(sortedFeedback)).toEqual(["feedback-2", "feedback-4"]);
  });

  it("performs no fetch, browser-storage access, or File read", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const fileRead = vi.fn();
    const originalArrayBuffer = Object.getOwnPropertyDescriptor(File.prototype, "arrayBuffer");
    Object.defineProperty(File.prototype, "arrayBuffer", {
      configurable: true,
      value: fileRead
    });

    try {
      sortCompetitorCandidateRows([competitorRow(0)], "mapping_readiness");
      sortFeedbackCandidateRows([feedbackRow(0)], "primary_label");
      expect(fetchMock).not.toHaveBeenCalled();
      expect(storageGet).not.toHaveBeenCalled();
      expect(storageSet).not.toHaveBeenCalled();
      expect(storageRemove).not.toHaveBeenCalled();
      expect(fileRead).not.toHaveBeenCalled();
    } finally {
      if (originalArrayBuffer) {
        Object.defineProperty(File.prototype, "arrayBuffer", originalArrayBuffer);
      } else {
        delete (File.prototype as unknown as { arrayBuffer?: unknown }).arrayBuffer;
      }
    }
  });
});

import { describe, expect, it } from "vitest";

import type { StructuredResultReviewModel } from "./resultReview";
import {
  clearResultShortlistSelection,
  createResultShortlistKey,
  groupResultShortlist,
  isResultShortlistKey,
  setResultShortlistSelection,
  type ResultShortlistKey
} from "./resultShortlist";

function reviewModel(): StructuredResultReviewModel {
  return {
    opportunities: [
      { title: "Shared title", analysis: "First", evidenceIds: ["cmp-shared"], classification: "analysis_inference" },
      { title: "Shared title", analysis: "Second", evidenceIds: ["cmp-shared"], classification: "analysis_inference" }
    ],
    risks: [
      { title: "Shared title", analysis: "Risk", evidenceIds: ["cmp-shared"], classification: "analysis_inference" }
    ],
    recommendationCandidates: [
      {
        title: "Shared title", recommendationType: "research_followup_candidate",
        rationale: "First", caveat: "Bounded", supportingEvidenceIds: ["cmp-shared"],
        derivedFrom: ["Shared title"], classification: "analysis/inference"
      },
      {
        title: "Later recommendation", recommendationType: "research_followup_candidate",
        rationale: "Second", caveat: "Bounded", supportingEvidenceIds: ["cmp-shared"],
        derivedFrom: ["Shared title"], classification: "analysis/inference"
      }
    ]
  } as StructuredResultReviewModel;
}

describe("result shortlist helpers", () => {
  it("creates only canonical current-response family-position keys", () => {
    expect(createResultShortlistKey("opportunity", 0)).toBe("opportunity:0");
    expect(createResultShortlistKey("risk", 12)).toBe("risk:12");
    expect(createResultShortlistKey("recommendation", 2)).toBe("recommendation:2");
    expect(createResultShortlistKey("risk", -1)).toBeNull();
    expect(createResultShortlistKey("risk", 1.5)).toBeNull();
    expect(createResultShortlistKey("other" as "risk", 0)).toBeNull();

    for (const invalid of [
      "opportunity:-1", "opportunity:01", "opportunity:1.0", "opportunity:",
      "opportunity:1:2", "other:0", "risk:9007199254740992"
    ]) expect(isResultShortlistKey(invalid)).toBe(false);
    expect(isResultShortlistKey("opportunity:0")).toBe(true);
  });

  it("adds, removes, and clears without mutating the supplied selection", () => {
    const original = new Set<ResultShortlistKey>(["opportunity:0"]);
    const added = setResultShortlistSelection(original, "risk:0", true);
    expect([...original]).toEqual(["opportunity:0"]);
    expect([...added]).toEqual(["opportunity:0", "risk:0"]);
    expect(setResultShortlistSelection(added, "invalid", true)).toBe(added);
    expect(setResultShortlistSelection(added, "risk:0", true)).toBe(added);

    const removed = setResultShortlistSelection(added, "opportunity:0", false);
    expect([...removed]).toEqual(["risk:0"]);
    expect(clearResultShortlistSelection(removed)).toEqual(new Set());
    expect(clearResultShortlistSelection(new Set())).toEqual(new Set());
  });

  it("groups in fixed family and authoritative array order with position-only identity", () => {
    const selection = new Set<ResultShortlistKey>([
      "recommendation:1", "opportunity:1", "risk:0", "opportunity:0", "recommendation:0"
    ]);
    const groups = groupResultShortlist(reviewModel(), selection);

    expect(groups.map((group) => group.label)).toEqual([
      "Opportunities", "Risks", "Recommendation candidates"
    ]);
    expect(groups.flatMap((group) => group.items.map((item) => item.key))).toEqual([
      "opportunity:0", "opportunity:1", "risk:0", "recommendation:0", "recommendation:1"
    ]);
    expect(groups[0].items).toEqual([
      { key: "opportunity:0", family: "opportunity", index: 0, title: "Shared title" },
      { key: "opportunity:1", family: "opportunity", index: 1, title: "Shared title" }
    ]);
    expect(groups.flatMap((group) => group.items)).toHaveLength(5);
  });

  it("ignores stale, malformed, and out-of-range keys when deriving the summary", () => {
    const selection = new Set<ResultShortlistKey>([
      "opportunity:99", "risk:0", "recommendation:8"
    ]);
    expect(groupResultShortlist(reviewModel(), selection).flatMap((group) => group.items)).toEqual([
      { key: "risk:0", family: "risk", index: 0, title: "Shared title" }
    ]);
  });
});

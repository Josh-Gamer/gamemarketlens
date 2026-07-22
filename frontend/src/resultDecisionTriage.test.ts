import { describe, expect, it } from "vitest";

import {
  RESULT_DECISION_DISPOSITIONS,
  RESULT_DECISION_DISPOSITION_LABELS,
  clearResultDecisionTriage,
  createEmptyResultDecisionTriageState,
  groupResultDecisionTriage,
  hasMeaningfulResultDecision,
  hasMeaningfulResultDecisionNote,
  isResultDecisionDisposition,
  setResultDecisionDisposition,
  setResultDecisionNote,
  setResultDecisionTriageSelection,
  summarizeResultDecisionTriage,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import type { StructuredResultReviewModel } from "./resultReview";
import type { ResultShortlistKey } from "./resultShortlist";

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

function selectedState(...keys: ResultShortlistKey[]): ResultDecisionTriageState {
  return keys.reduce(
    (state, key) => setResultDecisionTriageSelection(state, key, true),
    createEmptyResultDecisionTriageState()
  );
}

function expectSubsetInvariant(state: ResultDecisionTriageState): void {
  for (const key of state.decisionByKey.keys()) expect(state.shortlistSelection.has(key)).toBe(true);
}

describe("result decision triage helpers", () => {
  it("locks the exact four dispositions and user-facing labels", () => {
    expect(RESULT_DECISION_DISPOSITIONS).toEqual([
      "not_assessed", "advance", "hold", "no_current_follow_up"
    ]);
    expect(RESULT_DECISION_DISPOSITION_LABELS).toEqual({
      not_assessed: "Not assessed",
      advance: "Advance for follow-up",
      hold: "Hold for later review",
      no_current_follow_up: "No current follow-up"
    });
    for (const value of RESULT_DECISION_DISPOSITIONS) expect(isResultDecisionDisposition(value)).toBe(true);
    expect(isResultDecisionDisposition("approve")).toBe(false);
  });

  it("creates a fresh default through an immutable shortlist add", () => {
    const original = createEmptyResultDecisionTriageState();
    const selected = setResultDecisionTriageSelection(original, "opportunity:0", true);

    expect(original.shortlistSelection).toEqual(new Set());
    expect(original.decisionByKey).toEqual(new Map());
    expect(selected.shortlistSelection).toEqual(new Set(["opportunity:0"]));
    expect(selected.decisionByKey.get("opportunity:0")).toEqual({
      disposition: "not_assessed", note: ""
    });
    expect(selected.shortlistSelection).not.toBe(original.shortlistSelection);
    expect(selected.decisionByKey).not.toBe(original.decisionByKey);
    expectSubsetInvariant(selected);
  });

  it("updates disposition and note immutably without coupling the two fields", () => {
    const selected = selectedState("risk:0");
    const assessed = setResultDecisionDisposition(selected, "risk:0", "hold");
    const noted = setResultDecisionNote(assessed, "risk:0", "Revisit after feasibility review.");
    const advanced = setResultDecisionDisposition(noted, "risk:0", "advance");

    expect(selected.decisionByKey.get("risk:0")).toEqual({ disposition: "not_assessed", note: "" });
    expect(assessed.decisionByKey.get("risk:0")).toEqual({ disposition: "hold", note: "" });
    expect(noted.decisionByKey.get("risk:0")).toEqual({
      disposition: "hold", note: "Revisit after feasibility review."
    });
    expect(advanced.decisionByKey.get("risk:0")).toEqual({
      disposition: "advance", note: "Revisit after feasibility review."
    });
    expect(advanced.shortlistSelection).toBe(selected.shortlistSelection);
    expectSubsetInvariant(advanced);
  });

  it("accepts 499 and 500 note characters and rejects 501 without truncation", () => {
    const selected = selectedState("recommendation:0");
    const at499 = setResultDecisionNote(selected, "recommendation:0", "a".repeat(499));
    const at500 = setResultDecisionNote(at499, "recommendation:0", "b".repeat(500));
    const at501 = setResultDecisionNote(at500, "recommendation:0", "c".repeat(501));

    expect(at499.decisionByKey.get("recommendation:0")?.note).toHaveLength(499);
    expect(at500.decisionByKey.get("recommendation:0")?.note).toHaveLength(500);
    expect(at501).toBe(at500);
    expect(at501.decisionByKey.get("recommendation:0")?.note).toBe("b".repeat(500));
  });

  it("treats whitespace-only notes as empty without rewriting stored text", () => {
    expect(hasMeaningfulResultDecisionNote(" \n\t ")).toBe(false);
    expect(hasMeaningfulResultDecisionNote("  reason  ")).toBe(true);
    expect(hasMeaningfulResultDecision({ disposition: "not_assessed", note: " \n" })).toBe(false);
    expect(hasMeaningfulResultDecision({ disposition: "hold", note: " \n" })).toBe(true);
    expect(hasMeaningfulResultDecision({ disposition: "not_assessed", note: " reason " })).toBe(true);
  });

  it("atomically removes membership and its decision for Remove and checkbox unselect", () => {
    const selected = selectedState("opportunity:0", "risk:0");
    const assessed = setResultDecisionDisposition(selected, "opportunity:0", "advance");
    const noted = setResultDecisionNote(assessed, "opportunity:0", "Keep exact spacing.  ");
    const removed = setResultDecisionTriageSelection(noted, "opportunity:0", false);

    expect(removed.shortlistSelection).toEqual(new Set(["risk:0"]));
    expect(removed.decisionByKey.has("opportunity:0")).toBe(false);
    expect(removed.decisionByKey.get("risk:0")).toEqual({ disposition: "not_assessed", note: "" });
    expect(noted.decisionByKey.get("opportunity:0")?.note).toBe("Keep exact spacing.  ");
    expectSubsetInvariant(removed);
  });

  it("clears every draft atomically and re-selection starts from a fresh default", () => {
    const selected = selectedState("opportunity:0", "risk:0", "recommendation:0");
    const assessed = setResultDecisionDisposition(selected, "risk:0", "no_current_follow_up");
    const noted = setResultDecisionNote(assessed, "recommendation:0", "Current response only.");
    const cleared = clearResultDecisionTriage(noted);
    const reselected = setResultDecisionTriageSelection(cleared, "recommendation:0", true);

    expect(cleared.shortlistSelection).toEqual(new Set());
    expect(cleared.decisionByKey).toEqual(new Map());
    expect(reselected.decisionByKey.get("recommendation:0")).toEqual({
      disposition: "not_assessed", note: ""
    });
    expectSubsetInvariant(reselected);
  });

  it("rejects malformed keys, invalid dispositions, and updates for unshortlisted items", () => {
    const selected = selectedState("opportunity:0");
    expect(setResultDecisionTriageSelection(selected, "opportunity:01", true)).toBe(selected);
    expect(setResultDecisionTriageSelection(selected, "risk:-1", true)).toBe(selected);
    expect(setResultDecisionDisposition(selected, "opportunity:0", "approve")).toBe(selected);
    expect(setResultDecisionDisposition(selected, "risk:0", "advance")).toBe(selected);
    expect(setResultDecisionNote(selected, "risk:0", "hidden draft")).toBe(selected);
  });

  it("fails closed for stale and out-of-range keys while preserving family and source order", () => {
    let state = selectedState(
      "recommendation:1", "opportunity:1", "risk:0", "opportunity:0", "recommendation:0",
      "opportunity:99", "risk:8"
    );
    state = {
      shortlistSelection: new Set([...state.shortlistSelection, "other:0" as ResultShortlistKey]),
      decisionByKey: new Map([
        ...state.decisionByKey,
        ["other:0" as ResultShortlistKey, { disposition: "advance" as const, note: "must not render" }]
      ])
    };
    const groups = groupResultDecisionTriage(reviewModel(), state);

    expect(groups.map((group) => group.label)).toEqual([
      "Opportunities", "Risks", "Recommendation candidates"
    ]);
    expect(groups.flatMap((group) => group.items.map((item) => item.key))).toEqual([
      "opportunity:0", "opportunity:1", "risk:0", "recommendation:0", "recommendation:1"
    ]);
    expect(groups[0].items.map((item) => item.title)).toEqual(["Shared title", "Shared title"]);
  });

  it("counts only valid current-response items and only non-default dispositions as assessed", () => {
    let state = selectedState("opportunity:0", "risk:0", "recommendation:0", "risk:99");
    state = setResultDecisionDisposition(state, "opportunity:0", "advance");
    state = setResultDecisionDisposition(state, "risk:0", "hold");
    state = setResultDecisionNote(state, "recommendation:0", "A note alone is not assessed.");

    expect(summarizeResultDecisionTriage(reviewModel(), state)).toEqual({
      selected: 3, assessed: 2, notAssessed: 1
    });
  });

  it("uses a fresh empty state for replacement-response reset safety", () => {
    let previous = selectedState("opportunity:0");
    previous = setResultDecisionDisposition(previous, "opportunity:0", "advance");
    previous = setResultDecisionNote(previous, "opportunity:0", "Old-response decision");
    const replacement = createEmptyResultDecisionTriageState();

    expect(groupResultDecisionTriage(reviewModel(), replacement).flatMap((group) => group.items)).toEqual([]);
    expect(summarizeResultDecisionTriage(reviewModel(), replacement)).toEqual({
      selected: 0, assessed: 0, notAssessed: 0
    });
    expect(previous.decisionByKey.get("opportunity:0")?.note).toBe("Old-response decision");
  });
});

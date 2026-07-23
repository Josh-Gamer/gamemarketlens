import { describe, expect, it, vi } from "vitest";

import { captureDecisionContinuity, hasInvalidUtf16Sequence } from "./decisionContinuity";
import {
  createEmptyResultDecisionTriageState,
  setResultDecisionDisposition,
  setResultDecisionNote,
  setResultDecisionTriageSelection,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import type { JsonObject } from "./types";

function resultJson(): JsonObject {
  return {
    schema_version: "3c.3",
    normalized_inputs: {
      game: { name: "Project", genre: "Action", platforms: ["PC"], target_market: "NA",
        audience: "Players", business_question: "Question", source_label: "Brief" },
      competitors: [{ name: "Rival", genre: "Action", platforms: ["PC"], positioning: "Fast",
        differentiators: ["Variety"], source_label: "CSV", source_url: "https://example.invalid",
        source_type: null, evidence_id: "cmp-111111111111" }],
      player_feedback: [{ text: "Feedback", source_label: "TXT", source_url: null,
        source_type: null, evidence_id: "fb-222222222222" }]
    },
    competitor_summary: {
      overview: "Overview",
      claims: [{ text: "Claim", evidence_ids: ["cmp-111111111111"] }],
      provider: "mock",
      model: "deterministic-mock-v1",
      prompt_version: "mock-v1"
    },
    player_feedback_themes: [{
      title: "Theme",
      sentiment: "positive",
      analysis: "Theme analysis",
      evidence_ids: ["fb-222222222222"],
      classification: "analysis_inference"
    }],
    opportunities_and_risks: [
      { kind: "opportunity", title: "Duplicate", analysis: "First",
        evidence_ids: ["cmp-111111111111"], classification: "analysis_inference" },
      { kind: "opportunity", title: "Duplicate", analysis: "Second",
        evidence_ids: ["fb-222222222222"], classification: "analysis_inference" },
      { kind: "risk", title: "Duplicate", analysis: "Risk",
        evidence_ids: ["fb-222222222222"], classification: "analysis_inference" }
    ],
    recommendation_candidates: [{ title: "Duplicate", classification: "analysis/inference",
      recommendation_type: "research_followup_candidate", rationale: "Rationale", caveat: "Caveat",
      supporting_evidence_ids: ["cmp-111111111111"], derived_from: ["Duplicate"] }],
    executive_snapshot: { classification: "analysis/inference", items: [], coverage_note: "Bounded" }
  };
}

function selected(...keys: Array<"opportunity:0" | "opportunity:1" | "risk:0" | "recommendation:0">): ResultDecisionTriageState {
  return keys.reduce(
    (state, key) => setResultDecisionTriageSelection(state, key, true),
    createEmptyResultDecisionTriageState()
  );
}

describe("decision continuity capture", () => {
  it("serializes authoritative triage only at capture time in canonical family order", () => {
    let state = selected("recommendation:0", "risk:0", "opportunity:1", "opportunity:0");
    state = setResultDecisionDisposition(state, "opportunity:0", "advance");
    state = setResultDecisionDisposition(state, "opportunity:1", "hold");
    state = setResultDecisionDisposition(state, "risk:0", "no_current_follow_up");
    state = setResultDecisionNote(state, "opportunity:0", "");
    state = setResultDecisionNote(state, "opportunity:1", "   ");
    state = setResultDecisionNote(state, "risk:0", "line one\nline two ");

    const captured = captureDecisionContinuity(resultJson(), state);

    expect(captured.status).toBe("available");
    if (captured.status !== "available") return;
    expect(captured.capture.json_export).toBeDefined();
    expect(captured.capture.triage_items).toEqual([
      { item_key: "opportunity:0", disposition: "advance", note: "" },
      { item_key: "opportunity:1", disposition: "hold", note: "   " },
      { item_key: "risk:0", disposition: "no_current_follow_up", note: "line one\nline two " },
      { item_key: "recommendation:0", disposition: "not_assessed", note: "" }
    ]);
    expect(captured.capture.triage_items.map((item) => item.item_key)).toEqual([
      "opportunity:0", "opportunity:1", "risk:0", "recommendation:0"
    ]);
  });

  it("uses JavaScript UTF-16 units and rejects malformed surrogate sequences", () => {
    let exact = selected("opportunity:0");
    exact = setResultDecisionNote(exact, "opportunity:0", "😀".repeat(250));
    expect(captureDecisionContinuity(resultJson(), exact).status).toBe("available");

    const over: ResultDecisionTriageState = {
      shortlistSelection: new Set(["opportunity:0"]),
      decisionByKey: new Map([[
        "opportunity:0",
        { disposition: "not_assessed", note: `${"😀".repeat(250)}x` }
      ]])
    };
    expect(captureDecisionContinuity(resultJson(), over).status).toBe("unavailable");
    expect(hasInvalidUtf16Sequence("valid 😀")).toBe(false);
    expect(hasInvalidUtf16Sequence("\ud800")).toBe(true);
    expect(hasInvalidUtf16Sequence("\udc00")).toBe(true);
  });

  it("fails closed for unavailable review, zero shortlist, and triage mismatch", () => {
    expect(captureDecisionContinuity({ schema_version: "3c.3" }, selected("opportunity:0")).status)
      .toBe("unavailable");
    expect(captureDecisionContinuity(resultJson(), createEmptyResultDecisionTriageState()).status)
      .toBe("unavailable");
    const mismatch: ResultDecisionTriageState = {
      shortlistSelection: new Set(["opportunity:0"]),
      decisionByKey: new Map([
        ["opportunity:0", { disposition: "advance", note: "" }],
        ["risk:0", { disposition: "hold", note: "" }]
      ])
    };
    expect(captureDecisionContinuity(resultJson(), mismatch).status).toBe("unavailable");
  });

  it("does not write browser persistence", () => {
    const local = vi.spyOn(Storage.prototype, "setItem");
    const session = vi.spyOn(window.sessionStorage, "setItem");
    expect(captureDecisionContinuity(resultJson(), selected("opportunity:0")).status)
      .toBe("available");
    expect(local).not.toHaveBeenCalled();
    expect(session).not.toHaveBeenCalled();
  });
});

import { describe, expect, it } from "vitest";

import {
  buildHistoricalDecisionCards,
  buildHistoricalEvidenceCards,
  filterHistoricalDecisionCards,
  filterHistoricalEvidenceCards,
  normalizeHistoricalQuery
} from "./historicalDecisionContext";
import type {
  DecisionContinuityTriageItem,
  SavedCompetitorEvidence,
  SavedDecisionFinding,
  SavedDecisionRecommendation,
  SavedFeedbackEvidence
} from "./types";

const opportunities: SavedDecisionFinding[] = [
  {
    item_key: "opportunity:0",
    family: "opportunity",
    original_index: 0,
    title: "Shared duplicate title",
    analysis: "Opportunity analysis marker and multi marker",
    evidence_ids: ["cmp-opportunity-marker"]
  },
  {
    item_key: "opportunity:1",
    family: "opportunity",
    original_index: 1,
    title: "Shared duplicate title",
    analysis: "Second opportunity analysis",
    evidence_ids: ["fb-opportunity-marker"]
  }
];
const risks: SavedDecisionFinding[] = [{
  item_key: "risk:0",
  family: "risk",
  original_index: 0,
  title: "Risk title marker",
  analysis: "Risk analysis marker",
  evidence_ids: ["cmp-risk-marker"]
}];
const recommendations: SavedDecisionRecommendation[] = [{
  item_key: "recommendation:0",
  family: "recommendation",
  original_index: 0,
  title: "Recommendation title marker",
  recommendation_type: "research_followup_candidate",
  rationale: "Rationale marker",
  caveat: "Caveat marker",
  supporting_evidence_ids: ["fb-recommendation-marker"],
  derived_from: ["Derived marker"]
}];
const decisions: DecisionContinuityTriageItem[] = [
  { item_key: "opportunity:0", disposition: "advance", note: "Analyst note marker and multi marker" },
  { item_key: "opportunity:1", disposition: "hold", note: "Second note" },
  { item_key: "risk:0", disposition: "no_current_follow_up", note: "Risk note" },
  { item_key: "recommendation:0", disposition: "not_assessed", note: "" }
];

const competitors: SavedCompetitorEvidence[] = [{
  evidence_id: "cmp-111111111111",
  name: "Competitor name marker",
  genre: "Genre marker",
  platforms: ["Platform marker"],
  positioning: "Positioning marker",
  differentiators: ["Differentiator marker"],
  source_label: "Competitor source label marker",
  source_url: "https://research.example.test/path/source-url-marker",
  source_type: "Store page marker"
}];
const feedback: SavedFeedbackEvidence[] = [
  {
    evidence_id: "fb-222222222222",
    text: "Feedback text marker",
    source_label: "Feedback source label marker",
    source_url: "https://feedback.example.test/thread-marker",
    source_type: "Forum marker"
  },
  {
    evidence_id: "fb-333333333333",
    text: "Feedback without optional source metadata",
    source_label: "Plain feedback label",
    source_url: null,
    source_type: null
  }
];

describe("historical decision context helpers", () => {
  it("normalizes with trim and case folding, then applies stable substring matching", () => {
    const cards = buildHistoricalDecisionCards(opportunities, risks, recommendations, decisions);
    expect(normalizeHistoricalQuery("  DUPLICATE TIT  ")).toBe("duplicate tit");
    expect(filterHistoricalDecisionCards(cards, "  DUPLICATE TIT  ").map((card) => card.item.item_key))
      .toEqual(["opportunity:0", "opportunity:1"]);
    expect(filterHistoricalDecisionCards(cards, "   ").map((card) => card.item.item_key))
      .toEqual(["opportunity:0", "opportunity:1", "risk:0", "recommendation:0"]);
  });

  it("searches every approved decision field", () => {
    const cases: Array<[string, string[]]> = [
      ["shared duplicate title", ["opportunity:0", "opportunity:1"]],
      ["opportunity", ["opportunity:0", "opportunity:1"]],
      ["risk", ["risk:0"]],
      ["recommendation", ["recommendation:0"]],
      ["advance for follow-up", ["opportunity:0"]],
      ["hold for later review", ["opportunity:1"]],
      ["no current follow-up", ["risk:0"]],
      ["not assessed", ["recommendation:0"]],
      ["analyst note marker", ["opportunity:0"]],
      ["risk analysis marker", ["risk:0"]],
      ["research_followup_candidate", ["recommendation:0"]],
      ["rationale marker", ["recommendation:0"]],
      ["caveat marker", ["recommendation:0"]],
      ["derived marker", ["recommendation:0"]],
      ["cmp-risk-marker", ["risk:0"]],
      ["fb-recommendation-marker", ["recommendation:0"]]
    ];
    const cards = buildHistoricalDecisionCards(opportunities, risks, recommendations, decisions);
    for (const [query, expectedKeys] of cases) {
      expect(filterHistoricalDecisionCards(cards, query).map((card) => card.item.item_key))
        .toEqual(expectedKeys);
    }
  });

  it("counts a multi-field match once and preserves duplicate identity, order, and inputs", () => {
    const inputsBefore = JSON.stringify({ opportunities, risks, recommendations, decisions });
    const cards = buildHistoricalDecisionCards(opportunities, risks, recommendations, decisions);
    const matches = filterHistoricalDecisionCards(cards, "multi marker");
    expect(matches).toHaveLength(1);
    expect(matches[0].item).toBe(opportunities[0]);
    expect(cards.map((card) => card.item.item_key)).toEqual([
      "opportunity:0", "opportunity:1", "risk:0", "recommendation:0"
    ]);
    expect(cards[0].item.title).toBe(cards[1].item.title);
    expect(cards[0].item.item_key).not.toBe(cards[1].item.item_key);
    expect(JSON.stringify({ opportunities, risks, recommendations, decisions })).toBe(inputsBefore);
  });

  it("searches every approved evidence field", () => {
    const cases: Array<[string, string[]]> = [
      ["cmp-111111111111", ["cmp-111111111111"]],
      ["competitor name marker", ["cmp-111111111111"]],
      ["genre marker", ["cmp-111111111111"]],
      ["platform marker", ["cmp-111111111111"]],
      ["positioning marker", ["cmp-111111111111"]],
      ["differentiator marker", ["cmp-111111111111"]],
      ["feedback text marker", ["fb-222222222222"]],
      ["competitor source label marker", ["cmp-111111111111"]],
      ["forum marker", ["fb-222222222222"]],
      ["source-url-marker", ["cmp-111111111111"]],
      ["thread-marker", ["fb-222222222222"]]
    ];
    const cards = buildHistoricalEvidenceCards(competitors, feedback);
    for (const [query, expectedIds] of cases) {
      expect(filterHistoricalEvidenceCards(cards, query).map((card) => card.evidence.evidence_id))
        .toEqual(expectedIds);
    }
  });

  it("does not index display fallbacks for null source metadata", () => {
    const cards = buildHistoricalEvidenceCards(competitors, feedback);
    expect(filterHistoricalEvidenceCards(cards, "not supplied")).toEqual([]);
  });

  it("keeps evidence duplicates, source order, and source arrays unchanged", () => {
    const duplicateFeedback: SavedFeedbackEvidence = {
      ...feedback[0],
      evidence_id: "fb-444444444444"
    };
    const sourceFeedback = [...feedback, duplicateFeedback];
    const before = JSON.stringify({ competitors, sourceFeedback });
    const cards = buildHistoricalEvidenceCards(competitors, sourceFeedback);
    expect(filterHistoricalEvidenceCards(cards, "feedback text marker").map((card) => card.evidence.evidence_id))
      .toEqual(["fb-222222222222", "fb-444444444444"]);
    expect(cards.map((card) => card.evidence.evidence_id)).toEqual([
      "cmp-111111111111", "fb-222222222222", "fb-333333333333", "fb-444444444444"
    ]);
    expect(JSON.stringify({ competitors, sourceFeedback })).toBe(before);
  });
});

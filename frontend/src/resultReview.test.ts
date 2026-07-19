import { describe, expect, it } from "vitest";

import {
  buildEvidenceReviewIndex,
  lookupEvidenceReview,
  parseStructuredResultReview,
  type CompetitorEvidenceReview,
  type FeedbackEvidenceReview
} from "./resultReview";

type MutableRecord = Record<string, unknown>;

function validPayload(): MutableRecord {
  return {
    schema_version: "3c.3",
    normalized_inputs: {
      game: {
        name: "Project Aurora",
        genre: "Action roguelike",
        platforms: ["PC", "Nintendo Switch"],
        target_market: "North America",
        audience: "Players who value replayability",
        business_question: "Which supplied signals deserve follow-up?",
        source_label: "Analyst-supplied project scope"
      },
      competitors: [
        {
          name: "Rival One",
          genre: "Action roguelike",
          platforms: ["PC"],
          positioning: "Fast repeat runs",
          differentiators: ["Weapon variety"],
          source_label: "Competitor source one",
          source_url: "https://example.com/rival-one",
          source_type: "official page",
          evidence_id: "cmp-111111111111"
        },
        {
          name: "Rival Two",
          genre: "Action RPG",
          platforms: ["PC", "PlayStation"],
          positioning: "Narrative progression",
          differentiators: ["Changing dialogue", "Hub upgrades"],
          source_label: "Competitor source two",
          source_url: "https://example.com/rival-two",
          source_type: null,
          evidence_id: "cmp-222222222222"
        }
      ],
      player_feedback: [
        {
          text: "Combat variety supports another run.",
          source_label: "Feedback one",
          source_url: null,
          source_type: null,
          evidence_id: "fb-333333333333"
        },
        {
          text: "Upgrade choices need clearer explanation.",
          source_label: "Feedback two",
          source_url: "https://example.com/feedback-two",
          source_type: "review excerpt",
          evidence_id: "fb-444444444444"
        }
      ]
    },
    competitor_summary: {
      overview: "The supplied set emphasizes repeat-run combat and narrative progression.",
      claims: [
        { text: "Rival One emphasizes fast repeat runs.", evidence_ids: ["cmp-111111111111"] },
        { text: "Rival Two emphasizes narrative progression.", evidence_ids: ["cmp-222222222222"] }
      ],
      provider: "mock",
      model: "deterministic-mock-v1",
      prompt_version: "mock-competitor-summary-v1"
    },
    player_feedback_themes: [
      {
        title: "Combat variety",
        sentiment: "positive",
        analysis: "The supplied feedback links variety with replay interest.",
        evidence_ids: ["fb-333333333333"],
        classification: "analysis_inference"
      },
      {
        title: "Upgrade clarity",
        sentiment: "negative",
        analysis: "The supplied feedback identifies a clarity concern.",
        evidence_ids: ["fb-444444444444"],
        classification: "analysis_inference"
      }
    ],
    opportunities_and_risks: [
      {
        kind: "opportunity",
        title: "First opportunity",
        analysis: "Combat variety is a supported opportunity signal.",
        evidence_ids: ["fb-333333333333", "cmp-111111111111"],
        classification: "analysis_inference"
      },
      {
        kind: "risk",
        title: "First risk",
        analysis: "Upgrade clarity is a supported risk signal.",
        evidence_ids: ["fb-444444444444"],
        classification: "analysis_inference"
      },
      {
        kind: "opportunity",
        title: "Second opportunity",
        analysis: "Narrative progression is another opportunity signal.",
        evidence_ids: ["cmp-222222222222"],
        classification: "analysis_inference"
      }
    ],
    recommendation_candidates: [
      {
        title: "Validate combat variety",
        classification: "analysis/inference",
        recommendation_type: "product_focus_candidate",
        rationale: "The supplied evidence supports further validation.",
        caveat: "The bounded dataset is not representative research.",
        supporting_evidence_ids: ["fb-333333333333", "cmp-111111111111"],
        derived_from: ["First opportunity", "Combat variety"]
      },
      {
        title: "Research upgrade clarity",
        classification: "analysis/inference",
        recommendation_type: "research_followup_candidate",
        rationale: "The supplied feedback identifies a follow-up question.",
        caveat: "This is not a designed solution.",
        supporting_evidence_ids: ["fb-444444444444"],
        derived_from: ["First risk"]
      }
    ],
    executive_snapshot: {
      classification: "analysis/inference",
      items: [
        {
          label: "Primary opportunity signal",
          item_type: "opportunity_signal",
          summary: "Combat variety is the primary opportunity signal.",
          evidence_ids: ["fb-333333333333", "cmp-111111111111"]
        },
        {
          label: "Primary risk signal",
          item_type: "risk_signal",
          summary: "Upgrade clarity is the primary risk signal.",
          evidence_ids: ["fb-444444444444"]
        }
      ],
      coverage_note: "Two snapshot items cite resolved normalized evidence IDs."
    },
    evidence_audit: [{ unconsumed: true }],
    source_register: [{ unconsumed: true }],
    analysis_trace: { unconsumed: true },
    provider_metadata: { unconsumed: true },
    generated_at: "2026-07-19T00:00:00Z",
    markdown: "# Raw report remains a raw-view concern"
  };
}

function clonePayload(): MutableRecord {
  return structuredClone(validPayload());
}

function nested(record: MutableRecord, key: string): MutableRecord {
  return record[key] as MutableRecord;
}

function array(record: MutableRecord, key: string): unknown[] {
  return record[key] as unknown[];
}

function expectUnavailable(payload: unknown): void {
  expect(parseStructuredResultReview(payload)).toEqual({ status: "unavailable" });
}

describe("parseStructuredResultReview", () => {
  it("parses the complete consumed schema into a new ordered view model", () => {
    const payload = validPayload();
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;

    expect(result.review.scope).toEqual(expect.objectContaining({
      projectName: "Project Aurora",
      platforms: ["PC", "Nintendo Switch"],
      competitorCount: 2,
      feedbackCount: 2,
      gameSourceLabel: "Analyst-supplied project scope"
    }));
    expect(result.review.playerFeedbackThemes.map((item) => item.title)).toEqual([
      "Combat variety", "Upgrade clarity"
    ]);
    expect(result.review.opportunities.map((item) => item.title)).toEqual([
      "First opportunity", "Second opportunity"
    ]);
    expect(result.review.risks.map((item) => item.title)).toEqual(["First risk"]);
    expect(result.review.executiveSnapshot.items).toHaveLength(2);
    expect(result.review.recommendationCandidates).toHaveLength(2);
    expect(result.review.playerFeedbackThemes[0].classification).toBe("analysis_inference");
    expect(result.review.recommendationCandidates[0].classification).toBe("analysis/inference");
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).toEqual({
      kind: "competitor",
      evidenceId: "cmp-111111111111",
      name: "Rival One",
      genre: "Action roguelike",
      platforms: ["PC"],
      positioning: "Fast repeat runs",
      differentiators: ["Weapon variety"],
      sourceLabel: "Competitor source one",
      sourceUrl: "https://example.com/rival-one",
      sourceType: "official page"
    });
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).toEqual({
      kind: "feedback",
      evidenceId: "fb-333333333333",
      text: "Combat variety supports another run.",
      sourceLabel: "Feedback one",
      sourceUrl: null,
      sourceType: null
    });
  });

  it("accepts independently empty opportunities and risks while preserving the other kind", () => {
    const withoutOpportunities = clonePayload();
    withoutOpportunities.opportunities_and_risks = array(withoutOpportunities, "opportunities_and_risks")
      .filter((item) => (item as MutableRecord).kind === "risk");
    const riskResult = parseStructuredResultReview(withoutOpportunities);
    expect(riskResult.status).toBe("available");
    if (riskResult.status === "available") {
      expect(riskResult.review.opportunities).toEqual([]);
      expect(riskResult.review.risks.map((item) => item.title)).toEqual(["First risk"]);
    }

    const withoutRisks = clonePayload();
    withoutRisks.opportunities_and_risks = array(withoutRisks, "opportunities_and_risks")
      .filter((item) => (item as MutableRecord).kind === "opportunity");
    const opportunityResult = parseStructuredResultReview(withoutRisks);
    expect(opportunityResult.status).toBe("available");
    if (opportunityResult.status === "available") {
      expect(opportunityResult.review.risks).toEqual([]);
      expect(opportunityResult.review.opportunities.map((item) => item.title)).toEqual([
        "First opportunity", "Second opportunity"
      ]);
    }
  });

  it("accepts empty recommendation candidates and empty snapshot items", () => {
    const payload = clonePayload();
    payload.recommendation_candidates = [];
    nested(payload, "executive_snapshot").items = [];
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status === "available") {
      expect(result.review.recommendationCandidates).toEqual([]);
      expect(result.review.executiveSnapshot.items).toEqual([]);
    }
  });

  it("accepts unconsumed top-level fields without validating or interpreting them", () => {
    const payload = clonePayload();
    payload.future_raw_view_field = { any: ["shape"] };
    expect(parseStructuredResultReview(payload).status).toBe("available");
  });

  it.each([
    ["schema version", (payload: MutableRecord) => { payload.schema_version = "9.9"; }],
    ["missing consumed subtree", (payload: MutableRecord) => { delete payload.competitor_summary; }],
    ["missing required nested field", (payload: MutableRecord) => { delete nested(nested(payload, "normalized_inputs"), "game").audience; }],
    ["wrong nested type", (payload: MutableRecord) => { nested(nested(payload, "normalized_inputs"), "game").platforms = "PC"; }],
    ["missing normalized competitors", (payload: MutableRecord) => { delete nested(payload, "normalized_inputs").competitors; }],
    ["wrong normalized competitor array type", (payload: MutableRecord) => { nested(payload, "normalized_inputs").competitors = {}; }],
    ["empty normalized competitors", (payload: MutableRecord) => { nested(payload, "normalized_inputs").competitors = []; }],
    ["missing normalized feedback", (payload: MutableRecord) => { delete nested(payload, "normalized_inputs").player_feedback; }],
    ["wrong normalized feedback array type", (payload: MutableRecord) => { nested(payload, "normalized_inputs").player_feedback = {}; }],
    ["empty normalized feedback", (payload: MutableRecord) => { nested(payload, "normalized_inputs").player_feedback = []; }],
    ["empty summary claims", (payload: MutableRecord) => { nested(payload, "competitor_summary").claims = []; }],
    ["empty themes", (payload: MutableRecord) => { payload.player_feedback_themes = []; }],
    ["missing required evidence array", (payload: MutableRecord) => { delete (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids; }],
    ["wrong required evidence array type", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids = {}; }],
    ["empty required evidence array", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids = []; }],
    ["non-string evidence reference", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids = [42]; }],
    ["blank evidence reference", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids = ["   "]; }],
    ["invalid provider literal", (payload: MutableRecord) => { nested(payload, "competitor_summary").provider = "other"; }],
    ["invalid sentiment literal", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).sentiment = "neutral"; }],
    ["invalid item type literal", (payload: MutableRecord) => { (array(nested(payload, "executive_snapshot"), "items")[0] as MutableRecord).item_type = "priority"; }],
    ["invalid finding kind literal", (payload: MutableRecord) => { (array(payload, "opportunities_and_risks")[0] as MutableRecord).kind = "priority"; }],
    ["invalid recommendation type literal", (payload: MutableRecord) => { (array(payload, "recommendation_candidates")[0] as MutableRecord).recommendation_type = "launch_strategy"; }],
    ["wrong theme classification spelling", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).classification = "analysis/inference"; }],
    ["wrong recommendation classification spelling", (payload: MutableRecord) => { (array(payload, "recommendation_candidates")[0] as MutableRecord).classification = "analysis_inference"; }],
    ["unexpected consumed object key", (payload: MutableRecord) => { nested(payload, "competitor_summary").unexpected = true; }],
    ["unexpected consumed item key", (payload: MutableRecord) => { (array(payload, "player_feedback_themes")[0] as MutableRecord).unexpected = true; }],
    ["blank required text", (payload: MutableRecord) => { nested(nested(payload, "normalized_inputs"), "game").name = "   "; }]
  ])("fails safely for %s", (_label, mutate) => {
    const payload = clonePayload();
    mutate(payload);
    expectUnavailable(payload);
  });

  it("preserves malformed non-empty tokens in every consumed reference array", () => {
    const payload = clonePayload();
    const references = {
      claim: "malformed<claim>",
      theme: "malformed<theme>",
      finding: "malformed<finding>",
      recommendation: "malformed<recommendation>",
      snapshot: "malformed<snapshot>"
    };
    (array(nested(payload, "competitor_summary"), "claims")[0] as MutableRecord).evidence_ids = [
      references.claim
    ];
    (array(payload, "player_feedback_themes")[0] as MutableRecord).evidence_ids = [references.theme];
    (array(payload, "opportunities_and_risks")[0] as MutableRecord).evidence_ids = [
      "fb-333333333333", references.finding
    ];
    (array(payload, "recommendation_candidates")[0] as MutableRecord).supporting_evidence_ids = [
      references.recommendation
    ];
    (array(nested(payload, "executive_snapshot"), "items")[0] as MutableRecord).evidence_ids = [
      references.snapshot
    ];
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(result.review.competitorSummary.claims[0].evidenceIds).toEqual([references.claim]);
    expect(result.review.playerFeedbackThemes[0].evidenceIds).toEqual([references.theme]);
    expect(result.review.opportunities[0].evidenceIds).toEqual([
      "fb-333333333333", references.finding
    ]);
    expect(result.review.recommendationCandidates[0].supportingEvidenceIds)
      .toEqual([references.recommendation]);
    expect(result.review.executiveSnapshot.items[0].evidenceIds).toEqual([references.snapshot]);
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
    for (const reference of Object.values(references)) {
      expect(lookupEvidenceReview(result.review.evidenceById, reference)).toBeNull();
    }
    expect(result.review.playerFeedbackThemes).toHaveLength(2);
    expect(result.review.recommendationCandidates).toHaveLength(2);
  });

  it("keeps an invalid competitor URL local while preserving counts and feedback detail", () => {
    const payload = clonePayload();
    (array(nested(payload, "normalized_inputs"), "competitors")[0] as MutableRecord).source_url =
      "not-a-url";
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(result.review.scope.competitorCount).toBe(2);
    expect(result.review.scope.feedbackCount).toBe(2);
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
  });

  it.each([
    ["a missing required field", (row: MutableRecord) => { delete row.source_label; }],
    ["an unexpected key", (row: MutableRecord) => { row.unexpected = true; }],
    ["a blank required field", (row: MutableRecord) => { row.text = "   "; }],
    ["a wrong field type", (row: MutableRecord) => { row.source_label = 42; }]
  ])("keeps feedback detail unavailable for %s without hiding competitor detail", (_label, mutate) => {
    const payload = clonePayload();
    const row = array(nested(payload, "normalized_inputs"), "player_feedback")[0] as MutableRecord;
    mutate(row);
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(result.review.scope.feedbackCount).toBe(2);
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).not.toBeNull();
  });

  it("fails a wrong-kind row token closed without converting it", () => {
    const payload = clonePayload();
    (array(nested(payload, "normalized_inputs"), "competitors")[0] as MutableRecord).evidence_id =
      "fb-aaaaaaaaaaaa";
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-aaaaaaaaaaaa")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-222222222222")).not.toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
  });

  it.each([
    ["valid plus malformed", (rows: MutableRecord[]) => {
      rows[1].evidence_id = "cmp-111111111111";
      rows[1].source_url = "not-a-url";
    }],
    ["malformed plus malformed", (rows: MutableRecord[]) => {
      rows[0].source_url = "not-a-url";
      rows[1].evidence_id = "cmp-111111111111";
      rows[1].source_url = "also-not-a-url";
    }]
  ])("makes duplicate normalized IDs unavailable for %s rows", (_label, mutate) => {
    const payload = clonePayload();
    const rows = array(nested(payload, "normalized_inputs"), "competitors") as MutableRecord[];
    mutate(rows);
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
  });

  it("does not guess an index entry for a malformed row without a usable ID", () => {
    const payload = clonePayload();
    const row = array(nested(payload, "normalized_inputs"), "competitors")[0] as MutableRecord;
    delete row.evidence_id;
    row.source_url = "not-a-url";
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(result.review.scope.competitorCount).toBe(2);
    expect(Object.keys(result.review.evidenceById)).not.toContain("cmp-111111111111");
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
  });

  it("accepts long text without truncating or interpreting it", () => {
    const payload = clonePayload();
    const longText = "Long supplied analysis text ".repeat(500);
    (array(payload, "player_feedback_themes")[0] as MutableRecord).analysis = longText;
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status === "available") expect(result.review.playerFeedbackThemes[0].analysis).toBe(longText);
  });

  it("does not mutate or reuse source objects or arrays", () => {
    const payload = clonePayload();
    const before = JSON.stringify(payload);
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    expect(JSON.stringify(payload)).toBe(before);
    if (result.status !== "available") return;
    const normalizedInputs = nested(payload, "normalized_inputs");
    const sourcePlatforms = nested(normalizedInputs, "game").platforms;
    const sourceCompetitor = array(normalizedInputs, "competitors")[0] as MutableRecord;
    const competitor = lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111");
    const feedback = lookupEvidenceReview(result.review.evidenceById, "fb-333333333333");
    expect(result.review.scope.platforms).not.toBe(sourcePlatforms);
    expect(competitor).not.toBe(sourceCompetitor);
    expect(feedback).not.toBe(array(normalizedInputs, "player_feedback")[0]);
    if (competitor?.kind !== "competitor") return;
    expect(competitor.platforms).not.toBe(sourceCompetitor.platforms);
    expect(competitor.differentiators).not.toBe(sourceCompetitor.differentiators);
    result.review.scope.platforms[0] = "Changed only in the view model";
    competitor.platforms[0] = "Changed evidence platform";
    competitor.differentiators[0] = "Changed evidence differentiator";
    expect((sourcePlatforms as string[])[0]).toBe("PC");
    expect((sourceCompetitor.platforms as string[])[0]).toBe("PC");
    expect((sourceCompetitor.differentiators as string[])[0]).toBe("Weapon variety");
    expect(JSON.stringify(payload)).toBe(before);
  });

  it("uses one canonical detail for repeated finding references and fails closed for a missing ID", () => {
    const result = parseStructuredResultReview(clonePayload());
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    const snapshotId = result.review.executiveSnapshot.items[0].evidenceIds[1];
    const opportunityId = result.review.opportunities[0].evidenceIds[1];
    expect(snapshotId).toBe("cmp-111111111111");
    expect(opportunityId).toBe(snapshotId);
    expect(lookupEvidenceReview(result.review.evidenceById, snapshotId))
      .toBe(lookupEvidenceReview(result.review.evidenceById, opportunityId));

    const missingPayload = clonePayload();
    (array(nested(missingPayload, "competitor_summary"), "claims")[0] as MutableRecord).evidence_ids = [
      "cmp-aaaaaaaaaaaa"
    ];
    const missingResult = parseStructuredResultReview(missingPayload);
    expect(missingResult.status).toBe("available");
    if (missingResult.status === "available") {
      expect(lookupEvidenceReview(missingResult.review.evidenceById, "cmp-aaaaaaaaaaaa")).toBeNull();
    }
  });

  it("keeps the review available but makes a duplicate normalized ID unavailable", () => {
    const payload = clonePayload();
    (array(nested(payload, "normalized_inputs"), "competitors")[1] as MutableRecord).evidence_id =
      "cmp-111111111111";
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111")).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "fb-333333333333")).not.toBeNull();
  });

  it("builds a pure copied index and rejects missing or wrong-prefix lookups", () => {
    const competitor: CompetitorEvidenceReview = {
      kind: "competitor",
      evidenceId: "cmp-aaaaaaaaaaaa",
      name: "Exact rival",
      genre: "Exact genre",
      platforms: ["PC"],
      positioning: "Exact positioning",
      differentiators: ["Exact differentiator"],
      sourceLabel: "Exact source",
      sourceUrl: "https://example.com/exact",
      sourceType: null
    };
    const feedback: FeedbackEvidenceReview = {
      kind: "feedback",
      evidenceId: "fb-bbbbbbbbbbbb",
      text: "Exact feedback",
      sourceLabel: "Exact feedback source",
      sourceUrl: null,
      sourceType: null
    };
    const index = buildEvidenceReviewIndex([competitor, feedback]);
    const copiedCompetitor = lookupEvidenceReview(index, competitor.evidenceId);
    expect(copiedCompetitor).toEqual(competitor);
    expect(copiedCompetitor).not.toBe(competitor);
    if (copiedCompetitor?.kind === "competitor") {
      expect(copiedCompetitor.platforms).not.toBe(competitor.platforms);
      expect(copiedCompetitor.differentiators).not.toBe(competitor.differentiators);
    }
    expect(lookupEvidenceReview(index, "cmp-cccccccccccc")).toBeNull();
    expect(lookupEvidenceReview(index, "fb-aaaaaaaaaaaa")).toBeNull();
    expect(lookupEvidenceReview(index, "not-an-evidence-id")).toBeNull();
    expect(lookupEvidenceReview(buildEvidenceReviewIndex([competitor, competitor]), competitor.evidenceId))
      .toBeNull();
  });

  it("preserves exact long and HTML-like normalized evidence text without reinterpretation", () => {
    const payload = clonePayload();
    const htmlLike = '<img src="x" onerror="secret()"><script>secret()</script>';
    const longText = `  ${htmlLike} ${"exact evidence ".repeat(300)}  `;
    const normalizedInputs = nested(payload, "normalized_inputs");
    (array(normalizedInputs, "competitors")[0] as MutableRecord).positioning = longText;
    (array(normalizedInputs, "competitors")[0] as MutableRecord).differentiators = [htmlLike, longText];
    (array(normalizedInputs, "player_feedback")[0] as MutableRecord).text = longText;
    const result = parseStructuredResultReview(payload);
    expect(result.status).toBe("available");
    if (result.status !== "available") return;
    const competitor = lookupEvidenceReview(result.review.evidenceById, "cmp-111111111111");
    const feedback = lookupEvidenceReview(result.review.evidenceById, "fb-333333333333");
    expect(competitor?.kind === "competitor" ? competitor.positioning : null).toBe(longText);
    expect(competitor?.kind === "competitor" ? competitor.differentiators : null).toEqual([htmlLike, longText]);
    expect(feedback?.kind === "feedback" ? feedback.text : null).toBe(longText);
    expect(feedback?.sourceUrl).toBeNull();
    expect(feedback?.sourceType).toBeNull();
    expect(lookupEvidenceReview(result.review.evidenceById, "cmp-222222222222")?.sourceType).toBeNull();
  });

  it("still returns only the safe unavailable discriminant when input access throws", () => {
    const input = new Proxy({}, { get() { throw new Error("secret parser path"); } });
    expect(parseStructuredResultReview(input)).toEqual({ status: "unavailable" });
  });
});

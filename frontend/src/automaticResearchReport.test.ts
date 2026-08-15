import { describe, expect, it } from "vitest";

import {
  isAutomaticResearchReportRunData,
  isResearchReportExamplesData,
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData,
  isSelectedWikidataAutomaticResearchReportRunData,
  resolveAutomaticReportEvidence,
  type AutomaticResearchReportRunData,
  type SelectedIgdbAutomaticResearchReportRunData
} from "./automaticResearchReport";
import {
  createAutomaticResearchReportRunData,
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData,
  createSelectedWikidataResearchReportRunData,
  researchReportCatalogueData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject,
  selectedIgdbWikidataResearchObject,
  selectedWikidataResearchObject
} from "./test/automaticResearchReportFixture";

function cloneRun(): AutomaticResearchReportRunData {
  return structuredClone(createAutomaticResearchReportRunData());
}

describe("automatic research-report contract", () => {
  it("accepts the exact catalogue and rejects extra, missing, malformed, or duplicate examples", () => {
    expect(isResearchReportExamplesData(researchReportCatalogueData)).toBe(true);
    expect(isResearchReportExamplesData({ ...researchReportCatalogueData, extra: true })).toBe(false);
    expect(isResearchReportExamplesData({ operation: "research_report_example_list" })).toBe(false);
    expect(isResearchReportExamplesData({
      ...researchReportCatalogueData,
      examples: [{ ...researchReportCatalogueData.examples[0], disclosure: 5 }]
    })).toBe(false);
    expect(isResearchReportExamplesData({
      ...researchReportCatalogueData,
      examples: [researchReportCatalogueData.examples[0], researchReportCatalogueData.examples[0]]
    })).toBe(false);
  });

  it("accepts one complete automatic-report run and catalogue summary match", () => {
    const run = cloneRun();
    expect(isAutomaticResearchReportRunData(run, run.example)).toBe(true);
    expect(isAutomaticResearchReportRunData(run, "synthetic-foundation")).toBe(true);
  });

  it.each([
    ["extra top-level key", (run: AutomaticResearchReportRunData) => Object.assign(run, { extra: true })],
    ["wrong schema", (run: AutomaticResearchReportRunData) => Object.assign(run.json_export, { schema_version: "3c.3" })],
    ["wrong contract", (run: AutomaticResearchReportRunData) => Object.assign(run.json_export, { report_contract_version: "other" })],
    ["bad report ID", (run: AutomaticResearchReportRunData) => { run.json_export.report_id = "report-bad"; }],
    ["bad game ID", (run: AutomaticResearchReportRunData) => { run.json_export.research_object.research_object_id = "game-bad"; }],
    ["bad source ID", (run: AutomaticResearchReportRunData) => { run.json_export.source_records[0].source_id = "src-bad"; }],
    ["bad fact ID", (run: AutomaticResearchReportRunData) => { run.json_export.structured_facts[0].fact_id = "fact-bad"; }],
    ["bad claim ID", (run: AutomaticResearchReportRunData) => { run.json_export.report_claims[0].claim_id = "claim-bad"; }],
    ["classification escalation", (run: AutomaticResearchReportRunData) => {
      run.json_export.structured_facts[0].classification = "quotation_summary";
    }],
    ["non-primary top finding", (run: AutomaticResearchReportRunData) => {
      run.json_export.report_claims[0].importance = "supporting";
    }],
    ["wrong section order", (run: AutomaticResearchReportRunData) => { run.json_export.sections.reverse(); }],
    ["available without claims", (run: AutomaticResearchReportRunData) => { run.json_export.sections[0].claim_ids = []; }],
    ["unavailable with claims", (run: AutomaticResearchReportRunData) => {
      run.json_export.sections[1].claim_ids = [run.json_export.report_claims[0].claim_id];
    }],
    ["dangling fact source", (run: AutomaticResearchReportRunData) => {
      run.json_export.structured_facts[0].source_references[0].source_id = "src-999999999999";
    }],
    ["dangling claim fact", (run: AutomaticResearchReportRunData) => {
      run.json_export.report_claims[0].fact_ids[0] = "fact-999999999999";
    }],
    ["dangling section claim", (run: AutomaticResearchReportRunData) => {
      run.json_export.sections[0].claim_ids[0] = "claim-999999999999";
    }],
    ["dangling top finding", (run: AutomaticResearchReportRunData) => {
      run.json_export.top_finding_claim_ids[0] = "claim-999999999999";
    }],
    ["audit fact mismatch", (run: AutomaticResearchReportRunData) => {
      run.json_export.claim_evidence_audit[0].resolved_fact_ids[0] = "fact-999999999999";
    }],
    ["audit source mismatch", (run: AutomaticResearchReportRunData) => {
      run.json_export.claim_evidence_audit[0].resolved_source_ids[0] = "src-999999999999";
    }],
    ["cross-object source", (run: AutomaticResearchReportRunData) => {
      run.json_export.source_records[0].research_object_id = "game-999999999999";
    }],
    ["cross-revision fact", (run: AutomaticResearchReportRunData) => {
      run.json_export.structured_facts[0].research_object_revision = 2;
    }],
    ["Markdown mismatch", (run: AutomaticResearchReportRunData) => { run.rendered_markdown = "different"; }],
    ["metadata mismatch", (run: AutomaticResearchReportRunData) => { run.run_metadata.report_id = "report-999999999999"; }]
  ])("rejects %s", (_label, mutate) => {
    const run = cloneRun();
    mutate(run);
    expect(isAutomaticResearchReportRunData(run, run.example)).toBe(false);
  });

  it("rejects duplicate source, fact, claim, top-finding, and audit IDs", () => {
    const duplicateSource = cloneRun();
    duplicateSource.json_export.source_records.push({ ...duplicateSource.json_export.source_records[0] });
    expect(isAutomaticResearchReportRunData(duplicateSource)).toBe(false);

    const duplicateFact = cloneRun();
    duplicateFact.json_export.structured_facts.push({ ...duplicateFact.json_export.structured_facts[0] });
    expect(isAutomaticResearchReportRunData(duplicateFact)).toBe(false);

    const duplicateClaim = cloneRun();
    duplicateClaim.json_export.report_claims.push({ ...duplicateClaim.json_export.report_claims[0] });
    expect(isAutomaticResearchReportRunData(duplicateClaim)).toBe(false);

    const duplicateTop = cloneRun();
    duplicateTop.json_export.top_finding_claim_ids.push(duplicateTop.json_export.top_finding_claim_ids[0]);
    expect(isAutomaticResearchReportRunData(duplicateTop)).toBe(false);

    const duplicateAudit = cloneRun();
    duplicateAudit.json_export.claim_evidence_audit.push({ ...duplicateAudit.json_export.claim_evidence_audit[0] });
    expect(isAutomaticResearchReportRunData(duplicateAudit)).toBe(false);
  });

  it("requires the returned example summary to match the current catalogue entry", () => {
    const run = cloneRun();
    run.example.label = "Changed label";
    expect(isAutomaticResearchReportRunData(run, researchReportCatalogueData.examples[0])).toBe(false);
  });

  it("accepts only the exact selected IGDB source, object, OpenAI, and one-source binding", () => {
    const run = createSelectedIgdbResearchReportRunData();
    expect(isSelectedIgdbAutomaticResearchReportRunData(
      run,
      selectedIgdbResearchObject
    )).toBe(true);

    const mutations: Array<(value: SelectedIgdbAutomaticResearchReportRunData) => void> = [
      (value) => { value.research_source.source_game_id = 1943; },
      (value) => { value.json_export.research_object.revision = 8; },
      (value) => { value.json_export.research_object.canonical_source = "Other"; },
      (value) => { value.json_export.research_object.canonical_url = "https://example.com/game"; },
      (value) => { value.json_export.source_records[0].source_type = "other"; },
      (value) => { value.json_export.source_records[0].canonical_url += "?query=1"; },
      (value) => { value.json_export.provider_metadata.provider_call_count = 1; },
      (value) => { value.run_metadata.provider_mode = "offline"; }
    ];
    for (const mutate of mutations) {
      const invalid = structuredClone(run);
      mutate(invalid);
      expect(isSelectedIgdbAutomaticResearchReportRunData(
        invalid,
        selectedIgdbResearchObject
      )).toBe(false);
    }
  });

  it("accepts only the exact selected Wikidata match and source binding", () => {
    const run = createSelectedWikidataResearchReportRunData();
    expect(isSelectedWikidataAutomaticResearchReportRunData(
      run, selectedWikidataResearchObject
    )).toBe(true);
    const invalid = structuredClone(run);
    invalid.research_source.aggregation_revision = "agr-ffffffffffff";
    expect(isSelectedWikidataAutomaticResearchReportRunData(
      invalid, selectedWikidataResearchObject
    )).toBe(false);
    const leaked = structuredClone(run) as unknown as Record<string, unknown>;
    (leaked.research_source as Record<string, unknown>).raw_claims = {};
    expect(isSelectedWikidataAutomaticResearchReportRunData(
      leaked, selectedWikidataResearchObject
    )).toBe(false);
  });

  it.each([
    ["IGDB", createSelectedIgdbResearchReportRunData,
      (value: unknown) => isSelectedIgdbAutomaticResearchReportRunData(
        value, selectedIgdbResearchObject
      )],
    ["Wikidata", createSelectedWikidataResearchReportRunData,
      (value: unknown) => isSelectedWikidataAutomaticResearchReportRunData(
        value, selectedWikidataResearchObject
      )],
    ["combined", createSelectedIgdbWikidataResearchReportRunData,
      (value: unknown) => isSelectedIgdbWikidataAutomaticResearchReportRunData(
        value, selectedIgdbWikidataResearchObject
      )],
    ["Steam direct", createSelectedIgdbSteamResearchReportRunData,
      (value: unknown) => isSelectedIgdbSteamAutomaticResearchReportRunData(
        value, selectedIgdbSteamResearchObject
      )],
    ["Steam browser", createSelectedIgdbSteamBrowserResearchReportRunData,
      (value: unknown) => isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(
        value, selectedIgdbSteamResearchObject
      )],
    ["player feedback direct", createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
      (value: unknown) => isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(
        value, selectedIgdbSteamResearchObject
      )],
    ["player feedback browser", createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
      (value: unknown) => isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(
        value, selectedIgdbSteamResearchObject
      )]
  ] satisfies Array<[string, () => object, (value: unknown) => boolean]>)(
    "requires one exact history-capture status for %s results",
    (_label, createRun, guard) => {
      for (const status of ["saved", "not_configured", "save_failed"] as const) {
        const run = createRun() as unknown as Record<string, unknown>;
        run.history_capture = status;
        expect(guard(run)).toBe(true);
      }
      const missing = createRun() as unknown as Record<string, unknown>;
      delete missing.history_capture;
      expect(guard(missing)).toBe(false);
      const unknown = createRun() as unknown as Record<string, unknown>;
      unknown.history_capture = "unknown";
      expect(guard(unknown)).toBe(false);
    }
  );

  it("accepts exact bilingual aggregate coverage and rejects review-detail leakage", () => {
    const base = createSelectedIgdbSteamResearchReportRunData();
    const report = structuredClone(base.json_export);
    const reviewTypes = [
      "steam_user_reviews_recent_english_positive",
      "steam_user_reviews_recent_english_negative",
      "steam_user_reviews_recent_simplified_chinese_positive",
      "steam_user_reviews_recent_simplified_chinese_negative"
    ];
    report.source_records.push(...reviewTypes.map((sourceType, index) => ({
      ...structuredClone(report.source_records[1]),
      source_id: `src-${String(index + 10).padStart(12, "0")}`,
      source_family: "player_feedback" as const,
      source_type: sourceType,
      source_label: `Bounded review stratum ${index + 1}`,
      canonical_url: `https://store.steampowered.com/appreviews/${selectedIgdbSteamResearchObject.steamAppId}?json=1`,
      provider_source_id: `${selectedIgdbSteamResearchObject.steamAppId}:${index}`,
      language: index < 2 ? "English" : "Simplified Chinese",
      platform: "Steam",
      region: null,
      safe_excerpt: "Four recent Steam reviews were included in the bounded analysis sample."
    })));
    report.markdown = `Limited bilingual player-feedback research report\n${report.markdown}`;
    const stratum = (source_type: string, polarity: "positive" | "negative") => ({
      source_type,
      polarity,
      received_count: 4,
      eligible_count: 4,
      projected_count: 4,
      duplicate_omitted_count: 0,
      unsafe_omitted_count: 0,
      short_omitted_count: 0,
      overlong_omitted_count: 0,
      segment_bound_omitted_count: 0,
      steam_purchase_projected_count: 4,
      received_for_free_projected_count: 0,
      early_access_projected_count: 0,
      oldest_projected_at: "2026-08-09T00:00:00Z",
      newest_projected_at: "2026-08-09T00:00:00Z"
    });
    const run = {
      operation: "research_report_igdb_steam_store_player_feedback_run",
      research_sources: {
        ...structuredClone(base.research_sources),
        steam_user_reviews: {
          provider: "steam_user_reviews",
          steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
          method: "get_list",
          endpoint: `https://store.steampowered.com/appreviews/${selectedIgdbSteamResearchObject.steamAppId}`,
          filter: "recent",
          purchase_type: "all",
          language_codes: ["english", "schinese"],
          raw_review_retained: false
        }
      },
      coverage: {
        report_label: "Limited bilingual player-feedback research report",
        source_count: 6,
        collected_dimensions: [
          "identity_and_profile_metadata", "official_product_description",
          "player_feedback_english", "player_feedback_simplified_chinese"
        ],
        not_collected_dimensions: [
          "competitor_context", "recent_official_developments", "commercial_market_context"
        ],
        independent_triangulation: false,
        player_feedback: {
          method: "steam_user_reviews_recent_bilingual_strata",
          maximum_received_count: 80,
          maximum_projected_count: 16,
          representative: false,
          prevalence_estimate: false,
          language_is_market_proxy: false,
          raw_review_retained: false,
          language_pairs: [
            {
              language_code: "english", display_language: "English", status: "collected",
              strata: [stratum(reviewTypes[0], "positive"), stratum(reviewTypes[1], "negative")]
            },
            {
              language_code: "schinese", display_language: "Simplified Chinese", status: "collected",
              strata: [stratum(reviewTypes[2], "positive"), stratum(reviewTypes[3], "negative")]
            }
          ]
        }
      },
      rendered_markdown: report.markdown,
      json_export: report,
      run_metadata: structuredClone(base.run_metadata),
      history_capture: "not_configured"
    };
    expect(isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(
      run, selectedIgdbSteamResearchObject
    )).toBe(true);
    const leaked = structuredClone(run);
    Object.assign(leaked.coverage.player_feedback.language_pairs[0].strata[0], {
      review: "raw review prose"
    });
    expect(isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(
      leaked, selectedIgdbSteamResearchObject
    )).toBe(false);
  });

  it("accepts exact one-pair and no-pair player-feedback coverage", () => {
    const onePair = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    onePair.json_export.source_records.splice(2, 2);
    onePair.coverage.source_count = 4;
    onePair.coverage.collected_dimensions = [
      "identity_and_profile_metadata",
      "official_product_description",
      "player_feedback_simplified_chinese"
    ];
    onePair.coverage.player_feedback.language_pairs[0].status = "source_unavailable";
    onePair.coverage.player_feedback.language_pairs[0].strata = [];
    expect(isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(
      onePair, selectedIgdbSteamResearchObject
    )).toBe(true);

    const noPairs = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    noPairs.json_export.source_records.splice(2, 4);
    noPairs.coverage.source_count = 2;
    noPairs.coverage.collected_dimensions = [
      "identity_and_profile_metadata",
      "official_product_description"
    ];
    for (const pair of noPairs.coverage.player_feedback.language_pairs) {
      pair.status = "source_unavailable";
      pair.strata = [];
    }
    expect(isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(
      noPairs, selectedIgdbSteamResearchObject
    )).toBe(true);
  });

  it("accepts only the exact limited two-source report binding and coverage", () => {
    const run = createSelectedIgdbSteamResearchReportRunData();
    expect(isSelectedIgdbSteamAutomaticResearchReportRunData(
      run,
      selectedIgdbSteamResearchObject
    )).toBe(true);

    const mutations: Array<(value: ReturnType<typeof createSelectedIgdbSteamResearchReportRunData>) => void> = [
      (value) => { value.research_sources.steam_store_product_page.steam_app_id = 1145361; },
      (value) => { value.research_sources.steam_store_product_page.canonical_url += "?cc=us"; },
      (value) => { value.coverage.source_count = 1 as 2; },
      (value) => { value.coverage.collected_dimensions.reverse(); },
      (value) => { value.coverage.not_collected_dimensions.reverse(); },
      (value) => { value.coverage.independent_triangulation = true as false; },
      (value) => { value.json_export.source_records.reverse(); },
      (value) => { value.json_export.source_records[1].source_type = "other"; },
      (value) => { value.json_export.structured_facts.pop(); },
      (value) => { value.rendered_markdown = "missing required report label"; }
    ];
    for (const mutate of mutations) {
      const invalid = structuredClone(run);
      mutate(invalid);
      expect(isSelectedIgdbSteamAutomaticResearchReportRunData(
        invalid,
        selectedIgdbSteamResearchObject
      )).toBe(false);
    }
  });

  it("resolves claim to facts and deduplicated sources in first-reference order", () => {
    const run = cloneRun();
    const report = run.json_export;
    const secondSource = {
      ...report.source_records[0],
      source_id: "src-666666666666",
      provider_source_id: "overview-2",
      canonical_url: "https://example.com/games/aster-vale/second",
      content_sha256: "b".repeat(64)
    };
    report.source_records.push(secondSource);
    report.structured_facts[0].source_references.push({
      source_id: secondSource.source_id,
      locator: "Overview paragraph 2"
    });
    const secondFact = {
      ...report.structured_facts[0],
      fact_id: "fact-777777777777",
      statement: "A second synthetic observation supports the same claim.",
      source_references: [
        { source_id: secondSource.source_id, locator: "Overview paragraph 3" },
        { source_id: report.source_records[0].source_id, locator: "Overview paragraph 4" }
      ]
    };
    report.structured_facts.push(secondFact);
    report.report_claims[0].fact_ids.push(secondFact.fact_id);
    report.claim_evidence_audit[0].resolved_fact_ids.push(secondFact.fact_id);
    report.claim_evidence_audit[0].resolved_source_ids.push(secondSource.source_id);
    expect(isAutomaticResearchReportRunData(run)).toBe(true);

    const evidence = resolveAutomaticReportEvidence(report, report.report_claims[0].claim_id);
    expect(evidence?.facts.map((fact) => fact.fact_id)).toEqual([
      report.structured_facts[0].fact_id,
      secondFact.fact_id
    ]);
    expect(evidence?.sources.map((source) => source.source_id)).toEqual([
      report.source_records[0].source_id,
      secondSource.source_id
    ]);
  });
});

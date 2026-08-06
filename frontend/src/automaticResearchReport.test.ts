import { describe, expect, it } from "vitest";

import {
  isAutomaticResearchReportRunData,
  isResearchReportExamplesData,
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbSteamAutomaticResearchReportRunData,
  resolveAutomaticReportEvidence,
  type AutomaticResearchReportRunData,
  type SelectedIgdbAutomaticResearchReportRunData
} from "./automaticResearchReport";
import {
  createAutomaticResearchReportRunData,
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  researchReportCatalogueData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject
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

import {
  AUTOMATIC_REPORT_SECTION_IDS,
  type AutomaticResearchReportRunData,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbAutomaticResearchReportRunData
} from "../automaticResearchReport";

export const researchReportCatalogueData: ResearchReportExamplesData = {
  operation: "research_report_example_list",
  examples: [{
    id: "synthetic-foundation",
    label: "Synthetic automatic-report foundation",
    description: "Fictional checked-in source packet proving the fixed report contract.",
    disclosure: "Synthetic checked-in fixture; not live research or representative market evidence."
  }]
};

const unavailableStatuses = [
  "insufficient_evidence",
  "not_collected",
  "source_unavailable",
  "conflicting_sources"
] as const;

export function createAutomaticResearchReportRunData(): AutomaticResearchReportRunData {
  const markdown = "# Synthetic automatic report\n\nNo live source acquisition occurred.\n";
  const generatedAt = "2026-08-02T00:00:00Z";
  const reportId = "report-111111111111";
  const objectId = "game-222222222222";
  const sourceId = "src-333333333333";
  const factId = "fact-444444444444";
  const claimId = "claim-555555555555";
  const providerMetadata = {
    provider: "mock" as const,
    mode: "offline" as const,
    extractor_model: "checked-in-fact-fixture-v1",
    extractor_prompt_version: "fixture-fact-extractor-v1",
    synthesizer_model: "checked-in-report-plan-fixture-v2",
    synthesizer_prompt_version: "fixture-report-planner-v2",
    provider_call_count: 0
  };
  return {
    operation: "research_report_example_run",
    example: { ...researchReportCatalogueData.examples[0] },
    rendered_markdown: markdown,
    json_export: {
      schema_version: "automatic_research_report_v1",
      report_contract_version: "general_game_report_v1",
      report_id: reportId,
      research_object: {
        title: "Aster Vale: Signalbound",
        canonical_source: "Fictional official metadata",
        canonical_source_id: "aster-vale-signalbound",
        canonical_url: "https://example.com/games/aster-vale",
        revision: 1,
        research_object_id: objectId
      },
      source_records: [{
        source_id: sourceId,
        research_object_id: objectId,
        research_object_revision: 1,
        source_family: "official_product_page",
        source_type: "fictional product page",
        source_label: "Fictional official overview",
        canonical_url: "https://example.com/games/aster-vale/overview",
        provider_source_id: "overview-1",
        retrieved_at: "2026-08-01T00:00:00Z",
        published_at: "2026-07-01T00:00:00Z",
        language: "en",
        platform: "PC",
        region: "global",
        time_scope: "synthetic fixture",
        attribution: "Fictional checked-in material",
        reuse_note: "For offline contract testing only.",
        content_sha256: "a".repeat(64),
        safe_excerpt: "Synthetic source excerpt for evidence review.",
        validation_outcome: "validated"
      }],
      structured_facts: [{
        fact_type: "game_profile",
        subject: "Aster Vale: Signalbound",
        statement: "The fictional game is presented as cooperative exploration.",
        classification: "observation",
        source_references: [{ source_id: sourceId, locator: "Overview paragraph 1" }],
        conflict_group: "synthetic-positioning",
        limitation: "This observation comes from a fictional checked-in source.",
        fact_id: factId,
        research_object_id: objectId,
        research_object_revision: 1
      }],
      report_claims: [{
        title: "Cooperative exploration anchors the synthetic profile",
        statement: "The checked-in material frames the fictional game around cooperative exploration.",
        classification: "observation",
        fact_ids: [factId],
        importance: "primary",
        claim_id: claimId,
        research_object_id: objectId,
        research_object_revision: 1,
        section_id: "executive_summary"
      }],
      sections: AUTOMATIC_REPORT_SECTION_IDS.map((sectionId, index) => index === 0 ? {
        section_id: sectionId,
        title: "Executive summary",
        status: "available" as const,
        summary: "The synthetic source supports one bounded observation.",
        limitation: null,
        claim_ids: [claimId]
      } : {
        section_id: sectionId,
        title: sectionId.replaceAll("_", " "),
        status: unavailableStatuses[(index - 1) % unavailableStatuses.length],
        summary: null,
        limitation: `Synthetic fixture limitation for ${sectionId}.`,
        claim_ids: []
      }),
      top_finding_claim_ids: [claimId],
      claim_evidence_audit: [{
        claim_id: claimId,
        section_id: "executive_summary",
        resolved_fact_ids: [factId],
        resolved_source_ids: [sourceId]
      }],
      provider_metadata: providerMetadata,
      generated_at: generatedAt,
      markdown
    },
    run_metadata: {
      schema_version: "automatic_research_report_v1",
      report_contract_version: "general_game_report_v1",
      report_id: reportId,
      generated_at: generatedAt,
      provider: providerMetadata.provider,
      provider_mode: providerMetadata.mode,
      extractor_model: providerMetadata.extractor_model,
      extractor_prompt_version: providerMetadata.extractor_prompt_version,
      synthesizer_model: providerMetadata.synthesizer_model,
      synthesizer_prompt_version: providerMetadata.synthesizer_prompt_version,
      provider_call_count: providerMetadata.provider_call_count
    }
  };
}

export const selectedIgdbResearchObject: SelectedAutomaticReportResearchObject = {
  provider: "igdb",
  sourceGameId: 1942,
  title: "Synthetic Quest",
  selectionRevision: 7
};

export function createSelectedIgdbResearchReportRunData(): SelectedIgdbAutomaticResearchReportRunData {
  const example = createAutomaticResearchReportRunData();
  const report = example.json_export;
  const source = report.source_records[0];
  report.research_object = {
    ...report.research_object,
    title: selectedIgdbResearchObject.title,
    canonical_source: "IGDB",
    canonical_source_id: String(selectedIgdbResearchObject.sourceGameId),
    canonical_url: "https://www.igdb.com/games/synthetic-quest",
    revision: selectedIgdbResearchObject.selectionRevision
  };
  report.source_records = [{
    ...source,
    research_object_revision: selectedIgdbResearchObject.selectionRevision,
    source_family: "identity_official_metadata",
    source_type: "igdb_game_profile",
    source_label: "IGDB Synthetic Quest",
    canonical_url: "https://www.igdb.com/games/synthetic-quest",
    provider_source_id: String(selectedIgdbResearchObject.sourceGameId),
    attribution: "IGDB — third-party game database metadata",
    reuse_note: "Not an official developer or publisher statement."
  }];
  report.structured_facts = report.structured_facts.map((fact) => ({
    ...fact,
    subject: selectedIgdbResearchObject.title,
    research_object_revision: selectedIgdbResearchObject.selectionRevision
  }));
  report.report_claims = report.report_claims.map((claim) => ({
    ...claim,
    research_object_revision: selectedIgdbResearchObject.selectionRevision
  }));
  const providerMetadata = {
    provider: "openai" as const,
    mode: "online" as const,
    extractor_model: "bounded-model",
    extractor_prompt_version: "openai-research-fact-extractor-v1",
    synthesizer_model: "bounded-model",
    synthesizer_prompt_version: "openai-research-report-synthesizer-v5",
    provider_call_count: 2
  };
  report.provider_metadata = providerMetadata;
  const markdown = "# Synthetic Quest automatic research report\n\nOne live exact-ID IGDB source.\n";
  report.markdown = markdown;
  return {
    operation: "research_report_igdb_game_profile_run",
    research_source: {
      provider: "igdb",
      source_game_id: selectedIgdbResearchObject.sourceGameId,
      title: selectedIgdbResearchObject.title
    },
    rendered_markdown: markdown,
    json_export: report,
    run_metadata: {
      ...example.run_metadata,
      provider: "openai",
      provider_mode: "online",
      extractor_model: providerMetadata.extractor_model,
      extractor_prompt_version: providerMetadata.extractor_prompt_version,
      synthesizer_model: providerMetadata.synthesizer_model,
      synthesizer_prompt_version: providerMetadata.synthesizer_prompt_version,
      provider_call_count: 2
    }
  };
}

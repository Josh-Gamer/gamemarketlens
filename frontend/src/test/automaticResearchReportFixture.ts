import {
  AUTOMATIC_REPORT_SECTION_IDS,
  type AutomaticResearchReportRunData,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbAutomaticResearchReportRunData,
  type SelectedWikidataAutomaticReportResearchObject,
  type SelectedWikidataAutomaticResearchReportRunData,
  type SelectedIgdbWikidataAutomaticReportResearchObject,
  type SelectedIgdbWikidataAutomaticResearchReportRunData,
  type SelectedIgdbSteamAutomaticReportResearchObject,
  type SelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  type SelectedIgdbSteamAutomaticResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackResearchReportRunData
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
    },
    history_capture: "not_configured"
  };
}

export const selectedWikidataResearchObject: SelectedWikidataAutomaticReportResearchObject = {
  wikidataQid: "Q42",
  selectedTitle: "Synthetic Adventure",
  selectedMatchId: "gim-0123456789ab",
  aggregationRevision: "agr-0123456789ab",
  selectionRevision: 3,
  requestedLanguage: "en"
};

export function createSelectedWikidataResearchReportRunData(): SelectedWikidataAutomaticResearchReportRunData {
  const selected = createSelectedIgdbResearchReportRunData();
  const report = selected.json_export;
  report.research_object = {
    ...report.research_object,
    title: "Synthetic Quest",
    canonical_source: "Wikidata",
    canonical_source_id: selectedWikidataResearchObject.wikidataQid,
    canonical_url: "https://www.wikidata.org/wiki/Q42",
    revision: selectedWikidataResearchObject.selectionRevision
  };
  report.source_records[0] = {
    ...report.source_records[0],
    research_object_revision: selectedWikidataResearchObject.selectionRevision,
    source_type: "wikidata_game_profile",
    source_label: "Wikidata Synthetic Quest",
    canonical_url: "https://www.wikidata.org/wiki/Q42",
    provider_source_id: selectedWikidataResearchObject.wikidataQid,
    attribution: "Wikidata — community-maintained structured data (CC0)",
    reuse_note: "One-source exact-QID profile scope."
  };
  report.structured_facts = report.structured_facts.map((fact) => ({
    ...fact,
    subject: "Synthetic Quest",
    research_object_revision: selectedWikidataResearchObject.selectionRevision
  }));
  report.report_claims = report.report_claims.map((claim) => ({
    ...claim,
    research_object_revision: selectedWikidataResearchObject.selectionRevision
  }));
  report.provider_metadata.extractor_prompt_version =
    "openai-research-selected-wikidata-profile-fact-extractor-v1";
  const markdown = "# Synthetic Quest Wikidata-only automatic research report\n";
  report.markdown = markdown;
  return {
    operation: "research_report_wikidata_game_profile_run",
    research_source: {
      provider: "wikidata",
      wikidata_qid: selectedWikidataResearchObject.wikidataQid,
      title: "Synthetic Quest",
      selected_match_id: selectedWikidataResearchObject.selectedMatchId,
      aggregation_revision: selectedWikidataResearchObject.aggregationRevision,
      selection_revision: selectedWikidataResearchObject.selectionRevision
    },
    rendered_markdown: markdown,
    json_export: report,
    run_metadata: {
      ...selected.run_metadata,
      extractor_prompt_version:
        "openai-research-selected-wikidata-profile-fact-extractor-v1"
    },
    history_capture: "not_configured"
  };
}

export const selectedIgdbWikidataResearchObject:
SelectedIgdbWikidataAutomaticReportResearchObject = {
  selectedMatchId: "gim-ce910eef4171",
  selectedTitle: "Synthetic Lantern",
  matchClassification: "strong_match",
  aggregationRevision: "agr-cc47f7c25ddb",
  selectionRevision: 1,
  memberSourceReferences: [
    {
      provider: "wikidata",
      recordId: "pir-66634e9aea43",
      providerRecordId: "Q101",
      selectedRecordTitle: "Synthetic Lantern"
    },
    {
      provider: "igdb",
      recordId: "pir-a1bfa815b160",
      providerRecordId: 101,
      selectedRecordTitle: "Synthetic Lantern"
    }
  ],
  requestedLanguage: "en-US"
};

export function createSelectedIgdbWikidataResearchReportRunData():
SelectedIgdbWikidataAutomaticResearchReportRunData {
  const selected = createSelectedIgdbResearchReportRunData();
  const report = structuredClone(selected.json_export);
  const igdbSourceId = report.source_records[0].source_id;
  const wikidataSourceId = "src-666666666666";
  const conflictGroupId = "cfg-777777777777";
  const objectId = report.research_object.research_object_id;
  report.research_object = {
    ...report.research_object,
    title: selectedIgdbWikidataResearchObject.selectedTitle,
    canonical_source: "Provider-neutral selected game identity",
    canonical_source_id: selectedIgdbWikidataResearchObject.selectedMatchId,
    canonical_url: "https://www.wikidata.org/wiki/Q101",
    revision: selectedIgdbWikidataResearchObject.selectionRevision
  };
  const igdbSource = {
    ...report.source_records[0],
    research_object_id: objectId,
    research_object_revision: selectedIgdbWikidataResearchObject.selectionRevision,
    source_type: "igdb_game_profile",
    provider_source_id: "101",
    canonical_url: "https://www.igdb.com/games/synthetic-lantern",
    source_label: "IGDB Synthetic Lantern"
  };
  report.source_records = [igdbSource, {
    ...igdbSource,
    source_id: wikidataSourceId,
    source_type: "wikidata_game_profile",
    source_label: "Wikidata Synthetic Lantern",
    canonical_url: "https://www.wikidata.org/wiki/Q101",
    provider_source_id: "Q101",
    attribution: "Wikidata — community-maintained structured data (CC0)",
    content_sha256: "b".repeat(64)
  }];
  report.structured_facts[0] = {
    ...report.structured_facts[0],
    subject: selectedIgdbWikidataResearchObject.selectedTitle,
    statement: "IGDB records the release date as 2023-01-01.",
    source_references: [{
      source_id: igdbSourceId,
      locator: "json:igdb_game_profile_source_v1#/first_release_date"
    }],
    conflict_group: conflictGroupId,
    research_object_id: objectId,
    research_object_revision: selectedIgdbWikidataResearchObject.selectionRevision
  };
  report.structured_facts.push({
    ...report.structured_facts[0],
    fact_id: "fact-777777777777",
    statement: "Wikidata records the release date as 2024-01-01.",
    source_references: [{
      source_id: wikidataSourceId,
      locator: "json:wikidata_game_profile_source_v1#/publication_dates"
    }]
  });
  report.report_claims = report.report_claims.map((claim) => ({
    ...claim,
    research_object_id: objectId,
    research_object_revision: selectedIgdbWikidataResearchObject.selectionRevision
  }));
  report.claim_evidence_audit[0] = {
    ...report.claim_evidence_audit[0],
    resolved_source_ids: [igdbSourceId]
  };
  report.provider_metadata = {
    ...report.provider_metadata,
    extractor_prompt_version:
      "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1",
    provider_call_count: 2
  };
  const reportMarkdown = "# Synthetic Lantern combined automatic research report\n";
  const outerMarkdown = [
    "## Source coverage",
    "",
    "IGDB and Wikidata collected.",
    "",
    "## Unresolved source differences",
    "",
    "Release date differs.",
    "",
    reportMarkdown
  ].join("\n");
  report.markdown = reportMarkdown;
  const runMetadata = {
    ...selected.run_metadata,
    extractor_prompt_version:
      "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1",
    provider_call_count: 2
  };
  return {
    operation: "research_report_igdb_wikidata_game_profile_run",
    rendered_markdown: outerMarkdown,
    json_export: {
      schema_version: "selected_igdb_wikidata_research_report_v1",
      selection_binding: {
        binding_mode: "stateless_self_consistency_and_fresh_source_revalidation",
        selected_match_id: selectedIgdbWikidataResearchObject.selectedMatchId,
        selected_title: selectedIgdbWikidataResearchObject.selectedTitle,
        match_classification: selectedIgdbWikidataResearchObject.matchClassification,
        aggregation_revision: selectedIgdbWikidataResearchObject.aggregationRevision,
        selection_revision: selectedIgdbWikidataResearchObject.selectionRevision,
        source_revalidation_status: [
          { provider: "igdb", status: "revalidated", source_error_code: null },
          { provider: "wikidata", status: "revalidated", source_error_code: null }
        ],
        fresh_cross_source_relation: "revalidated",
        historical_aggregation_revalidated: false
      },
      source_coverage: {
        requested_source_count: 2,
        collected_source_count: 2,
        publication_mode: "combined",
        independent_triangulation: false,
        sources: [
          {
            provider: "igdb",
            status: "collected",
            source_id: igdbSourceId,
            source_error_code: null,
            explanation: "Fresh exact-ID IGDB profile collected."
          },
          {
            provider: "wikidata",
            status: "collected",
            source_id: wikidataSourceId,
            source_error_code: null,
            explanation: "Fresh exact-QID Wikidata profile collected."
          }
        ],
        limitation_codes: []
      },
      conflict_groups: [{
        conflict_group_id: conflictGroupId,
        comparison_field: "release_date",
        status: "unresolved_difference",
        observations: [
          {
            provider: "igdb",
            source_id: igdbSourceId,
            locator: "json:igdb_game_profile_source_v1#/first_release_date",
            canonical_values: ["2023-01-01"],
            language: null,
            precision: [11]
          },
          {
            provider: "wikidata",
            source_id: wikidataSourceId,
            locator: "json:wikidata_game_profile_source_v1#/publication_dates",
            canonical_values: ["2024-01-01"],
            language: null,
            precision: [11]
          }
        ]
      }],
      report,
      markdown: outerMarkdown
    },
    run_metadata: runMetadata,
    history_capture: "not_configured"
  };
}
export const selectedIgdbSteamResearchObject: SelectedIgdbSteamAutomaticReportResearchObject = {
  igdbId: selectedIgdbResearchObject.sourceGameId,
  selectedTitle: selectedIgdbResearchObject.title,
  steamAppId: 1145360,
  steamExpectedTitle: selectedIgdbResearchObject.title,
  researchObjectRevision: 9
};

export function createSelectedIgdbSteamResearchReportRunData(): SelectedIgdbSteamAutomaticResearchReportRunData {
  const selected = createSelectedIgdbResearchReportRunData();
  const report = selected.json_export;
  const igdbSource = report.source_records[0];
  const steamSourceId = "src-666666666666";
  report.research_object.revision = selectedIgdbSteamResearchObject.researchObjectRevision;
  report.source_records = [
    {
      ...igdbSource,
      research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision
    },
    {
      ...igdbSource,
      source_id: steamSourceId,
      research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision,
      source_family: "official_product_page",
      source_type: "steam_store_app_page",
      source_label: "Steam Store product page — Synthetic Quest",
      canonical_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
      provider_source_id: "1145360",
      language: "en-US",
      attribution: "Steam Store — Valve-hosted product page.",
      reuse_note: "Marketing material; not independent verification.",
      content_sha256: "b".repeat(64),
      safe_excerpt: "Bounded official product description…"
    }
  ];
  report.structured_facts = report.structured_facts.map((fact) => ({
    ...fact,
    research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision
  }));
  report.report_claims = report.report_claims.map((claim) => ({
    ...claim,
    research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision
  }));
  report.structured_facts.push({
    ...report.structured_facts[0],
    fact_id: "fact-777777777777",
    fact_type: "product_positioning",
    subject: "Synthetic Quest Store positioning",
    statement: "The bounded Store copy presents a synthetic product position.",
    classification: "quotation_summary",
    source_references: [{
      source_id: steamSourceId,
      locator: "json:steam_store_product_page_v1#/short_description"
    }],
    conflict_group: null,
    research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision
  });
  const steamFactId = "fact-777777777777";
  const steamClaimId = "claim-888888888888";
  report.report_claims.push({
    ...report.report_claims[0],
    claim_id: steamClaimId,
    title: "The Store copy presents a synthetic product position",
    statement: "The bounded Store copy presents a synthetic product position.",
    classification: "quotation_summary",
    fact_ids: [steamFactId],
    importance: "supporting",
    section_id: "product_positioning"
  });
  const productSection = report.sections.find((section) =>
    section.section_id === "product_positioning"
  );
  if (!productSection) throw new Error("Missing product-positioning fixture section.");
  productSection.status = "available";
  productSection.summary = "The Store source supports one bounded positioning claim.";
  productSection.limitation = null;
  productSection.claim_ids = [steamClaimId];
  report.claim_evidence_audit.push({
    claim_id: steamClaimId,
    section_id: "product_positioning",
    resolved_fact_ids: [steamFactId],
    resolved_source_ids: [steamSourceId]
  });
  const markdown = "# Synthetic Quest automatic research report\n\nLimited multi-source research report\n";
  report.markdown = markdown;
  return {
    operation: "research_report_igdb_steam_store_profile_run",
    research_sources: {
      igdb_game_profile: {
        provider: "igdb",
        source_game_id: selectedIgdbSteamResearchObject.igdbId,
        title: selectedIgdbSteamResearchObject.selectedTitle
      },
      steam_store_product_page: {
        provider: "steam_store",
        steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
        title: selectedIgdbSteamResearchObject.steamExpectedTitle,
        canonical_url: report.source_records[1].canonical_url
      }
    },
    coverage: {
      report_label: "Limited multi-source research report",
      source_count: 2,
      collected_dimensions: [
        "identity_and_profile_metadata",
        "official_product_description"
      ],
      not_collected_dimensions: [
        "player_feedback",
        "competitor_context",
        "recent_official_developments",
        "commercial_market_context"
      ],
      independent_triangulation: false
    },
    rendered_markdown: markdown,
    json_export: report,
    run_metadata: {
      ...selected.run_metadata,
      provider_call_count: 2
    },
    history_capture: "not_configured"
  };
}

export function createSelectedIgdbSteamBrowserResearchReportRunData(): SelectedIgdbSteamBrowserAutomaticResearchReportRunData {
  const direct = createSelectedIgdbSteamResearchReportRunData();
  direct.json_export.source_records[1].attribution =
    "Steam Store page supplied through an explicit WebExtension action.";
  direct.json_export.source_records[1].reuse_note =
    "The user manually completed provider access outside GMI; the backend did not fetch or automate the accepted page; no Cookie, session, account, or payment state was imported; the raw capsule was not retained; technical success is not provider permission, truth, credibility, freshness, representativeness, usefulness, or provider-wide support.";
  return {
    operation: "research_report_igdb_steam_store_browser_page_run",
    research_sources: direct.research_sources,
    coverage: direct.coverage,
    source_handoff: {
      method: "webextension_active_tab",
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      explicit_user_action: "send_current_steam_page",
      user_completion_attestation: "manual_provider_access_outside_gmi",
      backend_fetched_accepted_page: false,
      challenge_automation_performed: false,
      cookie_or_account_state_imported: false,
      raw_capture_retained: false
    },
    rendered_markdown: direct.rendered_markdown,
    json_export: direct.json_export,
    run_metadata: direct.run_metadata,
    history_capture: "not_configured"
  };
}

export function createSelectedIgdbSteamPlayerFeedbackResearchReportRunData(): SelectedIgdbSteamPlayerFeedbackResearchReportRunData {
  const base = createSelectedIgdbSteamResearchReportRunData();
  const report = structuredClone(base.json_export);
  const reviewTypes = [
    "steam_user_reviews_recent_english_positive",
    "steam_user_reviews_recent_english_negative",
    "steam_user_reviews_recent_simplified_chinese_positive",
    "steam_user_reviews_recent_simplified_chinese_negative"
  ] as const;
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
  const stratum = (sourceType: string, polarity: "positive" | "negative") => ({
    source_type: sourceType,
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
  return {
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
        "identity_and_profile_metadata",
        "official_product_description",
        "player_feedback_english",
        "player_feedback_simplified_chinese"
      ],
      not_collected_dimensions: [
        "competitor_context",
        "recent_official_developments",
        "commercial_market_context"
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
            language_code: "english",
            display_language: "English",
            status: "collected",
            strata: [
              stratum(reviewTypes[0], "positive"),
              stratum(reviewTypes[1], "negative")
            ]
          },
          {
            language_code: "schinese",
            display_language: "Simplified Chinese",
            status: "collected",
            strata: [
              stratum(reviewTypes[2], "positive"),
              stratum(reviewTypes[3], "negative")
            ]
          }
        ]
      }
    },
    rendered_markdown: report.markdown,
    json_export: report,
    run_metadata: structuredClone(base.run_metadata),
    history_capture: "not_configured"
  };
}

export function createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(): SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData {
  const direct = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
  direct.json_export.source_records[1].attribution =
    "Steam Store page supplied through an explicit WebExtension action.";
  return {
    operation: "research_report_igdb_steam_store_player_feedback_browser_page_run",
    research_sources: direct.research_sources,
    coverage: direct.coverage,
    source_handoff: {
      method: "webextension_active_tab",
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      explicit_user_action: "send_current_steam_page",
      user_completion_attestation: "manual_provider_access_outside_gmi",
      backend_fetched_accepted_page: false,
      challenge_automation_performed: false,
      cookie_or_account_state_imported: false,
      raw_capture_retained: false
    },
    rendered_markdown: direct.rendered_markdown,
    json_export: direct.json_export,
    run_metadata: direct.run_metadata,
    history_capture: "not_configured"
  };
}

import {
  type AutomaticReportHistoryListData,
  type AutomaticReportHistoryMetadata,
  type AutomaticReportHistoryReadData,
  type AutomaticReportSafeOperationMetadata,
  type AutomaticReportHistorySummary,
  type AutomaticReportSectionStatusSummary,
  type PublishedAutomaticReportJson,
  publishedAutomaticReportInner
} from "../automaticReportHistory";
import {
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData,
  createSelectedWikidataResearchReportRunData
} from "./automaticResearchReportFixture";

function sectionStatuses(
  report: ReturnType<typeof publishedAutomaticReportInner>
): AutomaticReportSectionStatusSummary {
  const values: AutomaticReportSectionStatusSummary = {
    available: 0,
    insufficient_evidence: 0,
    not_collected: 0,
    source_unavailable: 0,
    conflicting_sources: 0
  };
  for (const section of report.sections) values[section.status] += 1;
  return values;
}

function summary(
  published: PublishedAutomaticReportJson,
  family: AutomaticReportHistorySummary["report_family"],
  operation: AutomaticReportHistorySummary["generation_operation"],
  savedAt: string
): AutomaticReportHistorySummary {
  const report = publishedAutomaticReportInner(published);
  return {
    report_id: report.report_id,
    generation_operation: operation,
    report_family: family,
    saved_at: savedAt,
    generated_at: report.generated_at,
    research_object: {
      research_object_id: report.research_object.research_object_id,
      title: report.research_object.title
    },
    lineage: {
      root_report_id: report.report_id,
      parent_report_id: null,
      generation_number: 0
    }
  };
}

function baseMetadata(
  published: PublishedAutomaticReportJson,
  history: AutomaticReportHistorySummary
): Omit<AutomaticReportHistoryMetadata, "operation_metadata"> {
  const report = publishedAutomaticReportInner(published);
  return {
    public_schema_version: report.schema_version,
    report_contract_version: report.report_contract_version,
    outer_schema_version: published.schema_version ===
      "selected_igdb_wikidata_research_report_v1"
      ? published.schema_version : null,
    sources: report.source_records.map((source) => ({
      source_id: source.source_id,
      source_family: source.source_family,
      source_type: source.source_type,
      provider_source_id: source.provider_source_id,
      language: source.language,
      platform: source.platform,
      region: source.region
    })),
    section_statuses: sectionStatuses(report),
    provider: { ...report.provider_metadata },
    lineage: {
      refinement_kind: "initial",
      refinement_note: null,
      ...history.lineage
    },
    retention: {
      policy: "global_latest_five",
      limit: 5,
      automatic_ttl: false,
      application_layer_encryption: false,
      secure_erase_guaranteed: false,
      deletion_mode: "best_effort_filesystem_delete"
    }
  };
}

function ordinaryHistoryReadData(
  published: Exclude<PublishedAutomaticReportJson, {
    schema_version: "selected_igdb_wikidata_research_report_v1" | "selected_igdb_itad_price_snapshot_v1" |
      "selected_igdb_opencritic_critic_evidence_v1";
  }>,
  family: AutomaticReportHistorySummary["report_family"],
  operation: AutomaticReportHistorySummary["generation_operation"],
  operationMetadata: AutomaticReportSafeOperationMetadata,
  savedAt: string,
  reportId: string
): AutomaticReportHistoryReadData {
  published.report_id = reportId;
  const history = summary(published, family, operation, savedAt);
  return {
    operation: "research_report_history_read",
    history,
    rendered_markdown: published.markdown,
    json_export: published,
    metadata: {
      ...baseMetadata(published, history),
      operation_metadata: operationMetadata
    },
    regeneration_eligibility: {
      status: "available",
      execution_kind: operation.includes("browser_page")
        ? "browser_assisted" : "direct"
    },
    cleanup_pending: false
  };
}

export function createIgdbHistoryReadData(
  savedAt = "2026-08-16T03:00:00Z"
): AutomaticReportHistoryReadData {
  const run = createSelectedIgdbResearchReportRunData();
  const published = run.json_export;
  const history = summary(
    published,
    "igdb_game_profile",
    "research_report_igdb_game_profile_run",
    savedAt
  );
  return {
    operation: "research_report_history_read",
    history,
    rendered_markdown: published.markdown,
    json_export: published,
    metadata: {
      ...baseMetadata(published, history),
      operation_metadata: {
        report_family: "igdb_game_profile",
        igdb_source_id: String(run.research_source.source_game_id),
        browser_assisted: false
      }
    },
    regeneration_eligibility: { status: "available", execution_kind: "direct" },
    cleanup_pending: false
  };
}

export function createCombinedHistoryReadData(
  savedAt = "2026-08-16T02:00:00Z"
): AutomaticReportHistoryReadData {
  const run = createSelectedIgdbWikidataResearchReportRunData();
  const published = run.json_export;
  published.report.report_id = "report-222222222222";
  const history = summary(
    published,
    "igdb_wikidata_game_profile",
    "research_report_igdb_wikidata_game_profile_run",
    savedAt
  );
  const igdb = published.report.source_records.find((source) =>
    source.source_type === "igdb_game_profile")?.provider_source_id ?? null;
  const wikidata = published.report.source_records.find((source) =>
    source.source_type === "wikidata_game_profile")?.provider_source_id ?? null;
  return {
    operation: "research_report_history_read",
    history,
    rendered_markdown: published.markdown,
    json_export: published,
    metadata: {
      ...baseMetadata(published, history),
      operation_metadata: {
        report_family: "igdb_wikidata_game_profile",
        selected_match_id: published.selection_binding.selected_match_id,
        aggregation_revision: published.selection_binding.aggregation_revision,
        selection_revision: published.selection_binding.selection_revision,
        igdb_source_id: igdb,
        wikidata_qid: wikidata,
        requested_source_count: 2,
        collected_source_count: published.source_coverage.collected_source_count,
        publication_mode: published.source_coverage.publication_mode,
        conflict_group_count: published.conflict_groups.length,
        browser_assisted: false
      }
    },
    regeneration_eligibility: { status: "available", execution_kind: "direct" },
    cleanup_pending: false
  };
}

export function createCombinedPartialHistoryReadData(
  provider: "igdb" | "wikidata",
  savedAt = "2026-08-16T01:55:00Z"
): AutomaticReportHistoryReadData {
  const template = createSelectedIgdbWikidataResearchReportRunData().json_export;
  const ordinary = provider === "igdb"
    ? createSelectedIgdbResearchReportRunData().json_export
    : createSelectedWikidataResearchReportRunData().json_export;
  const report = structuredClone(ordinary);
  report.report_id = provider === "igdb"
    ? "report-777777777777" : "report-888888888888";
  report.research_object = structuredClone(template.report.research_object);
  report.source_records = report.source_records.map((source) => ({
    ...source,
    research_object_id: report.research_object.research_object_id,
    research_object_revision: report.research_object.revision
  }));
  report.structured_facts = report.structured_facts.map((fact) => ({
    ...fact,
    conflict_group: null,
    research_object_id: report.research_object.research_object_id,
    research_object_revision: report.research_object.revision
  }));
  report.report_claims = report.report_claims.map((claim) => ({
    ...claim,
    research_object_id: report.research_object.research_object_id,
    research_object_revision: report.research_object.revision
  }));
  report.provider_metadata = structuredClone(template.report.provider_metadata);
  const published = structuredClone(template);
  published.report = report;
  published.conflict_groups = [];
  published.source_coverage.collected_source_count = 1;
  published.source_coverage.publication_mode = provider === "igdb"
    ? "igdb_partial" : "wikidata_partial";
  for (const source of published.source_coverage.sources) {
    if (source.provider === provider) {
      source.status = "collected";
      source.source_id = report.source_records[0].source_id;
      source.source_error_code = null;
      source.explanation = `${provider} was collected for this synthetic partial fixture.`;
    } else {
      source.status = "unavailable";
      source.source_id = null;
      source.source_error_code = "source_upstream";
      source.explanation = `${source.provider} was unavailable for this synthetic partial fixture.`;
    }
  }
  published.markdown = `# Synthetic partial combined publication\n\n${report.markdown}`;
  const history = summary(
    published,
    "igdb_wikidata_game_profile",
    "research_report_igdb_wikidata_game_profile_run",
    savedAt
  );
  const providerSourceId = report.source_records[0].provider_source_id;
  return {
    operation: "research_report_history_read",
    history,
    rendered_markdown: published.markdown,
    json_export: published,
    metadata: {
      ...baseMetadata(published, history),
      operation_metadata: {
        report_family: "igdb_wikidata_game_profile",
        selected_match_id: published.selection_binding.selected_match_id,
        aggregation_revision: published.selection_binding.aggregation_revision,
        selection_revision: published.selection_binding.selection_revision,
        igdb_source_id: provider === "igdb" ? providerSourceId : null,
        wikidata_qid: provider === "wikidata" ? providerSourceId : null,
        requested_source_count: 2,
        collected_source_count: 1,
        publication_mode: published.source_coverage.publication_mode,
        conflict_group_count: 0,
        browser_assisted: false
      }
    },
    regeneration_eligibility: { status: "available", execution_kind: "direct" },
    cleanup_pending: false
  };
}

export function createWikidataHistoryReadData(
  savedAt = "2026-08-16T01:50:00Z"
): AutomaticReportHistoryReadData {
  const run = createSelectedWikidataResearchReportRunData();
  return ordinaryHistoryReadData(
    run.json_export,
    "wikidata_game_profile",
    "research_report_wikidata_game_profile_run",
    {
      report_family: "wikidata_game_profile",
      wikidata_qid: run.research_source.wikidata_qid,
      selected_match_id: run.research_source.selected_match_id,
      aggregation_revision: run.research_source.aggregation_revision,
      selection_revision: run.research_source.selection_revision,
      browser_assisted: false
    },
    savedAt,
    "report-111111111111"
  );
}

function buildSteamHistoryReadData(
  browserAssisted: boolean,
  savedAt: string
): AutomaticReportHistoryReadData {
  const run = browserAssisted
    ? createSelectedIgdbSteamBrowserResearchReportRunData()
    : createSelectedIgdbSteamResearchReportRunData();
  return ordinaryHistoryReadData(
    run.json_export,
    browserAssisted ? "igdb_steam_store_browser_profile" :
      "igdb_steam_store_profile",
    browserAssisted ? "research_report_igdb_steam_store_browser_page_run" :
      "research_report_igdb_steam_store_profile_run",
    {
      report_family: browserAssisted ? "igdb_steam_store_browser_profile" :
        "igdb_steam_store_profile",
      igdb_source_id: String(run.research_sources.igdb_game_profile.source_game_id),
      steam_app_id: run.research_sources.steam_store_product_page.steam_app_id,
      steam_expected_title: run.research_sources.steam_store_product_page.title,
      requested_source_count: 2,
      collected_source_count: 2,
      browser_assisted: browserAssisted
    },
    savedAt,
    browserAssisted ? "report-444444444444" : "report-333333333333"
  );
}

export function createSteamHistoryReadData(
  savedAt = "2026-08-16T01:40:00Z"
): AutomaticReportHistoryReadData {
  return buildSteamHistoryReadData(false, savedAt);
}

export function createSteamBrowserHistoryReadData(
  savedAt = "2026-08-16T01:30:00Z"
): AutomaticReportHistoryReadData {
  return buildSteamHistoryReadData(true, savedAt);
}

function buildPlayerFeedbackHistoryReadData(
  browserAssisted: boolean,
  savedAt: string
): AutomaticReportHistoryReadData {
  const run = browserAssisted
    ? createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData()
    : createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
  const pairs = run.coverage.player_feedback.language_pairs;
  const english = pairs[0].status;
  const simplifiedChinese = pairs[1].status;
  const collectedPairs = Number(english === "collected") +
    Number(simplifiedChinese === "collected");
  return ordinaryHistoryReadData(
    run.json_export,
    browserAssisted ? "igdb_steam_player_feedback_browser" :
      "igdb_steam_player_feedback",
    browserAssisted ?
      "research_report_igdb_steam_store_player_feedback_browser_page_run" :
      "research_report_igdb_steam_store_player_feedback_run",
    {
      report_family: browserAssisted ? "igdb_steam_player_feedback_browser" :
        "igdb_steam_player_feedback",
      igdb_source_id: String(run.research_sources.igdb_game_profile.source_game_id),
      steam_app_id: run.research_sources.steam_store_product_page.steam_app_id,
      steam_expected_title: run.research_sources.steam_store_product_page.title,
      requested_language_pair_count: 2,
      collected_language_pair_count: collectedPairs,
      collected_source_count: run.coverage.source_count as 2 | 4 | 6,
      english_status: english,
      simplified_chinese_status: simplifiedChinese,
      browser_assisted: browserAssisted
    },
    savedAt,
    browserAssisted ? "report-666666666666" : "report-555555555555"
  );
}

export function createPlayerFeedbackHistoryReadData(
  savedAt = "2026-08-16T01:20:00Z"
): AutomaticReportHistoryReadData {
  return buildPlayerFeedbackHistoryReadData(false, savedAt);
}

export function createPlayerFeedbackBrowserHistoryReadData(
  savedAt = "2026-08-16T01:10:00Z"
): AutomaticReportHistoryReadData {
  return buildPlayerFeedbackHistoryReadData(true, savedAt);
}

export function createHistoryListData(
  details: AutomaticReportHistoryReadData[] = [
    createIgdbHistoryReadData(),
    createCombinedHistoryReadData()
  ]
): AutomaticReportHistoryListData {
  return {
    operation: "research_report_history_list",
    reports: details.map((detail) => structuredClone(detail.history)),
    retention: {
      policy: "global_latest_five",
      limit: 5,
      active_count: details.length
    },
    cleanup_pending: false
  };
}

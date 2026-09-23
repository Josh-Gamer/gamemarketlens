import { describe, expect, it } from "vitest";

import {
  AUTOMATIC_REPORT_OPERATION_FAMILY,
  isAutomaticReportHistoryDeleteData,
  isAutomaticReportHistoryListData,
  isAutomaticReportHistoryReadData
} from "./automaticReportHistory";
import {
  isAutomaticResearchReportExport,
  isSelectedIgdbWikidataResearchReportJsonExport
} from "./automaticResearchReport";
import {
  createCombinedHistoryReadData,
  createCombinedPartialHistoryReadData,
  createHistoryListData,
  createIgdbHistoryReadData,
  createPlayerFeedbackBrowserHistoryReadData,
  createPlayerFeedbackHistoryReadData,
  createSteamBrowserHistoryReadData,
  createSteamHistoryReadData,
  createWikidataHistoryReadData
} from "./test/automaticReportHistoryFixture";

describe("automatic-report history public guards", () => {
  it("freezes the exact generation-operation to report-family mapping", () => {
    expect(AUTOMATIC_REPORT_OPERATION_FAMILY).toEqual({
      research_report_igdb_game_profile_run: "igdb_game_profile",
      research_report_wikidata_game_profile_run: "wikidata_game_profile",
      research_report_igdb_wikidata_game_profile_run: "igdb_wikidata_game_profile",
      research_report_igdb_steam_store_profile_run: "igdb_steam_store_profile",
      research_report_igdb_steam_store_browser_page_run:
        "igdb_steam_store_browser_profile",
      research_report_igdb_steam_store_player_feedback_run:
        "igdb_steam_player_feedback",
      research_report_igdb_steam_store_player_feedback_browser_page_run:
        "igdb_steam_player_feedback_browser",
      research_report_igdb_itad_price_snapshot_run: "igdb_itad_price_snapshot",
      research_report_igdb_opencritic_critic_evidence_run: "igdb_opencritic_critic_evidence"
    });
  });
  it("accepts exact empty, one-report, and five-report list responses", () => {
    expect(isAutomaticReportHistoryListData(createHistoryListData([]))).toBe(true);
    expect(isAutomaticReportHistoryListData(createHistoryListData([
      createIgdbHistoryReadData()
    ]))).toBe(true);
    const reports = Array.from({ length: 5 }, (_, index) => {
      const detail = createIgdbHistoryReadData(`2026-08-16T0${5 - index}:00:00Z`);
      detail.history.report_id = `report-${String(index + 1).padStart(12, "0")}`;
      detail.history.lineage.root_report_id = detail.history.report_id;
      return detail;
    });
    expect(isAutomaticReportHistoryListData(createHistoryListData(reports))).toBe(true);
  });

  it("rejects list overflow, duplicate IDs, wrong order, wrong tie order, and active-count mismatch", () => {
    const six = Array.from({ length: 6 }, (_, index) => {
      const detail = createIgdbHistoryReadData(`2026-08-16T0${6 - index}:00:00Z`);
      detail.history.report_id = `report-${String(index + 1).padStart(12, "0")}`;
      detail.history.lineage.root_report_id = detail.history.report_id;
      return detail;
    });
    expect(isAutomaticReportHistoryListData(createHistoryListData(six))).toBe(false);
    const duplicate = createHistoryListData();
    duplicate.reports[1].report_id = duplicate.reports[0].report_id;
    duplicate.reports[1].lineage.root_report_id = duplicate.reports[1].report_id;
    expect(isAutomaticReportHistoryListData(duplicate)).toBe(false);
    const wrongOrder = createHistoryListData();
    wrongOrder.reports.reverse();
    expect(isAutomaticReportHistoryListData(wrongOrder)).toBe(false);
    const wrongTie = createHistoryListData();
    wrongTie.reports[1].saved_at = wrongTie.reports[0].saved_at;
    wrongTie.reports[0].report_id = "report-ffffffffffff";
    wrongTie.reports[0].lineage.root_report_id = wrongTie.reports[0].report_id;
    wrongTie.reports[1].report_id = "report-000000000001";
    wrongTie.reports[1].lineage.root_report_id = wrongTie.reports[1].report_id;
    expect(isAutomaticReportHistoryListData(wrongTie)).toBe(false);
    const mixedPrecision = createHistoryListData();
    mixedPrecision.reports[0].saved_at = "2026-08-16T03:00:00.1Z";
    mixedPrecision.reports[1].saved_at = "2026-08-16T03:00:00Z";
    expect(isAutomaticReportHistoryListData(mixedPrecision)).toBe(true);
    mixedPrecision.reports.reverse();
    expect(isAutomaticReportHistoryListData(mixedPrecision)).toBe(false);
    const count = createHistoryListData();
    count.retention.active_count = 1;
    expect(isAutomaticReportHistoryListData(count)).toBe(false);
  });

  it("rejects invalid list timestamps, operation-family mismatches, malformed lineage, and exact-key drift", () => {
    const timestamp = createHistoryListData();
    timestamp.reports[0].saved_at = "2026-02-30T03:00:00Z";
    expect(isAutomaticReportHistoryListData(timestamp)).toBe(false);
    const mapping = createHistoryListData();
    mapping.reports[0].report_family = "wikidata_game_profile";
    expect(isAutomaticReportHistoryListData(mapping)).toBe(false);
    const lineage = createHistoryListData();
    lineage.reports[0].lineage.generation_number = 1;
    expect(isAutomaticReportHistoryListData(lineage)).toBe(false);
    const extra = structuredClone(createHistoryListData()) as unknown as Record<string, unknown>;
    extra.unknown = true;
    expect(isAutomaticReportHistoryListData(extra)).toBe(false);
    const missing = structuredClone(createHistoryListData()) as unknown as Record<string, unknown>;
    delete missing.cleanup_pending;
    expect(isAutomaticReportHistoryListData(missing)).toBe(false);
  });

  it("accepts every exact ordinary operation family and the combined wrapper", () => {
    const details = {
      igdb: createIgdbHistoryReadData(),
      wikidata: createWikidataHistoryReadData(),
      combined: createCombinedHistoryReadData(),
      igdb_partial: createCombinedPartialHistoryReadData("igdb"),
      wikidata_partial: createCombinedPartialHistoryReadData("wikidata"),
      steam: createSteamHistoryReadData(),
      steam_browser: createSteamBrowserHistoryReadData(),
      player_feedback: createPlayerFeedbackHistoryReadData(),
      player_feedback_browser: createPlayerFeedbackBrowserHistoryReadData()
    };
    for (const provider of ["igdb", "wikidata"] as const) {
      const partial = details[`${provider}_partial`];
      if (partial.json_export.schema_version !==
          "selected_igdb_wikidata_research_report_v1") throw new Error("Expected outer wrapper.");
      expect(isAutomaticResearchReportExport(partial.json_export.report),
        `${provider} partial inner`).toBe(true);
      expect(isSelectedIgdbWikidataResearchReportJsonExport(partial.json_export),
        `${provider} partial outer`).toBe(true);
    }
    for (const [family, detail] of Object.entries(details)) {
      expect(isAutomaticReportHistoryReadData(detail), family).toBe(true);
    }
  });

  it("binds regeneration eligibility to cleanup state and execution kind", () => {
    const directMismatch = createIgdbHistoryReadData();
    directMismatch.regeneration_eligibility.execution_kind = "browser_assisted";
    expect(isAutomaticReportHistoryReadData(directMismatch)).toBe(false);

    const browserMismatch = createSteamBrowserHistoryReadData();
    browserMismatch.regeneration_eligibility.execution_kind = "direct";
    expect(isAutomaticReportHistoryReadData(browserMismatch)).toBe(false);

    const legacy = createIgdbHistoryReadData();
    legacy.regeneration_eligibility = {
      status: "legacy_unavailable",
      execution_kind: null
    };
    expect(isAutomaticReportHistoryReadData(legacy)).toBe(true);

    const cleanup = createIgdbHistoryReadData();
    cleanup.cleanup_pending = true;
    cleanup.regeneration_eligibility = {
      status: "cleanup_pending",
      execution_kind: null
    };
    expect(isAutomaticReportHistoryReadData(cleanup)).toBe(true);
  });

  it("rejects Markdown, outer/inner, report identity, provider, source, status, metadata, lineage, and retention mismatches", () => {
    const cases: Array<() => unknown> = [
      () => {
        const value = createIgdbHistoryReadData();
        value.rendered_markdown = `${value.rendered_markdown}changed\n`;
        return value;
      },
      () => {
        const value = createCombinedHistoryReadData();
        value.json_export.markdown = `${value.json_export.markdown}changed\n`;
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.history.report_id = "report-ffffffffffff";
        value.history.lineage.root_report_id = value.history.report_id;
        value.metadata.lineage.root_report_id = value.history.report_id;
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.history.research_object.title = "Wrong title";
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.history.generated_at = "2026-08-16T00:00:00Z";
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.history.research_object.research_object_id = "game-ffffffffffff";
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.metadata.provider.extractor_model = "wrong";
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.metadata.sources[0].source_id = "src-ffffffffffff";
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.metadata.section_statuses.available += 1;
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        if ("igdb_source_id" in value.metadata.operation_metadata) {
          value.metadata.operation_metadata.igdb_source_id = "999999";
        }
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.metadata.lineage.generation_number = 1;
        return value;
      },
      () => {
        const value = createIgdbHistoryReadData();
        value.metadata.retention.limit = 4 as 5;
        return value;
      },
      () => {
        const value = createCombinedHistoryReadData();
        if (value.json_export.schema_version ===
            "selected_igdb_wikidata_research_report_v1") {
          value.json_export.selection_binding.selected_title = "Wrong selected title";
        }
        return value;
      },
      () => {
        const value = createCombinedHistoryReadData();
        if (value.json_export.schema_version ===
            "selected_igdb_wikidata_research_report_v1") {
          value.json_export.source_coverage.collected_source_count = 1;
        }
        return value;
      },
      () => {
        const value = createCombinedHistoryReadData();
        if ("conflict_group_count" in value.metadata.operation_metadata) {
          value.metadata.operation_metadata.conflict_group_count += 1;
        }
        return value;
      },
      () => {
        const value = createSteamBrowserHistoryReadData();
        value.metadata.operation_metadata.browser_assisted = false;
        return value;
      },
      () => {
        const value = createPlayerFeedbackHistoryReadData();
        if ("english_status" in value.metadata.operation_metadata) {
          value.metadata.operation_metadata.english_status = "source_unavailable";
        }
        return value;
      }
    ];
    for (const create of cases) expect(isAutomaticReportHistoryReadData(create())).toBe(false);
  });

  it("rejects read exact-key drift and illegal ordinary/combined family wrapping", () => {
    const extra = structuredClone(createIgdbHistoryReadData()) as unknown as Record<string, unknown>;
    extra.unknown = true;
    expect(isAutomaticReportHistoryReadData(extra)).toBe(false);
    const missing = structuredClone(createIgdbHistoryReadData()) as unknown as Record<string, unknown>;
    delete missing.metadata;
    expect(isAutomaticReportHistoryReadData(missing)).toBe(false);
    const wrapped = createCombinedHistoryReadData();
    wrapped.history.report_family = "igdb_game_profile";
    wrapped.history.generation_operation = "research_report_igdb_game_profile_run";
    expect(isAutomaticReportHistoryReadData(wrapped)).toBe(false);
  });

  it("accepts only the exact committed delete response", () => {
    expect(isAutomaticReportHistoryDeleteData({
      operation: "research_report_history_delete",
      report_id: "report-0123456789ab",
      deleted: true,
      cleanup_pending: false
    })).toBe(true);
    expect(isAutomaticReportHistoryDeleteData({
      operation: "research_report_history_delete",
      report_id: "report-0123456789ab",
      deleted: false,
      cleanup_pending: false
    })).toBe(false);
  });

  it("accepts a consistent same-scope rerun lineage without creating it", () => {
    const value = createIgdbHistoryReadData();
    value.history.lineage = {
      root_report_id: "report-aaaaaaaaaaaa",
      parent_report_id: "report-bbbbbbbbbbbb",
      generation_number: 2
    };
    value.metadata.lineage = {
      refinement_kind: "rerun_same_scope",
      refinement_note: "Synthetic saved lineage note.",
      ...value.history.lineage
    };
    expect(isAutomaticReportHistoryReadData(value)).toBe(true);
  });
});

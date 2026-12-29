import type { GameIdentityMatchResolveData } from "../gameIdentityMatches";

// The combined display ranks IGDB 102 first, while the provider returned 101 first.
export function createRankedGameIdentityMatches(): GameIdentityMatchResolveData {
  const data = createGameIdentityMatchResolveData();
  const igdb = data.provider_records[1];
  if (igdb.provider !== "igdb") throw new Error("Invalid fixture.");
  data.provider_statuses[1].record_count = 2;
  data.provider_statuses[1].message = "Igdb returned 2 bounded identity record(s).";
  const display_title = "Synthetic Lantern Two";
  data.provider_records.push({
    ...igdb, display_title, record_id: "pir-a1bfa815b161", source_candidate_id: "idc-000000000102",
    provider_record_id: 102, provider_order: 1, external_identifiers: []
  });
  const first = data.matches[0];
  data.matches.unshift({
    ...first, display_title, match_id: "gim-111111111111", match_classification: "single_source",
    member_record_ids: ["pir-a1bfa815b161"], match_reason_codes: [], match_explanations: [],
    capabilities: {
      ...first.capabilities, source_coverage_available: ["igdb"],
      runtime_report_reason_code: "current_igdb_profile_report_on_primary_route",
      runtime_report_explanation:
        "The exact-ID IGDB profile report is available after explicit IGDB-only selection on the primary Research a game route."
    }
  });
  return data;
}

export function createGameIdentityMatchResolveData(): GameIdentityMatchResolveData {
  return {
    operation: "game_identity_match_resolve",
    request_mode: "name",
    aggregation_revision: "agr-cc47f7c25ddb",
    requested_name: "Synthetic Lantern",
    requested_language: "en-US",
    provider_statuses: [
      {
        provider: "wikidata",
        status: "completed",
        record_count: 1,
        warning_categories: [],
        error_category: null,
        message: "Wikidata returned 1 bounded identity record(s)."
      },
      {
        provider: "igdb",
        status: "completed",
        record_count: 1,
        warning_categories: [],
        error_category: null,
        message: "Igdb returned 1 bounded identity record(s)."
      }
    ],
    provider_records: [
      {
        record_id: "pir-66634e9aea43",
        source_candidate_id: "wdc-000000000101",
        display_title: "Synthetic Lantern",
        aliases: [],
        localized_titles: [],
        entity_url: "https://www.wikidata.org/wiki/Q101",
        description: "video game",
        first_release_year: null,
        developers: [],
        publishers: [],
        platforms: [],
        entity_class: null,
        entity_status: null,
        external_identifiers: [],
        provider_relation_context: {
          version_title: null,
          version_parent: null,
          parent_game: null
        },
        provider_order: 0,
        game_likeness: "likely_game",
        game_likeness_reason_code: "wikidata_high_precision_game_phrase",
        provider: "wikidata",
        provider_record_id: "Q101",
        provenance: {
          provider: "wikidata",
          attribution_source: "Wikidata",
          information_url: "https://www.wikidata.org/",
          entity_url: "https://www.wikidata.org/wiki/Q101",
          license: "CC0",
          projection_mode: "discovery_only"
        }
      },
      {
        record_id: "pir-a1bfa815b160",
        source_candidate_id: "idc-000000000101",
        display_title: "Synthetic Lantern",
        aliases: ["Project Lantern"],
        localized_titles: [],
        entity_url: "https://www.igdb.com/games/synthetic-lantern",
        description: null,
        first_release_year: 2023,
        developers: ["Synthetic Studio"],
        publishers: ["Synthetic Publisher"],
        platforms: ["PC"],
        entity_class: "main/base game",
        entity_status: "released",
        external_identifiers: [{ source: "Wikidata", uid: "Q101", name: null }],
        provider_relation_context: {
          version_title: null,
          version_parent: null,
          parent_game: null
        },
        provider_order: 0,
        game_likeness: "likely_game",
        game_likeness_reason_code: "igdb_games_identity_context",
        provider: "igdb",
        provider_record_id: 101,
        provenance: {
          provider: "igdb",
          attribution_source: "IGDB",
          information_url: "https://www.igdb.com/",
          entity_url: "https://www.igdb.com/games/synthetic-lantern"
        }
      }
    ],
    matches: [{
      match_id: "gim-ce910eef4171",
      display_title: "Synthetic Lantern",
      match_classification: "strong_match",
      presentation_group: "primary",
      member_record_ids: ["pir-66634e9aea43", "pir-a1bfa815b160"],
      game_likeness: "likely_game",
      match_reason_codes: ["exact_shared_wikidata_identifier"],
      match_explanations: [
        "The IGDB record carries the same exact allowlisted Wikidata QID."
      ],
      ambiguity_reason_codes: [],
      ambiguity_notes: [],
      hard_conflict_reason_codes: [],
      relation_notes: [],
      capabilities: {
        identity_selectable: true,
        identity_selectability_reason_code: "deterministic_match_identity_selectable",
        identity_selectability_explanation:
          "This deterministic identity match may be selected explicitly.",
        runtime_report_supported: true,
        runtime_report_reason_code:
          "current_igdb_wikidata_profile_report_on_primary_route",
        runtime_report_explanation:
          "The combined exact-ID IGDB and exact-QID Wikidata profile report is available after explicit combined selection on the primary Research a game route.",
        source_coverage_available: ["wikidata", "igdb"],
        report_generation_ready: false,
        report_generation_reason_code: "explicit_generate_preflight_required",
        report_generation_explanation:
          "An explicit Generate action must complete current provider, source, identity, guard, and binding preflight before report publication."
      }
    }],
    relations: [],
    metadata: {
      aggregation_mode: "deterministic_only",
      agent_call_count: 0,
      report_request_count: 0,
      report_generated: false,
      evidence_created: false,
      raw_provider_payload_retained: false,
      persistence: "none",
      provider_order: ["wikidata", "igdb"]
    }
  };
}

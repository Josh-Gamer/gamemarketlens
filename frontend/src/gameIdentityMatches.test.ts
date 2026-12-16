import { describe, expect, it } from "vitest";

import {
  buildSelectedGameIdentity,
  isGameIdentityMatchResolveData,
  validateGameIdentityMatchInput
} from "./gameIdentityMatches";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

describe("provider-neutral game match contract", () => {
  it("reuses name-mode input normalization and omits blank hints", () => {
    expect(validateGameIdentityMatchInput({
      gameName: "  Synthetic Lantern  ",
      language: "EN-us",
      platform: " PC ",
      region: "",
      releaseOrEdition: ""
    })).toEqual({
      request: {
        game_name: "Synthetic Lantern",
        language: "en-US",
        platform: "PC"
      },
      errors: {}
    });
  });

  it("fails invalid bounded input before a request can be created", () => {
    const result = validateGameIdentityMatchInput({
      gameName: "",
      language: "not_a_language",
      platform: "",
      region: "",
      releaseOrEdition: ""
    });
    expect(result.request).toBeNull();
    expect(result.errors.gameName).toBeTruthy();
    expect(result.errors.language).toBeTruthy();
  });

  it("accepts the exact deterministic strong-match response", () => {
    const data = createGameIdentityMatchResolveData();
    expect(isGameIdentityMatchResolveData(data, {
      game_name: "Synthetic Lantern",
      language: "en-US"
    })).toBe(true);
  });

  it("bounds the new IGDB assessment without altering selection or admitting it on Wikidata", () => {
    const data = createGameIdentityMatchResolveData();
    const selection = () => buildSelectedGameIdentity(data, data.matches[0]!, 1);
    const before = selection();
    const assessment = {
      version: "windows-release-v1", verdict: "supported", source: "igdb", overall: null, kind: "Main Game",
      checked: 32, retained: 14, coverage: "limited", windows_full: 2, conflicts: 0
    };
    const [wikidata, igdb] = data.provider_records;
    Object.assign(igdb, { release_assessment: assessment });
    expect(isGameIdentityMatchResolveData(data)).toBe(true);
    expect(selection()).toEqual(before);
    Object.assign(wikidata, { release_assessment: assessment });
    expect(isGameIdentityMatchResolveData(data)).toBe(false);
    Reflect.deleteProperty(wikidata, "release_assessment");
    for (const patch of [
      { version: "v2" }, { extra: true }, { source: "none" }, { source: "official" }, { verdict: "conflict" },
      { kind: "DLC" }, { kind: "Main Game " }, { overall: "Early Access" }, { conflicts: 1 }, { windows_full: 0 },
      { checked: 33 }, { checked: 31.5 }, { windows_full: -1 }, { retained: 33 }, { coverage: "complete" },
      { verdict: "conflict", source: "none", conflicts: 31 }, { verdict: "insufficient", source: "none", conflicts: 1 },
      { verdict: "different-edition", source: "none", kind: "A".repeat(181) },
      { verdict: "different-edition", source: "none", kind: "\u202e" }
    ]) {
      Object.assign(igdb, { release_assessment: { ...assessment, ...patch } });
      expect(isGameIdentityMatchResolveData(data)).toBe(false);
    }
    Object.assign(igdb, { release_assessment: { ...assessment, source: "none", verdict: "conflict", overall: " Released " } });
    expect(isGameIdentityMatchResolveData(data)).toBe(true);
  });

  it("accepts only provenance-backed bounded Wikidata match enrichment", () => {
    const enriched = createGameIdentityMatchResolveData();
    const wikidata = enriched.provider_records[0]!;
    if (wikidata.provider !== "wikidata") throw new Error("Expected Wikidata fixture");
    wikidata.aliases = ["Synthetic Lantern Remake"];
    wikidata.first_release_year = 2023;
    wikidata.entity_class = "video game";
    wikidata.external_identifiers = [{ source: "IGDB", uid: "101", name: null }];
    wikidata.provenance.projection_mode = "bounded_match_enrichment";
    expect(isGameIdentityMatchResolveData(enriched)).toBe(true);

    const unproven = structuredClone(enriched);
    const unprovenWikidata = unproven.provider_records[0]!;
    if (unprovenWikidata.provider !== "wikidata") throw new Error("Expected Wikidata fixture");
    unprovenWikidata.provenance.projection_mode = "discovery_only";
    expect(isGameIdentityMatchResolveData(unproven)).toBe(false);

    const wrongIdentifier = structuredClone(enriched);
    wrongIdentifier.provider_records[0]!.external_identifiers[0]!.source = "Other";
    expect(isGameIdentityMatchResolveData(wrongIdentifier)).toBe(false);

    const wrongWikidataClass = structuredClone(enriched);
    wrongWikidataClass.provider_records[0]!.entity_class = "remake";
    expect(isGameIdentityMatchResolveData(wrongWikidataClass)).toBe(false);

    const wrongIgdbClass = structuredClone(enriched);
    wrongIgdbClass.provider_records[1]!.entity_class = "video game";
    expect(isGameIdentityMatchResolveData(wrongIgdbClass)).toBe(false);
  });

  it("fails closed on widened fields, request mismatch, and capability inflation", () => {
    const widened = { ...createGameIdentityMatchResolveData(), hidden: true };
    expect(isGameIdentityMatchResolveData(widened)).toBe(false);

    const mismatched = createGameIdentityMatchResolveData();
    expect(isGameIdentityMatchResolveData(mismatched, {
      game_name: "Different game",
      language: "en-US"
    })).toBe(false);

    const inflated = createGameIdentityMatchResolveData();
    const match = inflated.matches[0]!;
    inflated.matches[0] = {
      ...match,
      capabilities: {
        ...match.capabilities,
        report_generation_ready: true
      }
    } as unknown as typeof match;
    expect(isGameIdentityMatchResolveData(inflated)).toBe(false);
  });

  it("requires current runtime support for a selectable IGDB-only match", () => {
    const data = createGameIdentityMatchResolveData();
    const igdb = data.provider_records[1]!;
    data.provider_statuses[0] = {
      provider: "wikidata",
      status: "empty",
      record_count: 0,
      warning_categories: [],
      error_category: null,
      message: "Wikidata returned no bounded identity records."
    };
    data.provider_records = [igdb];
    data.matches[0] = {
      ...data.matches[0]!,
      match_classification: "single_source",
      member_record_ids: [igdb.record_id],
      capabilities: {
        ...data.matches[0]!.capabilities,
        runtime_report_supported: true,
        runtime_report_reason_code: "current_igdb_profile_report_on_primary_route",
        runtime_report_explanation:
          "The exact-ID IGDB profile report is available after explicit IGDB-only selection on the primary Research a game route.",
        source_coverage_available: ["igdb"]
      }
    };
    expect(isGameIdentityMatchResolveData(data)).toBe(true);
    data.matches[0]!.capabilities.runtime_report_supported = false;
    expect(isGameIdentityMatchResolveData(data)).toBe(false);
  });

  it("preserves repeated-hyphen IGDB links through aggregate validation", () => {
    const data = createGameIdentityMatchResolveData();
    const record = data.provider_records.find(item => item.provider === "igdb")!;
    const url = "https://www.igdb.com/games/synthetic-lantern--1";
    record.entity_url = url;
    record.provenance.entity_url = url;
    expect(isGameIdentityMatchResolveData(data)).toBe(true);
    expect(buildSelectedGameIdentity(data, data.matches[0]!, 1).igdbId).toBe(101);
    for (const suffix of ["-bad", "bad-", "bad/path", "bad%2fpath", "bad?x=1", "a".repeat(201)]) {
      record.entity_url = record.provenance.entity_url = "https://www.igdb.com/games/" + suffix;
      expect(isGameIdentityMatchResolveData(data)).toBe(false);
    }
  });

  it("rejects lost records, duplicates, and fabricated relation endpoints", () => {
    const missing = createGameIdentityMatchResolveData();
    missing.provider_records.pop();
    expect(isGameIdentityMatchResolveData(missing)).toBe(false);

    const duplicate = createGameIdentityMatchResolveData();
    duplicate.provider_records.push(structuredClone(duplicate.provider_records[0]!));
    expect(isGameIdentityMatchResolveData(duplicate)).toBe(false);

    const dangling = createGameIdentityMatchResolveData();
    dangling.relations.push({
      source_match_id: dangling.matches[0]!.match_id,
      target_match_id: "gim-000000000000",
      relation_classification: "unresolved_relation",
      reason_codes: ["synthetic_test"],
      explanation: "Synthetic dangling relation."
    });
    expect(isGameIdentityMatchResolveData(dangling)).toBe(false);
  });

  it("rejects malformed IDs, provider order, candidate URLs, missing keys, and double references", () => {
    const malformedId = createGameIdentityMatchResolveData();
    malformedId.matches[0]!.match_id = "gim-not-hex";
    expect(isGameIdentityMatchResolveData(malformedId)).toBe(false);

    const wrongOrder = createGameIdentityMatchResolveData();
    wrongOrder.provider_records.reverse();
    expect(isGameIdentityMatchResolveData(wrongOrder)).toBe(false);

    const alternateUrl = createGameIdentityMatchResolveData();
    alternateUrl.provider_records[1]!.entity_url =
      "https://www.igdb.com/games/Synthetic-Lantern";
    expect(isGameIdentityMatchResolveData(alternateUrl)).toBe(false);

    const missingKey = createGameIdentityMatchResolveData() as unknown as
      Record<string, unknown>;
    delete missingKey.metadata;
    expect(isGameIdentityMatchResolveData(missingKey)).toBe(false);

    const doubled = createGameIdentityMatchResolveData();
    doubled.matches.push({
      ...structuredClone(doubled.matches[0]!),
      match_id: "gim-ffffffffffff"
    });
    expect(isGameIdentityMatchResolveData(doubled)).toBe(false);
  });

  it("builds a volatile selected identity only from a selectable published match", () => {
    const data = createGameIdentityMatchResolveData();
    expect(buildSelectedGameIdentity(data, data.matches[0]!, 3)).toMatchObject({
      selectedMatchId: "gim-ce910eef4171",
      displayTitle: "Synthetic Lantern",
      igdbId: 101,
      wikidataQid: "Q101",
      selectionRevision: 3,
      aggregationRevision: "agr-cc47f7c25ddb",
      explicitUserConfirmation: true
    });

    const unresolved = structuredClone(data.matches[0]!);
    unresolved.capabilities.identity_selectable = false;
    expect(() => buildSelectedGameIdentity(data, unresolved, 4)).toThrow(
      "Only a published selectable match"
    );
  });
});

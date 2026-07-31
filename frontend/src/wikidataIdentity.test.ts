import { describe, expect, it } from "vitest";

import {
  WIKIDATA_ENTITY_CLASS_LABELS,
  isWikidataIdentityResolveData,
  validateWikidataIdentityInput,
  wikidataEntityUrl
} from "./wikidataIdentity";

const request = { game_name: "Synthetic Quest", language: "en" } as const;
const candidate = {
  candidate_id: "wdc-0123456789ab",
  source: "wikidata",
  wikidata_id: "Q777",
  canonical_title: "Synthetic Quest",
  alternative_titles: ["Synthetic Alias"],
  description: "Synthetic description",
  entity_class: "video_game",
  developer_names: ["Synthetic Studio"],
  publisher_names: ["Synthetic Publisher"],
  platforms: ["PC"],
  publication_dates: ["2026-07-31"],
  official_website: "https://example.invalid/game",
  steam_app_ids: ["123456"],
  match_reasons: ["Exact canonical-title match"],
  ambiguity_notes: ["Confirmation required"],
  identity_provenance: {
    provider: "wikidata",
    wikidata_id: "Q777",
    entity_url: "https://www.wikidata.org/wiki/Q777"
  },
  requires_confirmation: true
} as const;
const data = {
  operation: "wikidata_identity_resolve",
  provider: "wikidata",
  request_mode: "name",
  requested_language: "en",
  candidates: [candidate],
  attribution: {
    source: "Wikidata",
    information_url: "https://www.wikidata.org/",
    license: "CC0"
  }
};

describe("Wikidata identity browser contract", () => {
  it("normalizes explicit input and defaults an omitted language to en", () => {
    expect(validateWikidataIdentityInput("  Cafe\u0301 Quest  ", "zh-hans-cn"))
      .toEqual({
        request: { game_name: "Café Quest", language: "zh-Hans-CN" },
        errors: {}
      });
    expect(validateWikidataIdentityInput("Synthetic Quest", "")).toEqual({
      request: { game_name: "Synthetic Quest" },
      errors: {}
    });
  });

  it("rejects unsafe names and malformed language tags before fetch", () => {
    const result = validateWikidataIdentityInput("Unsafe\u0000Quest", "en--US");
    expect(result.request).toBeNull();
    expect(result.errors).toHaveProperty("gameName");
    expect(result.errors).toHaveProperty("language");
  });

  it("accepts the exact bounded response and derives only validated QID URLs", () => {
    expect(isWikidataIdentityResolveData(data, request)).toBe(true);
    expect(wikidataEntityUrl("Q777")).toBe("https://www.wikidata.org/wiki/Q777");
    expect(wikidataEntityUrl("q777")).toBeNull();
    expect(wikidataEntityUrl("Q0")).toBeNull();
    expect(WIKIDATA_ENTITY_CLASS_LABELS.downloadable_content)
      .toBe("Downloadable content");
  });

  it.each([
    ["extra top-level key", { ...data, extra: true }],
    ["IGDB envelope", {
      operation: "game_identity_resolve",
      provider: "igdb",
      request_mode: "name",
      candidates: [],
      attribution: { source: "IGDB", information_url: "https://www.igdb.com/" }
    }],
    ["extra candidate key", {
      ...data,
      candidates: [{ ...candidate, hidden: true }]
    }],
    ["untrusted QID URL", {
      ...data,
      candidates: [{
        ...candidate,
        identity_provenance: {
          ...candidate.identity_provenance,
          entity_url: "https://example.invalid/Q777"
        }
      }]
    }],
    ["unsafe website port", {
      ...data,
      candidates: [{ ...candidate, official_website: "https://example.invalid:444/game" }]
    }],
    ["noncanonical AppID", {
      ...data,
      candidates: [{ ...candidate, steam_app_ids: ["00123456"] }]
    }],
    ["invalid date", {
      ...data,
      candidates: [{ ...candidate, publication_dates: ["2026-02-30"] }]
    }],
    ["wrong requested language", { ...data, requested_language: "fr" }]
  ])("fails closed for %s", (_label, value) => {
    expect(isWikidataIdentityResolveData(value, request)).toBe(false);
  });

  it("rejects duplicate candidate identities", () => {
    expect(isWikidataIdentityResolveData({
      ...data,
      candidates: [candidate, { ...candidate, candidate_id: "wdc-fedcba987654" }]
    }, request)).toBe(false);
  });
});

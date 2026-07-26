import { describe, expect, it } from "vitest";

import { createCompetitorCandidate } from "./manualIntake";
import {
  currentSteamNewsCompetitorLink,
  isSteamNewsCandidateFetchData,
  parseSteamNewsAppIds,
  planSteamNewsCompetitorDraft,
  setSteamNewsReviewState
} from "./steamNewsSourceCandidates";
import type {
  SteamNewsCandidateFetchData,
  SteamNewsSourceCandidate
} from "./types";

const candidate: SteamNewsSourceCandidate = {
  candidate_id: "steam-news-440-1",
  source_contract: "steam_news_candidate_v1",
  source_family: "official_steam_news",
  collection_method: "official_public_api",
  app_id: 440,
  news_gid: "gid-1",
  title: "<script>not executed</script> [b]Patch[/b]",
  source_url: "https://store.steampowered.com/news/app/440/view/1",
  is_external_url: false,
  feed_label: "Community Announcements",
  feed_name: "steam_community_announcements",
  published_at_unix: 1_700_000_000,
  published_at_utc: "2023-11-14T22:13:20Z",
  fetched_at_utc: "2026-07-26T18:00:00Z",
  source_excerpt: "[b]Raw[/b]\n<script>still text</script>",
  tags: ["patchnotes"]
};

function data(
  overrides: Partial<SteamNewsCandidateFetchData> = {}
): SteamNewsCandidateFetchData {
  return {
    operation: "steam_news_candidate_fetch",
    source_contract: "steam_news_candidate_v1",
    requested_app_ids: [440],
    fetched_at_utc: "2026-07-26T18:00:00Z",
    app_results: [{ app_id: 440, candidate_count: 1, candidates: [candidate] }],
    total_candidate_count: 1,
    ...overrides
  };
}

describe("Steam News AppID parser", () => {
  it.each([
    ["440,570", [440, 570]],
    ["440 570\n730", [440, 570, 730]],
    ["00440, 570\t730", [440, 570, 730]],
    ["1, 2, 3, 4, 4294967295", [1, 2, 3, 4, 4_294_967_295]]
  ])("normalizes %j while preserving order", (input, expected) => {
    expect(parseSteamNewsAppIds(input)).toEqual({ success: true, appIds: expected });
  });

  it.each([
    "",
    "   ",
    "440,,570",
    ",440",
    "440,",
    "440, ,570",
    "440,440",
    "0",
    "-1",
    "1.5",
    "1e3",
    "0x1b8",
    "true",
    "4294967296",
    "1 2 3 4 5 6"
  ])("rejects invalid input %j", (input) => {
    expect(parseSteamNewsAppIds(input).success).toBe(false);
  });
});

describe("Steam News exact response guard", () => {
  it("accepts exact ordered groups including valid empty groups", () => {
    const valid = data({
      requested_app_ids: [440, 570],
      app_results: [
        { app_id: 440, candidate_count: 1, candidates: [candidate] },
        { app_id: 570, candidate_count: 0, candidates: [] }
      ]
    });

    expect(isSteamNewsCandidateFetchData(valid)).toBe(true);
  });

  it("accepts original ordinal gaps and rejects reordered or duplicate ordinals", () => {
    const second = { ...candidate, candidate_id: "steam-news-440-2", news_gid: "gid-2" };
    const fourth = { ...candidate, candidate_id: "steam-news-440-4", news_gid: "gid-4" };
    const gapped = data({
      app_results: [{ app_id: 440, candidate_count: 2, candidates: [second, fourth] }],
      total_candidate_count: 2
    });

    expect(isSteamNewsCandidateFetchData(gapped)).toBe(true);
    expect(isSteamNewsCandidateFetchData(data({
      app_results: [{ app_id: 440, candidate_count: 2, candidates: [fourth, second] }],
      total_candidate_count: 2
    }))).toBe(false);
    expect(isSteamNewsCandidateFetchData(data({
      app_results: [{ app_id: 440, candidate_count: 2, candidates: [second, second] }],
      total_candidate_count: 2
    }))).toBe(false);
  });

  it.each([
    { ...data(), hidden: "not allowed" },
    data({ total_candidate_count: 2 }),
    data({ requested_app_ids: [440, 440] }),
    data({ requested_app_ids: [570] }),
    data({ app_results: [{ app_id: 440, candidate_count: 2, candidates: [candidate] }] }),
    data({
      app_results: [{
        app_id: 440,
        candidate_count: 1,
        candidates: [{ ...candidate, author: "not allowed" } as SteamNewsSourceCandidate]
      }]
    }),
    data({
      app_results: [{
        app_id: 440,
        candidate_count: 1,
        candidates: [{ ...candidate, candidate_id: "wrong" }]
      }]
    }),
    data({
      app_results: [{
        app_id: 440,
        candidate_count: 1,
        candidates: [{ ...candidate, fetched_at_utc: "different" }]
      }]
    }),
    data({
      app_results: [{
        app_id: 440,
        candidate_count: 1,
        candidates: [{ ...candidate, source_url: "javascript:alert(1)" }]
      }]
    })
  ])("rejects malformed or widened data", (value) => {
    expect(isSteamNewsCandidateFetchData(value)).toBe(false);
  });
});

describe("Steam News review and competitor draft planning", () => {
  it("changes only the requested source review state", () => {
    const original = { "steam-news-440-1": "candidate" as const };
    const updated = setSteamNewsReviewState(original, "steam-news-440-1", "deferred");

    expect(original).toEqual({ "steam-news-440-1": "candidate" });
    expect(updated).toEqual({ "steam-news-440-1": "deferred" });
  });

  it("prefills only the three approved metadata fields", () => {
    const draft = planSteamNewsCompetitorDraft(candidate, "competitor-7");

    expect(draft).toEqual({
      id: "competitor-7",
      review_state: "candidate",
      name: "",
      genre: "",
      platforms: "",
      positioning: "",
      differentiators: "",
      source_label: "Steam News · AppID 440 · Community Announcements",
      source_url: candidate.source_url,
      source_type: "official Steam news",
      provenance_note: "",
      boundary_reuse_note: "",
      review_note: "",
      decision_reason: ""
    });
    expect(JSON.stringify(draft)).not.toContain(candidate.title);
    expect(JSON.stringify(draft)).not.toContain(candidate.source_excerpt);
    expect(JSON.stringify(draft)).not.toContain(candidate.feed_name);
    expect(JSON.stringify(draft)).not.toContain(candidate.candidate_id);
  });

  it("derives the current authoritative candidate number and unlocks after deletion", () => {
    const first = createCompetitorCandidate("competitor-1");
    const linked = planSteamNewsCompetitorDraft(candidate, "competitor-2");
    const ids = { [candidate.candidate_id]: linked.id };

    expect(currentSteamNewsCompetitorLink(candidate.candidate_id, ids, [first, linked]))
      .toEqual({ competitorId: "competitor-2", candidateNumber: 2 });
    expect(currentSteamNewsCompetitorLink(candidate.candidate_id, ids, [first]))
      .toBeNull();
  });
});

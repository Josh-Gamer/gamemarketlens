import { describe, expect, it, vi } from "vitest";

import {
  fetchSteamNewsCandidates,
  getHealth,
  listExamples,
  resolveGameIdentityMatches,
  resolveGameIdentity,
  resolveWikidataIdentity,
  runExample
} from "./api";
import type { ApiEnvelope, ExamplesData, HealthData } from "./types";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

describe("api client", () => {
  it("preserves data, warnings, and errors separation", async () => {
    const envelope: ApiEnvelope<ExamplesData> = {
      data: { examples: [] },
      warnings: [{ category: "notice", message: "safe warning" }],
      errors: []
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(envelope)));

    await expect(listExamples()).resolves.toEqual(envelope);
  });

  it("posts exact Steam AppIDs and rejects widened source-candidate data", async () => {
    const sourceData = {
      operation: "steam_news_candidate_fetch",
      source_contract: "steam_news_candidate_v1",
      requested_app_ids: [440],
      fetched_at_utc: "2026-07-26T18:00:00Z",
      app_results: [{ app_id: 440, candidate_count: 0, candidates: [] }],
      total_candidate_count: 0
    };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ data: sourceData, warnings: [], errors: [] }))
      .mockResolvedValueOnce(jsonResponse({
        data: { ...sourceData, hidden: "not allowed" },
        warnings: [],
        errors: []
      }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    await expect(fetchSteamNewsCandidates([440], controller.signal)).resolves.toEqual({
      data: sourceData,
      warnings: [],
      errors: []
    });
    const [path, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(path).toBe("/api/source-candidates/steam-news/fetch");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ app_ids: [440] }));
    expect(init.signal).toBe(controller.signal);
    await expect(fetchSteamNewsCandidates([440])).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an unreadable response.",
        field: null
      }]
    });
  });

  it("accepts source_partial with a validated original-ordinal gap", async () => {
    const sourceData = {
      operation: "steam_news_candidate_fetch",
      source_contract: "steam_news_candidate_v1",
      requested_app_ids: [440],
      fetched_at_utc: "2026-07-26T18:00:00Z",
      app_results: [{
        app_id: 440,
        candidate_count: 1,
        candidates: [{
          candidate_id: "steam-news-440-2",
          source_contract: "steam_news_candidate_v1",
          source_family: "official_steam_news",
          collection_method: "official_public_api",
          app_id: 440,
          news_gid: "gid-2",
          title: "Safe title",
          source_url: "https://store.steampowered.com/news/app/440/view/2",
          is_external_url: false,
          feed_label: "Community Announcements",
          feed_name: "steam_community_announcements",
          published_at_unix: 1_700_000_000,
          published_at_utc: "2023-11-14T22:13:20Z",
          fetched_at_utc: "2026-07-26T18:00:00Z",
          source_excerpt: "Projected excerpt",
          tags: []
        }]
      }],
      total_candidate_count: 1
    };
    const warning = {
      category: "source_partial",
      message: "Steam News returned a partial validated result for AppID 440."
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({
      data: sourceData,
      warnings: [warning],
      errors: []
    })));

    await expect(fetchSteamNewsCandidates([440])).resolves.toEqual({
      data: sourceData,
      warnings: [warning],
      errors: []
    });
  });

  it("posts one exact identity request with AbortSignal and keeps safe errors", async () => {
    const envelope = {
      data: null,
      warnings: [],
      errors: [{
        category: "identity_configuration",
        message: "Synthetic safe response.",
        field: null
      }]
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const request = { mode: "igdb_id", igdb_id: 1942 } as const;

    await expect(resolveGameIdentity(request, controller.signal)).resolves.toEqual(envelope);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/game-identities/resolve",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify(request),
        signal: controller.signal
      })
    );
  });

  it("posts one exact Wikidata request and rejects an IGDB envelope", async () => {
    const request = { game_name: "Synthetic Quest", language: "en" } as const;
    const wikidataData = {
      operation: "wikidata_identity_resolve",
      provider: "wikidata",
      request_mode: "name",
      requested_language: "en",
      candidates: [],
      attribution: {
        source: "Wikidata",
        information_url: "https://www.wikidata.org/",
        license: "CC0"
      }
    };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({
        data: wikidataData,
        warnings: [],
        errors: []
      }))
      .mockResolvedValueOnce(jsonResponse({
        data: {
          operation: "game_identity_resolve",
          provider: "igdb",
          request_mode: "name",
          candidates: [],
          attribution: { source: "IGDB", information_url: "https://www.igdb.com/" }
        },
        warnings: [],
        errors: []
      }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    await expect(resolveWikidataIdentity(request, controller.signal)).resolves
      .toEqual({ data: wikidataData, warnings: [], errors: [] });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/game-identities/wikidata/resolve",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify(request),
        signal: controller.signal
      })
    );
    await expect(resolveWikidataIdentity(request)).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an unreadable response.",
        field: null
      }]
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("rejects identity candidate data carried by a non-success response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({
      data: {
        operation: "game_identity_resolve",
        provider: "igdb",
        request_mode: "igdb_id",
        candidates: [],
        attribution: { source: "IGDB", information_url: "https://www.igdb.com/" }
      },
      warnings: [],
      errors: []
    }, 503)));

    const result = await resolveGameIdentity({ mode: "igdb_id", igdb_id: 1942 });

    expect(result.data).toBeNull();
    expect(result.errors).toEqual([{
      category: "invalid_backend_response",
      message: "The local backend returned an unreadable error response.",
      field: null
    }]);
  });

  it("returns safe health network errors when the backend is unavailable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("Traceback C:\\Users\\secret.env"))
    );

    const result = await getHealth();

    expect(result.data).toBeNull();
    expect(result.warnings).toEqual([]);
    expect(result.errors).toEqual([
      {
        category: "network_error",
        message:
          "The local backend is unavailable. Start the local backend and try again.",
        field: null
      }
    ]);
    expect(JSON.stringify(result)).not.toContain("C:\\Users");
    expect(JSON.stringify(result)).not.toContain("secret.env");
  });

  it("returns backend unknown-example envelopes without rewriting them", async () => {
    const envelope = {
      data: null,
      warnings: [],
      errors: [
        {
          category: "unknown_example_id",
          message:
            "Unknown example ID. Available example IDs: hades, trails-first-chapter.",
          field: "example_id"
        }
      ]
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope, 404));
    vi.stubGlobal("fetch", fetchMock);

    await expect(runExample("missing/example")).resolves.toEqual(envelope);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/examples/missing%2Fexample/run",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("returns safe errors for unreadable backend responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("not json", {
          headers: { "Content-Type": "text/plain" },
          status: 500
        })
      )
    );

    const result = await getHealth();
    const expected: ApiEnvelope<HealthData> = {
      data: null,
      warnings: [],
      errors: [
        {
          category: "invalid_backend_response",
          message: "The local backend returned an unreadable error response.",
          field: null
        }
      ]
    };

    expect(result).toEqual(expected);
  });

  it("rethrows a deliberate abort from fetch", async () => {
    const abort = new DOMException("cancelled", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(abort));

    await expect(getHealth()).rejects.toBe(abort);
  });

  it("rethrows a deliberate abort while consuming the response body", async () => {
    const abort = new DOMException("cancelled", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      json: vi.fn().mockRejectedValue(abort)
    }));

    await expect(getHealth()).rejects.toBe(abort);
  });

  it("posts one exact provider-neutral match request and validates the response", async () => {
    const data = createGameIdentityMatchResolveData();
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({
      data,
      warnings: [],
      errors: []
    }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const request = {
      game_name: "Synthetic Lantern",
      language: "en-US",
      platform: "PC"
    };

    await expect(resolveGameIdentityMatches(request, controller.signal)).resolves.toEqual({
      data,
      warnings: [],
      errors: []
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/game-identities/matches/resolve",
      {
        method: "POST",
        headers: { "Accept": "application/json", "Content-Type": "application/json" },
        body: JSON.stringify(request),
        signal: controller.signal
      }
    );
  });

  it("fails closed on widened and oversized identity-match responses", async () => {
    const widened = { ...createGameIdentityMatchResolveData(), hidden: true };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ data: widened, warnings: [], errors: [] }))
      .mockResolvedValueOnce(jsonResponse({
        data: createGameIdentityMatchResolveData(),
        warnings: [],
        errors: [],
        hidden: true
      }))
      .mockResolvedValueOnce(new Response("x".repeat(512 * 1024 + 1), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const request = { game_name: "Synthetic Lantern", language: "en-US" };

    await expect(resolveGameIdentityMatches(request)).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an unreadable identity-match response.",
        field: null
      }]
    });
    await expect(resolveGameIdentityMatches(request)).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an unreadable identity-match response.",
        field: null
      }]
    });
    await expect(resolveGameIdentityMatches(request)).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an oversized identity-match response.",
        field: null
      }]
    });
  });

  it("preserves safe terminal provider failures and rethrows cancellation", async () => {
    const failureEnvelope = {
      data: null,
      warnings: [],
      errors: [{ category: "identity_busy", message: "Try again later.", field: null }]
    };
    const abort = new DOMException("cancelled", "AbortError");
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(jsonResponse(failureEnvelope, 409))
      .mockRejectedValueOnce(abort));

    await expect(resolveGameIdentityMatches({
      game_name: "Synthetic Lantern",
      language: "en"
    })).resolves.toEqual(failureEnvelope);
    await expect(resolveGameIdentityMatches({
      game_name: "Synthetic Lantern",
      language: "en"
    })).rejects.toBe(abort);
  });
});

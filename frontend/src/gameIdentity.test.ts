import { describe, expect, it } from "vitest";

import {
  gameIdentityCandidateId,
  isGameIdentityResolveData,
  rankGameIdentityCandidates,
  validateAnalystGameSetup,
  validateResearchObjective,
  type GameIdentityCandidate,
  type GameIdentityEntityStatus,
  type NameGameIdentityRequest
} from "./gameIdentity";

const FALLBACK_NOTE =
  "IGDB did not supply a recognized game-level status; a dated Full Release record at or before the resolve operation's frozen UTC evaluation instant supports released status.";
const request: NameGameIdentityRequest = {
  mode: "name",
  game_name: "Synthetic Same"
};

function candidate(
  sourceGameId: number,
  entityStatus: GameIdentityEntityStatus,
  ambiguityNotes: string[] = []
): GameIdentityCandidate {
  return {
    candidate_id: gameIdentityCandidateId(request, sourceGameId),
    source: "igdb",
    source_game_id: sourceGameId,
    canonical_title: "Synthetic Same",
    alternative_titles: [],
    localized_titles: [],
    entity_class: "unknown",
    entity_status: entityStatus,
    version_or_parent_context: {
      version_title: null,
      version_parent: null,
      parent_game: null
    },
    developer_names: [],
    publisher_names: [],
    platforms: [],
    release_context: {
      first_release_date: null,
      releases: []
    },
    external_ids: [],
    identity_provenance: {
      provider: "igdb",
      source_game_id: sourceGameId,
      information_url: "https://www.igdb.com/",
      entity_url: "https://www.igdb.com/games/synthetic-same"
    },
    match_reasons: ["Backend reason retained only until local rerank."],
    ambiguity_notes: ambiguityNotes,
    requires_confirmation: true
  };
}

describe("rankGameIdentityCandidates status boundary", () => {
  it("accepts 32 assessed rows only for releases, retaining the ID, confirmation and ranking guards", () => {
    const input = candidate(77, "released");
    const row = { date: 1609459200, human: null, platform: "Other", region: null, status: null };
    const releases = [...Array(31).fill(row), { ...row, platform: "PC (Microsoft Windows)", status: "Full Release" }];
    const assessment = {
      version: "windows-release-v1", kind: "Main Game", overall: null, verdict: "supported", source: "igdb",
      checked: 32, retained: 32, coverage: "complete", windows_full: 1, conflicts: 0
    } as const;
    const response = {
      operation: "game_identity_resolve", provider: "igdb", request_mode: "name", candidates: [input],
      attribution: { source: "IGDB", information_url: "https://www.igdb.com/" }
    };
    input.release_context.releases = releases.slice(0, 13);
    expect(isGameIdentityResolveData(response, request)).toBe(false);
    input.release_context = { first_release_date: null, releases, assessment };
    expect(isGameIdentityResolveData(response, request)).toBe(true);
    const ranked = rankGameIdentityCandidates(request, [input, candidate(76, "unknown")]);
    expect(ranked.map(c => c.source_game_id)).toEqual([76, 77]);
    expect(ranked[1]?.requires_confirmation).toBe(true);
    expect(ranked[1]?.release_context.assessment).toEqual(assessment);

    const exact = { mode: "igdb_id", igdb_id: 77 } as const;
    const [selected] = rankGameIdentityCandidates(exact, [input]);
    const exactResult = { ...response, request_mode: exact.mode, candidates: [selected] };
    expect(isGameIdentityResolveData(exactResult, exact)).toBe(true);
    expect(isGameIdentityResolveData(exactResult, { ...exact, igdb_id: 76 })).toBe(false);

    for (const patch of [{ platforms: Array(13).fill("PC") }, { requires_confirmation: false },
      { release_context: { ...input.release_context, assessment: null } },
      { release_context: { ...input.release_context, releases: releases.slice(0, 31) } },
      { release_context: { ...input.release_context, releases: [...releases, row],
        assessment: { ...assessment, checked: 33, retained: 33 } } }]) {
      expect(isGameIdentityResolveData({ ...response, candidates: [{ ...input, ...patch }] }, request)).toBe(false);
    }
  });

  it("does not treat a language code inside a title as language metadata", () => {
    const lower = candidate(100, "released");
    const higher = { ...candidate(200, "released"), localized_titles: ["Garden"] };
    const ranked = rankGameIdentityCandidates({ ...request, language: "en" }, [higher, lower], 1);
    expect(ranked.map(item => item.source_game_id)).toEqual([100, 200]);
    expect(ranked.flatMap(item => item.match_reasons).join(" ")).not.toContain("Language hint");
  });

  it("uses the source game ID tie-break when only entity status differs", () => {
    const ranked = rankGameIdentityCandidates(request, [
      candidate(300, "released"),
      candidate(100, "unknown"),
      candidate(200, "beta")
    ], 4);
    const statusesChanged = rankGameIdentityCandidates(request, [
      candidate(300, "unknown"),
      candidate(100, "released"),
      candidate(200, "beta")
    ], 4);

    expect(ranked.map((item) => item.source_game_id)).toEqual([100, 200, 300]);
    expect(statusesChanged.map((item) => item.source_game_id)).toEqual([100, 200, 300]);
    expect(ranked.map((item) => item.candidate_id)).toEqual([
      gameIdentityCandidateId(request, 100, 4),
      gameIdentityCandidateId(request, 200, 4),
      gameIdentityCandidateId(request, 300, 4)
    ]);
  });

  it("accepts the unchanged public shape and preserves the backend fallback note", () => {
    const input = candidate(77, "released", [FALLBACK_NOTE]);
    const response = {
      operation: "game_identity_resolve" as const,
      provider: "igdb" as const,
      request_mode: "name" as const,
      candidates: [input],
      attribution: {
        source: "IGDB" as const,
        information_url: "https://www.igdb.com/" as const
      }
    };

    expect(isGameIdentityResolveData(response, request)).toBe(true);
    expect(Object.keys(input).sort()).toEqual([
      "alternative_titles", "ambiguity_notes", "candidate_id", "canonical_title",
      "developer_names", "entity_class", "entity_status", "external_ids",
      "identity_provenance", "localized_titles", "match_reasons", "platforms",
      "publisher_names", "release_context", "requires_confirmation", "source",
      "source_game_id", "version_or_parent_context"
    ]);

    const [reranked] = rankGameIdentityCandidates(request, [input], 9);
    expect(reranked?.ambiguity_notes).toEqual([FALLBACK_NOTE]);
    expect(reranked?.ambiguity_notes.filter((note) => note === FALLBACK_NOTE)).toHaveLength(1);
    expect(input.ambiguity_notes).toEqual([FALLBACK_NOTE]);
    expect(reranked?.candidate_id).toBe(gameIdentityCandidateId(request, 77, 9));
    expect(reranked?.candidate_id).not.toBe(input.candidate_id);
    expect(reranked?.entity_status).toBe("released");
  });

  it("accepts only null or the exact supported IGDB candidate URL shape", () => {
    const supported = candidate(77, "released");
    const responseFor = (input: GameIdentityCandidate) => ({
      operation: "game_identity_resolve" as const,
      provider: "igdb" as const,
      request_mode: "name" as const,
      candidates: [input],
      attribution: {
        source: "IGDB" as const,
        information_url: "https://www.igdb.com/" as const
      }
    });

    expect(isGameIdentityResolveData(responseFor(supported), request)).toBe(true);
    expect(isGameIdentityResolveData(responseFor({
      ...supported,
      identity_provenance: { ...supported.identity_provenance, entity_url: null }
    }), request)).toBe(true);

    expect(isGameIdentityResolveData(responseFor({
      ...supported,
      identity_provenance: { ...supported.identity_provenance,
        entity_url: "https://www.igdb.com/games/synthetic-same--1" }
    }), request)).toBe(true);

    for (const entity_url of [
      "https://www.igdb.com/games/bad-",
      "https://www.igdb.com/games/-bad",
      "https://www.igdb.com/games/" + "a".repeat(201),
      "http://www.igdb.com/games/synthetic-same",
      "https://igdb.com/games/synthetic-same",
      "https://www.igdb.com/games/synthetic-same/",
      "https://www.igdb.com/games/synthetic-same?source=test",
      "https://www.igdb.com/games/synthetic-same#record",
      "https://www.igdb.com/games/synthetic/same"
    ]) {
      expect(isGameIdentityResolveData(responseFor({
        ...supported,
        identity_provenance: { ...supported.identity_provenance, entity_url }
      }), request)).toBe(false);
    }

    const missing = structuredClone(responseFor(supported)) as unknown as Record<string, unknown>;
    const missingProvenance = (missing.candidates as Array<Record<string, unknown>>)[0]!
      .identity_provenance as Record<string, unknown>;
    delete missingProvenance.entity_url;
    expect(isGameIdentityResolveData(missing, request)).toBe(false);

    const extra = structuredClone(responseFor(supported));
    Object.assign(extra.candidates[0]!.identity_provenance, { slug: "synthetic-same" });
    expect(isGameIdentityResolveData(extra, request)).toBe(false);

    expect(isGameIdentityResolveData(responseFor({
      ...supported,
      identity_provenance: { ...supported.identity_provenance, source_game_id: 78 }
    }), request)).toBe(false);
  });

});

describe("analyst-confirmed setup validation", () => {
  it("trims bounded safe titles and optional research objectives deterministically", () => {
    expect(validateAnalystGameSetup("  Synthetic Quest  ", "  Compare retention signals.  ")).toEqual({
      title: "Synthetic Quest",
      businessQuestion: "Compare retention signals.",
      errors: {}
    });
    expect(validateAnalystGameSetup("Synthetic Quest", "   ")).toEqual({
      title: "Synthetic Quest",
      businessQuestion: "",
      errors: {}
    });
  });

  it("rejects whitespace-only, unsafe, scalar-over-limit, and raw objective-over-limit input", () => {
    expect(validateAnalystGameSetup("   ", "").errors.analystTitle).toMatch(/1–120/);
    expect(validateAnalystGameSetup("Unsafe\u0000title", "").errors.analystTitle).toMatch(/safe Unicode/);
    expect(validateAnalystGameSetup("🎮".repeat(121), "").errors.analystTitle).toMatch(/1–120/);
    expect(validateResearchObjective("x".repeat(501))).toEqual({
      businessQuestion: "",
      error: "Use 500 characters or fewer."
    });
  });
});

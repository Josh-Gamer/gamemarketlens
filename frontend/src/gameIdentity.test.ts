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
      information_url: "https://www.igdb.com/"
    },
    match_reasons: ["Backend reason retained only until local rerank."],
    ambiguity_notes: ambiguityNotes,
    requires_confirmation: true
  };
}

describe("rankGameIdentityCandidates status boundary", () => {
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

import { describe, expect, it, vi } from "vitest";

import type { GameIdentityCandidate } from "./gameIdentity";
import {
  UNKNOWN_FIRST_RELEASE_YEAR,
  formatFirstReleaseYear,
  presentIgdbCandidate
} from "./igdbCandidatePresentation";

function candidate(
  overrides: Partial<GameIdentityCandidate> = {}
): GameIdentityCandidate {
  return {
    candidate_id: "idc-0123456789ab",
    source: "igdb",
    source_game_id: 123,
    canonical_title: "Synthetic Quest",
    alternative_titles: ["Second alternative", "First alternative"],
    localized_titles: ["Deuxième titre", "Premier titre"],
    entity_class: "remake",
    entity_status: "released",
    version_or_parent_context: {
      version_title: "Definitive Edition",
      version_parent: { source_game_id: 122, name: "Synthetic Quest Original" },
      parent_game: { source_game_id: 121, name: "Synthetic Series" }
    },
    developer_names: ["Synthetic Studio"],
    publisher_names: ["Synthetic Publisher"],
    platforms: ["PC"],
    release_context: {
      first_release_date: 1_577_836_800,
      releases: []
    },
    external_ids: [],
    identity_provenance: {
      provider: "igdb",
      source_game_id: 123,
      information_url: "https://www.igdb.com/",
      entity_url: "https://www.igdb.com/games/synthetic-edition"
    },
    match_reasons: ["Second reason.", "First reason."],
    ambiguity_notes: ["Exact D1 note.", "Explicit confirmation note."],
    requires_confirmation: true,
    ...overrides
  };
}

describe("IGDB candidate presentation", () => {
  it("formats valid Unix seconds as the exact UTC year without locale formatting", () => {
    const localeSpy = vi.spyOn(Date.prototype, "toLocaleDateString");

    expect(formatFirstReleaseYear(1_577_836_800)).toBe("2020");
    expect(formatFirstReleaseYear(1_609_459_199)).toBe("2020");
    expect(localeSpy).not.toHaveBeenCalled();
  });

  it.each([
    null,
    undefined,
    Number.NaN,
    Number.POSITIVE_INFINITY,
    0,
    -1,
    1.5,
    253_402_300_800,
    Number.MAX_SAFE_INTEGER
  ])("fails unsafe or unavailable release input %s to Unknown", (value) => {
    expect(formatFirstReleaseYear(value)).toBe(UNKNOWN_FIRST_RELEASE_YEAR);
  });

  it("preserves relation fields and every ordered response list as plain data", () => {
    const input = candidate();
    const before = structuredClone(input);

    expect(presentIgdbCandidate(input)).toEqual({
      firstReleaseYear: "2020",
      versionTitle: "Definitive Edition",
      versionParent: "Synthetic Quest Original",
      parentGame: "Synthetic Series",
      alternativeTitles: ["Second alternative", "First alternative"],
      localizedTitles: ["Deuxième titre", "Premier titre"],
      matchReasons: ["Second reason.", "First reason."],
      ambiguityNotes: ["Exact D1 note.", "Explicit confirmation note."]
    });
    expect(input).toEqual(before);
    expect(input.candidate_id).toBe("idc-0123456789ab");
    expect(input.entity_class).toBe("remake");
    expect(input.entity_status).toBe("released");
    expect(input.requires_confirmation).toBe(true);
  });

  it("fails empty relation and list context safely without inference", () => {
    const presentation = presentIgdbCandidate(candidate({
      alternative_titles: [],
      localized_titles: [],
      version_or_parent_context: {
        version_title: null,
        version_parent: null,
        parent_game: null
      },
      release_context: { first_release_date: null, releases: [] },
      match_reasons: [],
      ambiguity_notes: []
    }));

    expect(presentation).toEqual({
      firstReleaseYear: UNKNOWN_FIRST_RELEASE_YEAR,
      versionTitle: null,
      versionParent: null,
      parentGame: null,
      alternativeTitles: [],
      localizedTitles: [],
      matchReasons: [],
      ambiguityNotes: []
    });
  });
});

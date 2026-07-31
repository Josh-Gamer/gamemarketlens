import { describe, expect, it } from "vitest";

import {
  appendProgressiveResultGroup,
  arrivalLabel,
  initialProviderSearchStates,
  providerStatusLabel,
  type ProgressiveIdentityResultGroup
} from "./progressiveIdentitySearch";

const wikidataGroup: ProgressiveIdentityResultGroup = {
  provider: "wikidata",
  arrivalSequence: 1,
  candidates: [{
    provider: "wikidata",
    candidate: {
      candidate_id: "wdc-0123456789ab",
      source: "wikidata",
      wikidata_id: "Q777",
      display_title: "Synthetic Quest",
      description: null,
      identity_provenance: {
        provider: "wikidata",
        wikidata_id: "Q777",
        entity_url: "https://www.wikidata.org/wiki/Q777"
      },
      requires_confirmation: true
    }
  }],
  warnings: []
};

describe("progressive identity search presentation state", () => {
  it("starts in a fixed source order with independent idle states", () => {
    const states = initialProviderSearchStates();
    expect(Object.keys(states)).toEqual(["wikidata", "igdb"]);
    expect(providerStatusLabel(states.wikidata)).toBe("Not searched");
    expect(providerStatusLabel(states.igdb)).toBe("Not searched");
  });

  it("appends nonempty provider groups without reordering or replacement", () => {
    const first = appendProgressiveResultGroup([], wikidataGroup);
    const repeated = appendProgressiveResultGroup(first, {
      ...wikidataGroup,
      arrivalSequence: 2
    });
    expect(first).toEqual([wikidataGroup]);
    expect(repeated).toBe(first);
    expect(arrivalLabel(1)).toBe("arrived first");
    expect(arrivalLabel(2)).toBe("arrived second");
  });

  it("rejects empty and provider-mismatched groups", () => {
    expect(appendProgressiveResultGroup([], {
      ...wikidataGroup,
      candidates: []
    })).toEqual([]);
    expect(appendProgressiveResultGroup([], {
      ...wikidataGroup,
      provider: "igdb"
    })).toEqual([]);
  });
});

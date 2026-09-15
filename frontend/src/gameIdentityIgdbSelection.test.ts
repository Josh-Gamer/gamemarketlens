import { describe, expect, it } from "vitest";

import { buildSelectedGameIdentity } from "./gameIdentityMatches";
import { selectedHadesIgdbMember } from "./gameIdentityIgdbSelection";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

function hadesMatch() {
  const data = createGameIdentityMatchResolveData();
  data.requested_name = "Hades";
  data.requested_language = "en";
  data.matches[0].display_title = "Hades";
  data.provider_records.forEach((record) => { record.display_title = "Hades"; });
  return data;
}

describe("explicit IGDB-only projection", () => {
  it("keeps both providers and the strong-match classification", () => {
    const data = hadesMatch();
    const selected = buildSelectedGameIdentity(data, data.matches[0], 7);
    const original = structuredClone({ data, selected });
    expect(selectedHadesIgdbMember(selected, data)).toEqual({
      provider: "igdb", sourceGameId: 101, title: "Hades", selectionRevision: 7
    });
    expect({ data, selected }).toEqual(original);
    expect(selected.sourceReferences.map((item) => item.provider)).toEqual(["wikidata", "igdb"]);
    expect(selected.matchClassification).toBe("strong_match");
  });

  it("requires an explicit current Hades/en selection and one exact IGDB member", () => {
    const data = hadesMatch();
    const selected = buildSelectedGameIdentity(data, data.matches[0], 2);
    expect(selectedHadesIgdbMember(null, data)).toBeNull();
    expect(selectedHadesIgdbMember(selected, null)).toBeNull();
    for (const changed of [
      { ...selected, explicitUserConfirmation: false },
      { ...selected, aggregationRevision: "agr-000000000000" },
      { ...selected, selectionRevision: 0 },
      { ...selected, displayTitle: "Hades II" },
      { ...selected, igdbId: 202 },
      { ...selected, sourceReferences: selected.sourceReferences.filter((item) => item.provider !== "igdb") },
      { ...selected, sourceReferences: [...selected.sourceReferences, selected.sourceReferences[1]] }
    ]) {
      expect(selectedHadesIgdbMember(changed as unknown as typeof selected, data)).toBeNull();
    }
    expect(selectedHadesIgdbMember(selected, { ...data, requested_language: "zh" })).toBeNull();
    const changedRecord = structuredClone(data);
    changedRecord.provider_records[1].provider_record_id = 202;
    expect(selectedHadesIgdbMember(selected, changedRecord)).toBeNull();
    const ambiguous = structuredClone(data);
    ambiguous.matches[0].match_classification = "possible_match";
    expect(selectedHadesIgdbMember(selected, ambiguous)).toBeNull();
  });
});

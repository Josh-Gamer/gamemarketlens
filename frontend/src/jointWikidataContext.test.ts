import { expect, it } from "vitest";
import { jointSchema } from "./jointSchema";
import root from "./test/joint-root.json";

it("keeps old projections valid and accepts typed statement-local context", () => {
  expect(jointSchema(root)).toBe(true);
  const value = structuredClone(root);
  Object.assign(value.wikidata_projection, {
    statement_contexts: [{
      statement_id: "Q42$synthetic",
      rank: "normal",
      mainsnak: {
        property_id: "P400", snaktype: "value", datatype: "wikibase-item",
        value: { qid: "Q102", entity_url: "https://www.wikidata.org/wiki/Q102", label: null, label_language: null },
      },
      qualifiers: [{ property_id: "P156", snaktype: "novalue", datatype: "wikibase-item", value: null }],
      references: [{
        reference_hash: null,
        snaks: [{ property_id: "P854", snaktype: "value", datatype: "url", value: "https://example.test/source" }],
      }],
    }],
  });
  expect(jointSchema(value)).toBe(true);
  Object.assign(value.wikidata_projection, { statement_contexts: [{ rank: "invented" }] });
  expect(jointSchema(value)).toBe(false);
});

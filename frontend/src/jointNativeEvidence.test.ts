import { expect, it } from "vitest";
import { isJointIdentity, isJointReport, isJointRun, JOINT_STREAMS } from "./jointReport";
import { isJointSelection, selectedJoint } from "./jointSelection";
import { snapshot as legacyPrice } from "./itadPriceSnapshot";
import { snapshot as legacyCritic } from "./opencriticEvidence";
import { bffReportDetailGuard } from "./bffWire";
import { jointSchema } from "./jointSchema";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
import steam from "./test/joint-native-steam.json";
import wiki from "./test/joint-native-wiki.json";

it.each([steam, wiki])("reads a real synthetic native report without IGDB %#", raw => {
  expect(jointSchema(raw)).toBe(true);
  expect(isJointReport(raw)).toBe(true);
  const report = jointFixture(raw), scope = report.descriptor.scope;
  expect(report.igdb_projection).toBeNull();
  expect(legacyPrice(report.pricing)).toBe(false);
  expect(legacyCritic(report.critic_evidence?.projection, true)).toBe(false);
  expect(bffReportDetailGuard(report.report.report_id)(jointDetail(report))).toBe(true);
  const expected = { provider: scope.research_object.canonical_source.toLowerCase() as "steam" | "wikidata",
    sourceGameId: scope.research_object.canonical_source_id, title: scope.research_object.title,
    selectionRevision: scope.research_object.revision };
  expect(isJointRun(jointRun(report), expected)).toBe(true);
  expect(isJointRun(jointRun(report), { ...expected, provider: "igdb" })).toBe(false);
});
it.each([
  ["missing confirmation", (v: any) => { v.descriptor.scope.bindings.find((b: any) => b.stream === "itad").evidence_references = []; }],
  ["foreign native UUID", (v: any) => { v.pricing.binding.itad_id = "00000000-0000-4000-8000-000000000099"; }],
  ["foreign native critic", (v: any) => { v.critic_evidence.projection.binding.opencritic_game_id = 99; }],
  ["invented Steam link", (v: any) => { v.critic_evidence.projection.binding.steam_app_id = 123456; }],
  ["unknown canonical source", (v: any) => { v.descriptor.scope.research_object.canonical_source = v.report.research_object.canonical_source = "Other"; }],
  ["canonical excluded", (v: any) => { v.descriptor.scope.binding_exclusions = [{ stream: "wikidata", reason: "identity_conflict" }]; }],
  ["fake IGDB field", (v: any) => { v.pricing.binding.igdb_id = 42; }],
  ["foreign source title", (v: any) => { v.critic_evidence.projection.title = "Another game"; }]
])("rejects native identity tampering: %s", (_label, mutate) => {
  const value = structuredClone(wiki);
  (mutate as (v: unknown) => void)(value);
  expect(isJointReport(value)).toBe(false);
});
it("requires the selected IGDB binding for private and timed identities even when only Wikidata is requested", () => {
  const base = { operation: "joint_game_identity_manifest",
    selection: { igdb_id: 101, selected_title: "Lantern", research_object_revision: 3 },
    requested_streams: ["wikidata"], verified_at: "2026-10-01T00:00:00Z",
    expires_at: "2026-10-01T01:00:00Z", fresh_source_requests: 0, report_generated: false };
  expect(isJointIdentity(base)).toBe(true);
  expect(isJointIdentity({ ...base, bound_streams: null })).toBe(true);
  for (const scope of [{ private_access: true }, { trial_ends_at: base.expires_at }]) {
    const identity = { ...base, ...scope, fresh_source_requests: 4 };
    expect(isJointIdentity({ ...identity, bound_streams: ["igdb"] })).toBe(true);
    expect(isJointIdentity(identity)).toBe(false);
    for (const bound_streams of [null, [], ["wikidata"]]) {
      expect(isJointIdentity({ ...identity, bound_streams })).toBe(false);
    }
  }
});
it("validates native preparation without coercing a QID to IGDB", () => {
  const selection = { canonical_source: "Wikidata" as const, canonical_source_id: "Q42",
    selected_title: "原神", research_object_revision: 3 };
  const identity = { operation: "joint_game_identity_manifest", selection,
    requested_streams: [...JOINT_STREAMS], bound_streams: ["wikidata"],
    verified_at: "2026-10-01T00:00:00Z", expires_at: "2026-10-01T01:00:00Z",
    fresh_source_requests: 1, report_generated: false, private_access: true };
  expect(isJointIdentity(identity)).toBe(true);
  expect(selectedJoint(selection)).toEqual({ provider: "wikidata", sourceGameId: "Q42", title: "原神", selectionRevision: 3 });
  expect(isJointIdentity({ ...identity, private_access: false })).toBe(false);
  expect(isJointIdentity({ ...identity, bound_streams: ["igdb"] })).toBe(false);
  expect(isJointSelection({ ...selection, canonical_source_id: "42" })).toBe(false);
  expect(isJointSelection({ ...selection, igdb_id: 42 })).toBe(false);
  expect(isJointSelection({ ...selection, canonical_source: "Steam", canonical_source_id: "4294967296" })).toBe(false);
});

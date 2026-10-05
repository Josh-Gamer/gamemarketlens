import { expect, it } from "vitest";
import { bffReportDetailGuard } from "./bffWire";
import { canonicalScopeValid } from "./jointNativeEvidence";
import { isJointReport, isJointRun } from "./jointReport";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
import wikiRemake from "./test/joint-native-wiki-remake.json";
import steamPort from "./test/joint-native-steam-port.json";

// Produced by test_provider_entry_parity's complete mock-provider collector.
// Each export passed the backend's immutable report JSON round trip.
it.each([wikiRemake, steamPort])("reopens a native derivative report %#", raw => {
  expect(isJointReport(raw)).toBe(true);
  const report = jointFixture(raw), scope = report.descriptor.scope;
  expect(bffReportDetailGuard(report.report.report_id)(jointDetail(report))).toBe(true);
  expect(isJointRun(jointRun(report), {
    provider: scope.research_object.canonical_source.toLowerCase() as "steam" | "wikidata",
    sourceGameId: scope.research_object.canonical_source_id,
    title: scope.research_object.title,
    selectionRevision: scope.research_object.revision
  })).toBe(true);
  expect(scope.bindings.find(b => b.stream === "igdb")?.game_type).toBe(
    raw === wikiRemake ? "remake" : "port"
  );
  expect(scope.edition_base).toBeUndefined();
});

it.each(["remake", "remaster", "port"] as const)("admits standalone auxiliary %s identity", kind => {
  const scope = jointFixture(wikiRemake).descriptor.scope;
  scope.bindings.find(b => b.stream === "igdb")!.game_type = kind;
  expect(canonicalScopeValid(scope)).toBe(true);
});

it.each(["edition", "missing title", "different canonical ID", "Steam conflict"] as const)(
  "still rejects %s in a derivative report", change => {
    const report = jointFixture(wikiRemake), scope = report.descriptor.scope;
    const igdb = scope.bindings.find(b => b.stream === "igdb")!;
    if (change === "edition") igdb.edition = "selected_edition";
    if (change === "missing title") igdb.selected_title = null;
    if (change === "different canonical ID") {
      scope.bindings.find(b => b.stream === "wikidata")!.provider_id = "Q99";
    }
    if (change === "Steam conflict") {
      scope.bindings.push(
        { ...igdb, stream: "steam_store", provider_id: "123" },
        { ...igdb, stream: "steam_reviews", provider_id: "456" }
      );
    }
    expect(canonicalScopeValid(scope)).toBe(false);
    expect(isJointReport(report)).toBe(false);
  }
);

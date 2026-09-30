import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { ResearchPreparation } from "./components/ResearchPreparation";
import { isJointIdentity, isJointReport, JOINT_STREAMS, type JointIdentity } from "./jointReport";
import { jointFixture } from "./test/jointFixture";
import child from "./test/joint-child.json";

const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 1950, selected_title: "Clockwork Orchard", research_object_revision: 1 },
  requested_streams: [...JOINT_STREAMS], bound_streams: ["igdb"], private_access: true,
  verified_at: "2026-09-30T00:00:00Z", expires_at: "2026-10-01T00:00:00Z",
  fresh_source_requests: 5, report_generated: false,
  binding_exclusions: [{ stream: "wikidata", reason: "identity_conflict" }, { stream: "itad", reason: "provider_permission" }],
};
it("shows distinct preparation exclusions while generation remains available", () => {
  expect(isJointIdentity(identity)).toBe(true);
  render(<ResearchPreparation identity={identity} pending={false}><button>Generate report</button></ResearchPreparation>);
  expect(screen.getByText("Excluded: conflicting game ID")).toBeVisible();
  expect(screen.getByText("Source unavailable: provider access denied")).toBeVisible();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
});
it("rejects invented, duplicated, main-game and simultaneously bound exclusions", () => {
  for (const binding_exclusions of [
    [{ stream: "igdb", reason: "identity_conflict" }],
    [{ stream: "wikidata", reason: "invented" }],
    [identity.binding_exclusions![0], identity.binding_exclusions![0]],
  ]) expect(isJointIdentity({ ...identity, binding_exclusions })).toBe(false);
  expect(isJointIdentity({ ...identity, bound_streams: ["igdb", "wikidata"] })).toBe(false);
});
it("keeps old report bytes readable and accepts an attempted auxiliary exclusion", () => {
  expect(isJointReport(jointFixture())).toBe(true);
  const value = jointFixture(child);
  const rejected = value.outcomes.find(o => o.stream === "wikidata")!;
  expect(rejected.disposition).toBe("missing");
  rejected.disposition = "excluded"; rejected.reason = "identity_conflict";
  expect(rejected.attempt_count).toBeGreaterThan(0);
  expect(isJointReport(value)).toBe(true);
  rejected.retained_count = 1;
  expect(isJointReport(value)).toBe(false);
});

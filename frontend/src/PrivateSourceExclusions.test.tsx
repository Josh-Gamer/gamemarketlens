import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { ResearchPreparation } from "./components/ResearchPreparation";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import { sourceFailureLabel } from "./presentation/sourceFailure";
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
it.each(["en", "zh-CN", "zh-TW"] as const)("explains unstarted sources locally in %s and keeps preparation usable", language => {
  const value: JointIdentity = { ...identity, binding_exclusions: [
    { stream: "wikidata", reason: "source_queue_busy" },
    { stream: "itad", reason: "source_wait_expired" },
  ] };
  expect(isJointIdentity(value)).toBe(true);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <ResearchPreparation identity={value} pending={false}><button>Generate report</button></ResearchPreparation>
  </InterfaceLanguageProvider>);
  for (const reason of ["source_queue_busy", "source_wait_expired"]) {
    const label = sourceFailureLabel(reason);
    expect(screen.getByText(formatUi(label, language))).toBeVisible();
    if (language !== "en") expect(formatUi(label, language)).not.toBe(label);
  }
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
});
it.each(["source_queue_busy", "source_wait_expired"])("retains %s but rejects fabricated attempts when reopening", reason => {
  const value = jointFixture(child);
  const rejected = value.outcomes.find(o => o.stream === "wikidata")!;
  Object.assign(rejected, { disposition: "excluded", reason, attempt_at: null, started_at: null, ended_at: null,
    attempt_count: 0, authorized_dispatch_count: 0, observed_response_count: 0 });
  expect(isJointReport(value)).toBe(true);
  rejected.started_at = "2026-09-30T00:00:00Z";
  expect(isJointReport(value)).toBe(false);
  rejected.started_at = null;
  rejected.attempt_count = 1;
  expect(isJointReport(value)).toBe(false);
});
it("rejects fabricated, duplicated, main-game and simultaneously bound exclusions", () => {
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

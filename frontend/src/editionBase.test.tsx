import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { isJointIdentity, isJointReport, type JointIdentity } from "./jointReport";
import { bffReportDetailGuard } from "./bffWire";
import { supplementSelection } from "./jointSteamSupplement";
import { JointReportResult } from "./JointReportResult";
import { ResearchPreparation } from "./components/ResearchPreparation";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { SectionNotes } from "./presentation/JointSectionNotes";
import { jointDetail, jointFixture } from "./test/jointFixture";
import original from "./test/edition-base-root.json";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function identity(): JointIdentity {
  const scope = jointFixture(original).descriptor.scope;
  return {
    operation: "joint_game_identity_manifest",
    selection: { igdb_id: 200, selected_title: scope.research_object.title, research_object_revision: 1 },
    requested_streams: scope.requested_streams, bound_streams: scope.bindings.map(b => b.stream),
    verified_at: "2026-09-30T00:00:00Z", expires_at: "2026-09-30T01:00:00Z",
    fresh_source_requests: 9, report_generated: false, private_access: true,
    edition_base: scope.edition_base,
    steam_candidate: { title: scope.edition_base!.title,
      binding: scope.bindings.find(b => b.stream === "steam_store")!,
      source_url: "https://store.steampowered.com/app/123456/" }
  };
}

it("accepts a verified parent URL with repeated slug separators in preparation", () => {
  const value = identity();
  value.edition_base!.canonical_url = "https://www.igdb.com/games/clockwork-orchard--1";
  expect(isJointIdentity(value)).toBe(true);
  value.edition_base!.canonical_url += "?foreign=1";
  expect(isJointIdentity(value)).toBe(false);
});

it("decodes the saved edition/base export without relabelling inherited subjects", () => {
  const value = jointFixture(original);
  expect(bffReportDetailGuard(value.report.report_id)(jointDetail(value))).toBe(true);
  expect(value.report.research_object.canonical_source_id).toBe("200");
  expect(value.pricing?.binding).toHaveProperty("igdb_id", 1950);
  expect(value.pricing?.title).toBe("Clockwork Orchard");
  expect(value.critic_evidence?.projection.binding).toHaveProperty("igdb_id", 1950);
  expect(value.edition_base_projection?.canonical_title).toBe("Clockwork Orchard");
  expect(value.markdown).toContain("No verified price for Clockwork Orchard: Deluxe Edition is available.");
});

it.each([
  ["null bundle proof", (v: any) => { v.descriptor.scope.edition_base.bundle_members = null; }],
  ["empty bundle proof", (v: any) => { v.descriptor.scope.edition_base.bundle_members = []; }],
  ["unknown base field", (v: any) => { v.descriptor.scope.edition_base.unverified_parent = 999; }],
  ["missing base proof", (v: any) => { delete v.descriptor.scope.edition_base; }],
  ["missing inherited streams", (v: any) => { delete v.descriptor.scope.edition_base.inherited_streams; }],
  ["missing parent original", (v: any) => { v.edition_base_projection = null; }],
  ["wrong parent original", (v: any) => { v.edition_base_projection.source_game_id = 201; }],
  ["nested version", (v: any) => { v.edition_base_projection.version_parent = [999, "Other"]; }],
  ["unsupported base type", (v: any) => { v.edition_base_projection.game_type = "Bundle"; }],
  ["different relation", (v: any) => { v.igdb_projection.version_parent = [201, "Other"]; }],
  ["foreign selected version", (v: any) => { v.descriptor.scope.edition_base.selected_igdb_id = 201; }],
  ["undeclared base stream", (v: any) => { v.descriptor.scope.edition_base.inherited_streams.pop(); }],
  ["foreign Steam subject", (v: any) => { v.descriptor.scope.bindings[2].selected_title = "Other"; }],
  ["unsupported relation", (v: any) => { v.descriptor.scope.bindings[2].evidence_references[0] = "title:similar"; }],
  ["edition-labelled base price", (v: any) => { v.pricing.title = v.report.research_object.title; }],
  ["edition-owned base price", (v: any) => { v.pricing.binding.igdb_id = 200; }],
  ["edition-owned base critic", (v: any) => { v.critic_evidence.projection.binding.igdb_id = 200; }]
])("rejects %s", (_label, mutate) => {
  const value = structuredClone(original);
  (mutate as (value: unknown) => void)(value);
  expect(isJointReport(value)).toBe(false);
});

it("binds a supplement to the verified base Steam page while retaining the selected edition", () => {
  const value = identity();
  expect(isJointIdentity(value)).toBe(true);
  expect(supplementSelection(value)).toMatchObject({
    igdb_id: 200, selected_title: "Clockwork Orchard: Deluxe Edition",
    steam_app_id: 123456, steam_expected_title: "Clockwork Orchard"
  });
  expect(isJointIdentity({ ...value, steam_candidate: { ...value.steam_candidate, title: value.selection.selected_title } })).toBe(false);
  expect(isJointIdentity({ ...value, bound_streams: ["igdb"] })).toBe(false);
});

it.each(["zh-CN", "zh-TW"] as const)("shows both subjects before generation in %s", language => {
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <ResearchPreparation identity={identity()} pending={false}>{null}</ResearchPreparation>
  </InterfaceLanguageProvider>);
  expect(screen.getByRole("heading", { name: "Clockwork Orchard: Deluxe Edition" })).toBeVisible();
  expect(screen.getByText(language === "zh-CN"
    ? /所选版本：Clockwork Orchard: Deluxe Edition/
    : /所選版本：Clockwork Orchard: Deluxe Edition/)).toBeVisible();
});

it("keeps base prices distinct even when detailed limits are collapsed or absent", () => {
  const value = jointFixture(original), before = JSON.stringify(value);
  const network = vi.fn(() => Promise.reject(new Error("Offline reader")));
  vi.stubGlobal("fetch", network);
  const view = render(<JointReportResult value={value} saved={jointDetail(value)} enabled={false} />);
  const note = "Prices below are for the base game Clockwork Orchard. No verified price for Clockwork Orchard: Deluxe Edition is available.";
  const chapter = within(screen.getByRole("region", { name: "Pricing and promotions" }));
  expect(chapter.getByText(note)).toBeVisible();
  expect(chapter.getByText("Evidence limits and checks").closest("details")).not.toHaveAttribute("open");
  fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
  expect(screen.getByRole("tabpanel").textContent).toBe(value.markdown);
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
  view.unmount();
  const section = value.report.sections.find(s => s.section_id === "pricing_and_promotions")!;
  render(<SectionNotes value={value} section={{ ...section, limitation: null }} />);
  expect(screen.getByText(note)).toBeVisible();
});

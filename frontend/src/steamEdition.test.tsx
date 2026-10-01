import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { isJointIdentity, isJointReport, type JointIdentity } from "./jointReport";
import { bffReportDetailGuard } from "./bffWire";
import { supplementSelection } from "./jointSteamSupplement";
import { JointReportResult } from "./JointReportResult";
import { ResearchPreparation } from "./components/ResearchPreparation";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointDetail, jointFixture } from "./test/jointFixture";
import original from "./test/steam-edition-root.json";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function identity(): JointIdentity {
  const scope = jointFixture(original).descriptor.scope;
  return {
    operation: "joint_game_identity_manifest",
    selection: { igdb_id: 1950, selected_title: "Clockwork Orchard", research_object_revision: 1 },
    requested_streams: scope.requested_streams, bound_streams: scope.bindings.map(b => b.stream),
    verified_at: "2026-09-30T00:00:00Z", expires_at: "2026-09-30T01:00:00Z",
    fresh_source_requests: 9, report_generated: false, private_access: true,
    steam_edition: scope.steam_edition,
    steam_candidate: { title: scope.steam_edition!.title,
      binding: scope.bindings.find(b => b.stream === "steam_store")!,
      source_url: "https://store.steampowered.com/app/123456/" }
  };
}

it("decodes a real synthetic backend edition report and preserves the main game", () => {
  const value = jointFixture(original);
  expect(isJointReport(value)).toBe(true);
  expect(bffReportDetailGuard(value.report.report_id)(jointDetail(value))).toBe(true);
  expect(value.report.research_object.canonical_source_id).toBe("1950");
  expect(value.pricing?.binding).toHaveProperty("igdb_id", 1951);
  expect(value.critic_evidence?.projection.binding).toHaveProperty("igdb_id", 1950);
  expect(value.critic_evidence?.projection.binding.steam_app_id).toBeNull();
});

it.each([
  ["foreign base", (v: any) => { v.descriptor.scope.steam_edition.evidence_references[2] = "igdb:1951/base:999"; }],
  ["foreign addon parent", (v: any) => { v.descriptor.scope.steam_edition.evidence_references[3] = "igdb:1951/addon:1952/parent:999"; }],
  ["foreign Steam", (v: any) => { v.descriptor.scope.steam_edition.steam_app_id = 999; }],
  ["missing attribution", (v: any) => { delete v.descriptor.scope.steam_edition; }],
  ["wrong price edition", (v: any) => { v.pricing.binding.igdb_id = 1950; }],
  ["wrong price title", (v: any) => { v.pricing.title = "Clockwork Orchard"; }],
  ["inherited critic", (v: any) => { v.critic_evidence.projection.binding.igdb_id = 1951; }],
  ["unverified critic", (v: any) => { v.descriptor.scope.bindings.find((b: any) => b.stream === "opencritic").evidence_references = ["title:similar"]; }]
])("rejects %s", (_label, mutate) => {
  const value = structuredClone(original);
  (mutate as (value: unknown) => void)(value);
  expect(isJointReport(value)).toBe(false);
});

it("binds browser supplement to the edition while keeping selected main-game identity", () => {
  const value = identity();
  expect(isJointIdentity(value)).toBe(true);
  expect(supplementSelection(value)).toMatchObject({
    igdb_id: 1950, selected_title: "Clockwork Orchard",
    steam_app_id: 123456, steam_expected_title: "Clockwork Orchard Complete Edition"
  });
  expect(isJointIdentity({ ...value, steam_candidate: { ...value.steam_candidate, title: value.selection.selected_title } })).toBe(false);
  expect(isJointIdentity({ ...value, steam_edition: { ...value.steam_edition, steam_app_id: 999 } })).toBe(false);
});

it("shows edition attribution before generation in Chinese", () => {
  render(<InterfaceLanguageProvider initialLanguage="zh-CN">
    <ResearchPreparation identity={identity()} pending={false}>{null}</ResearchPreparation>
  </InterfaceLanguageProvider>);
  expect(screen.getByText(/已核实 Steam 发行版本：Clockwork Orchard Complete Edition/)).toBeVisible();
  expect(screen.getByRole("heading", { name: "Clockwork Orchard" })).toBeVisible();
});

it("keeps saved edition attribution visible in report, markdown and JSON without fetching", () => {
  const value = jointFixture(original), before = JSON.stringify(value);
  const network = vi.fn(() => Promise.reject(new Error("Offline reader")));
  vi.stubGlobal("fetch", network);
  render(<JointReportResult value={value} saved={jointDetail(value)} enabled={false} />);
  for (const id of ["executive_summary", "product_positioning", "core_experience_and_differentiation", "strengths", "weaknesses_and_player_pain_points", "player_feedback_themes", "pricing_and_promotions"]) {
    const section = value.report.sections.find(s => s.section_id === id)!;
    const chapter = within(screen.getByRole("region", { name: section.title }));
    expect(chapter.getByText("Research subject: Clockwork Orchard. Steam edition: Clockwork Orchard Complete Edition. Store information, player reviews and prices describe this edition; available media reviews describe the selected game.")).toBeVisible();
    const savedNote = chapter.getByText(section.limitation!, { normalizer: text => text });
    expect(savedNote).not.toBeVisible();
    fireEvent.click(chapter.getByText("Evidence limits and checks"));
    const originalNote = chapter.queryByText("Original saved note");
    if (originalNote) fireEvent.click(originalNote);
    expect(savedNote).toBeVisible();
    expect(section.limitation).toContain("Clockwork Orchard Complete Edition");
  }
  fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
  expect(screen.getByRole("tabpanel").textContent).toBe(value.markdown);
  fireEvent.click(screen.getByRole("tab", { name: "Json" }));
  expect(JSON.parse(screen.getByRole("tabpanel").textContent!)).toEqual(value);
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

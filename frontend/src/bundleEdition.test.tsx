import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { CapabilityRows } from "./GameMatchTechnicalPreviewWorkspace";
import { editionBaseOriginal, editionBaseProof } from "./editionBase";
import type { JointReportExport } from "./jointReport";
import { isJointReport } from "./jointReport";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import original from "./test/bundle-edition-root.json";

it("decodes a saved bundle with its actual base without inventing a version parent", () => {
  expect(isJointReport(original)).toBe(true);
  expect(original.igdb_projection.version_parent).toBeNull();
  expect(original.descriptor.scope.edition_base.bundle_members[0]?.igdb_id).toBe(100);
});

it.each(["matching", "untitled", "foreign_id", "foreign_name", "title_only", "parent"])(
  "checks the bundle's additional version edge: %s", caseName => {
    const value = structuredClone(original) as unknown as JointReportExport;
    const projection = value.igdb_projection!;
    const base = value.descriptor.scope.edition_base!;
    projection.version_parent = [base.igdb_id, base.title];
    projection.version_title = "Deluxe Edition";
    if (caseName === "untitled") projection.version_title = null;
    else if (caseName === "foreign_id") projection.version_parent = [999, base.title];
    else if (caseName === "foreign_name") projection.version_parent = [base.igdb_id, "Other game"];
    else if (caseName === "title_only") projection.version_parent = null;
    else if (caseName === "parent") projection.parent_game = [base.igdb_id, base.title];
    expect(editionBaseOriginal(value)).toBe(["matching", "untitled"].includes(caseName));
  }
);

it.each(["pack", "pack / addon"])("keeps %s tied to its own base", gameType => {
  const base = structuredClone(original.descriptor.scope.edition_base);
  base.bundle_members.push({
    igdb_id: 101, title: "Seasonal Skins", game_type: gameType, parent_igdb_id: 100 as any
  });
  expect(editionBaseProof(base, "200")).toBe(true);
  base.bundle_members[1]!.parent_igdb_id = 999 as any;
  expect(editionBaseProof(base, "200")).toBe(false);
  base.bundle_members[1]!.parent_igdb_id = null;
  expect(editionBaseProof(base, "200")).toBe(false);
});

it.each(["two_games", "foreign_addon", "unsorted", "wrong_subject", "nested", "unknown_key"])(
  "rejects an unverified bundle relation: %s", caseName => {
    const base = structuredClone(original.descriptor.scope.edition_base);
    if (caseName === "two_games") base.bundle_members.push({
      igdb_id: 101, title: "Other", game_type: "main game", parent_igdb_id: null
    });
    else if (caseName === "foreign_addon") base.bundle_members.push({
      igdb_id: 101, title: "Other", game_type: "dlc addon", parent_igdb_id: 999 as any
    });
    else if (caseName === "unsorted") base.bundle_members.unshift({
      igdb_id: 101, title: "Pack", game_type: "dlc addon", parent_igdb_id: 100 as any
    });
    else if (caseName === "wrong_subject") base.bundle_members[0]!.title = "Other";
    else if (caseName === "nested") base.bundle_members[0]!.parent_igdb_id = 99 as any;
    else Object.assign(base.bundle_members[0]!, { price: 10 });
    expect(editionBaseProof(base, "200")).toBe(false);
  }
);

it("lets a bundle without an AppID enter verification while generation remains unready", () => {
  const data = createGameIdentityMatchResolveData();
  const record = data.provider_records.find(row => row.provider === "igdb")!;
  record.entity_class = "bundle";
  record.external_identifiers = [];
  render(<CapabilityRows match={data.matches[0]!} joint records={[record]} />);
  expect(screen.getByText("Pending verification")).toBeVisible();
  expect(screen.getByText(
    "Select to verify that this product contains one game and its own add-ons. Multi-game collections cannot generate reports."
  )).toBeVisible();
  expect(screen.getByText("Report generation ready").nextElementSibling?.textContent).toContain("No");
});

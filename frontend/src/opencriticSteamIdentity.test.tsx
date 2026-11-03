import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { isOpenCriticRunData, snapshot } from "./opencriticEvidence";
import { OpenCriticEvidence } from "./ProfessionalCriticEvidence";
import rootFixture from "./test/opencritic_root_synthetic.json";
import legacyFixture from "./test/opencritic_missing_type_synthetic.json";

describe("saved exact Steam critic identity", () => {
  it("reads absent-type evidence without presenting the supplier type as known", () => {
    const result = structuredClone(rootFixture);
    const source = result.json_export.critic_evidence.source;
    Object.assign(source.projection, { limitation: "opencritic_game_type_not_supplied" });
    source.projection.coverage = "partial";
    expect(snapshot(source.projection)).toBe(true);
    if (!isOpenCriticRunData(result)) throw new Error("Invalid retained critic evidence");
    render(<OpenCriticEvidence evidence={result.json_export.critic_evidence} />);
    expect(screen.getByText(/opencritic game type not supplied/)).toBeVisible();
    expect(screen.getByRole("heading", { name: "Professional critic evidence — partial" })).toBeVisible();
  });

  it.each(["missing_steam", "missing_igdb", "author_confirmed", "url_conflict"])(
    "rejects an insufficient or conflicting saved identity: %s", (kind) => {
      const source = structuredClone(rootFixture.json_export.critic_evidence.source);
      Object.assign(source.projection, { limitation: "opencritic_game_type_not_supplied" });
      source.projection.coverage = "partial";
      if (kind === "missing_steam") Object.assign(source.projection.binding, { steam_app_id: null });
      if (kind === "missing_igdb") Object.assign(source.projection.binding, { igdb_id: null });
      if (kind === "author_confirmed") source.projection.binding.selection_method = "author_confirmed_candidate";
      if (kind === "url_conflict") source.projection.binding.opencritic_game_id = 99;
      expect(snapshot(source.projection)).toBe(false);
    },
  );

  it("preserves the existing legacy missing-type fixture byte-for-byte", () => {
    const before = JSON.stringify(legacyFixture);
    expect(snapshot(legacyFixture.json_export.critic_evidence.source.projection)).toBe(true);
    expect(JSON.stringify(legacyFixture)).toBe(before);
  });
});

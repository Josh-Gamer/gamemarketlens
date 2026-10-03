import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { InterfaceLanguageProvider, translateUi } from "./i18n/InterfaceLanguage";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { igdbMetadata } from "./presentation/igdbMetadata";
import { jointFixture } from "./test/jointFixture";

function metadataFixture() {
  const value = jointFixture();
  const fact = value.report.structured_facts.find(row => row.stream === "igdb" && row.kind === "metadata")!;
  const claim = value.report.report_claims.find(row => row.fact_ids[0] === fact.fact_id)!;
  Object.assign(value.igdb_projection!, {
    genres: ["Synthetic game_modes genre"], game_type: "Synthetic MainGame", game_status: "Synthetic Released"
  });
  fact.locator = "json:igdb_game_profile_source_v1#/genres";
  fact.statement = "IGDB lists genres: Synthetic game_modes genre. IGDB reports game_type: Synthetic MainGame. IGDB reports game_status: Synthetic Released.";
  claim.statement = fact.statement;
  return { value, fact, claim };
}

it.each(["en", "zh-CN", "zh-TW"] as const)("localizes owned labels and preserves source wording in %s", language => {
  const { value, fact, claim } = metadataFixture();
  const before = JSON.stringify(value);
  const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
    <JointReaderClaim value={value} claim={claim} />
  </InterfaceLanguageProvider>);
  const list = screen.getByRole("list");
  expect(within(list).getAllByRole("listitem")).toHaveLength(3);
  expect(list).toHaveTextContent(translateUi("Game type", language) + ": Synthetic MainGame");
  expect(list).toHaveTextContent("Synthetic game_modes genre");
  expect(list).not.toHaveTextContent("game_type:");
  const original = container.querySelector("details")!;
  expect(original.open).toBe(false);
  expect(original).toHaveTextContent(fact.statement);
  expect(JSON.stringify(value)).toBe(before);
});

it.each(["zh-CN", "zh-TW"] as const)("uses saved report language over UI and an existing untranslated-field translation in %s", language => {
  const { value, fact, claim } = metadataFixture();
  value.presentation = {
    version: "joint-report-translation-v1", language, coverage: "complete", untranslated_unit_ids: [],
    translations: [{ unit_id: fact.fact_id, original_sha256: "a".repeat(64), text: "Old AI game_type: retained" }]
  };
  const before = JSON.stringify(value);
  const { container } = render(<InterfaceLanguageProvider initialLanguage="en">
    <JointReaderClaim value={value} claim={claim} />
  </InterfaceLanguageProvider>);
  expect(screen.getByRole("list")).toHaveTextContent(translateUi("Game type", language));
  expect(container.textContent).not.toContain("Old AI");
  expect(container.textContent).not.toContain(translateUi("AI translation · check the original when precision matters.", language));
  expect(JSON.stringify(value)).toBe(before);
});

it.each(["platforms", "themes", "game_modes", "player_perspectives"])("keeps the source bound and base-game scope for %s", field => {
  const { value, fact } = metadataFixture();
  const shown = "🎮".repeat(79) + "…";
  value.igdb_projection![field] = Array.from({ length: 10 }, (_, i) => "🎮".repeat(81) + i);
  fact.locator = "json:igdb_game_profile_source_v1#/" + field;
  fact.statement = `IGDB lists ${field}: ${Array(7).fill(shown).join(", ")}.`;
  const rows = igdbMetadata(value, fact, text => text)!;
  expect(rows).toHaveLength(1);
  expect(rows[0].split(shown)).toHaveLength(8);
  value.edition_base_projection = value.igdb_projection;
  fact.locator = "/edition_base/" + fact.locator;
  fact.statement = `Base game — ${value.igdb_projection!.canonical_title}: ${fact.statement}`;
  expect(igdbMetadata(value, fact, (text, values) => values ? text.replace("{title}", String(values.title)) : text)?.[0])
    .toBe("Base-game metadata: " + value.igdb_projection!.canonical_title);
  value.edition_base_projection = null;
  expect(igdbMetadata(value, fact, text => text)).toBeNull();
});

it("does not rewrite unsupported shapes, different prose, multi-fact claims or analysis", () => {
  const { value, fact, claim } = metadataFixture();
  const original = fact.statement;
  fact.statement += " Other text.";
  expect(igdbMetadata(value, fact, text => text)).toBeNull();
  fact.statement = original;
  value.igdb_projection!.genres = [42];
  expect(igdbMetadata(value, fact, text => text)).toBeNull();
  value.igdb_projection!.genres = ["Synthetic game_modes genre"];
  const { container, rerender } = render(<JointReaderClaim value={value} claim={{ ...claim, fact_ids: [fact.fact_id, "other"] }} />);
  expect(container.querySelector("ul")).toBeNull();
  rerender(<JointReaderClaim value={value} claim={{ ...claim, classification: "analysis_inference" }} />);
  expect(container.querySelector("ul")).toBeNull();
  expect(container.textContent).toBe(original);
});

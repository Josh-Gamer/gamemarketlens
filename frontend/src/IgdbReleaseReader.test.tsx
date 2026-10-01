import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { InterfaceLanguageProvider, translateUi } from "./i18n/InterfaceLanguage";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { igdbReleases } from "./presentation/igdbReleases";
import { jointFixture } from "./test/jointFixture";

// The same three source rows exercised through real offline collectors in
// test_publication_igdb.py; the third is outside the saved observation's bound.
function datesFixture() {
  const value = jointFixture();
  const fact = value.report.structured_facts.find(f => f.stream === "igdb" && f.kind === "metadata")!;
  const claim = value.report.report_claims.find(c => c.fact_ids[0] === fact.fact_id)!;
  Object.assign(value.igdb_projection!, { release_dates: [
    [1600128000, "Sep 15, 2020", "Synthetic PC", "Worldwide", "Full Release"],
    [1700000000, null, "Synthetic Console", null, null],
    [null, "Third row must stay out of the observation", null, null, null]
  ] });
  fact.locator = "json:igdb_game_profile_source_v1#/release_dates";
  fact.statement = "IGDB reports release context: row 1 date 2020-09-15 UTC; row 1 label Sep 15, 2020; row 1 platform Synthetic PC; row 1 region Worldwide; row 1 status Full Release; row 2 date 2023-11-14 UTC; row 2 platform Synthetic Console.";
  claim.statement = fact.statement;
  return { value, fact, claim };
}

it.each(["en", "zh-CN", "zh-TW"] as const)("keeps dates and platforms together, with a closed original disclosure in %s", language => {
  const { value, claim } = datesFixture();
  const original = JSON.stringify(value);
  const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
    <JointReaderClaim value={value} claim={claim} />
  </InterfaceLanguageProvider>);
  const rows = screen.getAllByRole("listitem");
  expect(rows).toHaveLength(2);
  expect(rows[0]).toHaveTextContent("2020-09-15 UTC");
  expect(rows[0]).toHaveTextContent("Synthetic PC");
  expect(rows[0]).toHaveTextContent("Worldwide");
  expect(rows[1]).toHaveTextContent("2023-11-14 UTC");
  expect(rows[1]).toHaveTextContent("Synthetic Console");
  expect(rows[1]).not.toHaveTextContent("Worldwide");
  expect(screen.getByText(translateUi("Release dates recorded by IGDB", language))).toBeVisible();
  expect(container.textContent).not.toContain("Third row");
  const details = container.querySelector("details")!;
  expect(details.open).toBe(false);
  expect(details).toHaveTextContent(claim.statement);
  expect(JSON.stringify(value)).toBe(original);
});

it.each([undefined, {}, [[0]], [[Infinity, null, null, null, null]],
  [[0, 123, null, null, null]], [[253402300800, null, null, null, null]]])(
  "falls back without throwing when the projection cannot supply safe rows (%j)", raw => {
    const { value, fact } = datesFixture();
    value.igdb_projection!.release_dates = raw;
    expect(igdbReleases(value, fact, text => text)).toBeNull();
  }
);

it("preserves long Unicode component limits and excludes fields the saved fact did not contain", () => {
  const { value, fact } = datesFixture();
  const cjk = "界".repeat(79) + "…", game = "🎮".repeat(79) + "…";
  value.igdb_projection!.release_dates = [
    [1700000000, "界".repeat(81), "🎮".repeat(81), "R".repeat(80), "S".repeat(81)],
    [null, null, null, null, null]
  ];
  fact.statement = `IGDB reports release context: row 1 date 2023-11-14 UTC; row 1 label ${cjk}; row 1 platform ${game}; row 1 region ${"R".repeat(80)}; row 2 has no populated bounded release fields.`;
  const rows = igdbReleases(value, fact, text => text)!;
  expect(rows).toHaveLength(2);
  expect(rows[0]).toContain(game);
  expect(rows[0]).not.toContain("Release status");
  expect(rows[1]).toBe("Release date and conditions were not retained.");
});

it("does not rewrite a different claim, multi-fact claim, or inference", () => {
  const { value, fact, claim } = datesFixture();
  fact.locator = "/wrong";
  expect(igdbReleases(value, fact, text => text)).toBeNull();
  fact.locator = "json:igdb_game_profile_source_v1#/release_dates";
  fact.statement += " ";
  expect(igdbReleases(value, fact, text => text)).toBeNull();
  fact.statement = claim.statement;
  const { container, rerender } = render(<JointReaderClaim value={value} claim={{ ...claim, fact_ids: [fact.fact_id, "other"] }} />);
  expect(container.querySelector("ul")).toBeNull();
  rerender(<JointReaderClaim value={value} claim={{ ...claim, classification: "analysis_inference" }} />);
  expect(container.textContent).toBe(claim.statement);
  expect(container.querySelector("ul")).toBeNull();
});

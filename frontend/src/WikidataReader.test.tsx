import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import type { JointClaim, JointFact } from "./jointReport";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { wikidataPublication } from "./presentation/wikidataPublication";
import { jointFixture } from "./test/jointFixture";
import cases from "./test/wikidata-publication.json";

afterEach(() => vi.unstubAllGlobals());

it.each(["en", "zh-CN", "zh-TW"] as const)("presents date-local conditions and a keyboard-native original disclosure in %s", language => {
  const value = jointFixture();
  const sample = cases[0];
  value.wikidata_projection = sample.projection;
  const fact = sample.fact as JointFact;
  const claim = sample.claim as JointClaim;
  value.report.structured_facts = [fact];
  const before = JSON.stringify(value);
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(<InterfaceLanguageProvider initialLanguage={language}><JointReaderClaim value={value} claim={claim} /></InterfaceLanguageProvider>);
  const rows = screen.getAllByRole("listitem");
  expect(rows[0]).toHaveTextContent("2024-03");
  expect(rows[0]).toHaveTextContent("Q900");
  expect(rows[0]).not.toHaveTextContent("Q901");
  expect(rows[1]).toHaveTextContent("2025-04");
  expect(rows[1]).toHaveTextContent("Q901");
  expect(rows[1]).not.toHaveTextContent("Q900");
  expect(rows[0]).toHaveTextContent(language === "en" ? "month precision" : "精");
  const original = screen.getByText(claim.statement);
  expect(original).not.toBeVisible();
  fireEvent.click(screen.getByText(formatUi("Original saved date statement", language)));
  expect(original).toBeVisible();
  expect(JSON.stringify(value)).toBe(before);
  expect(fetch).not.toHaveBeenCalled();
});

it.each(cases)("matches Python's exact deterministic context including its bounded long variant", sample => {
  const value = jointFixture();
  value.wikidata_projection = sample.projection;
  const fact = sample.fact as JointFact;
  const copy = (text: string, values?: Readonly<Record<string, string | number>>) => formatUi(text, "en", values);
  const rows = wikidataPublication(value, fact, copy)!;
  expect(rows.length).toBe(sample.projection.statement_contexts.filter(row => row.mainsnak.property_id === "P577").length);
  expect(rows[0]).toContain("2024-03 (month precision)");
  expect(wikidataPublication(value, { ...fact, statement: fact.statement + " " }, copy)).toBeNull();
  expect(wikidataPublication(value, { ...fact, locator: "/other" }, copy)).toBeNull();
});

it("does not overwrite an inference or a different saved observation", () => {
  const value = jointFixture();
  value.wikidata_projection = cases[0].projection;
  value.report.structured_facts = [cases[0].fact as JointFact];
  const claim = { ...cases[0].claim, classification: "analysis_inference", statement: "Retained inference." } as JointClaim;
  const { rerender } = render(<InterfaceLanguageProvider initialLanguage="en"><JointReaderClaim value={value} claim={claim} /></InterfaceLanguageProvider>);
  expect(screen.getByText("Retained inference.")).toBeVisible();
  rerender(<InterfaceLanguageProvider initialLanguage="en"><JointReaderClaim value={value} claim={{ ...claim, classification: "observation", statement: "Unrecognized observation." }} /></InterfaceLanguageProvider>);
  expect(screen.getByText("Unrecognized observation.")).toBeVisible();
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});

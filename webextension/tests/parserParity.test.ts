import { readFileSync } from "node:fs";

import { JSDOM } from "jsdom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { captureCurrentSteamPage } from "../src/capture/captureCurrentPage";

type ExpectedOutcome = "success" | "source_structure_changed" | "source_identity_mismatch";

interface CandidateExpectation {
  canonical: string[];
  og_url: string[];
}

interface ParserParityCase {
  case_id: string;
  source_html: string;
  expected_capsule: string;
  steam_app_id: number;
  expected_title: string;
  expected_outcome: ExpectedOutcome;
  expected_short_description?: string;
  expected_about_text?: string;
  ignored_sentinels: string[];
  visible_sentinels: string[];
  candidate_expectation: CandidateExpectation;
}

interface ParserParityManifest {
  schema_version: "steam_store_webextension_parser_parity_fixture_v1";
  cases: ParserParityCase[];
}

const fixtureRoot = new URL("../test-fixtures/parser-parity/", import.meta.url);
const manifest = JSON.parse(
  readFileSync(new URL("manifest.json", fixtureRoot), "utf8")
) as ParserParityManifest;
const productionFormUrl = "https://store.steampowered.com/app/1145360/synthetic-quest/";

function checkedFixturePayload(name: string): string {
  const stored = readFileSync(new URL(name, fixtureRoot), "utf8");
  expect(stored.endsWith("\n"), `${name} must have a final LF`).toBe(true);
  expect(stored, `${name} must use LF only`).not.toContain("\r");
  return stored.slice(0, -1);
}

afterEach(() => vi.unstubAllGlobals());

describe("shared TypeScript/Python Steam parser parity fixtures", () => {
  for (const fixtureCase of manifest.cases) {
    it(`${fixtureCase.case_id} serializes the exact shared capsule`, () => {
      const source = checkedFixturePayload(fixtureCase.source_html);
      const expectedCapsule = checkedFixturePayload(fixtureCase.expected_capsule);
      const sourceDom = new JSDOM(source, { url: productionFormUrl });
      vi.stubGlobal("document", sourceDom.window.document);
      vi.stubGlobal("location", sourceDom.window.location);
      vi.stubGlobal("Node", sourceDom.window.Node);

      const capture = captureCurrentSteamPage();

      expect(capture.ok).toBe(true);
      if (!capture.ok) return;
      expect(capture.inside_before_url).toBe(productionFormUrl);
      expect(capture.inside_after_url).toBe(productionFormUrl);
      expect(sourceDom.window.location.href).toBe(productionFormUrl);
      expect(capture.page_html).toBe(expectedCapsule);
      expect(Array.from(capture.page_html)).toHaveLength(
        Array.from(expectedCapsule).length
      );
      expect(Array.from(capture.page_html).length).toBeLessThanOrEqual(32_768);
      expect(new TextEncoder().encode(capture.page_html).length).toBeLessThanOrEqual(
        131_072
      );

      const capsuleDom = new JSDOM(capture.page_html);
      const canonicalCandidates = Array.from(
        capsuleDom.window.document.querySelectorAll("link[rel=\"canonical\"]")
      ).map((element) => element.getAttribute("href"));
      const ogCandidates = Array.from(
        capsuleDom.window.document.querySelectorAll("meta[property=\"og:url\"]")
      ).map((element) => element.getAttribute("content"));
      expect(canonicalCandidates).toEqual(fixtureCase.candidate_expectation.canonical);
      expect(ogCandidates).toEqual(fixtureCase.candidate_expectation.og_url);

      for (const sentinel of fixtureCase.ignored_sentinels) {
        expect(capture.page_html, `${fixtureCase.case_id} retained ${sentinel}`).not.toContain(
          sentinel
        );
      }
      for (const visible of fixtureCase.visible_sentinels) {
        expect(capture.page_html, `${fixtureCase.case_id} dropped ${visible}`).toContain(
          visible
        );
      }

      if (fixtureCase.case_id === "accepted-marker-variants") {
        const bothMarkers = sourceDom.window.document.querySelectorAll(
          "meta[name][property]"
        );
        expect(bothMarkers).toHaveLength(1);
        expect(ogCandidates).toHaveLength(1);
      }
      if (fixtureCase.case_id === "accepted-empty-candidates") {
        expect(sourceDom.window.document.querySelectorAll("link")).toHaveLength(2);
        expect(sourceDom.window.document.querySelectorAll("meta")).toHaveLength(2);
        expect(canonicalCandidates).toHaveLength(1);
        expect(ogCandidates).toHaveLength(1);
      }
    });
  }
});

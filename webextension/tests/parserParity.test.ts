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
  source_html?: string;
  source_html_inline?: string;
  expected_capsule?: string;
  expected_capsule_inline?: string;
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
  python_strip_code_points: number[];
  python_non_strip_boundary_code_points: number[];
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

function casePayload(
  fixtureCase: ParserParityCase,
  fileKey: "source_html" | "expected_capsule",
  inlineKey: "source_html_inline" | "expected_capsule_inline"
): string {
  const fileName = fixtureCase[fileKey];
  const inline = fixtureCase[inlineKey];
  expect([fileName, inline].filter((value) => value !== undefined)).toHaveLength(1);
  return inline ?? checkedFixturePayload(fileName as string);
}

afterEach(() => vi.unstubAllGlobals());

describe("shared TypeScript/Python Steam parser parity fixtures", () => {
  for (const fixtureCase of manifest.cases) {
    it(`${fixtureCase.case_id} serializes the exact shared capsule`, () => {
      const source = casePayload(
        fixtureCase,
        "source_html",
        "source_html_inline"
      );
      const expectedCapsule = casePayload(
        fixtureCase,
        "expected_capsule",
        "expected_capsule_inline"
      );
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
      if (fixtureCase.case_id === "accepted-about-content-headings") {
        const headings = Array.from(
          capsuleDom.window.document.querySelectorAll(
            "#game_area_description h1, #game_area_description h2, " +
            "#game_area_description h3, #game_area_description h4, " +
            "#game_area_description h5, #game_area_description h6"
          )
        );
        expect(headings.map((heading) => heading.tagName.toLowerCase())).toEqual([
          "h1",
          "h2",
          "h4",
          "h6"
        ]);
        expect(headings.map((heading) => heading.textContent)).toEqual([
          "About This Game",
          "Feature One",
          "",
          "Feature Two"
        ]);
      }
    });
  }

  it("applies the complete manifest-owned Python strip set through real capture", () => {
    const expectedUrl = productionFormUrl;
    const allCodePoints = [
      ...manifest.python_strip_code_points.map((codePoint) => [codePoint, true] as const),
      ...manifest.python_non_strip_boundary_code_points.map(
        (codePoint) => [codePoint, false] as const
      )
    ];

    for (const [codePoint, strips] of allCodePoints) {
      const character = String.fromCodePoint(codePoint);
      const sourceDom = new JSDOM(
        "<!doctype html><html lang=\"en\"><head></head><body>" +
        "<div class=\"apphub_AppName\">Synthetic Quest</div>" +
        "<div class=\"game_description_snippet\">Whitespace authority.</div>" +
        "<div id=\"game_area_description\"><h2>About This Game</h2>" +
        "<p>Whitespace authority body.</p></div></body></html>",
        { url: productionFormUrl }
      );
      const document = sourceDom.window.document;
      const edgeLink = document.createElement("link");
      edgeLink.setAttribute("rel", `${character}canonical${character}`);
      edgeLink.setAttribute("href", expectedUrl);
      document.head.append(edgeLink);
      const candidateLink = document.createElement("link");
      candidateLink.setAttribute("rel", "canonical");
      candidateLink.setAttribute("href", character);
      document.head.append(candidateLink);
      const validOg = document.createElement("meta");
      validOg.setAttribute("property", "og:url");
      validOg.setAttribute("content", expectedUrl);
      document.head.append(validOg);
      const candidateOg = document.createElement("meta");
      candidateOg.setAttribute("property", "og:url");
      candidateOg.setAttribute("content", character);
      document.head.append(candidateOg);
      const wrappedOg = document.createElement("meta");
      wrappedOg.setAttribute("property", `${character}og:url${character}`);
      wrappedOg.setAttribute("content", "FORBIDDEN_WRAPPED_OG");
      document.head.append(wrappedOg);

      vi.stubGlobal("document", document);
      vi.stubGlobal("location", sourceDom.window.location);
      vi.stubGlobal("Node", sourceDom.window.Node);
      const capture = captureCurrentSteamPage();
      expect(capture.ok, `U+${codePoint.toString(16).toUpperCase()}`).toBe(true);
      if (!capture.ok) continue;
      const capsuleDom = new JSDOM(capture.page_html);
      const canonical = Array.from(
        capsuleDom.window.document.querySelectorAll("link[rel=\"canonical\"]")
      ).map((element) => element.getAttribute("href"));
      const og = Array.from(
        capsuleDom.window.document.querySelectorAll("meta[property=\"og:url\"]")
      ).map((element) => element.getAttribute("content"));
      expect(canonical, `canonical U+${codePoint.toString(16).toUpperCase()}`).toEqual(
        strips ? [expectedUrl] : [character]
      );
      expect(og, `OG U+${codePoint.toString(16).toUpperCase()}`).toEqual(
        strips ? [expectedUrl] : [expectedUrl, character]
      );
      expect(capture.page_html).not.toContain("FORBIDDEN_WRAPPED_OG");
      expect(capture.inside_before_url).toBe(productionFormUrl);
      expect(capture.inside_after_url).toBe(productionFormUrl);
      expect(Array.from(capture.page_html).length).toBeLessThanOrEqual(32_768);
      expect(new TextEncoder().encode(capture.page_html).length).toBeLessThanOrEqual(
        131_072
      );
      vi.unstubAllGlobals();
    }
  });
});

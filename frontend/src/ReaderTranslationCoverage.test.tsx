/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash } from "node:crypto";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { isJointReport } from "./jointReport";
import { JointReportResult } from "./JointReportResult";
import { formatUi, InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { SavedTranslation } from "./presentation/SavedTranslation";
import { ReadingNotes, translationReadingNotes } from "./presentation/ReportReadingNotes";
import { exclusionReadingNotes } from "./presentation/analysisExclusionNotes";
import { EXCLUSION_REASONS, type ReaderExclusion } from "./strategyExclusions";
import { missingReaderTranslations, translationSources, type ReportLanguage, type TranslationVersion } from "./reportLanguage";
import fixture from "./test/reader-unselected.json";
import inferenceFixture from "./test/joint-root.json";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("reads same-language comments exactly without relabeling an old %s revision", language => {
  const value = translated("joint-report-translation-v2", language);
  const sourceLanguage = language === "en" ? "english" : "schinese";
  const fact = value.report.structured_facts.find(row => row.kind === "player_text" && row.language === sourceLanguage &&
    value.presentation!.translations.some(saved => saved.unit_id === row.fact_id))!;
  expect(fact).toBeDefined();
  const before = JSON.stringify(value), network = vi.fn();
  vi.stubGlobal("fetch", network);
  const original = fact.statement;
  const savedText = value.presentation!.translations.find(row => row.unit_id === fact.fact_id)!.text;
  render(<SavedTranslation value={value} unitId={fact.fact_id} original={original} originalLanguage={fact.language} />);
  if (language === "zh-TW") {
    expect(screen.getByText(savedText)).toBeVisible();
    expect(screen.getByText(original)).not.toBeVisible();
    expect(screen.getByText(formatUi("AI translation · check the original when precision matters.", language))).toBeVisible();
  } else {
    expect(screen.getByText(original)).toBeVisible();
    expect(screen.queryByText(savedText)).not.toBeInTheDocument();
    expect(screen.queryByText(formatUi("AI translation · check the original when precision matters.", language))).not.toBeInTheDocument();
    expect(screen.queryByText(formatUi("Read original text", language))).not.toBeInTheDocument();
  }
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

function translated(version: TranslationVersion, language: ReportLanguage, source: unknown = fixture) {
  const value: unknown = structuredClone(source);
  if (!isJointReport(value)) throw new Error("Invalid retained-critic report fixture");
  value.descriptor.report_language = language;
  const sources = translationSources(value, version);
  value.presentation = {
    version, language,
    translations: sources.filter(row => row.modelEligible).map(row => ({
      unit_id: row.unitId, original_sha256: createHash("sha256").update(row.original).digest("hex"),
      text: "合成译文：" + row.original
    })),
    untranslated_unit_ids: sources.filter(row => !row.modelEligible).map(row => row.unitId),
    coverage: sources.some(row => !row.modelEligible) ? "partial" : "complete"
  };
  expect(isJointReport(value)).toBe(true);
  return value;
}

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("discloses old omitted excerpts in saved %s reports without rewriting or requests", language => {
  const value = translated("joint-report-translation-v1", language);
  const before = JSON.stringify(value), gaps = missingReaderTranslations(value);
  expect(gaps).toHaveLength(language === "en" ? 0 : 1);
  const omitted = translationSources(value).find(row => !value.presentation!.translations.some(saved => saved.unit_id === row.unitId))!;
  expect(value.presentation!.coverage).toBe("complete");
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <JointReportResult value={value} enabled={false} />
    <SavedTranslation value={value} unitId={omitted.unitId} original={omitted.original} />
  </InterfaceLanguageProvider>);
  const coverage = screen.queryByRole("region", { name: language === "en" ? "Reading notes" : language === "zh-CN" ? "阅读说明" : "閱讀說明" });
  const notice = screen.queryByText(formatUi("Original text · omitted from this older saved translation.", language));
  if (language === "en") {
    expect(coverage).not.toBeInTheDocument();
    expect(notice).not.toBeInTheDocument();
  } else {
    expect(coverage).toBeVisible();
    expect(notice).toBeVisible();
  }
  expect(screen.getByText(omitted.original)).toBeVisible();
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
  value.presentation!.version = "joint-report-translation-v2";
  expect(isJointReport(value)).toBe(false);
});

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("covers every retained critic excerpt in a new %s translation and rejects an omitted row", language => {
  const value = translated("joint-report-translation-v2", language);
  expect(missingReaderTranslations(value)).toEqual([]);
  const cited = new Set(value.report.report_claims.flatMap(row => row.fact_ids));
  const fact = value.report.structured_facts.find(row => row.kind === "critic_entry" && !cited.has(row.fact_id))!;
  expect(fact).toBeDefined();
  const row = value.presentation!.translations.find(row => row.unit_id === fact.fact_id)!;
  const original = translationSources(value).find(row => row.unitId === fact.fact_id)!.original;
  render(<SavedTranslation value={value} unitId={fact.fact_id} original={original} />);
  if (language === "en") {
    expect(screen.getByText(original)).toBeVisible();
    expect(screen.queryByText(row.text)).not.toBeInTheDocument();
    expect(screen.queryByText(/AI translation/)).not.toBeInTheDocument();
  } else {
    expect(screen.getByText(row.text)).toBeVisible();
    expect(screen.getByText(original)).not.toBeVisible();
  }
  value.presentation!.translations = value.presentation!.translations.filter(row => row.unit_id !== fact.fact_id);
  expect(isJointReport(value)).toBe(false);
});

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("keeps analysis and translation disclosures together in %s", language => {
  const value = translated("joint-report-translation-v3", language);
  const saved = value.presentation!;
  saved.translations = [];
  saved.untranslated_unit_ids = translationSources(value).map(unit => unit.unitId);
  saved.coverage = "partial";
  expect(isJointReport(value)).toBe(true);
  const exclusions = EXCLUSION_REASONS.map((reason, index): ReaderExclusion => {
    if (reason === "review_limitations_invalid")
      return { kind: "review_notes", unit_id: null, section: null, reason };
    if (reason === "summary_reference_invalid")
      return { kind: "summary", unit_id: "summary-missing", section: "executive_summary", reason };
    return { kind: "finding", unit_id: "omitted-" + index, section: null, reason };
  });
  const notes = [...exclusionReadingNotes(exclusions, language), ...translationReadingNotes(value, language)];
  expect(notes.length).toBeGreaterThan(8);
  expect(notes.length).toBeLessThanOrEqual(13);
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  const { container } = render(<ReadingNotes notes={notes} language={language} />);
  const items = container.querySelectorAll("details li");
  expect(items).toHaveLength(notes.length);
  notes.forEach((note, i) => {
    expect(items[i].textContent).toContain(note.summary);
    expect(items[i].textContent).toContain(note.explanation);
  });
  expect(network).not.toHaveBeenCalled();
});

it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("keeps valid v3 units and originals readable with an explicit %s validation gap", language => {
  const value = translated("joint-report-translation-v3", language);
  const units = translationSources(value);
  const fact = value.report.structured_facts.find(row => row.kind === "critic_entry" && units.some(unit => unit.unitId === row.fact_id))!;
  const omitted = units.find(unit => unit.unitId === fact.fact_id)!;
  const dependent = value.report.report_claims.filter(row => row.fact_ids.includes(fact.fact_id));
  const missing = new Set([fact.fact_id, ...dependent.map(row => row.claim_id)]);
  value.presentation!.translations = value.presentation!.translations.filter(row => !missing.has(row.unit_id));
  value.presentation!.untranslated_unit_ids = units.filter(row => missing.has(row.unitId) || !row.modelEligible).map(row => row.unitId);
  value.presentation!.coverage = "partial";
  expect(isJointReport(value)).toBe(true);
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  const before = JSON.stringify(value);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <JointReportResult value={value} enabled={false} />
    <SavedTranslation value={value} unitId={omitted.unitId} original={omitted.original} />
  </InterfaceLanguageProvider>);
  expect(screen.getByText(omitted.original)).toBeVisible();
  if (language !== "en") {
    const notes = translationReadingNotes(value, language);
    expect(notes.length).toBeGreaterThan(0);
    expect(screen.getAllByText(notes.map(row => row.summary).join(" "))[0]).toBeVisible();
    expect(screen.getByText(formatUi("Original text · no checked translation is available for this passage.", language))).toBeVisible();
  }
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
  value.presentation!.version = "joint-report-translation-v2";
  expect(isJointReport(value)).toBe(false);
});

it("rejects a v3 translated summary whose supporting translation was omitted", () => {
  const value = translated("joint-report-translation-v3", "zh-TW", inferenceFixture);
  const units = translationSources(value);
  const claim = value.report.report_claims.find(row => row.classification === "analysis_inference" && row.fact_ids.some(id => units.some(unit => unit.unitId === id)))!;
  expect(claim).toBeDefined();
  const fact = claim.fact_ids.find(id => units.some(unit => unit.unitId === id))!;
  value.presentation!.translations = value.presentation!.translations.filter(row => row.unit_id !== fact);
  value.presentation!.untranslated_unit_ids = units.filter(row => row.unitId === fact || !row.modelEligible).map(row => row.unitId);
  value.presentation!.coverage = "partial";
  expect(value.presentation!.translations.some(row => row.unit_id === claim.claim_id)).toBe(true);
  expect(isJointReport(value)).toBe(false);
});

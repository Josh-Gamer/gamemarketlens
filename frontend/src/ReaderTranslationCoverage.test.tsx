/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash } from "node:crypto";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { isJointReport } from "./jointReport";
import { JointReportResult } from "./JointReportResult";
import { formatUi, InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { SavedTranslation } from "./presentation/SavedTranslation";
import { missingReaderTranslations, translationSources, type ReportLanguage, type TranslationVersion } from "./reportLanguage";
import fixture from "./test/reader-unselected.json";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function translated(version: TranslationVersion, language: ReportLanguage) {
  const value: unknown = structuredClone(fixture);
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
  expect(gaps).toHaveLength(1);
  expect(value.presentation!.coverage).toBe("complete");
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <JointReportResult value={value} enabled={false} />
    <SavedTranslation value={value} unitId={gaps[0].unitId} original={gaps[0].original} />
  </InterfaceLanguageProvider>);
  expect(screen.getByText(formatUi("Translation is partial: this older saved translation omits some retained reader excerpts. Original text is still available.", language))).toBeVisible();
  expect(screen.getByText(formatUi("Original text · omitted from this older saved translation.", language))).toBeVisible();
  expect(screen.getByText(gaps[0].original)).toBeVisible();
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
  expect(screen.getByText(row.text)).toBeVisible();
  expect(screen.getByText(original)).not.toBeVisible();
  value.presentation!.translations = value.presentation!.translations.filter(row => row.unit_id !== fact.fact_id);
  expect(isJointReport(value)).toBe(false);
});

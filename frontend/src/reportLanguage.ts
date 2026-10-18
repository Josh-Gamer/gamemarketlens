/** Reader-only translation metadata; source evidence and original text stay immutable. */
import type { JointReportExport } from "./jointReport";
import { same } from "./jointSchema";

export type ReportLanguage = "en" | "zh-CN" | "zh-TW";
export interface ReportTranslation { unit_id: string; original_sha256: string; text: string }
export type TranslationVersion = "joint-report-translation-v1" | "joint-report-translation-v2" | "joint-report-translation-v3";
export const PRESENTATION_VERSION: TranslationVersion = "joint-report-translation-v3";
export interface JointReportPresentation {
  version: TranslationVersion;
  language: ReportLanguage;
  translations: ReportTranslation[];
  untranslated_unit_ids: string[];
  coverage: "complete" | "partial";
}
export interface TranslationSource {
  unitId: string; original: string; modelEligible: boolean;
}

/** Called after the original evidence graph has been validated. Hash binding is checked by the server. */
export function translationSources(value: JointReportExport, version: TranslationVersion = PRESENTATION_VERSION): TranslationSource[] {
  const cited = new Set(value.report.report_claims.flatMap(claim => claim.fact_ids));
  const units: TranslationSource[] = [];
  for (const fact of value.report.structured_facts) {
    const readerCritic = version !== "joint-report-translation-v1" && fact.kind === "critic_entry";
    if ((!cited.has(fact.fact_id) && !readerCritic) || !["metadata", "metadata_text", "store_text", "player_text", "critic_entry"].includes(fact.kind)) continue;
    if (fact.kind === "metadata" && (
      fact.stream === "igdb" && fact.locator === "json:igdb_game_profile_source_v1#/release_dates" ||
      fact.stream === "wikidata" && ["json:wikidata_game_profile_source_v1#/publication_dates",
        "json:wikidata_game_profile_source_v1#/statement_contexts"].includes(fact.locator))) continue;
    const original = fact.kind === "critic_entry"
      ? value.critic_evidence?.projection.reviews.find((_, i) => fact.locator === "/reviews/" + i)?.snippet
      : fact.statement;
    if (original == null) throw new Error("Translation has no saved original.");
    units.push({ unitId: fact.fact_id, original, modelEligible: fact.model_eligible });
  }
  const facts = new Map(value.report.structured_facts.map(fact => [fact.fact_id, fact]));
  for (const claim of value.report.report_claims) {
    if (claim.classification === "analysis_inference") units.push({
      unitId: claim.claim_id, original: claim.statement,
      modelEligible: claim.fact_ids.every(id => facts.get(id)?.model_eligible === true)
    });
  }
  return units;
}

/** Mirrors saved provenance on the server; a display preference is not language proof. */
export function matchingLanguageUnits(value: JointReportExport, language: ReportLanguage): Set<string> {
  const aliases: Record<ReportLanguage, string[]> = {
    en: ["en", "en-us", "en-gb", "english"],
    "zh-CN": ["zh-cn", "zh-hans", "schinese"],
    "zh-TW": ["zh-tw", "zh-hant", "tchinese"]
  };
  const facts = new Map(value.report.structured_facts.map(row => [row.fact_id, row]));
  return new Set(translationSources(value).filter(unit => {
    const fact = facts.get(unit.unitId);
    if (!fact) return false;
    const provenance = fact.kind === "critic_entry"
      ? value.critic_evidence?.projection.reviews.find((_, i) => fact.locator === "/reviews/" + i)?.language
      : fact.language;
    return provenance != null && aliases[language].includes(provenance.toLowerCase());
  }).map(unit => unit.unitId));
}

export function originalHasLanguage(value: JointReportExport, language: ReportLanguage): boolean {
  const matching = matchingLanguageUnits(value, language);
  return translationSources(value).every(unit => matching.has(unit.unitId));
}

const numbers = (value: string) => (value.match(/[0-9]+(?:[.,:/-][0-9]+)*/g) ?? []).sort();
const links = (value: string) => (value.match(/https?:\/\/[^\s<>"']+/g) ?? []).sort();
export function reportPresentationValid(value: JointReportExport): boolean {
  const presentation = value.presentation;
  const language = value.reader_language ?? value.descriptor.report_language;
  if (presentation == null) return value.reader_language == null ||
    originalHasLanguage(value, value.reader_language);
  if (language == null || presentation.language !== language) return false;
  try {
    const sources = translationSources(value, presentation.version), rows = presentation.translations;
    const allowed = sources.filter(row => row.modelEligible), translated = new Set(rows.map(row => row.unit_id));
    const partialUnits = presentation.version === "joint-report-translation-v3";
    const missing = sources.filter(row => partialUnits ? !translated.has(row.unitId) : !row.modelEligible);
    if (partialUnits && value.report.report_claims.some(claim =>
      translated.has(claim.claim_id) && claim.fact_ids.some(id => missing.some(unit => unit.unitId === id)))) return false;
    if (sources.length > 64 || translated.size !== rows.length ||
        rows.some(row => !allowed.some(unit => unit.unitId === row.unit_id)) ||
        !partialUnits && !same([...translated].sort(), allowed.map(row => row.unitId).sort()) ||
        !same(presentation.untranslated_unit_ids, missing.map(row => row.unitId)) ||
        presentation.coverage !== (missing.length ? "partial" : "complete") ||
        rows.reduce((count, row) => count + [...row.text].length, 0) > 120000) return false;
    return rows.every(row => {
      const source = allowed.find(unit => unit.unitId === row.unit_id)!;
      return row.text === row.text.trim() &&
        !/[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/.test(row.text) &&
        same(numbers(row.text), numbers(source.original)) && same(links(row.text), links(source.original));
    });
  } catch { return false; }
}

/** Current reader gaps may exceed the source set of an immutable v1 presentation. */
export function missingReaderTranslations(value: JointReportExport): TranslationSource[] {
  if (!value.presentation) return [];
  const translated = new Set(value.presentation.translations.map(row => row.unit_id));
  const matching = matchingLanguageUnits(value, value.presentation.language);
  return translationSources(value).filter(row => !translated.has(row.unitId) && !matching.has(row.unitId));
}

export const REPORT_LANGUAGE_NAMES: Readonly<Record<ReportLanguage, string>> = {
  en: "English", "zh-CN": "简体中文", "zh-TW": "繁體中文"
};

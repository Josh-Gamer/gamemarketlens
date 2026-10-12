import { jointFixture } from "./jointFixture";
import { translationSources, type ReportLanguage } from "../reportLanguage";
import type { ReportLanguageData, LanguageRevision } from "../reportLanguageVersions";
import type { JointReportExport } from "../jointReport";

export const languageRevision = (n: number) => "00000000-0000-0000-0000-" + n.toString(16).padStart(12, "0");
export function languageOriginal(): JointReportExport {
  const value = jointFixture();
  value.descriptor.report_language = "zh-CN";
  return value;
}
export function pendingLanguage(language: ReportLanguage = "zh-CN"): ReportLanguageData {
  return { report_id: languageOriginal().report.report_id, language, availability: "not_generated",
    source: null, state: "not_requested", attempt_id: null, current_revision: null, selected_revision: null,
    add_allowed: true, retry_allowed: false, retranslate_allowed: false, blocked_by: null, report: null,
    revisions: [], next_before: null };
}
export function revisionMetadata(n: number): LanguageRevision {
  return { revision_id: languageRevision(n), created_at: "2026-10-04T12:00:00Z",
    completed_at: "2026-10-04T12:01:00Z", coverage: "complete", version: "joint-report-translation-v2" };
}
export function completedLanguage(language: ReportLanguage = "zh-CN", n = 1, original = languageOriginal()): ReportLanguageData {
  const report = structuredClone(original), units = translationSources(report);
  const untranslated = units.filter(row => !row.modelEligible).map(row => row.unitId);
  report.reader_language = language;
  report.presentation = { version: "joint-report-translation-v2", language,
    translations: units.filter(row => row.modelEligible).map(row => ({
      unit_id: row.unitId, original_sha256: "a".repeat(64), text: language + " " + row.original
    })), untranslated_unit_ids: untranslated, coverage: untranslated.length ? "partial" : "complete" };
  return { ...pendingLanguage(language), report_id: report.report.report_id, availability: untranslated.length ? "partial" : "complete",
    source: "translation", state: "completed", attempt_id: languageRevision(n),
    current_revision: languageRevision(n), selected_revision: languageRevision(n), add_allowed: false,
    retry_allowed: !!untranslated.length, retranslate_allowed: !untranslated.length, report,
    revisions: [{ ...revisionMetadata(n), coverage: report.presentation.coverage }] };
}

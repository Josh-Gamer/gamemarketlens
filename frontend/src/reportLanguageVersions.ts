/** Owner-scoped saved language data; latest attempts never substitute for saved versions. */
import { keys, type Guard } from "./bffWire";
import { isJointReport, type JointReportExport } from "./jointReport";
import { same, stamp } from "./jointSchema";
import { missingReaderTranslations, originalHasLanguage,
  type ReportLanguage, type TranslationVersion } from "./reportLanguage";
import { isReportLanguage, revisionId, type ReportLanguageSelection } from "./reportLanguageSelection";
import type { TranslationState } from "./savedReportTranslation";

export type TranslationMode = "add" | "retry" | "retranslate";
export interface LanguageRevision {
  revision_id: string; created_at: string; completed_at: string;
  coverage: "complete" | "partial"; version: TranslationVersion;
}
export interface ReportLanguageData {
  report_id: string; language: ReportLanguage;
  availability: "not_generated" | "partial" | "complete";
  source: "original" | "translation" | null;
  state: Exclude<TranslationState, "pending">;
  attempt_id: string | null; current_revision: string | null; selected_revision: string | null;
  add_allowed: boolean; retry_allowed: boolean; retranslate_allowed: boolean;
  blocked_by: { language: ReportLanguage; state: "reserved" | "dispatched" | "settled" | "uncertain"; attempt_id: string } | null;
  report: JointReportExport | null;
  revisions: LanguageRevision[]; next_before: string | null;
}
function isRevision(value: unknown): value is LanguageRevision {
  return keys(value, ["revision_id", "created_at", "completed_at", "coverage", "version"]) &&
    revisionId(value.revision_id) && stamp(value.created_at) && stamp(value.completed_at) &&
    Date.parse(value.created_at) <= Date.parse(value.completed_at) &&
    (value.coverage === "complete" || value.coverage === "partial") &&
    (value.version === "joint-report-translation-v1" || value.version === "joint-report-translation-v2" ||
      value.version === "joint-report-translation-v3");
}
const active = ["reserved", "dispatched", "settled", "uncertain"];
const failed = ["failed_before_dispatch", "failed_after_settlement"];
const fields = ["report_id", "language", "availability", "source", "state", "attempt_id",
  "current_revision", "selected_revision", "add_allowed", "retry_allowed", "retranslate_allowed",
  "blocked_by", "report", "revisions", "next_before"];

export function reportLanguageGuard(original: JointReportExport,
  selection: ReportLanguageSelection): Guard<ReportLanguageData> {
  return (value): value is ReportLanguageData => {
    if (!keys(value, fields) || value.report_id !== original.report.report_id ||
        value.language !== selection.language ||
        !["not_requested", "completed", ...active, ...failed].includes(value.state as string) ||
        (value.state === "not_requested" ? value.attempt_id !== null : !revisionId(value.attempt_id)) ||
        ![value.current_revision, value.selected_revision, value.next_before].every(v => v === null || revisionId(v)) ||
        ![value.add_allowed, value.retry_allowed, value.retranslate_allowed].every(v => typeof v === "boolean") ||
        !Array.isArray(value.revisions) || value.revisions.length > 20 || !value.revisions.every(isRevision) ||
        new Set(value.revisions.map(row => row.revision_id)).size !== value.revisions.length ||
        value.next_before !== null && (value.revisions.length !== 20 ||
          value.next_before !== value.revisions[19].revision_id)) return false;
    const blocker = value.blocked_by;
    if (blocker !== null && (!keys(blocker, ["language", "state", "attempt_id"]) ||
        !isReportLanguage(blocker.language) || !active.includes(blocker.state as string) ||
        !revisionId(blocker.attempt_id))) return false;
    const replacement = value.state === "uncertain" && value.retry_allowed && blocker === null;
    if (active.includes(value.state as string) && !replacement &&
        (!blocker || blocker.language !== selection.language ||
          blocker.state !== value.state || blocker.attempt_id !== value.attempt_id)) return false;
    const retryable = replacement || failed.includes(value.state as string) ||
      value.state === "completed" && value.retry_allowed;
    if (value.add_allowed !== (!blocker && value.state === "not_requested" && value.source !== "original") ||
        value.retry_allowed !== (!blocker && !!retryable) ||
        value.retranslate_allowed !== (!blocker && value.state === "completed" && !value.retry_allowed) ||
        value.state === "not_requested" && value.current_revision !== null ||
        value.state === "completed" && value.current_revision === null) return false;
    if (selection.revision !== undefined && value.selected_revision !== selection.revision ||
        selection.revision === undefined && value.selected_revision !== value.current_revision) return false;
    if (value.availability === "not_generated") return value.report === null && value.source === null &&
      value.selected_revision === null && value.current_revision === null;
    if (!["partial", "complete"].includes(value.availability as string) || !isJointReport(value.report)) return false;
    const { presentation: _originalPresentation, reader_language: _originalLanguage, ...canonical } = original;
    const { presentation, reader_language: readerLanguage, ...derived } = value.report;
    if (!same(canonical, derived) ||
        (readerLanguage ?? presentation?.language ?? value.report.descriptor.report_language) !== selection.language) return false;
    if (value.source === "original") return presentation == null && value.selected_revision === null &&
      value.availability === "complete" && originalHasLanguage(original, selection.language);
    if (value.source !== "translation" || !presentation || !revisionId(value.selected_revision) ||
        !revisionId(value.current_revision) || presentation.language !== selection.language) return false;
    return value.availability === (missingReaderTranslations(value.report).length ? "partial" : "complete");
  };
}

import { exact, object } from "./jointSchema";
import type { JointReportExport } from "./jointReport";
import type { ReportLanguage } from "./reportLanguage";

export const reviewedOriginal = "2dcaeffde238bcd1919a8189c3a9afbeae5232d6953d46973e402dcb8184b20e";
const factorioOriginal = "7e9df9f18546e3ced4f4129895673878570e091f9eb2823489d6343649c7a67c";

export function reviewedOriginalFor(reportId: string) {
  if (reportId === "report-cb609f31f15f") return "078cc973fa7916edea10be5e193a8ee18b33341fed4e3b18d3bc5f2a17f0973f";
  return reportId === "report-463fab0a2339" ? factorioOriginal : reviewedOriginal;
}

export const readingFields = ["rationale", "limitations", "condition", "validation_metric", "stop_condition", "priority"] as const;
export const readingFieldLabels: Record<ReportLanguage, Record<typeof readingFields[number], string>> = {
  en: { rationale: "Rationale", limitations: "Limitations", condition: "Conditions", validation_metric: "Measure to check", stop_condition: "When to stop", priority: "Priority" },
  "zh-CN": { rationale: "依据", limitations: "局限", condition: "适用条件", validation_metric: "验证指标", stop_condition: "停止条件", priority: "优先级" },
  "zh-TW": { rationale: "依據", limitations: "限制", condition: "適用條件", validation_metric: "驗證指標", stop_condition: "停止條件", priority: "優先順序" }
};

const digest = (value: unknown) => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
export interface ReviewedParagraph {
  unit_id: string; section: string; text: string; credit: string;
  rationale?: string; limitations?: string; condition?: string; validation_metric?: string;
  stop_condition?: string; priority?: string; supporting: string[]; opposing: string[];
}
export interface ReviewedReading {
  version: "reviewed-reading-v1"; language: ReportLanguage; original_sha256: string;
  edition_sha256: string; review_sha256: string; paragraphs: ReviewedParagraph[];
}
export function reviewedReadingGuard(original: JointReportExport, language: ReportLanguage) {
  const facts = new Set(original.report.structured_facts.map(f => f.fact_id));
  const sections = new Set<string>(original.report.sections.map(s => s.section_id));
  const claims = new Map(original.report.report_claims.map(c => [c.claim_id, c]));
  return (v: unknown): v is ReviewedReading => {
    if (original.report.report_id === "report-cb609f31f15f" && language !== "zh-TW") return false;
    if (!exact(v, ["version", "language", "original_sha256", "edition_sha256", "review_sha256", "paragraphs"]) ||
      v.version !== "reviewed-reading-v1" || v.language !== language || v.original_sha256 !== reviewedOriginalFor(original.report.report_id) ||
      !digest(v.edition_sha256) || !digest(v.review_sha256) || !Array.isArray(v.paragraphs) ||
      !v.paragraphs.length || v.paragraphs.length > 64) return false;
    const seen = new Set<string>();
    return v.paragraphs.every((row: unknown) => {
      if (!object(row) || !exact(row, ["unit_id", "section", "text", "credit", "supporting", "opposing",
        ...readingFields.filter(k => Object.hasOwn(row, k))]) ||
        typeof row.unit_id !== "string" || !/^(claim-[a-f0-9]{12}|f-[a-z0-9-]{1,70})$/.test(row.unit_id) ||
        seen.has(row.unit_id) || typeof row.section !== "string" || !sections.has(row.section) ||
        typeof row.credit !== "string" || row.credit.length > 300 ||
        [row.text, ...readingFields.filter(k => Object.hasOwn(row,k)).map(k => row[k])].some(
          s => typeof s !== "string" || !s.length || s.length > 12000) ||
        !Array.isArray(row.supporting) || !row.supporting.length || row.supporting.length > 32 ||
        !Array.isArray(row.opposing) || row.opposing.length > 32) return false;
      const ids = [...row.supporting, ...row.opposing];
      if (ids.some(k => !facts.has(k)) || new Set(ids).size !== ids.length) return false;
      seen.add(row.unit_id);
      return !row.unit_id.startsWith("claim-") ||
        JSON.stringify(ids) === JSON.stringify(claims.get(row.unit_id)?.fact_ids);
    });
  };
}

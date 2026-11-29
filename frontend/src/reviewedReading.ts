import { exact, object } from "./jointSchema";
import type { JointReportExport } from "./jointReport";
import type { ReportLanguage } from "./reportLanguage";

export const reviewedOriginal = "2dcaeffde238bcd1919a8189c3a9afbeae5232d6953d46973e402dcb8184b20e";
const digest = (value: unknown) => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
export interface ReviewedParagraph {
  unit_id: string; section: string; text: string; credit: string;
  rationale?: string; limitations?: string; supporting: string[]; opposing: string[];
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
    if (!exact(v, ["version", "language", "original_sha256", "edition_sha256", "review_sha256", "paragraphs"]) ||
      v.version !== "reviewed-reading-v1" || v.language !== language || v.original_sha256 !== reviewedOriginal ||
      !digest(v.edition_sha256) || !digest(v.review_sha256) || !Array.isArray(v.paragraphs) ||
      !v.paragraphs.length || v.paragraphs.length > 64) return false;
    const seen = new Set<string>();
    return v.paragraphs.every((row: unknown) => {
      if (!object(row) || !exact(row, ["unit_id", "section", "text", "credit", "supporting", "opposing",
        ...["rationale", "limitations"].filter(k => Object.hasOwn(row, k))]) ||
        typeof row.unit_id !== "string" || !/^(claim-[a-f0-9]{12}|f-[a-z0-9-]{1,70})$/.test(row.unit_id) ||
        seen.has(row.unit_id) || typeof row.section !== "string" || !sections.has(row.section) ||
        typeof row.credit !== "string" || row.credit.length > 300 ||
        [row.text, ...["rationale","limitations"].filter(k => Object.hasOwn(row,k)).map(k => row[k])].some(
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

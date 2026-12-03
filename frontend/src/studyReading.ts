import { keys, reportId, utc } from "./bffWire";
import { JOINT_SECTIONS } from "./jointReport";
import type { ReportLanguage } from "./reportLanguage";
import type { StudyArm } from "./reportLanguageSelection";

export interface ReadingSource {
  key: string; source_id: string; source_name: string; source_url: string;
  text: string; locator: string; retrieved_at: string; qualifications: string[];
}
interface Paragraph {
  unit_id: string; text: string; credit: string; details: { label: string; text: string }[];
  supporting: string[]; opposing: string[];
}
export interface StudyReading {
  report_id: string; game_title: string; language: ReportLanguage; arm: StudyArm; edition_sha256: string;
  sections: { key: string; title: string; paragraphs: Paragraph[] }[]; evidence: ReadingSource[];
}
const text = (v: unknown, limit: number, empty = false): v is string =>
  typeof v === "string" && v.length <= limit && (empty || v.trim().length > 0);
const identifier = (v: unknown): v is string => typeof v === "string" && /^[a-zA-Z0-9_.:-]{1,160}$/.test(v);
function safeSource(value: unknown): boolean {
  if (value === "") return true;
  if (!text(value, 2000, false)) return false;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password;
  } catch { return false; }
}
export function studyReadingGuard(arm: StudyArm, language: ReportLanguage) {
  return (v: unknown): v is StudyReading => {
    if (!keys(v, ["report_id", "game_title", "language", "arm", "edition_sha256", "sections", "evidence"]) ||
      !reportId(v.report_id) || !text(v.game_title, 300) || v.arm !== arm || v.language !== language ||
      typeof v.edition_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(v.edition_sha256) ||
      !Array.isArray(v.sections) || v.sections.length !== JOINT_SECTIONS.length ||
      !Array.isArray(v.evidence) || v.evidence.length > 256) return false;
    const evidence = new Set<string>(), paragraphs = new Set<string>();
    for (const item of v.evidence) {
      if (!keys(item, ["key", "source_id", "source_name", "source_url", "text", "locator", "retrieved_at", "qualifications"]) ||
        !identifier(item.key) || evidence.has(item.key) || !identifier(item.source_id) || !text(item.source_name, 300) ||
        !safeSource(item.source_url) || !text(item.text, 12000) || !text(item.locator, 2048, true) || !utc(item.retrieved_at) ||
        !Array.isArray(item.qualifications) || item.qualifications.length > 32 ||
        !item.qualifications.every(part => text(part, 4000))) return false;
      evidence.add(item.key);
    }
    return v.sections.every((section, index) => {
      if (!keys(section, ["key", "title", "paragraphs"]) || section.key !== JOINT_SECTIONS[index] ||
        !text(section.title, 300) || !Array.isArray(section.paragraphs) || section.paragraphs.length > 64) return false;
      return section.paragraphs.every(row => {
        if (!keys(row, ["unit_id", "text", "credit", "details", "supporting", "opposing"]) ||
          !identifier(row.unit_id) || paragraphs.has(row.unit_id) || !text(row.text, 12000) ||
          !text(row.credit, 500, true) || !Array.isArray(row.details) || row.details.length > 6 ||
          !row.details.every(d => keys(d, ["label", "text"]) && text(d.label, 180) && text(d.text, 12000)) ||
          !Array.isArray(row.supporting) || !row.supporting.length || row.supporting.length > 32 ||
          !Array.isArray(row.opposing) || row.opposing.length > 32) return false;
        const cited = [...row.supporting, ...row.opposing];
        paragraphs.add(row.unit_id);
        return paragraphs.size <= 64 && new Set(cited).size === cited.length && cited.every(ref => evidence.has(ref));
      });
    });
  };
}

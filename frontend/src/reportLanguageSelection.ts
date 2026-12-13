/** Finite selectors only; never accept a caller-provided URL or query string. */
import { uuid } from "./bffWire";
import type { ReportLanguage } from "./reportLanguage";

/** PDF may explicitly retain mixed-language originals without selecting a translation. */
export type StudyArm = "baseline" | "candidate";
/** Immutable digest of the single previously claimed study PDF eligible for redelivery. */
export const STUDY_REDELIVERY_DIGEST = "73854ae952ddaaad1f8732da6926996f86bdf5b533fedea27bd0cab2a3732ac0";
export const STUDY_PDF_ONLY = {
  study: "baseline", language: "zh-CN", digest: STUDY_REDELIVERY_DIGEST, redelivery: "pdf-only",
  reportSha256: "79778ed12d7c3e8aad0c6284c03f175585e7a178726b67e9164e2a1d7f9fc12f",
} as const;
export interface PairDelivery {
  ordinal: "111" | "112" | "113" | "114" | "119" | "120" | "121" | "122" |
    "130" | "131" | "132" | "136" | "137" | "138" | "142" | "143" | "144" | "148" | "149" | "150" | "154" | "160" | "161" | "162" | "166" | "167" | "168" | "173" | "174" | "175" |
    "198" | "199" | "200" | "206" | "207" | "208" | "212" | "214" | "216" | "218" | "224" | "226" |
    "229" | "230" | "231" | "238" | "239" | "240" | "249" | "250" | "252" | "253" | "255" | "256" | "258" | "259" |
    "265" | "266" | "267" | "277" | "278" | "279";
  wording?: string;
  confirmation: string;
}
export interface ControlledDelivery {
  experiment: "controlled-pair-v1";
  registration: string;
  expected: string;
  lane: string;
}
export type StudyPdfSelection = typeof STUDY_PDF_ONLY |
  { study: StudyArm; language: ReportLanguage; reportId: string; digest: string; redelivery?: true; pair?: PairDelivery; controlled?: ControlledDelivery };
export type ReportPdfSelection = ReportLanguageSelection | "original" | { reviewed: ReportLanguage; digest: string } | StudyPdfSelection;

export interface ReportLanguageSelection {
  /** Saved EN/CN/TW version, independently of the initial request. */
  language: ReportLanguage;
  revision?: string;
  before?: string;
}
export function isReportLanguage(value: unknown): value is ReportLanguage {
  return value === "en" || value === "zh-CN" || value === "zh-TW";
}
export const revisionId = (value: unknown): value is string =>
  uuid(value) && value !== "00000000-0000-0000-0000-000000000000";

/** Report-page links contain only finite language/revision selectors, never private text. */
export function languageFromSearch(search: string): ReportLanguageSelection | undefined {
  const query = new URLSearchParams(search), language = query.get("language");
  if (!isReportLanguage(language) || query.getAll("language").length !== 1 ||
      [...query.keys()].some(key => key !== "language" && key !== "revision") ||
      query.getAll("revision").length > 1) return undefined;
  const revision = query.get("revision");
  if (revision !== null && !revisionId(revision)) return undefined;
  return { language, ...(revision ? { revision } : {}) };
}

export function languageQuery(selection?: ReportLanguageSelection, history = false): string {
  if (selection === undefined) return "";
  if (!isReportLanguage(selection.language) ||
      Object.keys(selection).some(key => !["language", "revision", "before"].includes(key)) ||
      selection.revision !== undefined && !revisionId(selection.revision) ||
      selection.before !== undefined && (!history || !revisionId(selection.before)) ||
      selection.revision !== undefined && selection.before !== undefined) {
    throw new Error("Invalid report language selection.");
  }
  return "?language=" + selection.language +
    (selection.revision !== undefined ? "&revision=" + selection.revision :
      selection.before !== undefined ? "&before=" + selection.before : "");
}

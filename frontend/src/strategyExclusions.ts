/** Closed omission metadata; rejected provider prose never enters this projection. */
import { keys, type Guard } from "./bffWire";
import { JOINT_SECTIONS } from "./jointReport";
import { key, one } from "./strategyWirePrimitives";

export const EXCLUSION_REASONS = [
  "numeric_wording_invalid", "finding_content_invalid", "summary_reference_invalid",
  "review_wording_invalid", "review_missing", "review_incomplete", "review_rejected",
  "review_limitations_invalid", "evidence_not_permitted",
] as const;
export type ExclusionReason = typeof EXCLUSION_REASONS[number];
export interface ReaderExclusion {
  kind: "finding" | "summary" | "review_notes";
  unit_id: string | null;
  section: typeof JOINT_SECTIONS[number] | null;
  reason: ExclusionReason;
}
export const readerExclusion: Guard<ReaderExclusion> = (v): v is ReaderExclusion => {
  if (!keys(v, ["kind", "unit_id", "section", "reason"]) ||
    !one(v.reason, EXCLUSION_REASONS) || !(v.section === null || one(v.section, JOINT_SECTIONS))) return false;
  if (v.kind === "summary") return key(v.unit_id) && v.section === "executive_summary" && v.reason === "summary_reference_invalid";
  if (v.kind === "review_notes") return v.unit_id === null && v.section === null && v.reason === "review_limitations_invalid";
  return v.kind === "finding" && key(v.unit_id) &&
    !one(v.reason, ["summary_reference_invalid", "review_limitations_invalid"]);
};

import type { CommercialPresentation } from "./commercialWire";

export const validCommercialSelection = (value: string): boolean => value === "none" ||
  /^commercial_target:(?:[0-9a-f]{64}|not_saved)(?:,commercial_comparisons:(?:[0-9a-f]{64}|not_saved))?(?:,audience:(?:[0-9a-f]{64}|not_saved))?$/.test(value);
export function commercialSelection(value: CommercialPresentation | null): string {
  if (value === null) return "none";
  const phases = value.phases.map(slot => slot.phase + ":" + (slot.material?.saved_sha256 ?? "not_saved"));
  if (value.audience) phases.push("audience:" + (value.audience.material?.bundle_sha256 ?? "not_saved"));
  return phases.join(",");
}

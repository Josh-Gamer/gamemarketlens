/** Exact source identities for private joint reports; never coerce IDs between providers. */
import { exact, integer, text } from "./jointSchema";

export type CanonicalSource = "IGDB" | "Wikidata" | "Steam";
export type JointSelection =
  { igdb_id: number; selected_title: string; research_object_revision: number } |
  { canonical_source: "Wikidata" | "Steam"; canonical_source_id: string;
    selected_title: string; research_object_revision: number };
export interface SelectedJointResearchObject {
  provider: "igdb" | "wikidata" | "steam";
  sourceGameId: string | number;
  title: string;
  selectionRevision: number;
}
export function nativeId(source: unknown, id: unknown): id is string {
  return typeof id === "string" && (source === "Wikidata" ? /^Q[1-9][0-9]{0,19}$/.test(id) :
    source === "Steam" && /^[1-9][0-9]{0,9}$/.test(id) && integer(Number(id), 1, 4294967295));
}
export function isJointSelection(value: unknown): value is JointSelection {
  const base = ["selected_title", "research_object_revision"];
  return ((exact(value, ["igdb_id", ...base]) && integer(value.igdb_id, 1)) ||
    (exact(value, ["canonical_source", "canonical_source_id", ...base]) &&
      nativeId(value.canonical_source, value.canonical_source_id))) &&
    text(value.selected_title, 180) && value.selected_title === value.selected_title.trim() &&
    !/[\u0000-\u001f\u007f]/.test(value.selected_title) && integer(value.research_object_revision, 1);
}
export function selectionSource(selection: JointSelection): CanonicalSource {
  return "igdb_id" in selection ? "IGDB" : selection.canonical_source;
}
export function selectionId(selection: JointSelection): string {
  return "igdb_id" in selection ? String(selection.igdb_id) : selection.canonical_source_id;
}
export function selectedJoint(selection: JointSelection): SelectedJointResearchObject {
  return { provider: selectionSource(selection).toLowerCase() as SelectedJointResearchObject["provider"],
    sourceGameId: selectionId(selection), title: selection.selected_title,
    selectionRevision: selection.research_object_revision };
}

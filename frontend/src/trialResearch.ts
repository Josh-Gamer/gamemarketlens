import { isGameIdentityMatchResolveData, type GameIdentityMatchResolveData, type GameIdentityMatchResolveRequest } from "./gameIdentityMatches";
import { exact, object, stamp } from "./jointSchema";
import { nativeId, type CanonicalSource } from "./jointSelection";

export interface TrialSearch {
  operation: "trial_game_search";
  matches: GameIdentityMatchResolveData;
  ends_at: string | null;
  canonical_sources?: CanonicalSource[];
}
interface IgdbTrialSelection {
  igdb_id: number;
  selected_title: string;
  language: "en" | "zh-CN" | "zh-TW";
  wikidata_qid?: string | null;
  exclude_ambiguous_wikidata?: true;
}
export type TrialSelection = IgdbTrialSelection | {
  canonical_source: "Wikidata" | "Steam"; canonical_source_id: string;
  exclude_ambiguous_igdb?: true;
  selected_title: string; language: "en" | "zh-CN" | "zh-TW";
};
export function isTrialSearch(value: unknown, input: GameIdentityMatchResolveRequest): value is TrialSearch {
  const fields = ["operation", "matches", "ends_at"];
  if (object(value) && Object.hasOwn(value, "canonical_sources")) fields.push("canonical_sources");
  return exact(value, fields) && value.operation === "trial_game_search" &&
    (value.canonical_sources === undefined || Array.isArray(value.canonical_sources) &&
      value.canonical_sources.length > 0 && value.canonical_sources.length <= 3 &&
      new Set(value.canonical_sources).size === value.canonical_sources.length &&
      value.canonical_sources.every(source => ["IGDB", "Wikidata", "Steam"].includes(source))) &&
    (value.ends_at === null || stamp(value.ends_at)) && isGameIdentityMatchResolveData(value.matches, input);
}
export function trialSelectionMatches(selection: import("./jointSelection").JointSelection, input: TrialSelection): boolean {
  return selection.selected_title === input.selected_title && ("igdb_id" in input ?
    "igdb_id" in selection && selection.igdb_id === input.igdb_id :
    "canonical_source" in selection && nativeId(input.canonical_source, input.canonical_source_id) &&
      selection.canonical_source === input.canonical_source && selection.canonical_source_id === input.canonical_source_id);
}

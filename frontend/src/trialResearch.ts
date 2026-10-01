import { isGameIdentityMatchResolveData, type GameIdentityMatchResolveData, type GameIdentityMatchResolveRequest } from "./gameIdentityMatches";
import { exact, stamp } from "./jointSchema";

export interface TrialSearch {
  operation: "trial_game_search";
  matches: GameIdentityMatchResolveData;
  ends_at: string | null;
}
export interface TrialSelection {
  igdb_id: number;
  selected_title: string;
  language: "en" | "zh-CN" | "zh-TW";
  wikidata_qid?: string | null;
}
export function isTrialSearch(value: unknown, input: GameIdentityMatchResolveRequest): value is TrialSearch {
  return exact(value, ["operation", "matches", "ends_at"]) && value.operation === "trial_game_search" &&
    (value.ends_at === null || stamp(value.ends_at)) && isGameIdentityMatchResolveData(value.matches, input);
}

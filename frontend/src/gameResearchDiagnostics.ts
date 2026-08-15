import type {
  GameIdentityMatchInputValues,
  GameIdentityMatchResolveData,
  SelectedGameIdentity
} from "./gameIdentityMatches";

export interface GameResearchDiagnosticsSnapshot {
  request: GameIdentityMatchInputValues;
  result: GameIdentityMatchResolveData | null;
  selected: SelectedGameIdentity | null;
  profileDispatchFamily: "igdb" | "wikidata" | "igdb_wikidata" | null;
  steamEligible: boolean;
}

import type { GameIdentityCandidate } from "./gameIdentity";
import type { WikidataIdentityCandidate } from "./wikidataIdentity";

export type IdentitySearchProvider = "wikidata" | "igdb";

export type ProviderSearchStatus =
  | "idle"
  | "searching"
  | "completed"
  | "empty"
  | "unavailable"
  | "failed"
  | "canceled";

export type ProgressiveIdentityCandidate =
  | { provider: "igdb"; candidate: GameIdentityCandidate }
  | { provider: "wikidata"; candidate: WikidataIdentityCandidate };

export interface ProviderSearchState {
  provider: IdentitySearchProvider;
  status: ProviderSearchStatus;
  candidateCount: number;
  arrivalSequence: number | null;
  warnings: string[];
  error: string | null;
}

export interface ProgressiveIdentityResultGroup {
  provider: IdentitySearchProvider;
  arrivalSequence: number;
  candidates: ProgressiveIdentityCandidate[];
  warnings: string[];
}

export const IDENTITY_SEARCH_PROVIDERS = ["wikidata", "igdb"] as const;

export const IDENTITY_PROVIDER_LABELS: Record<IdentitySearchProvider, string> = {
  wikidata: "Wikidata",
  igdb: "IGDB"
};

export function initialProviderSearchStates(): Record<
  IdentitySearchProvider,
  ProviderSearchState
> {
  return {
    wikidata: {
      provider: "wikidata",
      status: "idle",
      candidateCount: 0,
      arrivalSequence: null,
      warnings: [],
      error: null
    },
    igdb: {
      provider: "igdb",
      status: "idle",
      candidateCount: 0,
      arrivalSequence: null,
      warnings: [],
      error: null
    }
  };
}

export function appendProgressiveResultGroup(
  groups: ProgressiveIdentityResultGroup[],
  group: ProgressiveIdentityResultGroup
): ProgressiveIdentityResultGroup[] {
  if (group.candidates.length === 0 ||
      group.candidates.some((item) => item.provider !== group.provider) ||
      groups.some((item) => item.provider === group.provider)) return groups;
  return [...groups, group];
}

export function providerStatusLabel(state: ProviderSearchState): string {
  if (state.status === "idle") return "Not searched";
  if (state.status === "searching") return "Searching";
  if (state.status === "completed") {
    return `${state.candidateCount} result${state.candidateCount === 1 ? "" : "s"}`;
  }
  if (state.status === "empty") return "No results";
  if (state.status === "unavailable") return "Unavailable";
  if (state.status === "failed") return "Failed";
  return "Canceled";
}

export function arrivalLabel(sequence: number): string {
  if (sequence === 1) return "arrived first";
  if (sequence === 2) return "arrived second";
  return `arrival ${sequence}`;
}

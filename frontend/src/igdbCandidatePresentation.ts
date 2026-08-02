import type { GameIdentityCandidate } from "./gameIdentity";

const MAX_DISPLAYABLE_UNIX_SECONDS = 253_402_300_799;

export const UNKNOWN_FIRST_RELEASE_YEAR = "Unknown" as const;

export interface IgdbCandidatePresentation {
  firstReleaseYear: string;
  versionTitle: string | null;
  versionParent: string | null;
  parentGame: string | null;
  alternativeTitles: string[];
  localizedTitles: string[];
  matchReasons: string[];
  ambiguityNotes: string[];
}

export function formatFirstReleaseYear(value: unknown): string {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value <= 0 ||
      value > MAX_DISPLAYABLE_UNIX_SECONDS) return UNKNOWN_FIRST_RELEASE_YEAR;
  const date = new Date(value * 1_000);
  if (Number.isNaN(date.getTime())) return UNKNOWN_FIRST_RELEASE_YEAR;
  const year = date.getUTCFullYear();
  return year >= 1970 && year <= 9999
    ? String(year)
    : UNKNOWN_FIRST_RELEASE_YEAR;
}

export function presentIgdbCandidate(
  candidate: GameIdentityCandidate
): IgdbCandidatePresentation {
  return {
    firstReleaseYear: formatFirstReleaseYear(
      candidate.release_context.first_release_date
    ),
    versionTitle: candidate.version_or_parent_context.version_title,
    versionParent: candidate.version_or_parent_context.version_parent?.name ?? null,
    parentGame: candidate.version_or_parent_context.parent_game?.name ?? null,
    alternativeTitles: [...candidate.alternative_titles],
    localizedTitles: [...candidate.localized_titles],
    matchReasons: [...candidate.match_reasons],
    ambiguityNotes: [...candidate.ambiguity_notes]
  };
}

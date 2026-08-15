import {
  createCompetitorCandidate,
  type CompetitorMappingCandidate
} from "./competitorCandidate";
import type {
  SteamNewsAppResult,
  SteamNewsCandidateFetchData,
  SteamNewsSourceCandidate
} from "./types";

const UINT32_MAX = 4_294_967_295;
const MAX_APP_IDS = 5;
const SOURCE_CANDIDATE_KEYS = [
  "candidate_id",
  "source_contract",
  "source_family",
  "collection_method",
  "app_id",
  "news_gid",
  "title",
  "source_url",
  "is_external_url",
  "feed_label",
  "feed_name",
  "published_at_unix",
  "published_at_utc",
  "fetched_at_utc",
  "source_excerpt",
  "tags"
] as const;

export type SteamNewsReviewState = "candidate" | "deferred" | "excluded";

export type SteamNewsAppIdParseResult =
  | { success: true; appIds: number[] }
  | { success: false; message: string };

export interface SteamNewsCompetitorLink {
  competitorId: string;
  candidateNumber: number;
}

function hasExactKeys(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === keys.length &&
    keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

function isUint32(value: unknown): value is number {
  return Number.isInteger(value) && Number(value) >= 1 && Number(value) <= UINT32_MAX;
}

function isSafeSourceUrl(value: unknown): value is string {
  if (typeof value !== "string" || value.length < 1 || value.length > 2_048) return false;
  try {
    const parsed = new URL(value);
    return ["http:", "https:"].includes(parsed.protocol) && Boolean(parsed.hostname) &&
      !parsed.username && !parsed.password && ["", "80", "443"].includes(parsed.port);
  } catch {
    return false;
  }
}

export function parseSteamNewsAppIds(input: string): SteamNewsAppIdParseResult {
  const normalized = input.trim();
  if (!normalized) {
    return { success: false, message: "Enter 1 to 5 Steam AppIDs." };
  }
  if (/(^|,)\s*(,|$)/.test(normalized)) {
    return { success: false, message: "Remove empty AppID entries." };
  }
  const tokens = normalized.split(/[,\s]+/);
  if (tokens.length > MAX_APP_IDS) {
    return { success: false, message: "Enter no more than 5 Steam AppIDs." };
  }
  const appIds: number[] = [];
  for (const token of tokens) {
    if (!/^[0-9]+$/.test(token)) {
      return {
        success: false,
        message: `AppID “${token}” must be a positive decimal integer.`
      };
    }
    const value = Number(token);
    if (!Number.isSafeInteger(value) || value < 1 || value > UINT32_MAX) {
      return {
        success: false,
        message: `AppID “${token}” must be between 1 and ${UINT32_MAX}.`
      };
    }
    if (appIds.includes(value)) {
      return { success: false, message: `AppID ${value} is duplicated.` };
    }
    appIds.push(value);
  }
  return { success: true, appIds };
}

function candidateOrdinal(candidateId: unknown, appId: number): number | null {
  if (typeof candidateId !== "string") return null;
  const prefix = `steam-news-${appId}-`;
  if (!candidateId.startsWith(prefix)) return null;
  const suffix = candidateId.slice(prefix.length);
  if (!/^[1-5]$/.test(suffix)) return null;
  return Number(suffix);
}

function isCandidate(
  value: unknown,
  appId: number,
  fetchedAt: string
): value is SteamNewsSourceCandidate {
  if (!hasExactKeys(value, SOURCE_CANDIDATE_KEYS)) return false;
  return candidateOrdinal(value.candidate_id, appId) !== null &&
    value.source_contract === "steam_news_candidate_v1" &&
    value.source_family === "official_steam_news" &&
    value.collection_method === "official_public_api" &&
    value.app_id === appId && typeof value.news_gid === "string" && value.news_gid.length > 0 &&
    typeof value.title === "string" && value.title.length > 0 &&
    isSafeSourceUrl(value.source_url) &&
    typeof value.is_external_url === "boolean" &&
    typeof value.feed_label === "string" && value.feed_label.length > 0 &&
    typeof value.feed_name === "string" && value.feed_name.length > 0 &&
    Number.isInteger(value.published_at_unix) && Number(value.published_at_unix) >= 0 &&
    typeof value.published_at_utc === "string" && value.published_at_utc.length > 0 &&
    value.fetched_at_utc === fetchedAt && typeof value.source_excerpt === "string" &&
    Array.isArray(value.tags) && value.tags.every((tag) => typeof tag === "string");
}

function isAppResult(value: unknown, fetchedAt: string): value is SteamNewsAppResult {
  if (!hasExactKeys(value, ["app_id", "candidate_count", "candidates"]) ||
      !isUint32(value.app_id) || !Array.isArray(value.candidates) ||
      !Number.isInteger(value.candidate_count) || value.candidate_count !== value.candidates.length ||
      value.candidates.length > 5) return false;
  let previousOrdinal = 0;
  for (const candidate of value.candidates) {
    if (!isCandidate(candidate, value.app_id, fetchedAt)) return false;
    const ordinal = candidateOrdinal(candidate.candidate_id, value.app_id);
    if (ordinal === null || ordinal <= previousOrdinal) return false;
    previousOrdinal = ordinal;
  }
  return true;
}

export function isSteamNewsCandidateFetchData(
  value: unknown
): value is SteamNewsCandidateFetchData {
  if (!hasExactKeys(value, [
    "operation",
    "source_contract",
    "requested_app_ids",
    "fetched_at_utc",
    "app_results",
    "total_candidate_count"
  ]) || value.operation !== "steam_news_candidate_fetch" ||
      value.source_contract !== "steam_news_candidate_v1" ||
      typeof value.fetched_at_utc !== "string" || !value.fetched_at_utc ||
      !Array.isArray(value.requested_app_ids) || value.requested_app_ids.length < 1 ||
      value.requested_app_ids.length > MAX_APP_IDS ||
      !value.requested_app_ids.every(isUint32) ||
      new Set(value.requested_app_ids).size !== value.requested_app_ids.length ||
      !Array.isArray(value.app_results) ||
      !value.app_results.every((group) => isAppResult(group, value.fetched_at_utc as string)) ||
      !Number.isInteger(value.total_candidate_count)) return false;
  const requested = value.requested_app_ids as number[];
  const groups = value.app_results as SteamNewsAppResult[];
  let requestPosition = -1;
  for (const group of groups) {
    const nextPosition = requested.indexOf(group.app_id, requestPosition + 1);
    if (nextPosition < 0) return false;
    requestPosition = nextPosition;
  }
  const total = groups.reduce((sum, group) => sum + group.candidate_count, 0);
  return value.total_candidate_count === total && total <= 25;
}

export function setSteamNewsReviewState(
  current: Record<string, SteamNewsReviewState>,
  candidateId: string,
  state: SteamNewsReviewState
): Record<string, SteamNewsReviewState> {
  return { ...current, [candidateId]: state };
}

export function planSteamNewsCompetitorDraft(
  candidate: SteamNewsSourceCandidate,
  id: string
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    source_label: `Steam News · AppID ${candidate.app_id} · ${candidate.feed_label}`,
    source_url: candidate.source_url,
    source_type: "official Steam news"
  };
}

export function currentSteamNewsCompetitorLink(
  candidateId: string,
  createdCompetitorIds: Readonly<Record<string, string>>,
  competitors: readonly CompetitorMappingCandidate[]
): SteamNewsCompetitorLink | null {
  const competitorId = createdCompetitorIds[candidateId];
  if (!competitorId) return null;
  const index = competitors.findIndex((candidate) => candidate.id === competitorId);
  return index < 0 ? null : { competitorId, candidateNumber: index + 1 };
}

import type { GameIdentityMatch, ProviderIdentityRecord } from "./gameIdentityMatches";

/** No provider request: inspect at most ten already-returned identity records. */
export const STEAM_CANDIDATE_BUDGET = { records: 10, externalIdsPerRecord: 24, requests: 0, modelCalls: 0 } as const;
export function steamAppIdFromInput(raw: string): number | null {
  let value = raw.trim();
  if (!/^[1-9][0-9]{0,9}$/.test(value)) {
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || url.hostname !== "store.steampowered.com" ||
          url.port || url.username || url.password || url.hash ||
          !/^\/app\/([1-9][0-9]{0,9})(?:\/[^/?#]*)?\/?$/.test(url.pathname)) return null;
      value = url.pathname.split("/")[2];
    } catch { return null; }
  }
  const id = Number(value);
  return Number.isSafeInteger(id) && id > 0 && id <= 4_294_967_295 ? id : null;
}
export interface SteamCandidate {
  appId: number;
  title: string;
  storeUrl: string;
  sources: Array<{ record: ProviderIdentityRecord; url: string; basis: string }>;
}
export interface SteamDiscovery {
  candidates: SteamCandidate[];
  issues: string[];
  reliableUnique: boolean;
  blocked: boolean;
}
export function discoverSteamCandidates(
  records: readonly ProviderIdentityRecord[], match: GameIdentityMatch
): SteamDiscovery {
  const issues = [...match.ambiguity_notes, ...match.relation_notes];
  const hard = match.hard_conflict_reason_codes;
  issues.push(...hard.map(code => "Identity conflict: " + code.replaceAll("_", " ")));
  const selected = records.filter(record => match.member_record_ids.includes(record.record_id));
  if (records.length > STEAM_CANDIDATE_BUDGET.records || selected.some(record =>
    record.external_identifiers.length > STEAM_CANDIDATE_BUDGET.externalIdsPerRecord)) {
    return { candidates: [], issues: ["Candidate discovery exceeded its fixed input budget."], reliableUnique: false, blocked: true };
  }
  const candidates = new Map<number, SteamCandidate>();
  for (const record of selected) {
    for (const external of record.external_identifiers) {
      if (external.source.toLowerCase() !== "steam") continue;
      // Provider IDs must be IDs; URL parsing is reserved for the user's fallback.
      const id = /^[1-9][0-9]{0,9}$/.test(external.uid) ? steamAppIdFromInput(external.uid) : null;
      if (!id || !record.entity_url) {
        issues.push("A Steam identifier has no valid AppID or exact source link; it cannot be recommended.");
        continue;
      }
      const candidate = candidates.get(id) ?? {
        appId: id, title: external.name ?? record.display_title,
        storeUrl: "https://store.steampowered.com/app/" + id + "/", sources: []
      };
      candidate.sources.push({ record, url: record.entity_url,
        basis: record.provider === "wikidata" ? "Wikidata P1733 external identifier" : "IGDB Steam external identifier" });
      candidates.set(id, candidate);
    }
  }
  if (candidates.size > 1) issues.push("Conflicting or ambiguous Steam identifiers. Compare the source records and confirm one candidate explicitly.");
  if (match.match_classification === "possible_match" || match.match_classification === "unresolved")
    issues.push("Similar names are candidate evidence only; they do not establish the same game.");
  const reliableUnique = candidates.size === 1 && hard.length === 0 && issues.length === 0 &&
    ["strong_match", "single_source"].includes(match.match_classification);
  return { candidates: [...candidates.values()], issues: [...new Set(issues)], reliableUnique, blocked: hard.length > 0 };
}

import { instant, keys, utc } from "./bffWire";
import { integer, list, one } from "./strategyWirePrimitives";

export const playFlags = ["campaigncoop", "dropin", "lancoop", "offlinecoop",
  "onlinecoop", "splitscreen", "splitscreenonline"] as const;
export const playCounts = ["offlinecoopmax", "offlinemax", "onlinecoopmax", "onlinemax"] as const;
export type PlayFeatures = Record<typeof playFlags[number], boolean | null> &
  Record<typeof playCounts[number], number | null>;
export interface PlayRow {
  source_index: number; id: number; game: number;
  platform: { id: number; name: string | null } | null;
  features: PlayFeatures;
}
export interface PlayCoverage {
  version: "igdb-multiplayer-modes-v1"; igdb_id: number; retrieved_at: string;
  scope: "exact_igdb_game_record"; completeness: "bounded_supplier_list";
  absence: "unknown_not_unsupported"; zero_ceiling: "retained_not_a_known_player_limit";
  state: "available" | "partial" | "unavailable"; rows: PlayRow[];
  omissions: { source_index: number; reason: "invalid_row" | "foreign_game" | "duplicate_id" | "conflicting_platform" }[];
  returned_count: number | null;
  reason: "not_returned" | "null" | "empty" | "invalid_shape" | "too_many_relations" | "no_valid_rows" | null;
}
const id = (v: unknown): v is number => integer(v, 1, 2_147_483_647);
function coherent(f: PlayFeatures) {
  return !((f.offlinecoopmax && (f.offlinecoop === false || f.offlinemax && f.offlinecoopmax > f.offlinemax)) ||
    (f.onlinecoopmax && (f.onlinecoop === false || f.onlinemax && f.onlinecoopmax > f.onlinemax)));
}
function playRow(v: unknown): v is PlayRow {
  if (!keys(v, ["source_index", "id", "game", "platform", "features"]) ||
    !integer(v.source_index, 0, 63) || !id(v.id) || !id(v.game) ||
    !(v.platform === null || keys(v.platform, ["id", "name"]) && id(v.platform.id) &&
      (v.platform.name === null || typeof v.platform.name === "string" &&
        [...v.platform.name].length > 0 && [...v.platform.name].length <= 96 &&
        new TextEncoder().encode(v.platform.name).byteLength <= 384 &&
        v.platform.name.trim() === v.platform.name && !/[\p{Cc}\p{Cf}\p{Cs}]/u.test(v.platform.name))) ||
    !keys(v.features, [...playFlags, ...playCounts])) return false;
  const f = v.features;
  return playFlags.every(k => f[k] === null || typeof f[k] === "boolean") &&
    playCounts.every(k => f[k] === null || integer(f[k], 0, 2_147_483_647)) &&
    coherent(f as PlayFeatures);
}
export function playCoverage(v: unknown): v is PlayCoverage {
  if (!keys(v, ["version", "igdb_id", "retrieved_at", "scope", "completeness", "absence",
    "zero_ceiling", "state", "rows", "omissions", "returned_count", "reason"]) ||
    v.version !== "igdb-multiplayer-modes-v1" || !id(v.igdb_id) || !utc(v.retrieved_at) ||
    v.scope !== "exact_igdb_game_record" || v.completeness !== "bounded_supplier_list" ||
    v.absence !== "unknown_not_unsupported" || v.zero_ceiling !== "retained_not_a_known_player_limit" ||
    !one(v.state, ["available", "partial", "unavailable"]) || !list(v.rows, playRow, 0, 64) ||
    !(v.returned_count === null || integer(v.returned_count, 0, 64)) ||
    !list<PlayCoverage["omissions"][number]>(v.omissions, (o): o is PlayCoverage["omissions"][number] =>
      keys(o, ["source_index", "reason"]) && integer(o.source_index, 0, 63) &&
      one(o.reason, ["invalid_row", "foreign_game", "duplicate_id", "conflicting_platform"]), 0, 64)) return false;
  const indices = [...v.rows, ...v.omissions].map(r => r.source_index).sort((a, b) => a - b);
  if (new TextEncoder().encode(JSON.stringify(v)).byteLength > 65_536 ||
    new Set(v.rows.map(r => r.id)).size !== v.rows.length || v.rows.some(r => r.game !== v.igdb_id) ||
    indices.length && (indices.length !== v.returned_count || indices.some((n, i) => n !== i))) return false;
  const platforms = new Map<number, PlayRow>();
  for (const r of v.rows) {
    if (!r.platform) continue;
    const previous = platforms.get(r.platform.id);
    if (!previous) { platforms.set(r.platform.id, structuredClone(r)); continue; }
    if (previous.platform!.name && r.platform.name && previous.platform!.name !== r.platform.name) return false;
    previous.platform!.name ??= r.platform.name;
    for (const k of playFlags) {
      if (previous.features[k] !== null && r.features[k] !== null && previous.features[k] !== r.features[k]) return false;
      previous.features[k] ??= r.features[k];
    }
    for (const k of playCounts) {
      if (previous.features[k] && r.features[k] && previous.features[k] !== r.features[k]) return false;
      if (r.features[k]) previous.features[k] = r.features[k];
    }
    if (!coherent(previous.features)) return false;
  }
  if (v.state !== "unavailable") return v.rows.length > 0 && v.reason === null &&
    v.returned_count === indices.length && (v.state === "partial") === (v.omissions.length > 0);
  if (v.rows.length || !one(v.reason, ["not_returned", "null", "empty", "invalid_shape", "too_many_relations", "no_valid_rows"])) return false;
  if (v.reason === "no_valid_rows") return v.omissions.length > 0 && v.returned_count === v.omissions.length;
  return !v.omissions.length && (v.reason === "empty" ? v.returned_count === 0 : v.returned_count === null);
}
export function boundPlay(v: unknown, source: { igdb_id: number; retrieved_at: string }) {
  return playCoverage(v) && v.igdb_id === source.igdb_id && instant(v.retrieved_at) === instant(source.retrieved_at);
}

/** Only equal platform IDs may merge complementary, already validated rows. */
export function playGroups(coverage: PlayCoverage) {
  const groups: PlayRow[] = [];
  for (const row of coverage.rows) {
    const previous = row.platform && groups.find(g => g.platform?.id === row.platform!.id);
    if (!previous) { groups.push(structuredClone(row)); continue; }
    previous.platform!.name ??= row.platform!.name;
    for (const key of playFlags) previous.features[key] ??= row.features[key];
    for (const key of playCounts) if (row.features[key]) previous.features[key] = row.features[key];
  }
  return groups;
}
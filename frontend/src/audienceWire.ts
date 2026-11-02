import { instant, keys, utc } from "./bffWire";
import { boundPlay, type PlayCoverage } from "./playWire";
import { hash, integer, key, list, one, text } from "./strategyWirePrimitives";

export interface AudienceLanguage {
  id: number; name: string | null; native_name: string | null; locale: string | null;
}
export interface AudienceLanguageRow {
  source_index: number; id: number; game: number; language: AudienceLanguage;
  language_support_type: { id: number; name: string }; updated_at: string | null;
}
export interface AudienceCoverage {
  version: "igdb-language-supports-v1"; igdb_id: number; retrieved_at: string;
  scope: "exact_igdb_game_record"; platform_scope: "not_supplied";
  completeness: "bounded_supplier_list"; absence: "unknown_not_unsupported";
  state: "available" | "partial" | "unavailable"; rows: AudienceLanguageRow[];
  omissions: { source_index: number; reason: "invalid_row" | "foreign_game" | "duplicate_id" |
    "conflicting_language" | "conflicting_support_type" }[];
  reason: "not_returned" | "null" | "empty" | "invalid_shape" | "too_many_relations" |
    "projection_too_large" | "no_valid_rows" | null;
  returned_count: number | null;
}
export interface AudienceSubject {
  subject_id: string; state: "available" | "partial" | "unavailable" | "not_saved" | "withheld";
  source: { igdb_id: number; title: string; url: string; retrieved_at: string; content_sha256: string } | null;
  coverage: AudienceCoverage | null;
  multiplayer?: PlayCoverage;
}
export interface AudienceMaterial {
  version: "audience-language-reader-v1" | "audience-language-reader-v2"; bundle_sha256: string; subjects: AudienceSubject[];
}
export interface AudienceSlot {
  state: "saved" | "not_saved"; material: AudienceMaterial | null;
}
const id = (v: unknown): v is number => integer(v, 1, 2_147_483_647);
const label = (v: unknown): v is string => text(v, 192) && [...v].length <= 96 &&
  v.trim() === v && !/[\p{Cc}\p{Cf}\p{Cs}]/u.test(v);
const nullableLabel = (v: unknown) => v === null || label(v);
function language(v: unknown): v is AudienceLanguage {
  return keys(v, ["id", "name", "native_name", "locale"]) && id(v.id) &&
    nullableLabel(v.name) && nullableLabel(v.native_name) && (v.locale === null ||
      typeof v.locale === "string" && v.locale.length <= 32 &&
      /^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8}){0,3}$/.test(v.locale)) &&
    [v.name, v.native_name, v.locale].some(s => s !== null);
}
function row(v: unknown): v is AudienceLanguageRow {
  return keys(v, ["source_index", "id", "game", "language", "language_support_type", "updated_at"]) &&
    integer(v.source_index, 0, 191) && id(v.id) && id(v.game) && language(v.language) &&
    keys(v.language_support_type, ["id", "name"]) && id(v.language_support_type.id) &&
    label(v.language_support_type.name) && (v.updated_at === null || utc(v.updated_at));
}
export function audienceCoverage(v: unknown): v is AudienceCoverage {
  if (!keys(v, ["version", "igdb_id", "retrieved_at", "scope", "platform_scope", "completeness",
    "absence", "state", "rows", "omissions", "reason", "returned_count"]) ||
    v.version !== "igdb-language-supports-v1" || !id(v.igdb_id) || !utc(v.retrieved_at) ||
    v.scope !== "exact_igdb_game_record" || v.platform_scope !== "not_supplied" ||
    v.completeness !== "bounded_supplier_list" || v.absence !== "unknown_not_unsupported" ||
    !one(v.state, ["available", "partial", "unavailable"]) ||
    !(v.returned_count === null || integer(v.returned_count, 0, 192)) ||
    !list(v.rows, row, 0, 192) ||
    !list<AudienceCoverage["omissions"][number]>(v.omissions, (o): o is AudienceCoverage["omissions"][number] =>
      keys(o, ["source_index", "reason"]) && integer(o.source_index, 0, 191) &&
      one(o.reason, ["invalid_row", "foreign_game", "duplicate_id", "conflicting_language", "conflicting_support_type"]), 0, 192))
    return false;
  const indices = [...v.rows, ...v.omissions].map(r => r.source_index).sort((a, b) => a - b);
  if (new TextEncoder().encode(JSON.stringify(v)).byteLength > 131_072 ||
    new Set(v.rows.map(r => r.id)).size !== v.rows.length ||
    v.rows.some(r => r.game !== v.igdb_id || r.updated_at !== null &&
      instant(r.updated_at)! > instant(v.retrieved_at)!) ||
    indices.length && (indices.length !== v.returned_count || indices.some((n, i) => n !== i))) return false;
  const languages = new Map<number, string>(), types = new Map<number, string>();
  for (const r of v.rows) {
    // Explicit tuples avoid making JSON object key order part of identity.
    const identity = JSON.stringify([r.language.name, r.language.native_name, r.language.locale]);
    if (languages.has(r.language.id) && languages.get(r.language.id) !== identity ||
      types.has(r.language_support_type.id) && types.get(r.language_support_type.id) !== r.language_support_type.name) return false;
    languages.set(r.language.id, identity);
    types.set(r.language_support_type.id, r.language_support_type.name);
  }
  if (v.state !== "unavailable") return v.rows.length > 0 && v.reason === null &&
    v.returned_count === indices.length && (v.state === "partial") === (v.omissions.length > 0);
  if (v.rows.length || !one(v.reason, ["not_returned", "null", "empty", "invalid_shape",
    "too_many_relations", "projection_too_large", "no_valid_rows"])) return false;
  if (v.reason === "no_valid_rows") return v.omissions.length > 0 && v.returned_count === v.omissions.length;
  if (v.omissions.length) return false;
  if (v.reason === "empty") return v.returned_count === 0;
  if (v.reason === "projection_too_large") return typeof v.returned_count === "number" && v.returned_count > 0;
  return v.returned_count === null;
}
function subject(v: unknown): v is AudienceSubject {
  if (!(keys(v, ["subject_id", "state", "source", "coverage"]) ||
    keys(v, ["subject_id", "state", "source", "coverage", "multiplayer"])) || !key(v.subject_id) ||
    !one(v.state, ["available", "partial", "unavailable", "not_saved", "withheld"])) return false;
  if (v.state === "not_saved" || v.state === "withheld")
    return v.source === null && v.coverage === null && !("multiplayer" in v);
  if (!keys(v.source, ["igdb_id", "title", "url", "retrieved_at", "content_sha256"]) ||
    !id(v.source.igdb_id) || !text(v.source.title, 300) || !utc(v.source.retrieved_at) ||
    !hash(v.source.content_sha256) || typeof v.source.url !== "string" ||
    !/^https:\/\/www\.igdb\.com\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?\/?$/.test(v.source.url) ||
    !audienceCoverage(v.coverage)) return false;
  return v.state === v.coverage.state && v.source.igdb_id === v.coverage.igdb_id &&
    instant(v.source.retrieved_at) === instant(v.coverage.retrieved_at) &&
    (!("multiplayer" in v) || boundPlay(v.multiplayer, { igdb_id: v.source.igdb_id, retrieved_at: v.source.retrieved_at }));
}
export function audienceSlot(v: unknown): v is AudienceSlot {
  if (!keys(v, ["state", "material"])) return false;
  if (v.state === "not_saved") return v.material === null;
  if (v.state !== "saved" || !keys(v.material, ["version", "bundle_sha256", "subjects"]) ||
    !one(v.material.version, ["audience-language-reader-v1", "audience-language-reader-v2"]) || !hash(v.material.bundle_sha256) ||
    !list(v.material.subjects, subject, 1, 6)) return false;
  const subjects = v.material.subjects, games = subjects.flatMap(s => s.source ? [s.source.igdb_id] : []);
  return (v.material.version === "audience-language-reader-v2") === subjects.some(s => s.multiplayer !== undefined) &&
    new Set(subjects.map(s => s.subject_id)).size === subjects.length && new Set(games).size === games.length;
}

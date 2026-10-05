/** Exact edition/base subjects; title similarity never establishes this relation. */
import type { JointReportExport, JointScope, JointStream } from "./jointReport";
import { exact, integer, object, same, text } from "./jointSchema";

const inheritedStreams = ["wikidata", "steam_store", "steam_reviews", "opencritic", "itad"] as const;
export interface EditionBase {
  selected_igdb_id: number; igdb_id: number; title: string; canonical_url: string;
  game_type: "base_game" | "remake" | "remaster" | "port" | "expanded_game";
  inherited_streams: (typeof inheritedStreams[number])[];
  bundle_members?: { igdb_id: number; title: string; game_type: string; parent_igdb_id: number | null }[];
}
function bundleMembers(base: Record<string, unknown>): boolean {
  const rows = base.bundle_members;
  if (rows === undefined) return true;
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 5) return false;
  const baseTypes: Record<string, string> = { "main game": "base_game", remake: "remake",
    remaster: "remaster", port: "port", "expanded game": "expanded_game" };
  let bases = 0, previousId = 0;
  for (const row of rows) {
    if (!exact(row, ["igdb_id", "title", "game_type", "parent_igdb_id"]) ||
        !integer(row.igdb_id, previousId + 1) || row.igdb_id === base.selected_igdb_id ||
        !text(row.title, 180) || row.title !== row.title.trim() ||
        /[\u0000-\u001f\u007f]/.test(row.title) || typeof row.game_type !== "string") return false;
    previousId = row.igdb_id;
    if (Object.hasOwn(baseTypes, row.game_type)) {
      bases++;
      if (row.igdb_id !== base.igdb_id || row.title !== base.title ||
          baseTypes[row.game_type] !== base.game_type || row.parent_igdb_id !== null) return false;
    } else if (!["dlc addon", "dlc add-on", "dlc", "expansion", "episode", "pack", "pack / addon"]
        .includes(row.game_type) || row.parent_igdb_id !== base.igdb_id) return false;
  }
  return bases === 1;
}
export function baseReferences(base: EditionBase): string[] {
  return base.bundle_members?.length
    ? ["igdb:" + base.selected_igdb_id + "/bundle_base:" + base.igdb_id,
       "igdb:" + base.igdb_id + "/bundles:" + base.selected_igdb_id]
    : ["igdb:" + base.selected_igdb_id + "/version_parent:" + base.igdb_id, "igdb:" + base.igdb_id];
}
export function editionBaseProof(value: unknown, selected: string): value is EditionBase {
  const keys = ["selected_igdb_id", "igdb_id", "title", "canonical_url", "game_type", "inherited_streams"];
  if (object(value) && Object.hasOwn(value, "bundle_members")) keys.push("bundle_members");
  if (!exact(value, keys) || !bundleMembers(value)) return false;
  const inherited = value.inherited_streams;
  return integer(value.selected_igdb_id, 1) && String(value.selected_igdb_id) === selected &&
    integer(value.igdb_id, 1) && value.igdb_id !== value.selected_igdb_id &&
    text(value.title, 180) && value.title === value.title.trim() && !/[\u0000-\u001f\u007f]/.test(value.title) &&
    text(value.canonical_url, 500) && /^https:\/\/www\.igdb\.com\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?\/?$/.test(value.canonical_url) &&
    ["base_game", "remake", "remaster", "port", "expanded_game"].includes(String(value.game_type)) &&
    Array.isArray(inherited) &&
    same(inherited, inheritedStreams.filter(stream => inherited.includes(stream)));
}
export function baseFor(scope: JointScope, stream: JointStream): EditionBase | null {
  return scope.edition_base?.inherited_streams.some(value => value === stream) ? scope.edition_base : null;
}
export function subjectIgdbId(scope: JointScope, stream: JointStream): string | undefined {
  const base = baseFor(scope, stream);
  return base ? String(base.igdb_id) : scope.bindings.find(binding => binding.stream === "igdb")?.provider_id;
}
export function editionBaseScope(scope: JointScope): boolean {
  const base = scope.edition_base;
  if (base == null) return true;
  const selected = scope.research_object, canonical = scope.bindings.find(binding => binding.stream === "igdb");
  if (selected.canonical_source !== "IGDB" || scope.steam_edition != null ||
      canonical?.game_type !== "version" || canonical.edition !== "selected_edition" ||
      !editionBaseProof(base, selected.canonical_source_id)) return false;
  const refs = baseReferences(base);
  return base.inherited_streams.every(stream => scope.bindings.some(binding =>
    binding.stream === stream && binding.selected_title === base.title)) &&
    scope.bindings.filter(binding => binding.stream !== "igdb").every(binding =>
      Boolean(baseFor(scope, binding.stream)) === refs.every(ref => binding.evidence_references.includes(ref))) &&
    (!(scope.bindings.some(binding => binding.stream === "steam_store") &&
       scope.bindings.some(binding => binding.stream === "steam_reviews")) ||
      Boolean(baseFor(scope, "steam_store")) === Boolean(baseFor(scope, "steam_reviews")));
}
export function editionBaseOriginal(value: JointReportExport): boolean {
  const base = value.descriptor.scope.edition_base, parent = value.edition_base_projection;
  if (!base) return parent == null;
  if (!value.igdb_projection) return parent == null;
  const types = { base_game: "main game", remake: "remake", remaster: "remaster", port: "port", expanded_game: "expanded game" };
  return !!parent && parent.source_game_id === base.igdb_id && parent.canonical_title === base.title &&
    typeof parent.game_type === "string" && parent.game_type.toLowerCase() === types[base.game_type] &&
    parent.canonical_url === base.canonical_url && parent.version_parent === null &&
    parent.parent_game === null && parent.version_title === null &&
    (base.bundle_members?.length
      ? value.igdb_projection.game_type?.toString().toLowerCase() === "bundle" &&
        value.igdb_projection.parent_game === null &&
        (same(value.igdb_projection.version_parent, [base.igdb_id, base.title]) ||
          value.igdb_projection.version_parent === null && value.igdb_projection.version_title === null)
      : same(value.igdb_projection.version_parent, [base.igdb_id, base.title]));
}

/** Exact edition/base subjects; title similarity never establishes this relation. */
import type { JointReportExport, JointScope, JointStream } from "./jointReport";
import { exact, integer, same, text } from "./jointSchema";

const inheritedStreams = ["wikidata", "steam_store", "steam_reviews", "opencritic", "itad"] as const;
export interface EditionBase {
  selected_igdb_id: number; igdb_id: number; title: string; canonical_url: string;
  game_type: "base_game" | "remake" | "remaster" | "port" | "expanded_game";
  inherited_streams: (typeof inheritedStreams[number])[];
}
export function baseReferences(base: EditionBase): string[] {
  return ["igdb:" + base.selected_igdb_id + "/version_parent:" + base.igdb_id, "igdb:" + base.igdb_id];
}
export function editionBaseProof(value: unknown, selected: string): value is EditionBase {
  if (!exact(value, ["selected_igdb_id", "igdb_id", "title", "canonical_url", "game_type", "inherited_streams"])) return false;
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
    same(value.igdb_projection.version_parent, [base.igdb_id, base.title]);
}

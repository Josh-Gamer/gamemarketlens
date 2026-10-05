/** Provider-native joint evidence. Legacy standalone validators remain closed. */
import { snapshotWithBinding as priceContent, type Snapshot, type PriceBinding } from "./itadPriceSnapshot";
import { snapshotWithBinding as criticContent, type CriticSnapshot, type CriticBinding } from "./opencriticEvidence";
import { exact, integer, same, text } from "./jointSchema";
import { nativeId } from "./jointSelection";
import type { JointScope, JointStream } from "./jointReport";

export interface NativePriceBinding extends Omit<PriceBinding, "igdb_id" | "steam_app_id" | "contract"> {
  native_identity: "steam" | "provider"; steam_app_id: number | null;
  contract: "joint_native_itad_price_snapshot_v1";
}
export interface NativeCriticBinding extends Omit<CriticBinding, "igdb_id"> {
  native_identity: "steam" | "wikidata" | "provider"; wikidata_id: string | null;
}
export type JointPrices = Snapshot<PriceBinding | NativePriceBinding>;
export type JointCritics = CriticSnapshot<CriticBinding | NativeCriticBinding>;
export function canonicalStream(source: string): JointStream | null {
  return source === "IGDB" ? "igdb" : source === "Wikidata" ? "wikidata" : source === "Steam" ? "steam_store" : null;
}
export function canonicalScopeValid(scope: JointScope): boolean {
  const selected = scope.research_object, stream = canonicalStream(selected.canonical_source);
  const binding = scope.bindings.find(b => b.stream === stream);
  if (!binding || binding.provider_id !== selected.canonical_source_id ||
      binding.method !== ({ igdb: "canonical_igdb", wikidata: "canonical_wikidata", steam_store: "canonical_steam" } as Record<string, string>)[stream!] ||
      binding.selected_title != null && binding.selected_title !== selected.title ||
      scope.bindings.some(b => b.stream !== stream && b.method.startsWith("canonical_")) ||
      scope.binding_exclusions?.some(e => e.stream === stream)) return false;
  const steam = scope.bindings.filter(b => ["steam_store", "steam_reviews"].includes(b.stream));
  if (new Set(steam.map(b => b.provider_id)).size > 1) return false;
  if (stream === "igdb") return true;
  const igdb = scope.bindings.find(b => b.stream === "igdb");
  return nativeId(selected.canonical_source, selected.canonical_source_id) &&
    selected.canonical_url === (stream === "wikidata" ? "https://www.wikidata.org/wiki/" + selected.canonical_source_id :
      "https://store.steampowered.com/app/" + selected.canonical_source_id + "/") &&
    binding.game_type === "base_game" && binding.edition === "base_game" &&
    scope.requested_streams.includes(stream!) && scope.steam_edition == null &&
    (!igdb || !!igdb.selected_title && ["base_game", "unknown", "remake", "remaster", "port"].includes(igdb.game_type) && igdb.edition === "base_game");
}
export function nativeEdge(scope: JointScope, stream: "opencritic" | "itad"): "steam" | "wikidata" | "provider" | null {
  const binding = scope.bindings.find(b => b.stream === stream);
  if (!binding?.selected_title) return null;
  const wiki = scope.bindings.find(b => b.stream === "wikidata");
  const igdb = scope.bindings.find(b => b.stream === "igdb");
  if (stream === "opencritic" && wiki && binding.method === "official_cross_id") {
    const edge = "wikidata:" + wiki.provider_id + "/igdb:" + igdb?.provider_id;
    if (wiki.method === "canonical_wikidata" &&
        same(wiki.evidence_references, ["wikidata:" + wiki.provider_id + "/P31:Q7889"]) &&
        same(binding.evidence_references, ["wikidata:" + wiki.provider_id + "/opencritic:" + binding.provider_id]) ||
        wiki.method === "official_cross_id" && igdb &&
        (wiki.evidence_references.includes(edge) || wiki.evidence_references.includes("igdb:" + igdb.provider_id + "/wikidata:" + wiki.provider_id)) &&
        same(binding.evidence_references, [edge, "wikidata:" + wiki.provider_id + "/opencritic:" + binding.provider_id])) return "wikidata";
  }
  const steam = scope.bindings.find(b => b.stream === "steam_store") ?? scope.bindings.find(b => b.stream === "steam_reviews");
  if (binding.method === "official_cross_id" && steam &&
      same(binding.evidence_references, ["steam:" + steam.provider_id + "/" + stream + ":" + binding.provider_id])) return "steam";
  const selected = scope.research_object;
  return binding.method === "author_confirmed_candidate" &&
    same(binding.evidence_references, ["confirmed:" + selected.canonical_source.toLowerCase() + ":" +
      selected.canonical_source_id + "/" + stream + ":" + binding.provider_id]) ? "provider" : null;
}
function priceBinding(value: unknown): value is NativePriceBinding {
  return exact(value, ["native_identity", "steam_app_id", "itad_id", "selection_revision", "country", "shops", "platform", "vouchers", "contract"]) &&
    ["steam", "provider"].includes(String(value.native_identity)) &&
    (value.steam_app_id === null ? value.native_identity === "provider" : integer(value.steam_app_id, 1, 4294967295)) &&
    typeof value.itad_id === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(value.itad_id) &&
    integer(value.selection_revision, 1) && value.country === "US" && same(value.shops, [61, 35]) &&
    value.platform === "Windows" && value.vouchers === false && value.contract === "joint_native_itad_price_snapshot_v1";
}
function criticBinding(value: unknown): value is NativeCriticBinding {
  if (!exact(value, ["native_identity", "steam_app_id", "wikidata_id", "opencritic_game_id", "selection_revision", "contract", "selection_method"]) ||
      !(value.steam_app_id === null || integer(value.steam_app_id, 1, 4294967295)) ||
      !integer(value.opencritic_game_id, 1, 2147483647) || !integer(value.selection_revision, 1) ||
      value.contract !== "opencritic_rapidapi_swaggerhub_1_0_0") return false;
  return value.native_identity === "steam" ? value.steam_app_id !== null && value.wikidata_id === null && value.selection_method === "official_steam_cross_id" :
    value.native_identity === "wikidata" ? nativeId("Wikidata", value.wikidata_id) && value.selection_method === "wikidata_cross_id" :
    value.native_identity === "provider" && value.wikidata_id === null && value.selection_method === "author_confirmed_candidate";
}
function steamId(scope: JointScope): number | null {
  const steam = scope.bindings.find(b => b.stream === "steam_store") ?? scope.bindings.find(b => b.stream === "steam_reviews");
  return steam ? Number(steam.provider_id) : null;
}
export function nativePriceSnapshot(value: unknown, scope: JointScope): value is Snapshot<NativePriceBinding> {
  if (!priceContent(value, priceBinding) || !nativeEdge(scope, "itad")) return false;
  const binding = scope.bindings.find(b => b.stream === "itad");
  return (value.binding.steam_app_id === steamId(scope) || value.binding.steam_app_id === null &&
      value.binding.native_identity === "provider" && nativeEdge(scope, "itad") === "provider") &&
    value.binding.itad_id === binding?.provider_id &&
    value.binding.selection_revision === scope.research_object.revision &&
    text(binding.selected_title, 180) && value.title.normalize("NFC").toLowerCase().replaceAll(":", " ").trim().split(/\s+/u).join(" ") ===
      binding.selected_title.normalize("NFC").toLowerCase().replaceAll(":", " ").trim().split(/\s+/u).join(" ");
}
export function nativeCriticSnapshot(value: unknown, scope: JointScope): value is CriticSnapshot<NativeCriticBinding> {
  if (!criticContent(value, criticBinding, true)) return false;
  const edge = nativeEdge(scope, "opencritic");
  const binding = scope.bindings.find(b => b.stream === "opencritic");
  return edge !== null && value.binding.native_identity === edge &&
    (edge !== "wikidata" || value.binding.wikidata_id === scope.bindings.find(b => b.stream === "wikidata")?.provider_id) &&
    value.binding.steam_app_id === (scope.steam_edition ? null : steamId(scope)) &&
    String(value.binding.opencritic_game_id) === binding?.provider_id &&
    value.binding.selection_revision === scope.research_object.revision &&
    text(binding?.selected_title, 180) && value.title.toLocaleLowerCase() === binding.selected_title.toLocaleLowerCase();
}

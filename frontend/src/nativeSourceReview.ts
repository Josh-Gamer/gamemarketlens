import { exact, integer, same, text } from "./jointSchema";
import { isJointSelection, selectionSource, selectionId, type JointSelection } from "./jointSelection";
import { isJointIdentity, type JointIdentity } from "./jointReport";
import { isPriceUrl } from "./itadPriceSnapshot";

export type ReviewProvider = "opencritic" | "itad" | "steam_store";
export interface NativeRecord {
  provider: ReviewProvider; provider_id: string; title: string; source_url: string;
  steam_app_id: number | null; game_type: "base_game" | "unknown";
}
export interface NativeReview {
  operation: "native_source_review"; selection: JointSelection; record: NativeRecord;
  conflict: "steam_identity_conflict" | "existing_binding_conflict" | null; report_generated: false;
}
export function nativeProviderId(provider: ReviewProvider, value: string): boolean {
  return provider === "itad" ? /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(value) :
    /^[1-9][0-9]{0,9}$/.test(value) && Number(value) <= (provider === "steam_store" ? 4294967295 : 2147483647);
}
export function isNativeRecord(value: unknown): value is NativeRecord {
  if (!exact(value, ["provider", "provider_id", "title", "source_url", "steam_app_id", "game_type"]) ||
      value.provider !== "opencritic" && value.provider !== "itad" && value.provider !== "steam_store" || !text(value.provider_id, 36) ||
      !nativeProviderId(value.provider, value.provider_id) || !text(value.title, 180) ||
      value.game_type !== (value.provider === "steam_store" ? "unknown" : "base_game") ||
      !(value.steam_app_id === null || integer(value.steam_app_id, 1, 4294967295)) ||
      !isPriceUrl(value.source_url)) return false;
  const url = new URL(value.source_url);
  if (value.provider === "steam_store") return !url.search && !url.hash &&
    url.hostname === "store.steampowered.com" && url.pathname === "/app/" + value.provider_id + "/" &&
    value.steam_app_id === Number(value.provider_id);
  return !url.search && !url.hash && (value.provider !== "opencritic" ?
    ["isthereanydeal.com", "www.isthereanydeal.com"].includes(url.hostname) :
    ["opencritic.com", "www.opencritic.com"].includes(url.hostname) &&
      url.pathname.split("/").slice(0, 3).join("/") === "/game/" + value.provider_id);
}
export function nativeReviewGuard(identity: JointIdentity, provider: ReviewProvider, id: string) {
  return (value: unknown): value is NativeReview => exact(value, ["operation", "selection", "record", "conflict", "report_generated"]) &&
    value.operation === "native_source_review" && value.report_generated === false &&
    isJointSelection(value.selection) && same(value.selection, identity.selection) && isNativeRecord(value.record) &&
    value.record.provider === provider && value.record.provider_id === id &&
    [null, "steam_identity_conflict", "existing_binding_conflict"].includes(value.conflict as string | null);
}
export function confirmedIdentityGuard(identity: JointIdentity, record: NativeRecord) {
  return (value: unknown): value is JointIdentity => isJointIdentity(value) && value.private_access === true &&
    selectionSource(value.selection) === selectionSource(identity.selection) && selectionId(value.selection) === selectionId(identity.selection) &&
    value.selection.selected_title === identity.selection.selected_title &&
    value.selection.research_object_revision > identity.selection.research_object_revision &&
    same(value.requested_streams, identity.requested_streams) && value.bound_streams?.includes(record.provider) === true &&
    (record.provider !== "steam_store" || value.steam_candidate?.binding.provider_id === record.provider_id);
}

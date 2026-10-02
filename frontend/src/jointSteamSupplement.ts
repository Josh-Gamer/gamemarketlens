import type { JointIdentity, JointReportExport } from "./jointReport";
import type { SteamBrowserCaptureMessage } from "./steamBrowserHandoff";
import { exact, same, stamp } from "./jointSchema";
import { steamAppIdFromInput } from "./steamCandidates";
import { baseFor } from "./editionBase";

export interface SteamSupplementProvenance {
  input_version: 1; method: "user_supplied_steam_store_capsule";
  relationship: "new_input_scope_root"; steam_app_id: number; page_url: string;
  received_at: string; content_sha256: string; previous_report_id: string | null;
}
export type SupplementSelection = JointIdentity["selection"] & {
  handoff_stage: "begin"; steam_app_id: number; steam_expected_title: string;
};
export interface JointSupplementPairing {
  operation: "joint_steam_supplement_pairing";
  pairing_id: string; pairing_token: string; bridge_nonce: string; expires_at: string;
  capture_protocol: "steam_store_browser_parser_capsule_v1"; research_object: SupplementSelection;
}
export function supplementSelection(identity: JointIdentity): SupplementSelection {
  if (!identity.steam_candidate) throw new Error("No admitted Steam handoff binding.");
  return { ...identity.selection, handoff_stage: "begin",
    steam_app_id: Number(identity.steam_candidate.binding.provider_id),
    steam_expected_title: identity.steam_candidate.title };
}
export function pairingGuard(identity: JointIdentity) {
  return (value: unknown): value is JointSupplementPairing =>
    exact(value, ["operation", "pairing_id", "pairing_token", "bridge_nonce", "expires_at", "capture_protocol", "research_object"]) &&
    value.operation === "joint_steam_supplement_pairing" && stamp(value.expires_at) &&
    value.capture_protocol === "steam_store_browser_parser_capsule_v1" &&
    typeof value.pairing_id === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.pairing_id) &&
    typeof value.pairing_token === "string" && /^[A-Za-z0-9_-]{43}$/.test(value.pairing_token) &&
    typeof value.bridge_nonce === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.bridge_nonce) &&
    same(value.research_object, supplementSelection(identity));
}
export function supplementSubmission(pairing: JointSupplementPairing, capture: SteamBrowserCaptureMessage) {
  return { ...pairing.research_object, handoff_stage: "submit",
    pairing_id: pairing.pairing_id, pairing_token: pairing.pairing_token,
    bridge_nonce: pairing.bridge_nonce, capture_method: "webextension_active_tab",
    capture_protocol: pairing.capture_protocol, page_url: capture.page_url, page_html: capture.page_html };
}
export function supplementEvidenceValid(value: JointReportExport): boolean {
  const supplement = value.descriptor.steam_supplement;
  const source = value.report.source_records.find(row => row.stream === "steam_store");
  const base = baseFor(value.descriptor.scope, "steam_store");
  const attribution = ("Steam Store — user-supplied public product page" +
    (base ? " — base game: " + base.title : "")).slice(0, 200);
  if (supplement === undefined) return source?.attribution !== attribution;
  if (!supplement || !value.descriptor.scope.requested_streams.includes("steam_store") ||
      !/^https:\/\/store\.steampowered\.com\/app\/[1-9][0-9]{0,9}(?:\/[A-Za-z0-9_-]+)?\/$/.test(supplement.page_url) ||
      supplement.page_url.length > 2048 ||
      steamAppIdFromInput(supplement.page_url) !== supplement.steam_app_id ||
      value.descriptor.scope.bindings.find(row => row.stream === "steam_store")?.provider_id !== String(supplement.steam_app_id) ||
      source?.content_sha256 !== supplement.content_sha256 || source.retrieved_at !== supplement.received_at ||
      source.attribution !== attribution ||
      source.provider_source_id !== String(supplement.steam_app_id)) return false;
  const outcome = value.outcomes.find(row => row.stream === "steam_store");
  return outcome?.disposition === "acquired" && outcome.attempt_count === 0 &&
    outcome.authorized_dispatch_count === 0 && outcome.observed_response_count === 0;
}

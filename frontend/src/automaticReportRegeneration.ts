import { apiRequest } from "./api";
import { isOpenCriticRunData } from "./opencriticEvidence";
import { isItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import type {
  AutomaticReportHistoryOperation,
  AutomaticReportHistoryReadData,
  AutomaticReportFamily
} from "./automaticReportHistory";
import {
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  isSelectedIgdbWikidataResearchReportJsonExport,
  isSelectedWikidataAutomaticResearchReportRunData,
  type AutomaticReportResultData,
  type SelectedReportCore,
  type AutomaticReportPresentationData,
  type AutomaticResearchReportExport,
  type AutomaticResearchReportRunMetadata,
  type SelectedIgdbSteamAutomaticReportResearchObject
} from "./automaticResearchReport";
import {
  STEAM_CAPTURE_PROTOCOL,
  type SteamBrowserCaptureMessage
} from "./steamBrowserHandoff";

export type RegenerationExecutionKind = "direct" | "browser_assisted";
export type RegenerationBrowserCapability = "steam_store_profile" | "player_feedback";

export interface ReportRegenerationIntentData {
  operation: "research_report_regeneration_intent_create";
  regeneration_intent_id: string;
  parent_report_id: string;
  generation_operation: AutomaticReportHistoryOperation;
  report_family: AutomaticReportFamily;
  execution_kind: RegenerationExecutionKind;
  expires_at: string;
  research_object: {
    research_object_id: string;
    title: string;
  };
}

interface RegenerationPairingResearchObject {
  igdb_id: number;
  selected_title: string;
  steam_app_id: number;
  steam_expected_title: string;
  research_object_revision: number;
}

export interface ReportRegenerationBrowserPairingData {
  operation:
    | "research_report_regeneration_igdb_steam_store_browser_page_pairing"
    | "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing";
  pairing_id: string;
  pairing_token: string;
  bridge_nonce: string;
  expires_at: string;
  capture_protocol: typeof STEAM_CAPTURE_PROTOCOL;
  research_object: RegenerationPairingResearchObject;
}

export type ReportRegenerationBrowserPublicPairing = Omit<
  ReportRegenerationBrowserPairingData,
  "pairing_token"
>;

export interface ReportRegenerationBrowserCancelData {
  operation:
    | "research_report_regeneration_igdb_steam_store_browser_page_pairing_cancel"
    | "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing_cancel";
  pairing_id: string;
  cancelled: true;
  cancel_reason: "user_cancelled" | "source_age_assurance_unsupported";
}

const INTENT_ID = /^[A-Za-z0-9_-]{43}$/;
const PAIRING_ID = /^[A-Za-z0-9_-]{22}$/;
const PAIRING_TOKEN = /^[A-Za-z0-9_-]{43}$/;
const NONCE = /^[A-Za-z0-9_-]{22}$/;
const REPORT_ID = /^report-[0-9a-f]{12}$/;
const GAME_ID = /^game-[0-9a-f]{12}$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: unknown,
  keys: readonly string[]
): value is Record<string, unknown> {
  return isRecord(value) && Object.keys(value).length === keys.length &&
    keys.every((key) => Object.hasOwn(value, key));
}

function isUtc(value: unknown): value is string {
  return typeof value === "string" && value.endsWith("Z") &&
    Number.isFinite(Date.parse(value));
}

function isHistoryCapture(value: unknown): boolean {
  return ["saved", "not_configured", "save_failed"].includes(String(value));
}

export function isReportRegenerationIntentData(
  value: unknown,
  parent: AutomaticReportHistoryReadData
): value is ReportRegenerationIntentData {
  const keys = [
    "operation", "regeneration_intent_id", "parent_report_id",
    "generation_operation", "report_family", "execution_kind", "expires_at",
    "research_object"
  ];
  return hasExactKeys(value, keys) &&
    value.operation === "research_report_regeneration_intent_create" &&
    typeof value.regeneration_intent_id === "string" &&
    INTENT_ID.test(value.regeneration_intent_id) &&
    value.parent_report_id === parent.history.report_id &&
    value.generation_operation === parent.history.generation_operation &&
    value.report_family === parent.history.report_family &&
    value.execution_kind === parent.regeneration_eligibility.execution_kind &&
    isUtc(value.expires_at) && Date.parse(value.expires_at) > Date.now() &&
    hasExactKeys(value.research_object, ["research_object_id", "title"]) &&
    value.research_object.research_object_id ===
      parent.history.research_object.research_object_id &&
    value.research_object.title === parent.history.research_object.title;
}

function expectedPairingOperation(capability: RegenerationBrowserCapability) {
  return capability === "steam_store_profile"
    ? "research_report_regeneration_igdb_steam_store_browser_page_pairing"
    : "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing";
}

function selectedFromPairing(
  data: ReportRegenerationBrowserPublicPairing
): SelectedIgdbSteamAutomaticReportResearchObject {
  return {
    igdbId: data.research_object.igdb_id,
    selectedTitle: data.research_object.selected_title,
    steamAppId: data.research_object.steam_app_id,
    steamExpectedTitle: data.research_object.steam_expected_title,
    researchObjectRevision: data.research_object.research_object_revision
  };
}

export function isReportRegenerationBrowserPairingData(
  value: unknown,
  capability: RegenerationBrowserCapability
): value is ReportRegenerationBrowserPairingData {
  const keys = [
    "operation", "pairing_id", "pairing_token", "bridge_nonce", "expires_at",
    "capture_protocol", "research_object"
  ];
  const objectKeys = [
    "igdb_id", "selected_title", "steam_app_id", "steam_expected_title",
    "research_object_revision"
  ];
  return hasExactKeys(value, keys) &&
    value.operation === expectedPairingOperation(capability) &&
    typeof value.pairing_id === "string" && PAIRING_ID.test(value.pairing_id) &&
    typeof value.pairing_token === "string" && PAIRING_TOKEN.test(value.pairing_token) &&
    typeof value.bridge_nonce === "string" && NONCE.test(value.bridge_nonce) &&
    isUtc(value.expires_at) && value.capture_protocol === STEAM_CAPTURE_PROTOCOL &&
    hasExactKeys(value.research_object, objectKeys) &&
    Number.isInteger(value.research_object.igdb_id) &&
    Number(value.research_object.igdb_id) > 0 &&
    typeof value.research_object.selected_title === "string" &&
    value.research_object.selected_title.length > 0 &&
    Number.isInteger(value.research_object.steam_app_id) &&
    Number(value.research_object.steam_app_id) > 0 &&
    typeof value.research_object.steam_expected_title === "string" &&
    value.research_object.steam_expected_title.length > 0 &&
    Number.isInteger(value.research_object.research_object_revision) &&
    Number(value.research_object.research_object_revision) > 0;
}

function isRunMetadata(
  value: unknown,
  report: AutomaticResearchReportExport
): value is AutomaticResearchReportRunMetadata {
  const keys = [
    "schema_version", "report_contract_version", "report_id", "generated_at",
    "provider", "provider_mode", "extractor_model", "extractor_prompt_version",
    "synthesizer_model", "synthesizer_prompt_version", "provider_call_count"
  ];
  const provider = report.provider_metadata;
  return hasExactKeys(value, keys) && value.schema_version === report.schema_version &&
    value.report_contract_version === report.report_contract_version &&
    value.report_id === report.report_id && value.generated_at === report.generated_at &&
    value.provider === provider.provider && value.provider_mode === provider.mode &&
    value.extractor_model === provider.extractor_model &&
    value.extractor_prompt_version === provider.extractor_prompt_version &&
    value.synthesizer_model === provider.synthesizer_model &&
    value.synthesizer_prompt_version === provider.synthesizer_prompt_version &&
    value.provider_call_count === provider.provider_call_count;
}

export function isReportRegenerationResultData(value: unknown): value is AutomaticReportResultData;
export function isReportRegenerationResultData(value: unknown, mode: "bff"): value is SelectedReportCore;
export function isReportRegenerationResultData(
  value: unknown, mode: "filesystem" | "bff" = "filesystem"
): value is AutomaticReportPresentationData {
  if (!isRecord(value) || typeof value.operation !== "string") return false;
  if (value.operation === "research_report_igdb_itad_price_snapshot_run") {
    return mode === "bff" && isItadPriceSnapshotRunData(value);
  }
  if (value.operation === "research_report_igdb_opencritic_critic_evidence_run") {
    return mode === "bff" && isOpenCriticRunData(value);
  }
  if (value.operation === "research_report_igdb_game_profile_run") {
    if (!isRecord(value.research_source) || !isRecord(value.json_export) ||
        !isRecord(value.json_export.research_object)) return false;
    return isSelectedIgdbAutomaticResearchReportRunData(value, {
      provider: "igdb",
      sourceGameId: Number(value.research_source.source_game_id),
      title: String(value.research_source.title),
      selectionRevision: Number(value.json_export.research_object.revision)
    }, mode);
  }
  if (value.operation === "research_report_wikidata_game_profile_run") {
    if (!isRecord(value.research_source) || !isRecord(value.json_export) ||
        !isRecord(value.json_export.research_object)) return false;
    return isSelectedWikidataAutomaticResearchReportRunData(value, {
      wikidataQid: String(value.research_source.wikidata_qid),
      selectedTitle: String(value.research_source.title),
      selectedMatchId: String(value.research_source.selected_match_id),
      aggregationRevision: String(value.research_source.aggregation_revision),
      selectionRevision: Number(value.research_source.selection_revision),
      requestedLanguage: "en"
    }, mode);
  }
  if (value.operation === "research_report_igdb_wikidata_game_profile_run") {
    const fields = ["operation", "rendered_markdown", "json_export", "run_metadata"];
    if (mode === "filesystem") fields.push("history_capture");
    if (!hasExactKeys(value, fields) ||
        !isSelectedIgdbWikidataResearchReportJsonExport(value.json_export) ||
        typeof value.rendered_markdown !== "string" ||
        value.rendered_markdown !== value.json_export.markdown ||
        (mode === "filesystem" && !isHistoryCapture(value.history_capture))) return false;
    return isRunMetadata(value.run_metadata, value.json_export.report);
  }
  if (!isRecord(value.research_sources) ||
      !isRecord(value.research_sources.igdb_game_profile) ||
      !isRecord(value.research_sources.steam_store_product_page) ||
      !isRecord(value.json_export) || !isRecord(value.json_export.research_object)) return false;
  const expected: SelectedIgdbSteamAutomaticReportResearchObject = {
    igdbId: Number(value.research_sources.igdb_game_profile.source_game_id),
    selectedTitle: String(value.research_sources.igdb_game_profile.title),
    steamAppId: Number(value.research_sources.steam_store_product_page.steam_app_id),
    steamExpectedTitle: String(value.research_sources.steam_store_product_page.title),
    researchObjectRevision: Number(value.json_export.research_object.revision)
  };
  if (value.operation === "research_report_igdb_steam_store_profile_run") {
    return isSelectedIgdbSteamAutomaticResearchReportRunData(value, expected, mode);
  }
  if (value.operation === "research_report_igdb_steam_store_browser_page_run") {
    return isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(value, expected, mode);
  }
  if (value.operation === "research_report_igdb_steam_store_player_feedback_run") {
    return isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(value, expected, mode);
  }
  return value.operation === "research_report_igdb_steam_store_player_feedback_browser_page_run" &&
    isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(value, expected, mode);
}

export function createReportRegenerationIntent(
  parent: AutomaticReportHistoryReadData,
  signal?: AbortSignal
) {
  const reportId = parent.history.report_id;
  return apiRequest<ReportRegenerationIntentData>(
    `/api/research-reports/history/${encodeURIComponent(reportId)}/regeneration-intents`,
    { method: "POST", signal },
    (value): value is ReportRegenerationIntentData =>
      isReportRegenerationIntentData(value, parent),
    true
  );
}

export function runReportRegenerationIntent(
  regenerationIntentId: string,
  signal?: AbortSignal
) {
  return apiRequest<AutomaticReportResultData>(
    "/api/research-reports/regeneration-intents/run",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ regeneration_intent_id: regenerationIntentId }),
      signal
    },
    isReportRegenerationResultData,
    true
  );
}

function browserPath(capability: RegenerationBrowserCapability): string {
  return capability === "steam_store_profile"
    ? "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"
    : "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page";
}

export function beginReportRegenerationBrowserHandoff(
  regenerationIntentId: string,
  capability: RegenerationBrowserCapability,
  signal?: AbortSignal
) {
  return apiRequest<ReportRegenerationBrowserPairingData>(
    browserPath(capability),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "begin",
        regeneration_intent_id: regenerationIntentId
      }),
      signal
    },
    (value): value is ReportRegenerationBrowserPairingData =>
      isReportRegenerationBrowserPairingData(value, capability),
    true
  );
}

export function submitReportRegenerationBrowserHandoff(
  pairing: ReportRegenerationBrowserPublicPairing,
  pairingToken: string,
  capture: SteamBrowserCaptureMessage,
  capability: RegenerationBrowserCapability,
  signal?: AbortSignal
) {
  const selected = selectedFromPairing(pairing);
  return apiRequest<AutomaticReportResultData>(
    browserPath(capability),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "submit",
        igdb_id: selected.igdbId,
        selected_title: selected.selectedTitle,
        steam_app_id: selected.steamAppId,
        steam_expected_title: selected.steamExpectedTitle,
        research_object_revision: selected.researchObjectRevision,
        pairing_id: pairing.pairing_id,
        pairing_token: pairingToken,
        bridge_nonce: pairing.bridge_nonce,
        capture_method: "webextension_active_tab",
        capture_protocol: STEAM_CAPTURE_PROTOCOL,
        page_url: capture.page_url,
        page_html: capture.page_html
      }),
      signal
    },
    isReportRegenerationResultData,
    true
  );
}

export function cancelReportRegenerationBrowserHandoff(
  pairing: ReportRegenerationBrowserPublicPairing,
  pairingToken: string,
  capability: RegenerationBrowserCapability,
  signal?: AbortSignal
) {
  const selected = selectedFromPairing(pairing);
  return apiRequest<ReportRegenerationBrowserCancelData>(
    browserPath(capability),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "cancel",
        igdb_id: selected.igdbId,
        selected_title: selected.selectedTitle,
        steam_app_id: selected.steamAppId,
        steam_expected_title: selected.steamExpectedTitle,
        research_object_revision: selected.researchObjectRevision,
        pairing_id: pairing.pairing_id,
        pairing_token: pairingToken,
        bridge_nonce: pairing.bridge_nonce,
        cancel_reason: "user_cancelled"
      }),
      signal
    },
    (value): value is ReportRegenerationBrowserCancelData =>
      hasExactKeys(value, ["operation", "pairing_id", "cancelled", "cancel_reason"]) &&
      value.operation === expectedPairingOperation(capability) + "_cancel" &&
      value.pairing_id === pairing.pairing_id && value.cancelled === true &&
      value.cancel_reason === "user_cancelled",
    true
  );
}

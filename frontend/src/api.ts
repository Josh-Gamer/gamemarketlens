import type {
  ApiEnvelope, ApiError, ApiWarning, HealthData, SteamNewsCandidateFetchData
} from "./types";
import {
  isAutomaticResearchReportRunData,
  isResearchReportExamplesData,
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData,
  isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSelectedWikidataAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  isSteamBrowserHandoffCancelData,
  isSteamBrowserHandoffPairingData,
  isSteamPlayerFeedbackBrowserHandoffCancelData,
  isSteamPlayerFeedbackBrowserHandoffPairingData,
  type AutomaticResearchReportRunData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbAutomaticResearchReportRunData,
  type SelectedIgdbWikidataAutomaticReportResearchObject,
  type SelectedIgdbWikidataAutomaticResearchReportRunData,
  type SelectedIgdbSteamAutomaticReportResearchObject,
  type SelectedIgdbSteamAutomaticResearchReportRunData,
  type SelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  type SelectedWikidataAutomaticReportResearchObject,
  type SelectedWikidataAutomaticResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  type SteamBrowserHandoffCancelData,
  type SteamBrowserHandoffPairingData,
  type SteamPlayerFeedbackBrowserHandoffCancelData,
  type SteamPlayerFeedbackBrowserHandoffPairingData
} from "./automaticResearchReport";
import {
  isGameIdentityResolveData,
  type GameIdentityResolveData,
  type GameIdentityResolveRequest
} from "./gameIdentity";
import {
  GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES,
  GAME_IDENTITY_MATCH_PATH,
  isGameIdentityMatchResolveData,
  type GameIdentityMatchResolveData,
  type GameIdentityMatchResolveRequest
} from "./gameIdentityMatches";
import {
  isWikidataIdentityResolveData,
  type WikidataIdentityRequest,
  type WikidataIdentityResolveData
} from "./wikidataIdentity";
import { isSteamNewsCandidateFetchData } from "./steamNewsSourceCandidates";

const API_BASE = (import.meta.env.VITE_GMI_API_BASE ?? "").replace(/\/$/, "");
const buildUrl = (path: string) => API_BASE ? `${API_BASE}${path}` : path;
const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isWarning = (value: unknown): value is ApiWarning =>
  isRecord(value) && typeof value.category === "string" && typeof value.message === "string";
const isError = (value: unknown): value is ApiError =>
  isRecord(value) && typeof value.category === "string" && typeof value.message === "string" &&
  (typeof value.field === "string" || value.field === null);
function isEnvelope<T>(value: unknown, guard?: (data: unknown) => data is T): value is ApiEnvelope<T> {
  return isRecord(value) && "data" in value &&
    (value.data === null || !guard || guard(value.data)) &&
    Array.isArray(value.warnings) && value.warnings.every(isWarning) &&
    Array.isArray(value.errors) && value.errors.every(isError);
}
function clientError(category: "network_error" | "invalid_backend_response", message: string): ApiEnvelope<never> {
  return { data: null, warnings: [], errors: [{ category, message, field: null }] };
}
export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException ? error.name === "AbortError" :
    isRecord(error) && error.name === "AbortError";
}
export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
  guard?: (data: unknown) => data is T,
  requireOkForData = false
): Promise<ApiEnvelope<T>> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  try {
    const response = await fetch(buildUrl(path), { ...init, headers });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch (error) {
      if (isAbortError(error)) throw error;
      payload = null;
    }
    if (isEnvelope(payload, guard) &&
        (!requireOkForData || response.ok || payload.data === null)) return payload;
    return clientError("invalid_backend_response", response.ok
      ? "The local backend returned an unreadable response."
      : "The local backend returned an unreadable error response.");
  } catch (error) {
    if (isAbortError(error)) throw error;
    return clientError("network_error", "The local backend is unavailable. Start the local backend and try again.");
  }
}
export const getHealth = () => apiRequest<HealthData>("/api/health");
export function fetchSteamNewsCandidates(appIds: number[], signal?: AbortSignal) {
  return apiRequest<SteamNewsCandidateFetchData>(
    "/api/source-candidates/steam-news/fetch",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ app_ids: appIds }),
      signal
    },
    isSteamNewsCandidateFetchData
  );
}
export function resolveGameIdentity(
  request: GameIdentityResolveRequest,
  signal?: AbortSignal
) {
  return apiRequest<GameIdentityResolveData>(
    "/api/game-identities/resolve",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal
    },
    (data): data is GameIdentityResolveData =>
      isGameIdentityResolveData(data, request),
    true
  );
}
export function resolveWikidataIdentity(
  request: WikidataIdentityRequest,
  signal?: AbortSignal
) {
  return apiRequest<WikidataIdentityResolveData>(
    "/api/game-identities/wikidata/resolve",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal
    },
    (data): data is WikidataIdentityResolveData =>
      isWikidataIdentityResolveData(data, request),
    true
  );
}
export async function resolveGameIdentityMatches(
  request: GameIdentityMatchResolveRequest,
  signal?: AbortSignal
): Promise<ApiEnvelope<GameIdentityMatchResolveData>> {
  try {
    const response = await fetch(buildUrl(GAME_IDENTITY_MATCH_PATH), {
      method: "POST",
      headers: {
        "Accept": "application/json",
        "Content-Type": "application/json"
      },
      body: JSON.stringify(request),
      signal
    });
    const raw = await response.text();
    if (new TextEncoder().encode(raw).byteLength >
        GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES) {
      return clientError(
        "invalid_backend_response",
        "The local backend returned an oversized identity-match response."
      );
    }
    let payload: unknown;
    try {
      payload = JSON.parse(raw) as unknown;
    } catch {
      payload = null;
    }
    const envelopePayload = isRecord(payload) ? payload : null;
    const exactEnvelope = envelopePayload !== null &&
      Object.keys(envelopePayload).length === 3 &&
      ["data", "warnings", "errors"].every((key) =>
        Object.prototype.hasOwnProperty.call(envelopePayload, key)) &&
      (envelopePayload.data === null ||
        isGameIdentityMatchResolveData(envelopePayload.data, request)) &&
      Array.isArray(envelopePayload.warnings) && envelopePayload.warnings.every((warning) =>
        isRecord(warning) && Object.keys(warning).length === 2 &&
        Object.keys(warning).every((key) => key === "category" || key === "message") &&
        isWarning(warning)) &&
      Array.isArray(envelopePayload.errors) && envelopePayload.errors.every((error) =>
        isRecord(error) && Object.keys(error).length === 3 &&
        Object.keys(error).every((key) =>
          key === "category" || key === "message" || key === "field") &&
        isError(error));
    if (exactEnvelope && (response.ok || envelopePayload.data === null)) {
      return envelopePayload as unknown as ApiEnvelope<GameIdentityMatchResolveData>;
    }
    return clientError(
      "invalid_backend_response",
      response.ok
        ? "The local backend returned an unreadable identity-match response."
        : "The local backend returned an unreadable identity-match error response."
    );
  } catch (error) {
    if (isAbortError(error)) throw error;
    return clientError(
      "network_error",
      "The local backend is unavailable. Start the local backend and try again."
    );
  }
}
export const listResearchReportExamples = (signal?: AbortSignal) =>
  apiRequest<ResearchReportExamplesData>(
    "/api/research-report-examples",
    { signal },
    isResearchReportExamplesData,
    true
  );
export function runResearchReportExample(
  exampleId: string,
  signal?: AbortSignal,
  expectedExample?: ResearchReportExampleSummary
) {
  return apiRequest<AutomaticResearchReportRunData>(
    `/api/research-report-examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST", signal },
    (data): data is AutomaticResearchReportRunData =>
      isAutomaticResearchReportRunData(data, expectedExample ?? exampleId),
    true
  );
}
export function runIgdbGameProfileResearchReport(
  selected: SelectedAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        igdb_id: selected.sourceGameId,
        selected_title: selected.title,
        research_object_revision: selected.selectionRevision
      }),
      signal
    },
    (data): data is SelectedIgdbAutomaticResearchReportRunData =>
      isSelectedIgdbAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runWikidataGameProfileResearchReport(
  selected: SelectedWikidataAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedWikidataAutomaticResearchReportRunData>(
    "/api/research-reports/wikidata-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        wikidata_qid: selected.wikidataQid,
        selected_title: selected.selectedTitle,
        selected_match_id: selected.selectedMatchId,
        aggregation_revision: selected.aggregationRevision,
        selection_revision: selected.selectionRevision,
        requested_language: selected.requestedLanguage
      }),
      signal
    },
    (data): data is SelectedWikidataAutomaticResearchReportRunData =>
      isSelectedWikidataAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbWikidataGameProfileResearchReport(
  selected: SelectedIgdbWikidataAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbWikidataAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-wikidata-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        selected_match_id: selected.selectedMatchId,
        selected_title: selected.selectedTitle,
        match_classification: selected.matchClassification,
        aggregation_revision: selected.aggregationRevision,
        selection_revision: selected.selectionRevision,
        member_source_references: selected.memberSourceReferences.map((reference) => ({
          provider: reference.provider,
          record_id: reference.recordId,
          provider_record_id: reference.providerRecordId,
          selected_record_title: reference.selectedRecordTitle
        })),
        requested_language: selected.requestedLanguage
      }),
      signal
    },
    (data): data is SelectedIgdbWikidataAutomaticResearchReportRunData =>
      isSelectedIgdbWikidataAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbSteamStoreResearchReport(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-steam-store-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        igdb_id: selected.igdbId,
        selected_title: selected.selectedTitle,
        steam_app_id: selected.steamAppId,
        steam_expected_title: selected.steamExpectedTitle,
        research_object_revision: selected.researchObjectRevision
      }),
      signal
    },
    (data): data is SelectedIgdbSteamAutomaticResearchReportRunData =>
      isSelectedIgdbSteamAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbSteamPlayerFeedbackResearchReport(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
    "/api/research-reports/igdb-steam-store-player-feedback",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(steamBrowserResearchObject(selected)),
      signal
    },
    (data): data is SelectedIgdbSteamPlayerFeedbackResearchReportRunData =>
      isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(data, selected),
    true
  );
}

const STEAM_BROWSER_USER_PAGE_PATH =
  "/api/research-reports/igdb-steam-store-profile/user-page";

function steamBrowserResearchObject(
  selected: SelectedIgdbSteamAutomaticReportResearchObject
) {
  return {
    igdb_id: selected.igdbId,
    selected_title: selected.selectedTitle,
    steam_app_id: selected.steamAppId,
    steam_expected_title: selected.steamExpectedTitle,
    research_object_revision: selected.researchObjectRevision
  };
}

export function beginSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SteamBrowserHandoffPairingData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "begin",
        ...steamBrowserResearchObject(selected)
      }),
      signal
    },
    (data): data is SteamBrowserHandoffPairingData =>
      isSteamBrowserHandoffPairingData(data, selected),
    true
  );
}

export function submitSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  capture: { pageUrl: string; pageHtml: string },
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamBrowserAutomaticResearchReportRunData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "submit",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        capture_method: "webextension_active_tab",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        page_url: capture.pageUrl,
        page_html: capture.pageHtml
      }),
      signal
    },
    (data): data is SelectedIgdbSteamBrowserAutomaticResearchReportRunData =>
      isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function cancelSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  cancelReason: "user_cancelled" | "source_age_assurance_unsupported",
  signal?: AbortSignal
) {
  return apiRequest<SteamBrowserHandoffCancelData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "cancel",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        cancel_reason: cancelReason
      }),
      signal
    },
    (data): data is SteamBrowserHandoffCancelData =>
      cancelReason === "user_cancelled" &&
      isSteamBrowserHandoffCancelData(data, pairing.pairingId),
    true
  );
}

const STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH =
  "/api/research-reports/igdb-steam-store-player-feedback/user-page";

export function beginSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SteamPlayerFeedbackBrowserHandoffPairingData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "begin",
        ...steamBrowserResearchObject(selected)
      }),
      signal
    },
    (data): data is SteamPlayerFeedbackBrowserHandoffPairingData =>
      isSteamPlayerFeedbackBrowserHandoffPairingData(data, selected),
    true
  );
}

export function submitSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  capture: { pageUrl: string; pageHtml: string },
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "submit",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        capture_method: "webextension_active_tab",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        page_url: capture.pageUrl,
        page_html: capture.pageHtml
      }),
      signal
    },
    (data): data is SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData =>
      isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(data, selected),
    true
  );
}

export function cancelSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  cancelReason: "user_cancelled" | "source_age_assurance_unsupported",
  signal?: AbortSignal
) {
  return apiRequest<SteamPlayerFeedbackBrowserHandoffCancelData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "cancel",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        cancel_reason: cancelReason
      }),
      signal
    },
    (data): data is SteamPlayerFeedbackBrowserHandoffCancelData =>
      cancelReason === "user_cancelled" &&
      isSteamPlayerFeedbackBrowserHandoffCancelData(data, pairing.pairingId),
    true
  );
}

export { listExamples, runExample } from "./analysisExamplesApi";
export {
  buildCustomFormData,
  buildProjectCreateRequest,
  previewCustom,
  runCustom
} from "./customAnalysisApi";
export type { ProjectCreateRequestBuildResult } from "./customAnalysisApi";
export {
  createProjectMetadata,
  deleteProject,
  listProjects,
  showProject,
  showProjectDecisionContext
} from "./projectRecordsApi";

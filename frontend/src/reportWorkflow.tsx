import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { downloadText } from "./downloadText";
import { TRANSPORT_MESSAGES } from "./transportDiagnostics";
import { refusalNotice } from "./requestRefusal";
import type { ApiError } from "./types";
import type { ReportLanguage } from "./reportLanguage";
import { createReportLanguageStore } from "./reportLanguageStore";
import type { ReportLanguageSelection, ReportPdfSelection } from "./reportLanguageSelection";
import { strategyGuard, type StrategyRequest } from "./strategyWire";
import { newsGuard, reviewReplyGuard } from "./newsWire";
import { marketComparisonGuard, marketPageGuard, savedVersionGuard, type MarketScope, type SavedMarketVersion } from "./marketComparisonWire";
import { commercialGuard } from "./commercialWire";
import { priceRefreshGuard, type RefreshScope } from "./priceRefreshWire";
import { isJointIdentity, isJointInsufficient, isJointRun,
  type JointIdentity, type JointInsufficient, type JointRunData, type JointScope } from "./jointReport";
import { isJointSteamAccessRequired, type JointGenerationData, type JointSteamAccessRequired, type SteamAccessDecision } from "./jointSteamAccess";
import { exact, object, same } from "./jointSchema";
import { beginProfileSearch, confirmDelivery, profilePending } from "./standingDelivery";
import { isTrialSearch, trialSelectionMatches, type TrialSearch, type TrialSelection } from "./trialResearch";
import { selectedJoint, type SelectedJointResearchObject } from "./jointSelection";
import { nativeReviewGuard, confirmedIdentityGuard, type NativeRecord, type ReviewProvider } from "./nativeSourceReview";
import { purchaseReviewGuard, confirmedPurchaseGuard } from "./purchaseReview";
import type { SteamPurchaseProduct } from "./steamPurchase";
import type { SteamPurchaseSelection } from "./steamPurchaseSelection";
import { pairingGuard, supplementSelection, supplementSubmission, type JointSupplementPairing } from "./jointSteamSupplement";
import { availableReportBody, availableReportGuard, type AvailableReportSelection } from "./availableReport";
import { isItadPriceSnapshotRunData, type ItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import { reviewedReadingGuard } from "./reviewedReading";
import type { JointReportExport } from "./jointReport";
import { useAccountSession } from "./AccountSessionBoundary";
import type { AccountSession } from "./accountSession";
import * as local from "./api";
import {
  isSelectedIgdbAutomaticResearchReportRunData, isSelectedWikidataAutomaticResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData, isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackResearchReportRunData, isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, isSteamBrowserHandoffPairingData,
  isSteamPlayerFeedbackBrowserHandoffPairingData, isSteamBrowserHandoffCancelData, isSteamPlayerFeedbackBrowserHandoffCancelData,
  type SelectedAutomaticReportResearchObject, type SelectedWikidataAutomaticReportResearchObject,
  type SelectedIgdbWikidataAutomaticReportResearchObject, type SelectedIgdbSteamAutomaticReportResearchObject,
  type SelectedReportCore, automaticResearchReportExport, type AutomaticReportResultData,
  type AutomaticReportPresentationData, type AutomaticReportHistoryCaptureStatus
} from "./automaticResearchReport";
import { isGameIdentityMatchResolveData, type GameIdentityMatchResolveRequest } from "./gameIdentityMatches";
import { requireCurrent, staleRequest, type BffOperation, type BffReply, type ChoiceDeadline } from "./bffTransport";
import { createProductRequests } from "./researchProductRequests";
import { PRODUCT_REQUEST_MESSAGES, productStatusEnvelope } from "./researchProductStatus";
import { JOB_ADMISSION_MESSAGES, PRODUCT_ADMISSION_MESSAGES } from "./researchProductAdmission";
import { jobListEnvelope, jobStatusEnvelope } from "./researchProductJobs";
import { generationGuard, researchEnvelopeGuard, RESEARCH_ERROR_MESSAGES,
  envelopeGuard, HISTORY_ERRORS, keys, bffReportPageGuard, isBffReportCapacity, bffReportDetailGuard,
  bffRegenerationIntentGuard, bffReportDeletedGuard, isResearchSessionPolicy,
  type BffEnvelope, type Guard, type HistoryCapture, type BffReportDetail, type BffReportSummary } from "./bffWire";
import * as localHistory from "./automaticReportHistoryApi";
import * as regeneration from "./automaticReportRegeneration";
import type { SteamBrowserCaptureMessage } from "./steamBrowserHandoff";
import type { AutomaticReportHistorySummary, AutomaticReportHistoryReadData,
  AutomaticReportHistoryOperation, AutomaticReportFamily } from "./automaticReportHistory";

export type ReportCapture = { kind: "local"; status: AutomaticReportHistoryCaptureStatus } |
  { kind: "protected"; value: HistoryCapture };
export type ProfileReport = Extract<SelectedReportCore, { operation:
  "research_report_igdb_game_profile_run" | "research_report_wikidata_game_profile_run" | "research_report_igdb_wikidata_game_profile_run" |
  "research_report_igdb_itad_price_snapshot_run" | "research_report_igdb_opencritic_critic_evidence_run" }>;
export type PlayerFeedbackReport = Extract<SelectedReportCore, { operation:
  "research_report_igdb_steam_store_player_feedback_run" | "research_report_igdb_steam_store_player_feedback_browser_page_run" }>;
export type SteamReport = PlayerFeedbackReport | Extract<SelectedReportCore, { operation:
  "research_report_igdb_steam_store_profile_run" | "research_report_igdb_steam_store_browser_page_run" }>;
/** Presentation only: wire contracts are validated before producing these notices. */
export interface WorkflowReply<T> {
  data: T | null;
  warnings: { category: string; message: string }[];
  errors: ApiError[];
  capture?: ReportCapture;
}
function present<T>(reply: BffReply<T>): WorkflowReply<T> {
  if (reply.ok) return { data: reply.data,
    warnings: reply.warnings.map((item) => ({ category: item.code, message: item.message })), errors: [] };
  const code = reply.failure.code;
  if (code === "identity_delivery_unconfirmed") return { data: null, warnings: [], errors: [{
    category: code, field: null,
    message: "Game details arrived, but the receipt is unconfirmed. Do not repeat the request. An administrator must verify delivery."
  }] };
  const message = Object.hasOwn(RESEARCH_ERROR_MESSAGES, code)
    ? code === "source_age_gate_required"
      ? "Steam requires a browser step. Explicitly begin a new handoff in this application session."
      : RESEARCH_ERROR_MESSAGES[code][0]
    : code === "report_capacity_unavailable"
      ? "Saved report capacity could not be confirmed. Refresh saved reports before creating a report."
      : JOB_ADMISSION_MESSAGES[code] ?? PRODUCT_ADMISSION_MESSAGES[code] ?? PRODUCT_REQUEST_MESSAGES[code] ?? TRANSPORT_MESSAGES[code] ??
        "The current response could not be confirmed. No automatic retry was made.";
  const unconfirmed = reply.failure.outcomeUncertain && (TRANSPORT_MESSAGES[code] ||
    reply.failure.diagnostic?.errorClass === "outcome_unknown" ||
    code === "research_attempt_uncertain" || code === "report_publication_response_unavailable" ||
    !!reply.failure.recoveryRequestId && (code === "service_unavailable" || code === "response_unavailable"));
  return { data: null, warnings: [], errors: [{ category: code, message: refusalNotice(reply.failure) ?? message, field: null,
    ...(reply.failure.recoveryRequestId && (PRODUCT_REQUEST_MESSAGES[code] || unconfirmed)
      ? { recovery_request_id: reply.failure.recoveryRequestId } : {}),
    ...(reply.failure.admission?.resets_at ? { resets_at: reply.failure.admission.resets_at } : {}),
    ...(reply.failure.diagnostic ? { request_id: reply.failure.diagnostic.requestId } : {}),
    ...(unconfirmed ? { check_library: true } : {}) }] };
}
/** Rendering fields only. Neither branch manufactures the other transport's metadata. */
export interface ReportSummaryPresentation {
  id: string; title: string; objectId: string; savedAt: string; generatedAt: string;
  operation: BffReportSummary["operation"]; family: BffReportSummary["report_family"];
  rootId: string; parentId: string | null; generation: number;
}
export type ReportHistoryDetail =
  | { kind: "local"; value: AutomaticReportHistoryReadData; summary: ReportSummaryPresentation }
  | { kind: "protected"; value: BffReportDetail; summary: ReportSummaryPresentation };
export interface ReportHistoryList {
  reports: ReportSummaryPresentation[]; cleanupPending: boolean;
  activeCount: number; limit: 5 | null; nextCursor: string | null;
}
export interface ReportHistoryDeleted { id: string; cleanupPending: boolean }
export function localReportSummary(value: AutomaticReportHistorySummary): ReportSummaryPresentation {
  return { id: value.report_id, title: value.research_object.title, objectId: value.research_object.research_object_id,
    savedAt: value.saved_at, generatedAt: value.generated_at, operation: value.generation_operation,
    family: value.report_family, rootId: value.lineage.root_report_id,
    parentId: value.lineage.parent_report_id, generation: value.lineage.generation_number };
}
export function protectedReportSummary(value: BffReportSummary): ReportSummaryPresentation {
  return { id: value.report_id, title: value.research_object_title, objectId: value.research_object_id,
    savedAt: value.saved_at, generatedAt: value.generated_at, operation: value.operation,
    family: value.report_family, rootId: value.root_report_id, parentId: value.parent_report_id,
    generation: value.generation_number };
}
function mapReply<A, B>(reply: WorkflowReply<A>, map: (value: A) => B): WorkflowReply<B> {
  return { data: reply.data ? map(reply.data) : null, warnings: reply.warnings, errors: reply.errors };
}

type Pairing = { pairingId: string; pairingToken: string; bridgeNonce: string };
type Capture = Readonly<{ pageUrl: string; pageHtml: string }>;
function steamBody(selected: SelectedIgdbSteamAutomaticReportResearchObject) {
  return { igdb_id: selected.igdbId, selected_title: selected.selectedTitle, steam_app_id: selected.steamAppId,
    steam_expected_title: selected.steamExpectedTitle, research_object_revision: selected.researchObjectRevision };
}
function pairingBody(pairing: Pairing) {
  return { pairing_id: pairing.pairingId, pairing_token: pairing.pairingToken, bridge_nonce: pairing.bridgeNonce };
}
function submittedBody(selected: SelectedIgdbSteamAutomaticReportResearchObject, pairing: Pairing, capture: Capture) {
  return { handoff_stage: "submit", ...steamBody(selected), ...pairingBody(pairing),
    capture_method: "webextension_active_tab", capture_protocol: "steam_store_browser_parser_capsule_v1",
    page_url: capture.pageUrl, page_html: capture.pageHtml };
}

/** Same workspaces, explicit transport selection, no global fetch interception or fallback. */
export type ReportCapacity = Readonly<
  { status: "ready"; count: number; limit: 5 | null } |
  { status: "idle" | "loading" | "unknown"; count: null; limit: null }
>;
export function createReportWorkflow(account: AccountSession | null) {
  // A saved parent fixes the research scope and language. New intents, handoff
  // tokens and page captures must not create a different identity for that work.
  const regenerationKey = ({ summary }: BffReportDetail) =>
    JSON.stringify(["regeneration", summary.report_id, summary.operation, summary.report_family]);
  const creatingIntents = new Set<string>();
  const created = account?.snapshot();
  // Capacity belongs to this hard epoch, alongside the existing report operations.
  const inFlight = () => !account || account.snapshot().epoch === created?.epoch;
  const current = () => inFlight() && (!account || account.snapshot().status === "authenticated");
  let capacity: ReportCapacity = { status: "idle", count: null, limit: null };
  let historyRevision = 0;
  let historyPending: Promise<WorkflowReply<ReportHistoryList>> | null = null;
  let historyPendingPassive = false;
  let historyPendingCursor: string | undefined;
  const listeners = new Set<() => void>();
  const setCapacity = (value: ReportCapacity) => { capacity = value; listeners.forEach((notify) => notify()); };
  const canGenerate = () => current() && (!account || (capacity.status === "ready" &&
    (capacity.limit === null || capacity.count < capacity.limit)));
  const capacityStore = {
    snapshot: () => capacity,
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; }
  };
  const invalidateCapacity = () => { ++historyRevision; historyPending = null; setCapacity({ status: "unknown", count: null, limit: null }); };
  account?.cleanupOnInvalidation(invalidateCapacity);
  const products = createProductRequests(
    id => request("productStatus", productStatusEnvelope(id), undefined, undefined, id), current, inFlight, undefined,
    account ? { mutate: (id, action) => request(action === "cancel" ? "cancelProduct" : "reauthorizeProduct",
      jobStatusEnvelope(id), {}, undefined, id) } : null,
    account ? () => request("productJobs", jobListEnvelope, undefined) : null);
  account?.cleanupOnInvalidation(products.clear);
  const translations = createReportLanguageStore(
    (operation, guard, body, id, selection) => request(operation, guard, body, undefined, id, selection,
      operation === "translateReport"), current, inFlight);
  account?.cleanupOnInvalidation(translations.clear);
  async function listReports(signal?: AbortSignal, passiveCapacity = false, after?: string): Promise<WorkflowReply<ReportHistoryList>> {
    if (!account) return mapReply(await localHistory.listAutomaticReportHistory(signal),
      (value) => ({ reports: value.reports.map(localReportSummary), cleanupPending: value.cleanup_pending,
        activeCount: value.reports.length, limit: 5, nextCursor: null }));
    if (!current()) throw staleRequest();
    // A foreground page request is never replaced by a passive capacity response.
    const passive = passiveCapacity && after === undefined &&
      isResearchSessionPolicy(account.snapshot().sessionPolicy);
    // The owner-scoped read survives a component remount. Presentation cancellation
    // is handled by each caller; an account boundary still aborts the shared request.
    if (historyPending &&
        (passive || !historyPendingPassive && historyPendingCursor === after)) return historyPending;
    historyPendingPassive = passive;
    historyPendingCursor = after;
    const revision = ++historyRevision;
    setCapacity({ status: "loading", count: null, limit: null });
    const pending = (async () => {
      try {
        const reply: WorkflowReply<ReportHistoryList> = passive
          ? mapReply(present(await request("reportCapacity", envelopeGuard(isBffReportCapacity, HISTORY_ERRORS), undefined)),
            (value) => ({ reports: [], cleanupPending: false, activeCount: value.active_count,
              limit: value.retention.retention_limit, nextCursor: null }))
          : mapReply(present(await request(after === undefined ? "reports" : "reportPage",
            envelopeGuard(bffReportPageGuard(after), HISTORY_ERRORS), undefined, undefined, after)),
            (value) => ({ reports: value.reports.map(protectedReportSummary), cleanupPending: false,
              activeCount: value.active_count, limit: value.retention.retention_limit, nextCursor: value.next_cursor }));
        if (current() && revision === historyRevision) setCapacity(reply.data
          ? { status: "ready", count: reply.data.activeCount, limit: reply.data.limit }
          : { status: "unknown", count: null, limit: null });
        return reply;
      } catch (error) {
        if (inFlight() && revision === historyRevision) setCapacity({ status: "unknown", count: null, limit: null });
        throw error;
      } finally { if (revision === historyRevision) historyPending = null; }
    })();
    historyPending = pending;
    return pending;
  }
  function refreshCapacity(passive = false) {
    if (!account || !current()) return;
    // Automatic capacity reads have a finite passive server contract.
    void listReports(undefined, passive).catch(() => undefined);
  }
  function ensureCapacity() {
    if (capacity.status === "idle") refreshCapacity(true);
  }
  async function request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, body: unknown,
    signal?: AbortSignal, id?: string, selection?: ReportLanguageSelection, paid: boolean | BffReportDetail = false,
    handledChoice?: (data: T) => boolean): Promise<BffReply<T>> {
    if (!account) throw new Error("Protected session boundary is missing.");
    if (!current() || ((operation === "search" || operation === "prepareTrial") && profilePending(account))) {
      throw staleRequest();
    }
    const createsReport = ["available", "igdb", "itad", "wikidata", "combined", "steam", "feedback", "createIntent", "runIntent"].includes(operation) ||
      (["steamBrowser", "feedbackBrowser", "regenerateSteamBrowser", "regenerateFeedbackBrowser"].includes(operation) &&
        !(typeof body === "object" && body !== null && "handoff_stage" in body && body.handoff_stage === "cancel"));
    if (createsReport && !canGenerate()) return { ok: false, failure: {
      code: capacity.status === "ready" && capacity.limit !== null && capacity.count >= capacity.limit
        ? "report_capacity_full" : "report_capacity_unavailable",
      status: null, outcomeUncertain: false
    } };
    const permit = account.lease();
    const controller = new AbortController();
    const abort = () => controller.abort();
    signal?.addEventListener("abort", abort, { once: true });
    if (signal?.aborted) abort();
    const unregister = account.cleanupOnInvalidation(abort);
    try {
      const options = { body, signal: controller.signal, id, selection };
      const transport = account.transport;
      const offer = operation === "search" ? beginProfileSearch(account, signal) : undefined;
      const result = await (paid
        ? products.execute(paid === true ? JSON.stringify([operation, id, selection, body]) :
          { regeneration: regenerationKey(paid) }, productRequestId =>
          transport.request(operation, guard, permit, { ...options, productRequestId }), handledChoice)
        : transport.request(operation, guard, permit, options));
      if ((operation === "search" || operation === "prepareTrial") &&
          result.ok && result.resultChallenge !== undefined && !permit.current())
        await permit.confirmed?.(controller.signal);
      requireCurrent(permit, controller.signal);
      account.observeFailure(result, permit);
      requireCurrent(permit, controller.signal);
      if (operation === "search" && result.ok && result.resultChallenge !== undefined &&
          object(body) && typeof body.game_name === "string" && typeof body.language === "string") {
        const input = { ...body, game_name: body.game_name, language: body.language };
        const search = result.data;
        const matches = isTrialSearch(search, input) && search.ends_at === null &&
          search.canonical_sources?.includes("IGDB") ? search.matches : null;
        let selectionUntil: ChoiceDeadline | null | undefined;
        const confirmed = matches && await confirmDelivery(account, permit, controller.signal, result.resultChallenge,
          { lane: "name", data: matches, request: input, onSelection: until => { selectionUntil = until; } });
        if (!permit.current()) await permit.confirmed?.(controller.signal);
        requireCurrent(permit, controller.signal);
        if (matches && result.orderedProfile) {
          const selectable = confirmed && result.orderedProfile !== "ordered-z1-blocked";
          await offer?.(matches, selectable ? result.resultChallenge : undefined,
            result.orderedProfile === "ordered-z1" ? input.game_name : undefined,
            confirmed ? result.relationStates : undefined, result.orderedUntil, selectionUntil);
          if (!permit.current()) await permit.confirmed?.(controller.signal);
          requireCurrent(permit, controller.signal);
        }
        // Preserve the validated search, including independent source results.
        if (!confirmed) return { ok: true, data: search, warnings: [...result.warnings, {
          code: "Status", message: "Search results arrived, but receipt is unconfirmed. Do not repeat the search. An administrator must verify delivery."
        }] };
      }
      if (operation === "prepareTrial" && result.ok && result.resultChallenge !== undefined &&
          object(body) && !Object.hasOwn(body, "action") && Object.hasOwn(body, "igdb_id")) {
        const confirmed = isJointIdentity(result.data) && current() &&
          await confirmDelivery(account, permit, controller.signal, result.resultChallenge,
            { lane: "identity", data: result.data, request: body });
        if (!permit.current()) await permit.confirmed?.(controller.signal);
        requireCurrent(permit, controller.signal);
        // Keep the selected search result, but do not start automatic artwork or
        // offer generation until a challenged preparation is confirmed.
        if (!confirmed || !current()) return { ok: false, failure: {
          code: "identity_delivery_unconfirmed", status: null, outcomeUncertain: true
        } };
      }
      if (!result.ok && result.failure.code === "report_capacity_full") {
        invalidateCapacity(); refreshCapacity(true);
      }
      return result;
    } finally {
      unregister(); signal?.removeEventListener("abort", abort);
    }
  }
  async function research<T>(operation: BffOperation, guard: Guard<T>, body: unknown, signal?: AbortSignal): Promise<WorkflowReply<T>> {
    return present(await request(operation, researchEnvelopeGuard(guard), body, signal));
  }
  async function generate<T extends SelectedReportCore>(
    operation: BffOperation, guard: Guard<T>, body: unknown, signal?: AbortSignal, parent?: ReportHistoryDetail
  ): Promise<WorkflowReply<T>> {
    if (parent && parent.kind !== "protected") throw new Error("Protected parent required.");
    const reply = await request(operation, researchEnvelopeGuard(generationGuard(guard)), body, signal,
      undefined, undefined, parent?.value ?? true);
    if (!reply.ok) return present(reply);
    if (reply.data.history_capture.status === "saved" || reply.warnings.some((item) => item.code === "report_capacity_full")) {
      invalidateCapacity(); refreshCapacity(true);
    }
    return { data: reply.data.result, capture: { kind: "protected", value: reply.data.history_capture },
      warnings: reply.warnings.map((item) => ({ category: item.code, message: item.message })), errors: [] };
  }
  async function generateJoint(
    operation: "available" | "runIntent", body: unknown, selected: SelectedJointResearchObject,
    signal?: AbortSignal, scope?: JointScope, parent?: BffReportDetail,
    supplement?: { appId: number; pageUrl: string; previous: string | null }, steamAppId?: number,
    reportLanguage?: ReportLanguage
  ): Promise<WorkflowReply<JointGenerationData>> {
    const reportGuard = (value: unknown): value is JointRunData => isJointRun(value, selected) &&
      (value.json_export.descriptor.report_language ?? undefined) === reportLanguage &&
      (!scope || same(value.json_export.descriptor.scope, scope)) &&
      value.run_metadata.report_id !== parent?.summary.report_id &&
      (supplement ? value.json_export.descriptor.steam_supplement?.steam_app_id === supplement.appId &&
        value.json_export.descriptor.steam_supplement.page_url === supplement.pageUrl &&
        value.json_export.descriptor.steam_supplement.previous_report_id === supplement.previous &&
        value.run_metadata.report_id !== supplement.previous : !value.json_export.descriptor.steam_supplement);
    const generated = generationGuard(reportGuard);
    // Joint publication only returns a report after saving it. Reject an inconsistent
    // success before the product tracker retires the original request.
    const guard = (value: unknown): value is JointInsufficient | JointSteamAccessRequired | { result: JointRunData; history_capture: HistoryCapture } =>
      isJointInsufficient(value) || (!supplement && isJointSteamAccessRequired(value, selected, steamAppId)) ||
      (generated(value) && value.history_capture.status === "saved");
    const reply = await request(operation, researchEnvelopeGuard(guard), body, signal, undefined, undefined, parent ?? true,
      data => !supplement && isJointSteamAccessRequired(data, selected, steamAppId));
    if (!reply.ok) return present(reply);
    if ("status" in reply.data) return { data: reply.data, warnings: [], errors: [] };
    invalidateCapacity(); refreshCapacity(true);
    // Read the outcome of the server-owned initial language stage.
    translations.afterGeneration(reply.data.result.json_export);
    return { data: reply.data.result, capture: { kind: "protected", value: reply.data.history_capture },
      warnings: [], errors: [] };
  }

  async function localGenerated<T extends SelectedReportCore & { history_capture: AutomaticReportHistoryCaptureStatus }>(
    result: Promise<WorkflowReply<T>>
  ): Promise<WorkflowReply<T>> {
    const reply = await result;
    return reply.data ? { ...reply, capture: { kind: "local", status: reply.data.history_capture } } : reply;
  }
  async function localRegenerated(result: Promise<WorkflowReply<AutomaticReportResultData>>): Promise<WorkflowReply<AutomaticReportPresentationData>> {
    const reply = await result;
    return reply.data && reply.data.operation !== "research_report_example_run"
      ? { ...reply, capture: { kind: "local", status: reply.data.history_capture } } : reply;
  }
  function regeneratedGuard(parent: ReportHistoryDetail): Guard<SelectedReportCore> {
    return (value): value is SelectedReportCore => {
      if (!regeneration.isReportRegenerationResultData(value, "bff") || value.operation !== parent.summary.operation) return false;
      const report = automaticResearchReportExport(value);
      return report.report_id !== parent.summary.id &&
        report.research_object.research_object_id === parent.summary.objectId &&
        report.research_object.title === parent.summary.title;
    };
  }
  const kind = account ? "protected" as const : "local" as const;
  const browserOperation = (capability: regeneration.RegenerationBrowserCapability) =>
    capability === "steam_store_profile" ? "regenerateSteamBrowser" as const : "regenerateFeedbackBrowser" as const;
  const regenerationPairingBody = (pairing: regeneration.ReportRegenerationBrowserPublicPairing, token: string) =>
    ({ ...pairing.research_object, pairing_id: pairing.pairing_id, pairing_token: token, bridge_nonce: pairing.bridge_nonce });
  return {
    kind, current, inFlight, canGenerate, capacityStore, products, ensureCapacity, refreshCapacity, translations,
    pendingRegeneration: (parent?: ReportHistoryDetail | null) =>
      current() && parent?.kind === "protected" ? products.pendingRegeneration(regenerationKey(parent.value)) : undefined,
    onInvalidation: (cleanup: () => void) => account?.cleanupOnInvalidation(cleanup) ?? (() => undefined),
    createReportRegenerationIntent: async (parent: ReportHistoryDetail, signal?: AbortSignal) => {
      if (!account && parent.kind === "local") return regeneration.createReportRegenerationIntent(parent.value, signal);
      if (!account || parent.kind !== "protected") throw new Error("History transport does not match the active session.");
      if (!current() || signal?.aborted) throw staleRequest();
      const key = regenerationKey(parent.value), prior = products.pendingRegeneration(key);
      if (prior || creatingIntents.has(key)) return present<never>({ ok: false, failure: {
        code: "research_product_pending", status: null, outcomeUncertain: true, recoveryRequestId: prior?.requestId
      } });
      creatingIntents.add(key);
      try {
        return present(await request("createIntent", researchEnvelopeGuard(bffRegenerationIntentGuard(parent.value)), {}, signal, parent.summary.id));
      } finally { creatingIntents.delete(key); }
    },
    runReportRegenerationIntent: async (parent: ReportHistoryDetail, id: string, signal?: AbortSignal) =>
      account ? generate("runIntent", regeneratedGuard(parent), { regeneration_intent_id: id }, signal, parent)
        : localRegenerated(regeneration.runReportRegenerationIntent(id, signal)),
    beginReportRegenerationBrowserHandoff: async (id: string, capability: regeneration.RegenerationBrowserCapability, signal?: AbortSignal) =>
      account ? research(browserOperation(capability),
        (value): value is regeneration.ReportRegenerationBrowserPairingData =>
          regeneration.isReportRegenerationBrowserPairingData(value, capability),
        { handoff_stage: "begin", regeneration_intent_id: id }, signal)
        : regeneration.beginReportRegenerationBrowserHandoff(id, capability, signal),
    submitReportRegenerationBrowserHandoff: async (parent: ReportHistoryDetail, pairing: regeneration.ReportRegenerationBrowserPublicPairing,
      token: string, capture: SteamBrowserCaptureMessage, capability: regeneration.RegenerationBrowserCapability, signal?: AbortSignal) =>
      account ? generate(browserOperation(capability), regeneratedGuard(parent), {
        handoff_stage: "submit", ...regenerationPairingBody(pairing, token),
        capture_method: "webextension_active_tab", capture_protocol: "steam_store_browser_parser_capsule_v1",
        page_url: capture.page_url, page_html: capture.page_html
      }, signal, parent) : localRegenerated(regeneration.submitReportRegenerationBrowserHandoff(pairing, token, capture, capability, signal)),
    cancelReportRegenerationBrowserHandoff: async (pairing: regeneration.ReportRegenerationBrowserPublicPairing,
      token: string, capability: regeneration.RegenerationBrowserCapability, signal?: AbortSignal) =>
      account ? research(browserOperation(capability), (value): value is regeneration.ReportRegenerationBrowserCancelData =>
        keys(value, ["operation", "pairing_id", "cancelled", "cancel_reason"]) &&
        value.operation === pairing.operation + "_cancel" && value.pairing_id === pairing.pairing_id &&
        value.cancelled === true && value.cancel_reason === "user_cancelled",
      { handoff_stage: "cancel", ...regenerationPairingBody(pairing, token), cancel_reason: "user_cancelled" }, signal)
        : regeneration.cancelReportRegenerationBrowserHandoff(pairing, token, capability, signal),
    listReports,
    priceRefresh: async (baseline: string, scope: RefreshScope, action: "status" | "start" | "open",
      signal: AbortSignal, operation?: string) =>
      present(await request("marketComparison", envelopeGuard(priceRefreshGuard(baseline, scope), HISTORY_ERRORS),
        { action: "price_refresh_" + action, scope, ...(action === "status" ? { library: "versions" } : {}),
          ...(operation ? { operation } : {}) }, signal, baseline)),
    compareReports: async (baseline: string, update: string, scope: MarketScope, signal?: AbortSignal) =>
      present(await request("marketComparison", envelopeGuard(marketComparisonGuard(baseline, update, scope), HISTORY_ERRORS),
        { action: "preview", update_id: update, scope }, signal, baseline)),
    saveMarketVersion: async (baseline: string, update: string, scope: MarketScope, digest: string, signal: AbortSignal) =>
      present(await request("marketComparison", envelopeGuard(savedVersionGuard(baseline, update, scope, digest), HISTORY_ERRORS),
        { action: "save", update_id: update, scope, version_sha256: digest }, signal, baseline)),
    marketVersions: async (baseline: string, after: string | null, signal: AbortSignal) =>
      present(await request("marketComparison", envelopeGuard(marketPageGuard(baseline, after), HISTORY_ERRORS),
        { action: "versions", after }, signal, baseline)),
    reopenMarketVersion: async (row: SavedMarketVersion, signal: AbortSignal) =>
      present(await request("marketComparison", envelopeGuard(marketComparisonGuard(row.baseline_id, row.update_id, row.scope), HISTORY_ERRORS),
        { action: "reopen", version_sha256: row.version_sha256 }, signal, row.baseline_id)),
    readReviewed: async (original: JointReportExport, language: ReportLanguage, signal: AbortSignal) =>
      present(await request("reviewedReading", envelopeGuard(reviewedReadingGuard(original, language), HISTORY_ERRORS),
        undefined, signal, original.report.report_id, { language })),
    readCommercial: async (id: string, originalSha256?: string, signal?: AbortSignal) =>
      present(await request("reportCommercial", envelopeGuard(commercialGuard(id, originalSha256), HISTORY_ERRORS), undefined, signal, id)),
    continueEventReview: async (id: string, signal?: AbortSignal) =>
      present(await request("continueEventReview", envelopeGuard(reviewReplyGuard, HISTORY_ERRORS), {}, signal, id, undefined, true)),
    readNews: async (id: string, originalSha256?: string, signal?: AbortSignal) =>
      present(await request("reportNews", envelopeGuard(newsGuard(id, originalSha256), HISTORY_ERRORS), undefined, signal, id)),
    readStrategy: async (id: string, signal?: AbortSignal) =>
      present(await request("reportStrategy", envelopeGuard(strategyGuard(id), HISTORY_ERRORS), undefined, signal, id)),
    executeStrategy: async (id: string, input: StrategyRequest, prior: string | null, signal?: AbortSignal) =>
      present(await request("executeStrategy", envelopeGuard(strategyGuard(id), HISTORY_ERRORS),
        { request: input, prior_attempt: prior }, signal, id, undefined, true)),
    readReport: async (id: string, signal?: AbortSignal): Promise<WorkflowReply<ReportHistoryDetail>> => {
      if (!account) return mapReply(await localHistory.readAutomaticReportHistory(id, signal),
        (value) => ({ kind: "local", value, summary: localReportSummary(value.history) }));
      return mapReply(present(await request("detail", envelopeGuard(bffReportDetailGuard(id), HISTORY_ERRORS), undefined, signal, id)),
        (value) => ({ kind: "protected", value, summary: protectedReportSummary(value.summary) }));
    },
    deleteReport: async (id: string, signal?: AbortSignal): Promise<WorkflowReply<ReportHistoryDeleted>> => {
      if (!account) return mapReply(await localHistory.deleteAutomaticReportHistory(id, signal),
        (value) => ({ id: value.report_id, cleanupPending: value.cleanup_pending }));
      invalidateCapacity();
      const reply = mapReply(present(await request("deleteReport", envelopeGuard(bffReportDeletedGuard(id), HISTORY_ERRORS), {}, signal, id)),
        (value) => ({ id: value.report_id, cleanupPending: false }));
      if (reply.data) { translations.remove(id); refreshCapacity(true); }
      return reply;
    },
    resolveGameIdentityMatches: async (input: GameIdentityMatchResolveRequest, signal?: AbortSignal) =>
      account ? research("search", (value): value is NonNullable<Awaited<ReturnType<typeof local.resolveGameIdentityMatches>>["data"]> | JointIdentity | TrialSearch =>
        isJointIdentity(value) || isTrialSearch(value, input) || isGameIdentityMatchResolveData(value, input), input, signal) : local.resolveGameIdentityMatches(input, signal),
    prepareTrial: (input: TrialSelection, signal?: AbortSignal) =>
      research("prepareTrial", (value): value is JointIdentity => isJointIdentity(value) &&
        trialSelectionMatches(value.selection, input) &&
        (!("canonical_source" in input && input.exclude_ambiguous_igdb) ||
          value.private_access === true && value.bound_streams?.includes("wikidata") === true &&
          value.binding_exclusions?.some(e => e.stream === "igdb" && e.reason === "binding_unverified") === true) &&
        (!("igdb_id" in input && input.exclude_ambiguous_wikidata) ||
          value.private_access === true && value.bound_streams?.includes("igdb") === true &&
          value.binding_exclusions?.some(e => e.stream === "wikidata" && e.reason === "binding_unverified") === true) &&
        (value.private_access === true || value.trial_ends_at !== null && value.trial_ends_at !== undefined), input, signal),
    inspectNativeSource: (identity: JointIdentity, provider: ReviewProvider, id: string, signal?: AbortSignal) =>
      research("prepareTrial", nativeReviewGuard(identity, provider, id), {
        action: "review_source", stage: "inspect", selection: identity.selection, provider, provider_id: id,
      }, signal),
    confirmNativeSource: (identity: JointIdentity, record: NativeRecord, signal?: AbortSignal) =>
      research("prepareTrial", confirmedIdentityGuard(identity, record), {
        action: "review_source", stage: "confirm", selection: identity.selection,
        provider: record.provider, provider_id: record.provider_id, record,
      }, signal),
    inspectPurchase: (identity: JointIdentity, product: SteamPurchaseProduct | null, signal?: AbortSignal) =>
      research("prepareTrial", purchaseReviewGuard(identity, product), {
        action: "review_purchase", stage: "inspect", selection: identity.selection, product,
      }, signal),
    confirmPurchase: (identity: JointIdentity, reviewed: SteamPurchaseSelection, signal?: AbortSignal) =>
      research("prepareTrial", confirmedPurchaseGuard(identity, reviewed), {
        action: "review_purchase", stage: "confirm", selection: identity.selection,
        product: reviewed.product, reviewed,
      }, signal),
    beginJointSteamSupplement: (identity: JointIdentity, previous: string | null, signal?: AbortSignal) =>
      research("available", pairingGuard(identity), { selection: identity.selection,
        steam_supplement: { handoff: supplementSelection(identity), previous_report_id: previous } }, signal),
    cancelJointSteamSupplement: (identity: JointIdentity, pairing: JointSupplementPairing, previous: string | null, signal?: AbortSignal) =>
      research("available", (value): value is { operation: "joint_steam_supplement_cancelled"; cancelled: true } =>
        exact(value, ["operation", "cancelled"]) && value.operation === "joint_steam_supplement_cancelled" && value.cancelled === true,
      { selection: identity.selection, steam_supplement: { previous_report_id: previous,
        handoff: { ...pairing.research_object, handoff_stage: "cancel", pairing_id: pairing.pairing_id,
          pairing_token: pairing.pairing_token, bridge_nonce: pairing.bridge_nonce, cancel_reason: "user_cancelled" } } }, signal),
    runJointSteamSupplement: (identity: JointIdentity, pairing: JointSupplementPairing,
      capture: SteamBrowserCaptureMessage, previous: string | null, signal?: AbortSignal, reportLanguage?: ReportLanguage) => generateJoint("available",
      { selection: identity.selection, ...(reportLanguage ? { report_language: reportLanguage } : {}), steam_supplement: {
        handoff: supplementSubmission(pairing, capture), previous_report_id: previous } },
      selectedJoint(identity.selection),
      signal, undefined, undefined, { appId: pairing.research_object.steam_app_id, pageUrl: capture.page_url, previous }, undefined, reportLanguage),
    runJointReport: (identity: JointIdentity, signal?: AbortSignal, decision?: SteamAccessDecision, reportLanguage?: ReportLanguage) => generateJoint("available",
      { selection: identity.selection, ...(decision ? { steam_access_decision: decision } : {}),
        ...(reportLanguage ? { report_language: reportLanguage } : {}) },
      selectedJoint(identity.selection), signal, undefined, undefined, undefined,
      identity.steam_candidate ? Number(identity.steam_candidate.binding.provider_id) : undefined, reportLanguage),

    runJointContinuation: (parent: BffReportDetail, intent: string, signal?: AbortSignal, decision?: SteamAccessDecision) => {
      if (parent.json_export.schema_version !== "selected_joint_game_evidence_v1") throw new Error("Joint parent required.");
      const scope = parent.json_export.descriptor.scope, selected = scope.research_object;
      if (!["IGDB", "Wikidata", "Steam"].includes(selected.canonical_source)) throw new Error("Unsupported joint identity.");
      const steam = scope.bindings.find(binding => binding.stream === "steam_store");
      return generateJoint("runIntent", { regeneration_intent_id: intent,
        ...(decision ? { steam_access_decision: decision } : {}) }, {
        provider: selected.canonical_source.toLowerCase() as SelectedJointResearchObject["provider"],
        sourceGameId: selected.canonical_source_id,
        title: selected.title, selectionRevision: selected.revision
      }, signal, scope, parent, undefined, steam ? Number(steam.provider_id) : undefined,
      parent.json_export.descriptor.report_language ?? undefined);
    },
    runIgdbGameProfileResearchReport: async (selected: SelectedAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? generate("igdb", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_game_profile_run" }> =>
        isSelectedIgdbAutomaticResearchReportRunData(value, selected, "bff"),
      { igdb_id: selected.sourceGameId, selected_title: selected.title, research_object_revision: selected.selectionRevision }, signal)
      : localGenerated(local.runIgdbGameProfileResearchReport(selected, signal)),
    runAvailableReport: async (selection: AvailableReportSelection, signal?: AbortSignal): Promise<WorkflowReply<ProfileReport>> => {
      if (!account) return { data: null, warnings: [], errors: [
        { category: "service_unavailable", message: "This report action requires a protected session.", field: null }
      ] };
      return generate("available", availableReportGuard(selection), availableReportBody(selection), signal);
    },
    runItadPriceSnapshot: async (selected: SelectedAutomaticReportResearchObject, signal?: AbortSignal): Promise<WorkflowReply<ItadPriceSnapshotRunData>> => {
      if (!account) return { data: null, warnings: [], errors: [
        { category: "itad_unavailable", message: "Price snapshots require a protected session.", field: null }
      ] };
      return generate("itad", (value): value is ItadPriceSnapshotRunData => isItadPriceSnapshotRunData(value, selected),
        { igdb_id: selected.sourceGameId, selected_title: selected.title, research_object_revision: selected.selectionRevision }, signal);
    },
    runWikidataGameProfileResearchReport: async (selected: SelectedWikidataAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? generate("wikidata", (value): value is Extract<SelectedReportCore, { operation: "research_report_wikidata_game_profile_run" }> =>
        isSelectedWikidataAutomaticResearchReportRunData(value, selected, "bff"),
      { wikidata_qid: selected.wikidataQid, selected_title: selected.selectedTitle, selected_match_id: selected.selectedMatchId,
        aggregation_revision: selected.aggregationRevision, selection_revision: selected.selectionRevision, requested_language: selected.requestedLanguage }, signal)
      : localGenerated(local.runWikidataGameProfileResearchReport(selected, signal)),
    runIgdbWikidataGameProfileResearchReport: async (selected: SelectedIgdbWikidataAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? generate("combined", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_wikidata_game_profile_run" }> =>
        isSelectedIgdbWikidataAutomaticResearchReportRunData(value, selected, "bff"),
      { selected_match_id: selected.selectedMatchId, selected_title: selected.selectedTitle, match_classification: selected.matchClassification,
        aggregation_revision: selected.aggregationRevision, selection_revision: selected.selectionRevision,
        member_source_references: selected.memberSourceReferences.map((ref) => ({ provider: ref.provider, record_id: ref.recordId,
          provider_record_id: ref.providerRecordId, selected_record_title: ref.selectedRecordTitle })), requested_language: selected.requestedLanguage }, signal)
      : localGenerated(local.runIgdbWikidataGameProfileResearchReport(selected, signal)),
    runIgdbSteamStoreResearchReport: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? generate("steam", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_steam_store_profile_run" }> =>
        isSelectedIgdbSteamAutomaticResearchReportRunData(value, selected, "bff"), steamBody(selected), signal)
      : localGenerated(local.runIgdbSteamStoreResearchReport(selected, signal)),
    runIgdbSteamPlayerFeedbackResearchReport: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? generate("feedback", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_steam_store_player_feedback_run" }> =>
        isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(value, selected, "bff"), steamBody(selected), signal)
      : localGenerated(local.runIgdbSteamPlayerFeedbackResearchReport(selected, signal)),
    beginSteamBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? research("steamBrowser", (value): value is NonNullable<Awaited<ReturnType<typeof local.beginSteamBrowserPageHandoff>>["data"]> =>
        isSteamBrowserHandoffPairingData(value, selected), { handoff_stage: "begin", ...steamBody(selected) }, signal)
      : local.beginSteamBrowserPageHandoff(selected, signal),
    beginSteamPlayerFeedbackBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, signal?: AbortSignal) =>
      account ? research("feedbackBrowser", (value): value is NonNullable<Awaited<ReturnType<typeof local.beginSteamPlayerFeedbackBrowserPageHandoff>>["data"]> =>
        isSteamPlayerFeedbackBrowserHandoffPairingData(value, selected), { handoff_stage: "begin", ...steamBody(selected) }, signal)
      : local.beginSteamPlayerFeedbackBrowserPageHandoff(selected, signal),
    submitSteamBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, pairing: Pairing, capture: Capture, signal?: AbortSignal) =>
      account ? generate("steamBrowser", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_steam_store_browser_page_run" }> =>
        isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(value, selected, "bff"), submittedBody(selected, pairing, capture), signal)
      : localGenerated(local.submitSteamBrowserPageHandoff(selected, pairing, capture, signal)),
    submitSteamPlayerFeedbackBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, pairing: Pairing, capture: Capture, signal?: AbortSignal) =>
      account ? generate("feedbackBrowser", (value): value is Extract<SelectedReportCore, { operation: "research_report_igdb_steam_store_player_feedback_browser_page_run" }> =>
        isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(value, selected, "bff"), submittedBody(selected, pairing, capture), signal)
      : localGenerated(local.submitSteamPlayerFeedbackBrowserPageHandoff(selected, pairing, capture, signal)),
    cancelSteamBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, pairing: Pairing, cancelReason: "user_cancelled" | "source_age_assurance_unsupported", signal?: AbortSignal) =>
      account ? research("steamBrowser", (value): value is NonNullable<Awaited<ReturnType<typeof local.cancelSteamBrowserPageHandoff>>["data"]> =>
        cancelReason === "user_cancelled" && isSteamBrowserHandoffCancelData(value, pairing.pairingId),
      { handoff_stage: "cancel", ...steamBody(selected), ...pairingBody(pairing), cancel_reason: cancelReason }, signal)
      : local.cancelSteamBrowserPageHandoff(selected, pairing, cancelReason, signal),
    cancelSteamPlayerFeedbackBrowserPageHandoff: async (selected: SelectedIgdbSteamAutomaticReportResearchObject, pairing: Pairing, cancelReason: "user_cancelled" | "source_age_assurance_unsupported", signal?: AbortSignal) =>
      account ? research("feedbackBrowser", (value): value is NonNullable<Awaited<ReturnType<typeof local.cancelSteamPlayerFeedbackBrowserPageHandoff>>["data"]> =>
        cancelReason === "user_cancelled" && isSteamPlayerFeedbackBrowserHandoffCancelData(value, pairing.pairingId),
      { handoff_stage: "cancel", ...steamBody(selected), ...pairingBody(pairing), cancel_reason: cancelReason }, signal)
      : local.cancelSteamPlayerFeedbackBrowserPageHandoff(selected, pairing, cancelReason, signal)
  };
}
const localSubscribe = () => () => undefined;
const localSnapshot = () => null;
type ReportWorkflow = ReturnType<typeof createReportWorkflow>;
const sessionWorkflows = new WeakMap<AccountSession, { epoch: number; workflow: ReportWorkflow }>();
export function useReportWorkflow() {
  const session = useAccountSession();
  const state = useSyncExternalStore(session?.subscribe ?? localSubscribe, session?.snapshot ?? localSnapshot);
  const epoch = state?.epoch;
  const workflow = useMemo(() => {
    if (!session) return createReportWorkflow(null);
    const existing = sessionWorkflows.get(session);
    if (existing && existing.epoch === epoch) return existing.workflow;
    const value = createReportWorkflow(session);
    sessionWorkflows.set(session, { epoch: session.snapshot().epoch, workflow: value });
    session.cleanupOnInvalidation(() => {
      if (sessionWorkflows.get(session)?.workflow === value) sessionWorkflows.delete(session);
    });
    return value;
  }, [session, epoch]);
  useSyncExternalStore(workflow.capacityStore.subscribe, workflow.capacityStore.snapshot);
  useEffect(() => {
    if (state?.status === "authenticated") workflow.ensureCapacity();
  }, [workflow, state?.status]);
  return workflow;
}

/** Own every pending artifact read, temporary link and object URL for this visible report. */
export function useReportDownload(identity: object, enabled = true, withinWindow?: () => boolean) {
  const account = useAccountSession();
  const currentIdentity = useRef(identity);
  const active = useRef(enabled);
  const mounted = useRef(false);
  const pending = useRef(false);
  const revision = useRef(0);
  const cleanups = useRef(new Set<() => void>());
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [requestId, setRequestId] = useState<string>();
  currentIdentity.current = identity; active.current = enabled;
  useLayoutEffect(() => {
    mounted.current = true; ++revision.current; pending.current = false; setBusy(false); setNote(""); setRequestId(undefined);
    return () => {
      mounted.current = false; ++revision.current;
      for (const cleanup of cleanups.current) cleanup();
      cleanups.current.clear(); pending.current = false;
    };
  }, [identity, enabled, account]);
  async function start(kind: "markdown" | "json" | "pdf", filename: string, contents: string,
    saved?: BffReportDetail, selection?: ReportPdfSelection, strategyHash?: string | null, newsHash?: string | null,
    commercialRevision?: string) {
    if (!enabled || !mounted.current || pending.current || withinWindow?.() === false ||
        (account && account.snapshot().status !== "authenticated")) return;
    const mime = kind === "pdf" ? "application/pdf" : kind === "json" ? "application/json;charset=utf-8" : "text/markdown;charset=utf-8";
    const pdfReportId = saved?.summary.report_id ?? (
      typeof selection === "object" && "reportId" in selection ? selection.reportId : undefined
    );
    const fixedDelivery = typeof selection === "object" && "redelivery" in selection && selection.redelivery === "pdf-only";
    if (kind === "pdf" && (!account || (!pdfReportId && !fixedDelivery))) {
      setNote("Open a confirmed saved joint report to download its PDF."); return;
    }
    if (!account) { downloadText(filename, contents, mime); return; }
    const lease = account.lease();
    const controller = new AbortController();
    const sequence = ++revision.current;
    const sameScope = () => mounted.current && active.current && withinWindow?.() !== false &&
      identity === currentIdentity.current && sequence === revision.current;
    const permit = { ...lease, current: () => lease.current() && sameScope(),
      inFlight: () => (lease.inFlight?.() ?? lease.current()) && sameScope() };
    let url: string | null = null, link: HTMLAnchorElement | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let unregister: () => void = () => undefined;
    const cleanup = () => {
      controller.abort();
      if (timer !== undefined) clearTimeout(timer);
      link?.remove(); link = null;
      if (url !== null) URL.revokeObjectURL(url);
      url = null; unregister(); cleanups.current.delete(cleanup);
    };
    unregister = account.cleanupOnInvalidation(cleanup);
    cleanups.current.add(cleanup);
    pending.current = true; setBusy(true); setRequestId(undefined);
    setNote(kind === "pdf" ? "Preparing GameMarketLens PDF…" : "Verifying saved original…");
    try {
      requireCurrent(permit, controller.signal);
      let blob: Blob;
      let downloadFilename = filename;
      if (kind === "pdf") {
        const reply = await account.transport.pdf(pdfReportId, permit, controller.signal, selection, strategyHash, newsHash, commercialRevision);
        requireCurrent(permit, controller.signal);
        account.observeFailure(reply, permit);
        requireCurrent(permit, controller.signal);
        if (!reply.ok) {
          const notes: Record<string, string> = {
            pdf_busy: "Another PDF is being prepared. Try again after it finishes.",
            pdf_limit: "This report exceeds the complete PDF export limit. Its original downloads remain available.",
            pdf_unsupported: "PDF export currently supports saved joint reports. Use the original downloads for this report."
          };
          setRequestId(reply.failure.diagnostic?.requestId);
          setNote(refusalNotice(reply.failure) ?? TRANSPORT_MESSAGES[reply.failure.code] ?? notes[reply.failure.code] ??
            "PDF preparation failed. No PDF download was started. You can explicitly try again."); return;
        }
        blob = new Blob([Uint8Array.from(reply.data.bytes).buffer], { type: mime });
        downloadFilename = reply.data.filename ?? filename;
      } else if (saved) {
        const artifact = saved.artifacts[kind];
        const reply = await account.transport.artifact({
          reportId: saved.summary.report_id, kind, downloadPath: artifact.download_path,
          byteCount: artifact.byte_count, sha256: artifact.sha256
        }, permit, controller.signal);
        requireCurrent(permit, controller.signal);
        account.observeFailure(reply, permit);
        requireCurrent(permit, controller.signal);
        if (!reply.ok) {
          setRequestId(reply.failure.diagnostic?.requestId);
          setNote(TRANSPORT_MESSAGES[reply.failure.code] ?? "The saved artifact could not be verified. No download was started."); return;
        }
        blob = new Blob([Uint8Array.from(reply.data).buffer], { type: mime });
      } else blob = new Blob([contents], { type: mime });
      requireCurrent(permit, controller.signal);
      url = URL.createObjectURL(blob);
      link = document.createElement("a"); link.href = url; link.download = downloadFilename;
      document.body.append(link);
      requireCurrent(permit, controller.signal);
      link.click(); link.remove(); link = null;
      setNote(kind === "pdf" ? "PDF download requested; check your browser's download list to confirm it was saved." : saved ? "Original verified. Download requested; check your browser's download list to confirm it was saved." : "Download requested; check your browser's download list to confirm it was saved.");
      timer = setTimeout(cleanup, 1000);
      return true;
    } catch {
      if (permit.current()) setNote("The download could not be completed. You can explicitly try again.");
    } finally {
      if (timer === undefined) cleanup();
      if (permit.current()) { pending.current = false; setBusy(false); }
    }
  }
  return { start, busy, note, requestId, protectedMode: account !== null };
}

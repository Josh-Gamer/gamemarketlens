import { lazy, useCallback, useEffect, useRef, useState } from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";
import { Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "./components/ui/dialog";
import TextField from "./components/ui/input";
import { SessionConfirmation } from "./SessionConfirmation";

import { isAbortError } from "./api";
import { steamAppIdFromInput } from "./steamCandidates";
import { useReportWorkflow, type WorkflowReply, type SteamReport, type ReportCapture } from "./reportWorkflow";
import {
  type AutomaticReportPresentationData as AutomaticReportResultData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbSteamAutomaticReportResearchObject
} from "./automaticResearchReport";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { needsReportStatus, ProductEnvelopeMessages as EnvelopeMessages } from "./ProductEnvelopeMessages";
import { LazyWorkspaceBoundary } from "./LazyWorkspaceBoundary";
import { StatusChip } from "./components/StatusChip";
import {
  isSteamBrowserCaptureMessage,
  STEAM_CAPTURE_PROTOCOL,
  STEAM_HANDOFF_PROTOCOL,
  type SteamBrowserPairingMarker
} from "./steamBrowserHandoff";
import styles from "./AutomaticResearchReportWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import dialogStyles from "./styles/shared/dialog.module.css";
import { UiElement, UiText, useUiCopy } from "./i18n/InterfaceLanguage";

export type RunStatus = "idle" | "running" | "tracked" | "completed" | "failed";
type SteamHandoffStatus =
  | "idle"
  | "source_age_gate_required"
  | "pairing_beginning"
  | "extension_status_unknown"
  | "waiting_for_capture"
  | "capture_received"
  | "browser_page_running"
  | "completed"
  | "failed"
  | "report_failed"
  | "assisted_report_failed"
  | "cancelled"
  | "expired"
  | "age_assurance_unsupported";
type SteamReportCapability = "limited" | "player_feedback";
export type AutomaticResearchReportSurface = "combined" | "examples" | "hidden" | "selected";

const HANDOFF_FAILURE_CATEGORIES = new Set([
  "research_report_input",
  "source_browser_handoff_not_eligible",
  "source_browser_handoff_expired",
  "source_browser_handoff_replayed",
  "source_browser_handoff_stale",
  "source_browser_handoff_wrong_page",
  "source_response_too_large",
  "source_structure_changed",
  "source_parser_contract"
]);
const DOWNSTREAM_REPORT_FAILURE_CATEGORIES = new Set([
  "provider_execution",
  "citation_validation",
  "invalid_export",
  "source_timeout",
  "source_rate_limited",
  "source_upstream",
  "source_response_invalid",
  "source_unavailable",
  "source_http_status",
  "source_content_type",
  "source_content_encoding",
  "source_utf8_invalid",
  "source_redirect_rejected"
]);

function classifyBrowserSubmitFailure(
  errors: WorkflowReply<unknown>["errors"]
): Extract<SteamHandoffStatus, "failed" | "report_failed" | "assisted_report_failed"> {
  if (errors.length === 0) return "assisted_report_failed";
  const classifications = errors.map((error) => {
    if (HANDOFF_FAILURE_CATEGORIES.has(error.category) ||
        (error.category === "source_identity_mismatch" &&
          ["steam_app_id", "steam_expected_title"].includes(error.field ?? ""))) {
      return "failed" as const;
    }
    if (DOWNSTREAM_REPORT_FAILURE_CATEGORIES.has(error.category) ||
        (error.category === "source_identity_mismatch" &&
          ["igdb_id", "selected_title"].includes(error.field ?? ""))) {
      return "report_failed" as const;
    }
    return "assisted_report_failed" as const;
  });
  return classifications.every((value) => value === "failed")
    ? "failed"
    : classifications.every((value) => value === "report_failed")
      ? "report_failed"
      : "assisted_report_failed";
}

const AutomaticReportTechnicalDemoEntry = import.meta.env.DEV ? lazy(
  () => import("./lazy/AutomaticReportTechnicalDemoEntry")
) : null;

function selectedResearchKey(value: SelectedAutomaticReportResearchObject | null): string | null {
  return value
    ? `${value.sourceGameId}:${value.selectionRevision}:${value.title}`
    : null;
}

function compositeResearchKey(
  value: SelectedIgdbSteamAutomaticReportResearchObject | null
): string | null {
  return value
    ? `${value.igdbId}:${value.selectedTitle}:${value.steamAppId}:${value.steamExpectedTitle}:${value.researchObjectRevision}`
    : null;
}

function canReceiveNavigationFocus(target: HTMLElement | null): target is HTMLElement {
  if (!target?.isConnected || target.closest("[hidden]")) return false;
  return !(target instanceof HTMLButtonElement) || !target.disabled;
}

function revealCompletedResult(
  idPrefix: string,
  isCurrent: () => boolean
): void {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (!isCurrent()) return;
    const revealTarget = document.getElementById(`${idPrefix}-result-surface`);
    const heading = document.getElementById(`${idPrefix}-result-heading`);
    if (!canReceiveNavigationFocus(revealTarget) ||
        !canReceiveNavigationFocus(heading)) return;
    revealTarget.scrollIntoView({ behavior: "auto", block: "start" });
    heading.focus({ preventScroll: true });
  }));
}

export function AutomaticResearchReportWorkspace({
  active,
  completedResultIdPrefix = "automatic-report-workspace",
  onClearSteamBinding = () => undefined,
  onConfirmSteamBinding = () => undefined,
  onSteamBindingIdentityMismatch = () => undefined,
  onSteamReportResultChange = () => undefined,
  onSteamRunStateChange,
  onWholeSelectionIdentityMismatch = () => undefined,
  onReportRunStart = () => undefined,
  renderCompletedResult = true,
  steamOnly = false,
  selectedIgdbSteamResearchObject = null,
  selectedResearchObject = null,
  surface
}: {
  active?: boolean;
  completedResultIdPrefix?: string;
  onClearSteamBinding?: () => void;
  onConfirmSteamBinding?: (steamAppId: number, steamExpectedTitle: string) => void;
  onSteamBindingIdentityMismatch?: (field: string | null) => void;
  onSteamReportResultChange?: (result: SteamReport | null, capture?: ReportCapture) => void;
  onSteamRunStateChange?: (state: RunStatus) => void;
  onWholeSelectionIdentityMismatch?: (field: string | null) => void;
  onReportRunStart?: () => void;
  renderCompletedResult?: boolean;
  steamOnly?: boolean;
  selectedIgdbSteamResearchObject?: SelectedIgdbSteamAutomaticReportResearchObject | null;
  selectedResearchObject?: SelectedAutomaticReportResearchObject | null;
  surface?: AutomaticResearchReportSurface;
}) {
  const { kind: workflowKind, current: workflowCurrent, canGenerate, inFlight: workflowInFlight, onInvalidation, beginSteamBrowserPageHandoff, beginSteamPlayerFeedbackBrowserPageHandoff,
    cancelSteamBrowserPageHandoff, cancelSteamPlayerFeedbackBrowserPageHandoff, runIgdbGameProfileResearchReport, runItadPriceSnapshot,
    runIgdbSteamStoreResearchReport, runIgdbSteamPlayerFeedbackResearchReport,
    submitSteamBrowserPageHandoff, submitSteamPlayerFeedbackBrowserPageHandoff } = useReportWorkflow();
  const t = useUiCopy();
  const resolvedSurface = surface ?? (active === false ? "hidden" : "combined");
  const showExamples = workflowKind === "local" && (resolvedSurface === "combined" || resolvedSurface === "examples");
  const showSelected = resolvedSurface === "combined" || resolvedSurface === "selected";
  const [examplesVisited, setExamplesVisited] = useState(showExamples);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runEnvelope, setRunEnvelope] = useState<WorkflowReply<AutomaticReportResultData> | null>(null);
  const [completedResult, setCompletedData] = useState<AutomaticReportResultData | null>(null);
  const [completedCapture, setCompletedCapture] = useState<ReportCapture | undefined>(undefined);
  function setCompletedResult(data: AutomaticReportResultData | null, capture?: ReportCapture) {
    setCompletedData(data); setCompletedCapture(data ? capture : undefined);
  }
  const [activeResultTab, setActiveResultTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const [steamAppIdInput, setSteamAppIdInput] = useState("");
  const [steamTitleInput, setSteamTitleInput] = useState("");
  const [steamBindingError, setSteamBindingError] = useState<string | null>(null);
  const [handoffStatus, setHandoffStatus] = useState<SteamHandoffStatus>("idle");
  const [handoffEnvelope, setHandoffEnvelope] = useState<WorkflowReply<unknown> | null>(null);
  const [pairingMarker, setPairingMarker] = useState<SteamBrowserPairingMarker | null>(null);
  const [handoffCapability, setHandoffCapability] = useState<SteamReportCapability>("limited");
  const [pendingSteamReview, setPendingSteamReview] = useState<{
    steamAppId: number;
    steamExpectedTitle: string;
  } | null>(null);
  const runSequence = useRef(0);
  const runController = useRef<AbortController | null>(null);
  const handoffController = useRef<AbortController | null>(null);
  const handoffSequence = useRef(0);
  const pairingToken = useRef<string | null>(null);
  const captureConsumed = useRef(false);
  const runContext = useRef<{
    kind: "selected" | "two_source" | "player_feedback";
    key: string;
  } | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);
  const handoffHeading = useRef<HTMLHeadingElement | null>(null);
  const prepareHandoffButton = useRef<HTMLButtonElement | null>(null);
  const steamReviewOpener = useRef<HTMLButtonElement | null>(null);
  const lastSelectedKey = useRef<string | null>(null);
  const mounted = useRef(true);
  const activeSelected = useRef(showSelected);
  const scope = useRef("");
  activeSelected.current = showSelected;
  scope.current = `${selectedResearchKey(selectedResearchObject)}|${compositeResearchKey(selectedIgdbSteamResearchObject)}`;
  function queueFocus(target: () => HTMLElement | null, reveal = false): void {
    const run = runSequence.current, handoff = handoffSequence.current, identity = scope.current;
    requestAnimationFrame(() => {
      if (!mounted.current || !activeSelected.current || !workflowCurrent() || run !== runSequence.current ||
          handoff !== handoffSequence.current || identity !== scope.current) return;
      const element = target();
      if (!canReceiveNavigationFocus(element)) return;
      if (reveal) element.scrollIntoView({ behavior: "auto", block: "start" });
      element.focus({ preventScroll: reveal });
    });
  }
  function invalidatePending(): void {
    runSequence.current += 1; handoffSequence.current += 1;
    runController.current?.abort(); handoffController.current?.abort();
    pairingToken.current = null; captureConsumed.current = true;
  }
  function handleIdentityMismatch(errors: Array<{ category: string; field: string | null }>): boolean {
    const mismatch = errors.find((error) => error.category === "source_identity_mismatch");
    if (!mismatch) return false;
    if (mismatch.field === "igdb_id" || mismatch.field === "selected_title" ||
        (workflowKind === "protected" && mismatch.field === null)) {
      onWholeSelectionIdentityMismatch(mismatch.field);
    } else {
      onSteamBindingIdentityMismatch(mismatch.field);
    }
    return true;
  }

  useEffect(() => {
    if (showExamples) setExamplesVisited(true);
  }, [showExamples]);

  useEffect(() => {
    mounted.current = true;
    const invalidate = () => { mounted.current = false; invalidatePending(); };
    const unregister = onInvalidation(invalidate);
    return () => { unregister(); invalidate(); };
  }, [onInvalidation]);
  useEffect(() => {
    if (showSelected) return;
    invalidatePending();
    setPairingMarker(null); setHandoffEnvelope(null); setHandoffStatus("idle");
    setRunEnvelope(null); setRunStatus("idle"); setPendingSteamReview(null);
  }, [showSelected]);
  const runSelectedGame = useCallback(async (family: "igdb" | "itad" = "igdb") => {
    if (!selectedResearchObject || runStatus === "running" || !mounted.current ||
        !activeSelected.current || !workflowCurrent() ||
        (runController.current && !runController.current.signal.aborted)) return;
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current, identity = scope.current;
    const isCurrent = () => mounted.current && activeSelected.current && workflowCurrent() &&
      sequence === runSequence.current && identity === scope.current;
    onReportRunStart();
    const key = selectedResearchKey(selectedResearchObject) as string;
    runContext.current = { kind: "selected", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const generate = family === "itad" ? runItadPriceSnapshot : runIgdbGameProfileResearchReport;
      const envelope = await generate(selectedResearchObject, controller.signal);
      if (!isCurrent()) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data, envelope.capture);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
      } else {
        setRunStatus(needsReportStatus(envelope.errors) ? "tracked" : "failed");
      }
    } catch (error) {
      if (!isAbortError(error) && isCurrent()) setRunStatus("failed");
    } finally {
      if (runController.current === controller) runController.current = null;
    }
  }, [onReportRunStart, runStatus, selectedResearchObject, workflowCurrent, runIgdbGameProfileResearchReport, runItadPriceSnapshot]);

  const runSteamReport = useCallback(async (capability: SteamReportCapability) => {
    if (!selectedIgdbSteamResearchObject || runStatus === "running" || !mounted.current ||
        !activeSelected.current || !workflowCurrent() ||
        (runController.current && !runController.current.signal.aborted)) return;
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current, identity = scope.current;
    const isCurrent = () => mounted.current && activeSelected.current && workflowCurrent() &&
      sequence === runSequence.current && identity === scope.current;
    onReportRunStart();
    handoffSequence.current += 1;
    handoffController.current?.abort();
    handoffController.current = null;
    pairingToken.current = null;
    captureConsumed.current = false;
    setPairingMarker(null);
    setHandoffEnvelope(null);
    setHandoffStatus("idle");
    setHandoffCapability(capability);
    const key = compositeResearchKey(selectedIgdbSteamResearchObject) as string;
    runContext.current = { kind: capability === "limited" ? "two_source" : "player_feedback", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const generate = capability === "limited"
        ? runIgdbSteamStoreResearchReport : runIgdbSteamPlayerFeedbackResearchReport;
      const envelope = await generate(selectedIgdbSteamResearchObject, controller.signal);
      if (!isCurrent()) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data, envelope.capture);
        onSteamReportResultChange(envelope.data, envelope.capture);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
        revealCompletedResult(completedResultIdPrefix, isCurrent);
      } else if (envelope.errors.some((error) =>
        error.category === "source_age_gate_required")) {
        setRunStatus("idle");
        setHandoffStatus("source_age_gate_required");
      } else if (!handleIdentityMismatch(envelope.errors)) {
        setRunStatus(needsReportStatus(envelope.errors) ? "tracked" : "failed");
      }
    } catch (error) {
      if (!isAbortError(error) && isCurrent()) setRunStatus("failed");
    } finally {
      if (runController.current === controller) runController.current = null;
    }
  }, [completedResultIdPrefix, onReportRunStart, onSteamReportResultChange, runStatus,
    selectedIgdbSteamResearchObject, workflowCurrent,
    runIgdbSteamStoreResearchReport, runIgdbSteamPlayerFeedbackResearchReport]);

  useEffect(() => {
    if (handoffStatus === "source_age_gate_required") {
      queueFocus(() => handoffHeading.current);
    }
  }, [handoffStatus]);

  async function prepareSteamBrowserHandoff(): Promise<void> {
    if (!selectedIgdbSteamResearchObject || handoffStatus !== "source_age_gate_required" ||
        !mounted.current || !activeSelected.current || !workflowCurrent() ||
        (handoffController.current && !handoffController.current.signal.aborted)) {
      return;
    }
    setRunEnvelope(null);
    handoffController.current?.abort();
    const controller = new AbortController();
    handoffController.current = controller;
    const sequence = ++handoffSequence.current, identity = scope.current;
    const isCurrent = () => mounted.current && activeSelected.current && workflowCurrent() &&
      sequence === handoffSequence.current && identity === scope.current;
    setHandoffEnvelope(null);
    setHandoffStatus("pairing_beginning");
    try {
      const envelope = handoffCapability === "player_feedback"
        ? await beginSteamPlayerFeedbackBrowserPageHandoff(
          selectedIgdbSteamResearchObject,
          controller.signal
        )
        : await beginSteamBrowserPageHandoff(
          selectedIgdbSteamResearchObject,
          controller.signal
        );
      if (!isCurrent()) return;
      setHandoffEnvelope(envelope);
      if (!envelope.data) {
        pairingToken.current = null;
        setPairingMarker(null);
        setHandoffStatus("failed");
        return;
      }
      const data = envelope.data;
      pairingToken.current = data.pairing_token;
      captureConsumed.current = false;
      setPairingMarker({
        pairingId: data.pairing_id,
        bridgeNonce: data.bridge_nonce,
        expiresAt: data.expires_at,
        selected: selectedIgdbSteamResearchObject
      });
      setHandoffStatus("waiting_for_capture");
      queueFocus(() => handoffHeading.current);
    } catch (error) {
      if (!isAbortError(error) && isCurrent()) {
        pairingToken.current = null;
        setPairingMarker(null);
        setHandoffStatus("failed");
      }
    } finally {
      if (handoffController.current === controller) handoffController.current = null;
    }
  }

  function openSteamProductPage(): void {
    if (!selectedIgdbSteamResearchObject || !activeSelected.current || !workflowCurrent()) return;
    window.open(
      `https://store.steampowered.com/app/${selectedIgdbSteamResearchObject.steamAppId}/`,
      "_blank",
      "noopener,noreferrer"
    );
  }

  async function cancelActiveSteamHandoff(
    reason: "user_cancelled" | "source_age_assurance_unsupported"
  ): Promise<void> {
    const marker = pairingMarker;
    const token = pairingToken.current;
    if (!marker || !token || !mounted.current || !activeSelected.current || !workflowCurrent()) return;
    const controller = new AbortController();
    handoffController.current?.abort();
    handoffController.current = controller;
    const sequence = ++handoffSequence.current, identity = scope.current;
    const isCurrent = () => mounted.current && activeSelected.current && workflowCurrent() &&
      sequence === handoffSequence.current && identity === scope.current;
    pairingToken.current = null;
    captureConsumed.current = true;
    setPairingMarker(null);
    setHandoffEnvelope(null);
    setHandoffStatus(reason === "user_cancelled" ? "cancelled" : "age_assurance_unsupported");
    try {
      const cancelRequest = handoffCapability === "player_feedback"
        ? cancelSteamPlayerFeedbackBrowserPageHandoff
        : cancelSteamBrowserPageHandoff;
      const envelope = await cancelRequest(
        marker.selected,
        {
          pairingId: marker.pairingId,
          pairingToken: token,
          bridgeNonce: marker.bridgeNonce
        },
        reason,
        controller.signal
      );
      if (!isCurrent()) return;
      setHandoffEnvelope(envelope);
    } catch (error) {
      if (!isAbortError(error) && isCurrent()) {
        setHandoffStatus("failed");
      }
    } finally {
      if (isCurrent()) queueFocus(() => handoffHeading.current);
      if (handoffController.current === controller) handoffController.current = null;
    }
  }

  useEffect(() => {
    if (!pairingMarker) return;
    const sequence = handoffSequence.current, identity = scope.current;
    const expiresAt = Date.parse(pairingMarker.expiresAt);
    const delay = Math.max(0, expiresAt - Date.now());
    const timer = window.setTimeout(() => {
      if (!mounted.current || !activeSelected.current || !workflowInFlight() ||
          captureConsumed.current || sequence !== handoffSequence.current || identity !== scope.current) return;
      handoffSequence.current += 1;
      handoffController.current?.abort();
      handoffController.current = null;
      pairingToken.current = null;
      captureConsumed.current = true;
      setPairingMarker(null);
      setHandoffEnvelope(null);
      setHandoffStatus("expired");
      queueFocus(() => handoffHeading.current);
    }, delay);
    return () => window.clearTimeout(timer);
  }, [pairingMarker]);

  useEffect(() => {
    if (!pairingMarker ||
        !["extension_status_unknown", "waiting_for_capture"].includes(handoffStatus)) {
      return;
    }
    const sequence = handoffSequence.current, identity = scope.current;
    const isCurrent = () => mounted.current && activeSelected.current && workflowCurrent() &&
      sequence === handoffSequence.current && identity === scope.current;
    const handleCapture = (event: MessageEvent<unknown>) => {
      const message = event.data;
      if (!isCurrent() || event.source !== window || event.origin !== window.location.origin ||
          captureConsumed.current || !isSteamBrowserCaptureMessage(message, pairingMarker)) return;
      const token = pairingToken.current;
      if (!token || Date.now() >= Date.parse(pairingMarker.expiresAt)) return;
      captureConsumed.current = true;
      pairingToken.current = null;
      // Pairing expiry governs capture admission, not the dispatched response.
      setPairingMarker(null);
      setHandoffStatus("capture_received");
      window.postMessage({
        type: "gmi.steam-page-handoff.received.v1",
        pairing_id: message.pairing_id, bridge_nonce: message.bridge_nonce,
        steam_app_id: message.steam_app_id,
        research_object_revision: message.research_object_revision
      }, window.location.origin);
      const controller = new AbortController();
      handoffController.current = controller;
      queueFocus(() => handoffController.current === controller ? handoffHeading.current : null, true);
      void (async () => {
        let pageHtml: string | undefined = message.page_html;
        try {
          setHandoffStatus("browser_page_running");
          const submitRequest = handoffCapability === "player_feedback"
            ? submitSteamPlayerFeedbackBrowserPageHandoff
            : submitSteamBrowserPageHandoff;
          const request = submitRequest(
            pairingMarker.selected,
            {
              pairingId: pairingMarker.pairingId,
              pairingToken: token,
              bridgeNonce: pairingMarker.bridgeNonce
            },
            { pageUrl: message.page_url, pageHtml },
            controller.signal
          );
          pageHtml = undefined;
          const envelope = await request;
          if (!isCurrent()) return;
          setPairingMarker(null);
          setHandoffEnvelope(envelope);
          if (envelope.data) {
            inspectorOpener.current = null;
            setCompletedResult(envelope.data, envelope.capture);
            onSteamReportResultChange(envelope.data, envelope.capture);
            setActiveResultTab("report");
            setInspectedClaimId(null);
            setRunStatus("completed");
            setHandoffStatus("completed");
            revealCompletedResult(completedResultIdPrefix, isCurrent);
          } else if (needsReportStatus(envelope.errors)) {
            setHandoffStatus("idle");
            setHandoffEnvelope(null);
            setRunEnvelope(envelope);
            setRunStatus("tracked");
          } else if (!handleIdentityMismatch(envelope.errors)) {
            setHandoffStatus(classifyBrowserSubmitFailure(envelope.errors));
            queueFocus(() => handoffHeading.current);
          }
        } catch (error) {
          if (!isAbortError(error) && isCurrent()) {
            setPairingMarker(null);
            setHandoffStatus("assisted_report_failed");
            queueFocus(() => handoffHeading.current);
          }
        } finally {
          pageHtml = undefined;
          if (handoffController.current === controller) handoffController.current = null;
        }
      })();
    };
    window.addEventListener("message", handleCapture);
    return () => window.removeEventListener("message", handleCapture);
  }, [completedResultIdPrefix, handoffCapability, handoffStatus, pairingMarker]);

  const selectedKey = selectedResearchKey(selectedResearchObject);
  const twoSourceKey = compositeResearchKey(selectedIgdbSteamResearchObject);
  useEffect(() => {
    if (runContext.current?.kind === "selected" && runContext.current.key !== selectedKey) {
      runSequence.current += 1;
      runController.current?.abort();
      runController.current = null;
      runContext.current = null;
      setRunEnvelope(null);
      setRunStatus("idle");
    }
  }, [selectedKey]);

  useEffect(() => {
    if ((runContext.current?.kind === "two_source" ||
        runContext.current?.kind === "player_feedback") &&
        runContext.current.key !== twoSourceKey) {
      // A consumed pairing no longer owns a marker; its request still owns this scope.
      if (captureConsumed.current) {
        handoffSequence.current += 1;
        handoffController.current?.abort();
        handoffController.current = null;
        setHandoffEnvelope(null);
        setHandoffStatus("idle");
      }
      runSequence.current += 1;
      runController.current?.abort();
      runController.current = null;
      runContext.current = null;
      setRunEnvelope(null);
      setRunStatus("idle");
    }
  }, [twoSourceKey]);

  useEffect(() => {
    if (!pairingMarker || compositeResearchKey(pairingMarker.selected) === twoSourceKey) {
      return;
    }
    const token = pairingToken.current;
    handoffSequence.current += 1;
    handoffController.current?.abort();
    handoffController.current = null;
    pairingToken.current = null;
    captureConsumed.current = true;
    setPairingMarker(null);
    setHandoffEnvelope(null);
    setHandoffStatus("idle");
    if (token) {
      const cancelRequest = handoffCapability === "player_feedback"
        ? cancelSteamPlayerFeedbackBrowserPageHandoff
        : cancelSteamBrowserPageHandoff;
      void cancelRequest(
        pairingMarker.selected,
        {
          pairingId: pairingMarker.pairingId,
          pairingToken: token,
          bridgeNonce: pairingMarker.bridgeNonce
        },
        "user_cancelled"
      ).catch(() => undefined);
    }
  }, [handoffCapability, pairingMarker, twoSourceKey]);

  useEffect(() => {
    if (lastSelectedKey.current === selectedKey) return;
    lastSelectedKey.current = selectedKey;
    setSteamAppIdInput("");
    setSteamTitleInput("");
    setSteamBindingError(null);
    setPendingSteamReview(null);
  }, [selectedKey]);

  useEffect(() => {
    if (!completedResult || completedResult.operation !== "research_report_igdb_game_profile_run") return;
    const currentKey = `${completedResult.research_source.source_game_id}:${completedResult.json_export.research_object.revision}:${completedResult.research_source.title}`;
    if (currentKey === selectedKey) return;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab("report");
    setCompletedResult(null);
  }, [completedResult, selectedKey]);

  useEffect(() => {
    if (!completedResult ||
        (completedResult.operation !== "research_report_igdb_steam_store_profile_run" &&
          completedResult.operation !== "research_report_igdb_steam_store_browser_page_run" &&
          completedResult.operation !== "research_report_igdb_steam_store_player_feedback_run" &&
          completedResult.operation !== "research_report_igdb_steam_store_player_feedback_browser_page_run")) return;
    const currentKey = `${completedResult.research_sources.igdb_game_profile.source_game_id}:${completedResult.research_sources.igdb_game_profile.title}:${completedResult.research_sources.steam_store_product_page.steam_app_id}:${completedResult.research_sources.steam_store_product_page.title}:${completedResult.json_export.research_object.revision}`;
    if (currentKey === twoSourceKey) return;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab("report");
    setCompletedResult(null);
  }, [completedResult, twoSourceKey]);

  function reviewSteamBinding(opener: HTMLButtonElement): void {
    const normalizedAppId = steamAppIdFromInput(steamAppIdInput);
    const normalizedTitle = steamTitleInput.normalize("NFC").trim();
    if (normalizedAppId === null) {
      setSteamBindingError("Enter a positive Steam AppID from 1 to 4294967295, or an exact HTTPS Steam store app link.");
      document.getElementById("steam-store-app-id")?.focus();
      return;
    }
    if (!normalizedTitle || Array.from(normalizedTitle).length > 180 ||
        new TextEncoder().encode(normalizedTitle).length > 720) {
      setSteamBindingError(
        "Enter the expected Steam display title within 180 characters and 720 UTF-8 bytes."
      );
      document.getElementById("steam-store-expected-title")?.focus();
      return;
    }
    steamReviewOpener.current = opener;
    setSteamBindingError(null);
    setPendingSteamReview({
      steamAppId: Number(normalizedAppId),
      steamExpectedTitle: normalizedTitle
    });
  }

  function cancelSteamReview(): void {
    const opener = steamReviewOpener.current;
    steamReviewOpener.current = null;
    setPendingSteamReview(null);
    queueFocus(() => opener);
  }

  function confirmReviewedSteamBinding(): void {
    if (!pendingSteamReview || !activeSelected.current || !workflowCurrent()) return;
    onConfirmSteamBinding(
      pendingSteamReview.steamAppId,
      pendingSteamReview.steamExpectedTitle
    );
    setSteamAppIdInput(String(pendingSteamReview.steamAppId));
    setSteamTitleInput(pendingSteamReview.steamExpectedTitle);
    steamReviewOpener.current = null;
    setPendingSteamReview(null);
  }

  function changeSteamBinding(): void {
    if (!selectedIgdbSteamResearchObject || !activeSelected.current || !workflowCurrent()) return;
    setSteamAppIdInput(String(selectedIgdbSteamResearchObject.steamAppId));
    setSteamTitleInput(selectedIgdbSteamResearchObject.steamExpectedTitle);
    onClearSteamBinding();
  }

  function clearSteamBinding(): void {
    if (!activeSelected.current || !workflowCurrent()) return;
    setSteamAppIdInput("");
    setSteamTitleInput("");
    setSteamBindingError(null);
    onClearSteamBinding();
  }

  const previousBinding = useRef(twoSourceKey);
  useEffect(() => {
    if (previousBinding.current === twoSourceKey) return;
    previousBinding.current = twoSourceKey;
    if (!activeSelected.current || !workflowCurrent()) return;
    queueFocus(() => document.getElementById(selectedIgdbSteamResearchObject
      ? "generate-steam-bound-report" : "steam-store-app-id"));
  }, [twoSourceKey]);

  const inspectEvidence = useCallback((claimId: string, opener: HTMLButtonElement) => {
    if (!activeSelected.current || !workflowCurrent()) return;
    inspectorOpener.current = opener;
    setInspectedClaimId(claimId);
  }, [workflowCurrent]);
  const closeInspector = useCallback(() => {
    const opener = inspectorOpener.current;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    queueFocus(() => [
      opener,
      document.getElementById("automatic-report-workspace-result-heading"),
      document.getElementById("automatic-report-workspace-section-index-heading"),
      document.querySelector<HTMLElement>('button[id^="automatic-report-workspace-section-index-"]')
    ].find(canReceiveNavigationFocus) ?? null);
  }, [workflowCurrent]);
  const changeResultTab = useCallback((tab: AutomaticReportResultTab) => {
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab(tab);
  }, []);

  const compatibleResult = showSelected ? completedResult : null;
  const currentRun = runContext.current;
  const currentRunVisible = showSelected && currentRun !== null && (
    (currentRun.kind === "selected" && currentRun.key === selectedKey) ||
    (showSelected && (currentRun.kind === "two_source" || currentRun.kind === "player_feedback") &&
      currentRun.key === twoSourceKey)
  );
  const currentRunKind = currentRunVisible ? currentRun?.kind ?? null : null;
  const handoffBusy = [
    "pairing_beginning", "extension_status_unknown", "waiting_for_capture",
    "capture_received", "browser_page_running"
  ].includes(handoffStatus);
  useEffect(() => {
    if (!mounted.current || !workflowCurrent()) return;
    const failed = ["failed", "report_failed", "assisted_report_failed", "cancelled", "expired", "age_assurance_unsupported"].includes(handoffStatus);
    onSteamRunStateChange?.(!showSelected ? "idle" : handoffBusy || runStatus === "running"
      ? "running" : failed ? "failed" : runStatus);
  }, [handoffBusy, handoffStatus, runStatus, showSelected, onSteamRunStateChange, workflowCurrent]);
  const emptyResultGuidance = !selectedResearchObject
    ? "Confirm an IGDB candidate to make automatic report generation available."
    : selectedIgdbSteamResearchObject
      ? "Use Generate report for the confirmed IGDB selection and Steam binding to review Report, Evidence, Markdown, and JSON."
      : "Generate the selected one-source profile report, or confirm a Steam binding to make Generate report available.";
  const failureGuidance = currentRunKind === "player_feedback"
    ? "The latest bounded bilingual player-feedback report attempt failed. The confirmed IGDB selection and Steam binding remain available for another explicit attempt."
    : currentRunKind === "two_source"
      ? "The latest limited IGDB plus Steam Store report attempt failed. The confirmed IGDB selection and Steam binding remain available for another explicit attempt."
      : "The latest one-source profile report attempt failed. The confirmed IGDB selection remains available for another explicit attempt.";

  return <div className={styles.workspace} hidden={resolvedSurface === "hidden"}>
    <SessionConfirmation open={pendingSteamReview !== null} onInvalidate={() => {
      setPendingSteamReview(null); steamReviewOpener.current = null;
    }}>{pendingSteamReview && workflowCurrent() ? <Dialog
      aria-describedby="steam-binding-review-description"
      aria-labelledby="steam-binding-review-heading"
      disableRestoreFocus
      onClose={(_, reason) => { if (reason === "escapeKeyDown") cancelSteamReview(); }}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle className={dialogStyles.title} component="h2" id="steam-binding-review-heading"><UiText text={"Confirm this Steam Store binding?"} /></DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText className={dialogStyles.description} id="steam-binding-review-description"><UiText text={"No request occurs on confirmation. Generation will later require the Store page display title to match exactly."} /></DialogContentText>
        <dl className={styles.detailList}>
          <div><dt><UiText text={"Steam AppID"} /></dt><dd>{pendingSteamReview.steamAppId}</dd></div>
          <div><dt><UiText text={"Expected display title"} /></dt><dd>{pendingSteamReview.steamExpectedTitle}</dd></div>
        </dl>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmReviewedSteamBinding}
          type="button"
          variant="contained"
        ><UiText text={"Confirm binding"} /></Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelSteamReview}
          type="button"
        ><UiText text={"Cancel"} /></Button>
      </DialogActions>
    </Dialog> : null}</SessionConfirmation>
    {examplesVisited && AutomaticReportTechnicalDemoEntry ? <UiElement as={LazyWorkspaceBoundary} textProps={["label","returnLabel"]}
      active={showExamples}
      boundaryId="automatic-report-technical-demo"
      label="Automatic report technical demo"
      onReturn={() => {
        setExamplesVisited(false);
        queueMicrotask(() => {
          document.getElementById("automatic-report-scope-heading")?.focus();
        });
      }}
      returnLabel="Return to report workspace"
    >
      <AutomaticReportTechnicalDemoEntry
        onReportRunStart={onReportRunStart}
        surface={showExamples ? "examples" : "hidden"}
      />
    </UiElement> : null}

    {showSelected && !steamOnly ? <Card className={[cardStyles.panel, styles.selectedGamePanel].join(" ")} component="section">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-scope-heading" tabIndex={-1} variant="h2"><UiText text={"One-source game profile"} /></Typography>
          {selectedResearchObject ? <>
            <Typography component="p"><strong>{selectedResearchObject.title}</strong></Typography>
            <Typography component="p"><UiText text={"IGDB ID "} />{selectedResearchObject.sourceGameId}<UiText text={" · selection revision "} />{selectedResearchObject.selectionRevision}
            </Typography>
            <dl className={styles.scopeGrid}>
              <div><dt><UiText text={"Source"} /></dt><dd><UiText text={"One exact-ID IGDB game profile"} /></dd></div>
              <div><dt><UiText text={"May include"} /></dt><dd><UiText text={"Profile, release, platform, and core-experience facts when extracted"} /></dd></div>
              <div><dt><UiText text={"Not collected"} /></dt><dd><UiText text={"Player feedback, competitor research, market data, or recent announcements"} /></dd></div>
              <div><dt><UiText text={"Retention"} /></dt><dd><UiText text={"Capture status is returned after generation; retention requires an explicit backend report-history root"} /></dd></div>
            </dl>
            <details className={styles.technicalDetails}>
              <summary><UiText text={"Technical details"} /></summary>
              <p><UiText text={"Generation cleans up the source token before the configured extraction and primary-selection calls. A configured backend may capture only the validated final public report."} /></p>
            </details>
          </> : <Typography component="p"><UiText text={"Confirm an IGDB candidate above to make this one-source profile report eligible. Manual or Wikidata confirmation does not create a report selection."} /></Typography>}
        </div>
        <StatusChip
          label={selectedResearchObject ? "IGDB game selected" : "No selection"}
          tone={selectedResearchObject ? "success" : "neutral"}
        />
      </div>
      {selectedResearchObject && !selectedIgdbSteamResearchObject ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={runStatus === "running" || !canGenerate()}
        onClick={() => void runSelectedGame()}
        type="button"
        variant="contained"
      ><UiText text={"Generate profile report"} /></Button> : null}
      {workflowKind === "protected" && selectedResearchObject ? <>
        <Typography component="p"><UiText text={"ITAD price snapshot: Windows base game, US, Steam and GOG. Dated supplier quotes may cover one or both shops. IGDB narrative generation still uses the configured model."} /></Typography>
        <Button disabled={runStatus === "running" || !canGenerate()} onClick={() => void runSelectedGame("itad")}
          type="button" variant="outlined"><UiText text={"Generate ITAD price snapshot"} /></Button>
      </> : null}
    </Card> : null}

    {showSelected && selectedResearchObject ? <Card
      className={[cardStyles.panel, styles.steamBindingPanel].join(" ")}
      component="section"
    >
      <div className={styles.sectionHeading}>
        <div>
          <Typography className={styles.eyebrow} component="p"><UiText text={"Optional second source"} /></Typography>
          <Typography component="h2" id="steam-store-binding-heading" variant="h2"><UiText text={"Add a Steam Store product page"} /></Typography>
          <Typography component="p"><UiText text={"Bind a known Steam AppID and the exact expected Store display title. Typing, Review, and Confirm make no request."} /></Typography>
        </div>
        <StatusChip
          label={selectedIgdbSteamResearchObject ? "Steam binding confirmed" : "Steam binding required"}
          tone={selectedIgdbSteamResearchObject ? "success" : "neutral"}
        />
      </div>
      {!selectedIgdbSteamResearchObject ? <>
        <div className={styles.bindingForm}>
          <UiElement as={TextField} textProps={["label","helperText"]}
            disabled={runStatus === "running"}
            id="steam-store-app-id"
            inputMode="text"
            label="Steam AppID"
            helperText="Paste an AppID or an HTTPS store.steampowered.com/app/ link."
            onChange={(event) => {
              setSteamAppIdInput(event.target.value);
              setSteamBindingError(null);
            }}
            value={steamAppIdInput}
          />
          <UiElement as={TextField} textProps={["label"]}
            disabled={runStatus === "running"}
            id="steam-store-expected-title"
            label="Expected Steam display title"
            onChange={(event) => {
              setSteamTitleInput(event.target.value);
              setSteamBindingError(null);
            }}
            value={steamTitleInput}
          />
        </div>
        {steamBindingError ? <Typography
          className={styles.errorText}
          component="p"
          role="alert"
        ><UiText text={steamBindingError} /></Typography> : null}
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={runStatus === "running"}
          onClick={(event) => reviewSteamBinding(event.currentTarget)}
          type="button"
          variant="contained"
        ><UiText text={"Review Steam binding"} /></Button>
      </> : <>
        <div className={styles.bindingSummary}>
          <Typography component="h3" variant="h3"><UiText text={"Confirmed binding"} /></Typography>
          <dl className={styles.scopeGrid}>
            <div><dt><UiText text={"IGDB source"} /></dt><dd>{selectedIgdbSteamResearchObject.selectedTitle}<UiText text={" · ID "} />{selectedIgdbSteamResearchObject.igdbId}</dd></div>
            <div><dt><UiText text={"Steam Store source"} /></dt><dd>{selectedIgdbSteamResearchObject.steamExpectedTitle}<UiText text={" · AppID "} />{selectedIgdbSteamResearchObject.steamAppId}</dd></div>
            <div><dt><UiText text={"Base report sources"} /></dt><dd><UiText text={"Exact-ID IGDB game profile and confirmed Steam Store product page"} /></dd></div>
            <div><dt><UiText text={"Player feedback"} /></dt><dd><UiText text={"Generate report attempts bounded recent English and Simplified Chinese Steam review samples; coverage may be unavailable"} /></dd></div>
            <div><dt><UiText text={"Still not collected"} /></dt><dd><UiText text={"Competitor context, recent official developments, or commercial market context"} /></dd></div>
            <div><dt><UiText text={"Retention"} /></dt><dd><UiText text={"Capture status is returned after generation; retention requires an explicit backend report-history root"} /></dd></div>
            <div><dt><UiText text={"Independent triangulation"} /></dt><dd><UiText text={"False"} /></dd></div>
          </dl>
        </div>
        <Card className={styles.limitedScopeDisclosure} component="section">
          <Typography component="h3" variant="h3"><UiText text={"Steam-backed report scope"} /></Typography>
          <Typography component="p"><UiText text={"Uses the confirmed IGDB profile and Steam Store product page, and attempts bounded recent English and Simplified Chinese Steam player-feedback samples. Any unavailable review coverage is reported explicitly in the generated report."} /></Typography>
          <Typography component="p"><UiText text={"The Steam Store page is Valve-hosted, but Store copy is developer/publisher-controlled marketing material—not independent verification, player sentiment, or market-performance evidence."} /></Typography>
          <Typography component="p"><UiText text={"This is an experimental local HTML method. Automation/reuse terms remain unresolved, and technical availability is not Valve permission."} /></Typography>
        </Card>
        <Card className={styles.limitedScopeDisclosure} component="section">
          <Typography component="h3" variant="h3"><UiText text={"Bounded bilingual player-feedback scope"} /></Typography>
          <Typography component="p"><UiText text={"Generate report requests fixed recent English and Simplified Chinese positive and negative Steam review strata after the exact IGDB profile and Steam Store product page. At most four reviews per stratum enter aggregate analysis."} /></Typography>
          <Typography component="p"><UiText text={"The samples are non-representative and provide no sentiment percentage, review score, prevalence, nationality, residence, region, or market inference. Language is not a market proxy."} /></Typography>
          <Typography component="p"><UiText text={"Findings are English aggregate paraphrases only. Raw review text and reviewer identity are not retained; report capture status is shown after generation."} /></Typography>
        </Card>
        <Typography component="p" id="steam-store-report-scope"><UiText text={"The Steam Store report uses IGDB + Steam Store. It excludes player reviews, sales estimates, and complete price analysis."} /></Typography>
        <div className={styles.bindingActions}>
          <Button
            aria-describedby="steam-store-report-scope"
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={runStatus === "running" || handoffBusy || !canGenerate()}
            id="generate-steam-store-report"
            onClick={() => void runSteamReport("limited")}
            type="button"
          ><UiText text={"Generate Steam Store report"} /></Button>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            disabled={runStatus === "running" || handoffBusy || !canGenerate()}
            id="generate-steam-bound-report"
            onClick={() => void runSteamReport("player_feedback")}
            type="button"
            variant="contained"
          ><UiText text={"Generate report"} /></Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={changeSteamBinding}
            type="button"
          ><UiText text={"Change binding"} /></Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={clearSteamBinding}
            type="button"
          ><UiText text={"Clear binding"} /></Button>
        </div>
      </>}
      <details className={styles.technicalDetails}>
        <summary><UiText text={"Source and method risk"} /></summary>
        <p><UiText text={"Generate report performs the existing exact-ID IGDB lifecycle and exact Steam Store request, and attempts the four fixed bounded review strata before the same two configured report-provider stages. Base-source failure publishes no report; unavailable review language pairs remain explicit coverage rather than triggering another report type."} /></p>
      </details>
    </Card> : null}

    {showSelected && selectedIgdbSteamResearchObject && handoffStatus !== "idle" ? <Card
      aria-labelledby="steam-browser-handoff-heading"
      className={[cardStyles.panel, styles.handoffPanel].join(" ")}
      component="section"
    >
      <div className={styles.sectionHeading}>
        <div>
          <Typography className={styles.eyebrow} component="p"><UiText text={"User-completed provider access"} /></Typography>
          <Typography
            component="h2"
            id="steam-browser-handoff-heading"
            ref={handoffHeading}
            tabIndex={-1}
            variant="h2"
          ><UiText text={"Complete Steam access in your browser"} /></Typography>
        </div>
        <StatusChip
          label={handoffStatus === "source_age_gate_required" ? "Age check required" :
            handoffStatus === "pairing_beginning" ? "Preparing" :
              handoffStatus === "extension_status_unknown" || handoffStatus === "waiting_for_capture" ? "Waiting for extension" :
                handoffStatus === "capture_received" || handoffStatus === "browser_page_running" ? "Steam page received" :
                  handoffStatus === "completed" ? "Completed" :
                    handoffStatus === "cancelled" ? "Cancelled" :
                      handoffStatus === "expired" ? "Expired" :
                        handoffStatus === "age_assurance_unsupported" ? "Unsupported assurance" :
                          handoffStatus === "report_failed" ? "Browser access completed; report generation failed" :
                            handoffStatus === "assisted_report_failed" ? "Browser-assisted report failed" : "Handoff failed"}
          tone={handoffStatus === "completed" ? "success" :
            ["failed", "report_failed", "assisted_report_failed", "expired", "age_assurance_unsupported"].includes(handoffStatus) ? "error" : "neutral"}
        />
      </div>
      <p aria-atomic="true" aria-live="polite" role="status">
        {handoffStatus === "source_age_gate_required" ? <UiText text={"Steam requires manual age verification in a normal browser. GameMarketLens followed no redirect and automated no challenge."} /> : handoffStatus === "pairing_beginning" ? <UiText text={"Preparing a single-use local browser handoff."} /> : handoffStatus === "extension_status_unknown" || handoffStatus === "waiting_for_capture" ? <UiText text={"Waiting for one explicit extension Send action on the paired Steam product page."} /> : handoffStatus === "capture_received" || handoffStatus === "browser_page_running" ? <UiText text={"The page was received. Keep this tab open while the supplied Steam page is validated and the report is generated."} /> : handoffStatus === "completed" ? <UiText text={"The browser-assisted current-response report completed."} /> : handoffStatus === "cancelled" ? <UiText text={"The browser handoff was cancelled. Run the direct report again to create new eligibility."} /> : handoffStatus === "expired" ? <UiText text={"The browser handoff expired. Run the direct report again to create new eligibility."} /> : handoffStatus === "age_assurance_unsupported" ? <UiText text={"Account- or payment-linked age assurance is unsupported."} /> : handoffStatus === "report_failed" ? <UiText text={"The browser handoff completed, but the report could not be generated safely. Run the direct report again to create new browser eligibility for another explicit attempt."} /> : handoffStatus === "assisted_report_failed" ? <UiText text={"The browser-assisted report could not be completed safely. Run the direct report again to create new browser eligibility for another explicit attempt."} /> : <UiText text={"The browser handoff failed safely. Run the direct report again to create new eligibility."} />}
      </p>
      {handoffStatus === "source_age_gate_required" ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        onClick={() => void prepareSteamBrowserHandoff()}
        disabled={!canGenerate()}
        ref={prepareHandoffButton}
        type="button"
        variant="contained"
      ><UiText text={"Prepare browser handoff"} /></Button> : null}
      {pairingMarker && (workflowKind === "local" || (workflowCurrent() && !captureConsumed.current && Date.now() < Date.parse(pairingMarker.expiresAt))) ? <>
        <div
          data-bridge-nonce={pairingMarker.bridgeNonce}
          data-capture-protocol={STEAM_CAPTURE_PROTOCOL}
          data-expires-at={pairingMarker.expiresAt}
          data-handoff-protocol={STEAM_HANDOFF_PROTOCOL}
          data-pairing-id={pairingMarker.pairingId}
          data-research-object-revision={pairingMarker.selected.researchObjectRevision}
          data-steam-app-id={pairingMarker.selected.steamAppId}
          hidden
          id="gmi-steam-page-handoff-marker"
        />
        <dl className={styles.scopeGrid}>
          <div><dt><UiText text={"Steam AppID"} /></dt><dd>{pairingMarker.selected.steamAppId}</dd></div>
          <div><dt><UiText text={"Research revision"} /></dt><dd>{pairingMarker.selected.researchObjectRevision}</dd></div>
          <div><dt><UiText text={"Pairing"} /></dt><dd>{pairingMarker.pairingId}</dd></div>
          <div><dt><UiText text={"Expires"} /></dt><dd>{pairingMarker.expiresAt}</dd></div>
        </dl>
        <Typography component="p"><UiText text={"Extension not yet confirmed — it may be unavailable, not installed, or not yet activated."} /></Typography>
        <ul className={styles.boundaryList}>
          <li><UiText text={"Complete every displayed Steam step manually; GameMarketLens does not fill or submit challenges."} /></li>
          <li><UiText text={"Only the existing English product-page structure is accepted."} /></li>
          <li><UiText text={"Do not supply credentials or Cookies to GameMarketLens; account/payment-linked assurance is unsupported."} /></li>
          <li><UiText text={"The extension sends one sanitized parser capsule through this React tab, never directly to the backend."} /></li>
        </ul>
        <div className={styles.bindingActions}>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            onClick={openSteamProductPage}
            type="button"
            variant="contained"
          ><UiText text={"Open Steam page for manual verification"} /></Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={() => void cancelActiveSteamHandoff("user_cancelled")}
            type="button"
          ><UiText text={"Cancel browser handoff"} /></Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={() => void cancelActiveSteamHandoff("source_age_assurance_unsupported")}
            type="button"
          ><UiText text={"This page requires account or payment-linked age assurance"} /></Button>
        </div>
      </> : null}
      {handoffEnvelope && (handoffEnvelope.errors.length > 0 ||
          handoffEnvelope.warnings.length > 0) ? <UiElement as={EnvelopeMessages} textProps={["label"]}
        errors={handoffEnvelope.errors}
        label="Steam browser handoff messages"
        warnings={handoffEnvelope.warnings}
      /> : null}
      <Typography component="p"><UiText text={"Manual HTML upload fallback is not implemented. Firefox, Safari, deployment, authentication, and extension-store distribution remain separately gated."} /></Typography>
    </Card> : null}

    {currentRunVisible && runStatus === "running" ? <Card className={[cardStyles.panel, styles.running].join(" ")} component="section">
      <p aria-live="polite" role="status">
        {currentRunKind === "selected"
          ? `Generating one-source profile report for ${selectedResearchObject?.title ?? "the current selection"}.`
          : currentRunKind === "player_feedback"
            ? `Generating a bounded bilingual player-feedback report for ${selectedResearchObject?.title ?? "the current selection"}.`
            : `Generating a limited IGDB plus Steam Store report for ${selectedResearchObject?.title ?? "the current selection"}.`}
      </p>
      {compatibleResult ? <Typography className={styles.disclosureText} component="p"><UiText text={"The completed report below is the previous successful result. It is not the result of the running attempt."} /></Typography> : null}
    </Card> : null}
    {currentRunVisible && runEnvelope && (runEnvelope.errors.length > 0 || runEnvelope.warnings.length > 0) ? <Card className={cardStyles.panel} component="section">
      <UiElement as={EnvelopeMessages} textProps={["label"]} errors={runEnvelope.errors} label="Automatic report run messages" warnings={runEnvelope.warnings} />
    </Card> : null}
    {currentRunVisible && runStatus === "failed" ? <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <UiElement as={StatusChip} textProps={["label"]} label="Latest attempt failed" tone="error" />
      <Typography component="p"><UiText text={failureGuidance} /></Typography>
      {compatibleResult ? <Typography className={styles.disclosureText} component="p"><UiText text={"The completed report below is the previous successful result. It does not belong to the failed latest attempt."} /></Typography> : null}
    </Card> : null}
    {showSelected && (renderCompletedResult && compatibleResult ? <AutomaticResearchReportResult
      activeTab={activeResultTab}
      data={compatibleResult}
      label={currentRunVisible && runStatus === "tracked" ? t("Previous successful result") : undefined}
      capture={completedCapture}
      downloadsEnabled={showSelected && workflowCurrent() && runStatus !== "running" && !handoffBusy}
      idPrefix={completedResultIdPrefix}
      inspectedClaimId={inspectedClaimId}
      onCloseInspector={closeInspector}
      onInspect={inspectEvidence}
      onTabChange={changeResultTab}
    /> : !renderCompletedResult || currentRunVisible && (runStatus === "running" || runStatus === "failed" || runStatus === "tracked") ? null : <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <UiElement as={StatusChip} textProps={["label"]} label="No completed automatic report yet" tone="neutral" />
      <Typography component="p"><UiText text={emptyResultGuidance} /></Typography>
    </Card>)}
  </div>;
}

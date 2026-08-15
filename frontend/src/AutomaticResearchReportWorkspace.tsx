import { useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import {
  beginSteamBrowserPageHandoff,
  beginSteamPlayerFeedbackBrowserPageHandoff,
  cancelSteamBrowserPageHandoff,
  cancelSteamPlayerFeedbackBrowserPageHandoff,
  isAbortError,
  listResearchReportExamples,
  runIgdbGameProfileResearchReport,
  runIgdbSteamPlayerFeedbackResearchReport,
  runResearchReportExample,
  submitSteamBrowserPageHandoff,
  submitSteamPlayerFeedbackBrowserPageHandoff
} from "./api";
import {
  type AutomaticReportResultData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbSteamAutomaticReportResearchObject,
  type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackResearchReportRunData
} from "./automaticResearchReport";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { EnvelopeMessages } from "./EnvelopeMessages";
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
import type { ApiEnvelope } from "./types";

type CatalogueStatus = "idle" | "loading" | "ready" | "failed";
type RunStatus = "idle" | "running" | "completed" | "failed";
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
  | "cancelled"
  | "expired"
  | "age_assurance_unsupported";
type SteamReportCapability = "limited" | "player_feedback";
export type AutomaticResearchReportSurface = "combined" | "examples" | "hidden" | "selected";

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

export function AutomaticResearchReportWorkspace({
  active,
  onClearSteamBinding = () => undefined,
  onConfirmSteamBinding = () => undefined,
  onSteamBindingIdentityMismatch = () => undefined,
  onSteamReportResultChange = () => undefined,
  onWholeSelectionIdentityMismatch = () => undefined,
  onReportRunStart = () => undefined,
  renderCompletedResult = true,
  steamOnly = false,
  selectedIgdbSteamResearchObject = null,
  selectedResearchObject = null,
  surface
}: {
  active?: boolean;
  onClearSteamBinding?: () => void;
  onConfirmSteamBinding?: (steamAppId: number, steamExpectedTitle: string) => void;
  onSteamBindingIdentityMismatch?: (field: string | null) => void;
  onSteamReportResultChange?: (
    result: SelectedIgdbSteamPlayerFeedbackResearchReportRunData |
      SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData | null
  ) => void;
  onWholeSelectionIdentityMismatch?: (field: string | null) => void;
  onReportRunStart?: () => void;
  renderCompletedResult?: boolean;
  steamOnly?: boolean;
  selectedIgdbSteamResearchObject?: SelectedIgdbSteamAutomaticReportResearchObject | null;
  selectedResearchObject?: SelectedAutomaticReportResearchObject | null;
  surface?: AutomaticResearchReportSurface;
}) {
  const resolvedSurface = surface ?? (active === false ? "hidden" : "combined");
  const showExamples = resolvedSurface === "combined" || resolvedSurface === "examples";
  const showSelected = resolvedSurface === "combined" || resolvedSurface === "selected";
  const [catalogueStatus, setCatalogueStatus] = useState<CatalogueStatus>("idle");
  const [catalogueEnvelope, setCatalogueEnvelope] = useState<ApiEnvelope<ResearchReportExamplesData> | null>(null);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<AutomaticReportResultData> | null>(null);
  const [completedResult, setCompletedResult] = useState<AutomaticReportResultData | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [activeResultTab, setActiveResultTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const [steamAppIdInput, setSteamAppIdInput] = useState("");
  const [steamTitleInput, setSteamTitleInput] = useState("");
  const [steamBindingError, setSteamBindingError] = useState<string | null>(null);
  const [handoffStatus, setHandoffStatus] = useState<SteamHandoffStatus>("idle");
  const [handoffEnvelope, setHandoffEnvelope] = useState<ApiEnvelope<unknown> | null>(null);
  const [pairingMarker, setPairingMarker] = useState<SteamBrowserPairingMarker | null>(null);
  const [handoffCapability, setHandoffCapability] = useState<SteamReportCapability>("limited");
  const [pendingSteamReview, setPendingSteamReview] = useState<{
    steamAppId: number;
    steamExpectedTitle: string;
  } | null>(null);
  const catalogueSequence = useRef(0);
  const runSequence = useRef(0);
  const catalogueController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
  const handoffController = useRef<AbortController | null>(null);
  const handoffSequence = useRef(0);
  const pairingToken = useRef<string | null>(null);
  const captureConsumed = useRef(false);
  const runContext = useRef<{
    kind: "example" | "selected" | "two_source" | "player_feedback";
    key: string;
  } | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);
  const handoffHeading = useRef<HTMLHeadingElement | null>(null);
  const prepareHandoffButton = useRef<HTMLButtonElement | null>(null);
  const steamReviewOpener = useRef<HTMLButtonElement | null>(null);
  const lastSelectedKey = useRef<string | null>(null);
  const mounted = useRef(true);

  function handleIdentityMismatch(errors: Array<{ category: string; field: string | null }>): boolean {
    const mismatch = errors.find((error) => error.category === "source_identity_mismatch");
    if (!mismatch) return false;
    if (mismatch.field === "igdb_id" || mismatch.field === "selected_title") {
      onWholeSelectionIdentityMismatch(mismatch.field);
    } else {
      onSteamBindingIdentityMismatch(mismatch.field);
    }
    return true;
  }

  const loadCatalogue = useCallback(async () => {
    catalogueController.current?.abort();
    const controller = new AbortController();
    catalogueController.current = controller;
    const sequence = ++catalogueSequence.current;
    setCatalogueStatus("loading");
    setCatalogueEnvelope(null);
    try {
      const envelope = await listResearchReportExamples(controller.signal);
      if (!mounted.current || sequence !== catalogueSequence.current) return;
      setCatalogueEnvelope(envelope);
      setCatalogueStatus(envelope.data ? "ready" : "failed");
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === catalogueSequence.current) {
        setCatalogueStatus("failed");
      }
    }
  }, []);

  useEffect(() => {
    if (showExamples && catalogueStatus === "idle") void loadCatalogue();
  }, [catalogueStatus, loadCatalogue, showExamples]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      catalogueSequence.current += 1;
      runSequence.current += 1;
      handoffSequence.current += 1;
      catalogueController.current?.abort();
      runController.current?.abort();
      handoffController.current?.abort();
      pairingToken.current = null;
      captureConsumed.current = true;
    };
  }, []);

  const runExample = useCallback(async (example: ResearchReportExampleSummary) => {
    if (runStatus === "running") return;
    onReportRunStart();
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    setSelectedExampleId(example.id);
    runContext.current = { kind: "example", key: example.id };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runResearchReportExample(example.id, controller.signal, example);
      if (!mounted.current || sequence !== runSequence.current) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
      } else {
        setRunStatus("failed");
      }
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === runSequence.current) {
        setRunStatus("failed");
      }
    }
  }, [onReportRunStart, runStatus]);

  const runSelectedGame = useCallback(async () => {
    if (!selectedResearchObject || runStatus === "running") return;
    onReportRunStart();
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    const key = selectedResearchKey(selectedResearchObject) as string;
    runContext.current = { kind: "selected", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runIgdbGameProfileResearchReport(
        selectedResearchObject,
        controller.signal
      );
      if (!mounted.current || sequence !== runSequence.current) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
      } else {
        setRunStatus("failed");
      }
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === runSequence.current) {
        setRunStatus("failed");
      }
    }
  }, [onReportRunStart, runStatus, selectedResearchObject]);

  const runPlayerFeedbackReport = useCallback(async () => {
    if (!selectedIgdbSteamResearchObject || runStatus === "running") return;
    onReportRunStart();
    handoffSequence.current += 1;
    handoffController.current?.abort();
    handoffController.current = null;
    pairingToken.current = null;
    captureConsumed.current = false;
    setPairingMarker(null);
    setHandoffEnvelope(null);
    setHandoffStatus("idle");
    setHandoffCapability("player_feedback");
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    const key = compositeResearchKey(selectedIgdbSteamResearchObject) as string;
    runContext.current = { kind: "player_feedback", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runIgdbSteamPlayerFeedbackResearchReport(
        selectedIgdbSteamResearchObject,
        controller.signal
      );
      if (!mounted.current || sequence !== runSequence.current) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data);
        onSteamReportResultChange(envelope.data);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
        requestAnimationFrame(() =>
          document.getElementById("automatic-report-result-heading")?.focus()
        );
      } else if (envelope.errors.some((error) =>
        error.category === "source_age_gate_required")) {
        setRunStatus("idle");
        setHandoffStatus("source_age_gate_required");
        requestAnimationFrame(() => handoffHeading.current?.focus());
      } else if (!handleIdentityMismatch(envelope.errors)) {
        setRunStatus("failed");
      }
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === runSequence.current) {
        setRunStatus("failed");
      }
    }
  }, [onReportRunStart, runStatus, selectedIgdbSteamResearchObject]);

  async function prepareSteamBrowserHandoff(): Promise<void> {
    if (!selectedIgdbSteamResearchObject || handoffStatus !== "source_age_gate_required") {
      return;
    }
    setRunEnvelope(null);
    handoffController.current?.abort();
    const controller = new AbortController();
    handoffController.current = controller;
    const sequence = ++handoffSequence.current;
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
      if (!mounted.current || sequence !== handoffSequence.current) return;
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
      setHandoffStatus("extension_status_unknown");
      requestAnimationFrame(() => {
        if (!mounted.current || sequence !== handoffSequence.current) return;
        setHandoffStatus("waiting_for_capture");
        handoffHeading.current?.focus();
      });
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === handoffSequence.current) {
        pairingToken.current = null;
        setPairingMarker(null);
        setHandoffStatus("failed");
      }
    }
  }

  function openSteamProductPage(): void {
    if (!selectedIgdbSteamResearchObject) return;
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
    if (!marker || !token) return;
    const controller = new AbortController();
    handoffController.current?.abort();
    handoffController.current = controller;
    const sequence = ++handoffSequence.current;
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
      if (!mounted.current || sequence !== handoffSequence.current) return;
      setHandoffEnvelope(envelope);
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === handoffSequence.current) {
        setHandoffStatus("failed");
      }
    } finally {
      queueMicrotask(() => handoffHeading.current?.focus());
    }
  }

  useEffect(() => {
    if (!pairingMarker) return;
    const expiresAt = Date.parse(pairingMarker.expiresAt);
    const delay = Math.max(0, expiresAt - Date.now());
    const timer = window.setTimeout(() => {
      handoffSequence.current += 1;
      handoffController.current?.abort();
      handoffController.current = null;
      pairingToken.current = null;
      captureConsumed.current = true;
      setPairingMarker(null);
      setHandoffEnvelope(null);
      setHandoffStatus("expired");
      requestAnimationFrame(() => handoffHeading.current?.focus());
    }, delay);
    return () => window.clearTimeout(timer);
  }, [pairingMarker]);

  useEffect(() => {
    if (!pairingMarker ||
        !["extension_status_unknown", "waiting_for_capture"].includes(handoffStatus)) {
      return;
    }
    const sequence = handoffSequence.current;
    const handleCapture = (event: MessageEvent<unknown>) => {
      const message = event.data;
      if (event.source !== window || event.origin !== window.location.origin ||
          captureConsumed.current ||
          !isSteamBrowserCaptureMessage(message, pairingMarker)) return;
      const token = pairingToken.current;
      if (!token || Date.now() >= Date.parse(pairingMarker.expiresAt)) return;
      captureConsumed.current = true;
      setHandoffStatus("capture_received");
      requestAnimationFrame(() => {
        if (!mounted.current || sequence !== handoffSequence.current ||
            pairingToken.current === null) return;
        handoffHeading.current?.scrollIntoView({ behavior: "auto", block: "start" });
        handoffHeading.current?.focus({ preventScroll: true });
      });
      const controller = new AbortController();
      handoffController.current = controller;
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
          if (!mounted.current || sequence !== handoffSequence.current) return;
          pairingToken.current = null;
          setPairingMarker(null);
          setHandoffEnvelope(envelope);
          if (envelope.data) {
            inspectorOpener.current = null;
            setCompletedResult(envelope.data);
            if (envelope.data.operation ===
                "research_report_igdb_steam_store_player_feedback_browser_page_run") {
              onSteamReportResultChange(envelope.data);
            }
            setActiveResultTab("report");
            setInspectedClaimId(null);
            setRunStatus("completed");
            setHandoffStatus("completed");
            requestAnimationFrame(() =>
              document.getElementById("automatic-report-result-heading")?.focus());
          } else if (!handleIdentityMismatch(envelope.errors)) {
            setHandoffStatus("failed");
          }
        } catch (error) {
          if (!isAbortError(error) && mounted.current &&
              sequence === handoffSequence.current) {
            pairingToken.current = null;
            setPairingMarker(null);
            setHandoffStatus("failed");
          }
        } finally {
          pageHtml = undefined;
        }
      })();
    };
    window.addEventListener("message", handleCapture);
    return () => window.removeEventListener("message", handleCapture);
  }, [handoffCapability, handoffStatus, pairingMarker]);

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
      );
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
    const normalizedAppId = steamAppIdInput.trim();
    const normalizedTitle = steamTitleInput.normalize("NFC").trim();
    if (!/^[1-9][0-9]{0,9}$/.test(normalizedAppId) ||
        Number(normalizedAppId) > 4_294_967_295) {
      setSteamBindingError("Enter a positive Steam AppID from 1 to 4294967295.");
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
    queueMicrotask(() => opener?.focus());
  }

  function confirmReviewedSteamBinding(): void {
    if (!pendingSteamReview) return;
    onConfirmSteamBinding(
      pendingSteamReview.steamAppId,
      pendingSteamReview.steamExpectedTitle
    );
    setSteamAppIdInput(String(pendingSteamReview.steamAppId));
    setSteamTitleInput(pendingSteamReview.steamExpectedTitle);
    steamReviewOpener.current = null;
    setPendingSteamReview(null);
    requestAnimationFrame(() => {
      document.getElementById("generate-steam-bound-report")?.focus();
    });
  }

  function changeSteamBinding(): void {
    if (!selectedIgdbSteamResearchObject) return;
    setSteamAppIdInput(String(selectedIgdbSteamResearchObject.steamAppId));
    setSteamTitleInput(selectedIgdbSteamResearchObject.steamExpectedTitle);
    onClearSteamBinding();
    requestAnimationFrame(() => document.getElementById("steam-store-app-id")?.focus());
  }

  function clearSteamBinding(): void {
    setSteamAppIdInput("");
    setSteamTitleInput("");
    setSteamBindingError(null);
    onClearSteamBinding();
    requestAnimationFrame(() => document.getElementById("steam-store-app-id")?.focus());
  }

  const inspectEvidence = useCallback((claimId: string, opener: HTMLButtonElement) => {
    inspectorOpener.current = opener;
    setInspectedClaimId(claimId);
  }, []);
  const closeInspector = useCallback(() => {
    const opener = inspectorOpener.current;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    queueMicrotask(() => {
      const fallbackTargets = [
        opener,
        document.getElementById("automatic-report-result-heading"),
        document.getElementById("automatic-report-section-index-heading"),
        document.querySelector<HTMLElement>('button[id^="automatic-report-section-index-"]')
      ];
      const target = fallbackTargets.find(canReceiveNavigationFocus);
      target?.focus({ preventScroll: true });
    });
  }, []);
  const changeResultTab = useCallback((tab: AutomaticReportResultTab) => {
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab(tab);
  }, []);

  const examples = catalogueEnvelope?.data?.examples ?? [];
  const resultIsSelected = completedResult !== null &&
    completedResult.operation !== "research_report_example_run";
  const compatibleResult = completedResult && (
    resolvedSurface === "combined" ||
    (showSelected && resultIsSelected) ||
    (showExamples && !resultIsSelected)
  ) ? completedResult : null;
  const currentRun = runContext.current;
  const currentRunVisible = currentRun !== null && (
    resolvedSurface === "combined" ||
    (showSelected && currentRun.kind === "selected" && currentRun.key === selectedKey) ||
    (showSelected && (currentRun.kind === "two_source" || currentRun.kind === "player_feedback") &&
      currentRun.key === twoSourceKey) ||
    (showExamples && currentRun.kind === "example" && currentRun.key === selectedExampleId)
  );
  const currentRunKind = currentRunVisible ? currentRun?.kind ?? null : null;
  const handoffBusy = [
    "pairing_beginning", "extension_status_unknown", "waiting_for_capture",
    "capture_received", "browser_page_running"
  ].includes(handoffStatus);
  const emptyResultGuidance = showSelected
    ? !selectedResearchObject
      ? "Confirm an IGDB candidate to make automatic report generation available."
      : selectedIgdbSteamResearchObject
        ? "Use Generate report for the confirmed IGDB selection and Steam binding to review Report, Evidence, Markdown, and JSON."
        : "Generate the selected one-source profile report, or confirm a Steam binding to make Generate report available."
    : "Explicitly run a checked-in example to review Report, Evidence, Markdown, and JSON.";
  const failureGuidance = currentRunKind === "player_feedback"
    ? "The latest bounded bilingual player-feedback report attempt failed. The confirmed IGDB selection and Steam binding remain available for another explicit attempt."
    : currentRunKind === "two_source"
      ? "The latest limited IGDB plus Steam Store report attempt failed. The confirmed IGDB selection and Steam binding remain available for another explicit attempt."
      : currentRunKind === "selected"
        ? "The latest one-source profile report attempt failed. The confirmed IGDB selection remains available for another explicit attempt."
        : "The latest checked-in automatic report attempt failed. The checked-in example remains available for another explicit attempt.";

  return <div className={styles.workspace} hidden={resolvedSurface === "hidden"}>
    {pendingSteamReview ? <Dialog
      aria-describedby="steam-binding-review-description"
      aria-labelledby="steam-binding-review-heading"
      disableRestoreFocus
      onClose={(_, reason) => { if (reason === "escapeKeyDown") cancelSteamReview(); }}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle className={dialogStyles.title} component="h2" id="steam-binding-review-heading">
        Confirm this Steam Store binding?
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText className={dialogStyles.description} id="steam-binding-review-description">
          No request occurs on confirmation. Generation will later require the Store page display title to match exactly.
        </DialogContentText>
        <dl className={styles.detailList}>
          <div><dt>Steam AppID</dt><dd>{pendingSteamReview.steamAppId}</dd></div>
          <div><dt>Expected display title</dt><dd>{pendingSteamReview.steamExpectedTitle}</dd></div>
        </dl>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmReviewedSteamBinding}
          type="button"
          variant="contained"
        >Confirm binding</Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelSteamReview}
          type="button"
        >Cancel</Button>
      </DialogActions>
    </Dialog> : null}
    {showExamples ? <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p">Technical demo</Typography>
      <Typography component="h2" id="automatic-report-demo-heading" tabIndex={-1} variant="h2">Automatic report technical demo</Typography>
      <Typography component="p">
        Run the unchanged checked-in synthetic automatic-report foundation.
      </Typography>
      <ul className={styles.boundaryList}>
        <li>Checked-in examples remain synthetic and offline by default</li>
        <li>The catalogue and each example run stay explicit</li>
        <li>Every result is current-response-only with no report history or persistence</li>
        <li>No automatic identity confirmation, fallback, or second research source</li>
      </ul>
    </Card> : null}

    {showSelected && !steamOnly ? <Card className={[cardStyles.panel, styles.selectedGamePanel].join(" ")} component="section">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-scope-heading" tabIndex={-1} variant="h2">One-source game profile</Typography>
          {selectedResearchObject ? <>
            <Typography component="p"><strong>{selectedResearchObject.title}</strong></Typography>
            <Typography component="p">
              IGDB ID {selectedResearchObject.sourceGameId} · selection revision {selectedResearchObject.selectionRevision}
            </Typography>
            <dl className={styles.scopeGrid}>
              <div><dt>Source</dt><dd>One exact-ID IGDB game profile</dd></div>
              <div><dt>May include</dt><dd>Profile, release, platform, and core-experience facts when extracted</dd></div>
              <div><dt>Not collected</dt><dd>Player feedback, competitor research, market data, or recent announcements</dd></div>
              <div><dt>Retention</dt><dd>Capture status is returned after generation; retention requires an explicit backend report-history root</dd></div>
            </dl>
            <details className={styles.technicalDetails}>
              <summary>Technical details</summary>
              <p>Generation cleans up the source token before the configured extraction and primary-selection calls. A configured backend may capture only the validated final public report.</p>
            </details>
          </> : <Typography component="p">
            Confirm an IGDB candidate above to make this one-source profile report eligible. Manual or Wikidata confirmation does not create a report selection.
          </Typography>}
        </div>
        <StatusChip
          label={selectedResearchObject ? "IGDB game selected" : "No selection"}
          tone={selectedResearchObject ? "success" : "neutral"}
        />
      </div>
      {selectedResearchObject && !selectedIgdbSteamResearchObject ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={runStatus === "running"}
        onClick={() => void runSelectedGame()}
        type="button"
        variant="contained"
      >Generate profile report</Button> : null}
    </Card> : null}

    {showSelected && selectedResearchObject ? <Card
      className={[cardStyles.panel, styles.steamBindingPanel].join(" ")}
      component="section"
    >
      <div className={styles.sectionHeading}>
        <div>
          <Typography className={styles.eyebrow} component="p">Optional second source</Typography>
          <Typography component="h2" id="steam-store-binding-heading" variant="h2">
            Add a Steam Store product page
          </Typography>
          <Typography component="p">
            Bind a known Steam AppID and the exact expected Store display title. Typing, Review, and Confirm make no request.
          </Typography>
        </div>
        <StatusChip
          label={selectedIgdbSteamResearchObject ? "Steam binding confirmed" : "Steam binding required"}
          tone={selectedIgdbSteamResearchObject ? "success" : "neutral"}
        />
      </div>
      {!selectedIgdbSteamResearchObject ? <>
        <div className={styles.bindingForm}>
          <TextField
            disabled={runStatus === "running"}
            id="steam-store-app-id"
            inputMode="numeric"
            label="Steam AppID"
            onChange={(event) => {
              setSteamAppIdInput(event.target.value);
              setSteamBindingError(null);
            }}
            value={steamAppIdInput}
          />
          <TextField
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
        >{steamBindingError}</Typography> : null}
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={runStatus === "running"}
          onClick={(event) => reviewSteamBinding(event.currentTarget)}
          type="button"
          variant="contained"
        >Review Steam binding</Button>
      </> : <>
        <div className={styles.bindingSummary}>
          <Typography component="h3" variant="h3">Confirmed binding</Typography>
          <dl className={styles.scopeGrid}>
            <div><dt>IGDB source</dt><dd>{selectedIgdbSteamResearchObject.selectedTitle} · ID {selectedIgdbSteamResearchObject.igdbId}</dd></div>
            <div><dt>Steam Store source</dt><dd>{selectedIgdbSteamResearchObject.steamExpectedTitle} · AppID {selectedIgdbSteamResearchObject.steamAppId}</dd></div>
            <div><dt>Base report sources</dt><dd>Exact-ID IGDB game profile and confirmed Steam Store product page</dd></div>
            <div><dt>Player feedback</dt><dd>Generate report attempts bounded recent English and Simplified Chinese Steam review samples; coverage may be unavailable</dd></div>
            <div><dt>Still not collected</dt><dd>Competitor context, recent official developments, or commercial market context</dd></div>
            <div><dt>Retention</dt><dd>Capture status is returned after generation; retention requires an explicit backend report-history root</dd></div>
            <div><dt>Independent triangulation</dt><dd>False</dd></div>
          </dl>
        </div>
        <Card className={styles.limitedScopeDisclosure} component="section">
          <Typography component="h3" variant="h3">Steam-backed report scope</Typography>
          <Typography component="p">
            Uses the confirmed IGDB profile and Steam Store product page, and attempts bounded recent English and Simplified Chinese Steam player-feedback samples. Any unavailable review coverage is reported explicitly in the generated report.
          </Typography>
          <Typography component="p">
            The Steam Store page is Valve-hosted, but Store copy is developer/publisher-controlled marketing material—not independent verification, player sentiment, or market-performance evidence.
          </Typography>
          <Typography component="p">
            This is an experimental local HTML method. Automation/reuse terms remain unresolved, and technical availability is not Valve permission.
          </Typography>
        </Card>
        <Card className={styles.limitedScopeDisclosure} component="section">
          <Typography component="h3" variant="h3">
            Bounded bilingual player-feedback scope
          </Typography>
          <Typography component="p">
            Generate report requests fixed recent English and Simplified Chinese positive and negative Steam review strata after the exact IGDB profile and Steam Store product page. At most four reviews per stratum enter aggregate analysis.
          </Typography>
          <Typography component="p">
            The samples are non-representative and provide no sentiment percentage, review score, prevalence, nationality, residence, region, or market inference. Language is not a market proxy.
          </Typography>
          <Typography component="p">
            Findings are English aggregate paraphrases only. Raw review text and reviewer identity are not retained; report capture status is shown after generation.
          </Typography>
        </Card>
        <div className={styles.bindingActions}>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            disabled={runStatus === "running" || handoffBusy}
            id="generate-steam-bound-report"
            onClick={() => void runPlayerFeedbackReport()}
            type="button"
            variant="contained"
          >Generate report</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={changeSteamBinding}
            type="button"
          >Change binding</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={clearSteamBinding}
            type="button"
          >Clear binding</Button>
        </div>
      </>}
      <details className={styles.technicalDetails}>
        <summary>Source and method risk</summary>
        <p>Generate report performs the existing exact-ID IGDB lifecycle and exact Steam Store request, and attempts the four fixed bounded review strata before the same two configured report-provider stages. Base-source failure publishes no report; unavailable review language pairs remain explicit coverage rather than triggering another report type.</p>
      </details>
    </Card> : null}

    {showSelected && selectedIgdbSteamResearchObject && handoffStatus !== "idle" ? <Card
      aria-labelledby="steam-browser-handoff-heading"
      className={[cardStyles.panel, styles.handoffPanel].join(" ")}
      component="section"
    >
      <div className={styles.sectionHeading}>
        <div>
          <Typography className={styles.eyebrow} component="p">User-completed provider access</Typography>
          <Typography
            component="h2"
            id="steam-browser-handoff-heading"
            ref={handoffHeading}
            tabIndex={-1}
            variant="h2"
          >Complete Steam access in your browser</Typography>
        </div>
        <StatusChip
          label={handoffStatus === "source_age_gate_required" ? "Age check required" :
            handoffStatus === "pairing_beginning" ? "Preparing" :
              handoffStatus === "extension_status_unknown" || handoffStatus === "waiting_for_capture" ? "Waiting for extension" :
                handoffStatus === "capture_received" || handoffStatus === "browser_page_running" ? "Steam page received" :
                  handoffStatus === "completed" ? "Completed" :
                    handoffStatus === "cancelled" ? "Cancelled" :
                      handoffStatus === "expired" ? "Expired" :
                        handoffStatus === "age_assurance_unsupported" ? "Unsupported assurance" : "Handoff failed"}
          tone={handoffStatus === "completed" ? "success" :
            ["failed", "expired", "age_assurance_unsupported"].includes(handoffStatus) ? "error" : "neutral"}
        />
      </div>
      <p aria-atomic="true" aria-live="polite" role="status">
        {handoffStatus === "source_age_gate_required"
          ? "Steam requires manual age verification in a normal browser. GMI followed no redirect and automated no challenge."
          : handoffStatus === "pairing_beginning"
            ? "Preparing a single-use local browser handoff."
            : handoffStatus === "extension_status_unknown" || handoffStatus === "waiting_for_capture"
              ? "Waiting for one explicit extension Send action on the paired Steam product page."
              : handoffStatus === "capture_received" || handoffStatus === "browser_page_running"
                ? "The page was received. Keep this tab open while the supplied Steam page is validated and the report is generated."
                : handoffStatus === "completed"
                  ? "The browser-assisted current-response report completed."
                  : handoffStatus === "cancelled"
                    ? "The browser handoff was cancelled. Run the direct report again to create new eligibility."
                    : handoffStatus === "expired"
                      ? "The browser handoff expired. Run the direct report again to create new eligibility."
                      : handoffStatus === "age_assurance_unsupported"
                        ? "Account- or payment-linked age assurance is unsupported."
                        : "The browser handoff failed safely. Run the direct report again to create new eligibility."}
      </p>
      {handoffStatus === "source_age_gate_required" ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        onClick={() => void prepareSteamBrowserHandoff()}
        ref={prepareHandoffButton}
        type="button"
        variant="contained"
      >Prepare browser handoff</Button> : null}
      {pairingMarker ? <>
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
          <div><dt>Steam AppID</dt><dd>{pairingMarker.selected.steamAppId}</dd></div>
          <div><dt>Research revision</dt><dd>{pairingMarker.selected.researchObjectRevision}</dd></div>
          <div><dt>Pairing</dt><dd>{pairingMarker.pairingId}</dd></div>
          <div><dt>Expires</dt><dd>{pairingMarker.expiresAt}</dd></div>
        </dl>
        <Typography component="p">
          Extension not yet confirmed — it may be unavailable, not installed, or not yet activated.
        </Typography>
        <ul className={styles.boundaryList}>
          <li>Complete every displayed Steam step manually; GMI does not fill or submit challenges.</li>
          <li>Only the existing English product-page structure is accepted.</li>
          <li>Do not supply credentials or Cookies to GMI; account/payment-linked assurance is unsupported.</li>
          <li>The extension sends one sanitized parser capsule through this React tab, never directly to the backend.</li>
        </ul>
        <div className={styles.bindingActions}>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            onClick={openSteamProductPage}
            type="button"
            variant="contained"
          >Open Steam page for manual verification</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={() => void cancelActiveSteamHandoff("user_cancelled")}
            type="button"
          >Cancel browser handoff</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={() => void cancelActiveSteamHandoff("source_age_assurance_unsupported")}
            type="button"
          >This page requires account or payment-linked age assurance</Button>
        </div>
      </> : null}
      {handoffEnvelope && (handoffEnvelope.errors.length > 0 ||
          handoffEnvelope.warnings.length > 0) ? <EnvelopeMessages
        errors={handoffEnvelope.errors}
        label="Steam browser handoff messages"
        warnings={handoffEnvelope.warnings}
      /> : null}
      <Typography component="p">
        Manual HTML upload fallback is not implemented. Firefox, Safari, deployment, authentication, and extension-store distribution remain separately gated.
      </Typography>
    </Card> : null}

    {showExamples ? <section aria-labelledby="automatic-report-catalogue-heading">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-catalogue-heading" variant="h2">Checked-in report examples</Typography>
          <Typography component="p">Choose and explicitly run one registry-owned synthetic example.</Typography>
        </div>
        <StatusChip
          label={catalogueStatus === "ready" ? `${examples.length} available` : catalogueStatus === "loading" ? "Loading" : catalogueStatus === "failed" ? "Unavailable" : "Not loaded"}
          tone={catalogueStatus === "failed" ? "error" : catalogueStatus === "ready" ? "success" : "neutral"}
        />
      </div>
      {catalogueStatus === "loading" ? <p aria-live="polite" role="status">Loading checked-in automatic-report catalogue.</p> : null}
      {catalogueStatus === "failed" ? <Card className={cardStyles.panel} component="section">
        <EnvelopeMessages errors={catalogueEnvelope?.errors ?? []} label="Automatic report catalogue messages" warnings={catalogueEnvelope?.warnings ?? []} />
        <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")} onClick={() => void loadCatalogue()} type="button" variant="contained">
          Retry catalogue
        </Button>
      </Card> : null}
      {catalogueStatus === "ready" ? <div className={styles.catalogue}>{examples.map((example) => <Card
        className={[cardStyles.panel, styles.exampleCard, selectedExampleId === example.id ? styles.selectedExample : ""].join(" ")}
        component="article"
        key={example.id}
      >
        <Typography component="h3" variant="h3">{example.label}</Typography>
        <Typography component="p">{example.description}</Typography>
        <Typography className={styles.disclosureText} component="p">{example.disclosure}</Typography>
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={runStatus === "running"}
          onClick={() => void runExample(example)}
          type="button"
          variant="contained"
        >Run automatic report</Button>
      </Card>)}</div> : null}
    </section> : null}

    {currentRunVisible && runStatus === "running" ? <Card className={[cardStyles.panel, styles.running].join(" ")} component="section">
      <p aria-live="polite" role="status">
        {currentRunKind === "selected"
          ? `Generating one-source profile report for ${selectedResearchObject?.title ?? "the current selection"}.`
          : currentRunKind === "player_feedback"
            ? `Generating a bounded bilingual player-feedback report for ${selectedResearchObject?.title ?? "the current selection"}.`
          : currentRunKind === "two_source"
            ? `Generating a limited IGDB plus Steam Store report for ${selectedResearchObject?.title ?? "the current selection"}.`
            : `Running checked-in automatic report for ${selectedExampleId}.`}
      </p>
      {compatibleResult ? <Typography className={styles.disclosureText} component="p">
        The completed report below is the previous successful result. It is not the result of the running attempt.
      </Typography> : null}
    </Card> : null}
    {currentRunVisible && runEnvelope && (runEnvelope.errors.length > 0 || runEnvelope.warnings.length > 0) ? <Card className={cardStyles.panel} component="section">
      <EnvelopeMessages errors={runEnvelope.errors} label="Automatic report run messages" warnings={runEnvelope.warnings} />
    </Card> : null}
    {currentRunVisible && runStatus === "failed" ? <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <StatusChip label="Latest attempt failed" tone="error" />
      <Typography component="p">{failureGuidance}</Typography>
      {compatibleResult ? <Typography className={styles.disclosureText} component="p">
        The completed report below is the previous successful result. It does not belong to the failed latest attempt.
      </Typography> : null}
    </Card> : null}
    {renderCompletedResult && compatibleResult ? <AutomaticResearchReportResult
      activeTab={activeResultTab}
      data={compatibleResult}
      inspectedClaimId={inspectedClaimId}
      onCloseInspector={closeInspector}
      onInspect={inspectEvidence}
      onTabChange={changeResultTab}
    /> : !renderCompletedResult || currentRunVisible && (runStatus === "running" || runStatus === "failed") ? null : <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <StatusChip label="No completed automatic report yet" tone="neutral" />
      <Typography component="p">{emptyResultGuidance}</Typography>
    </Card>}
  </div>;
}

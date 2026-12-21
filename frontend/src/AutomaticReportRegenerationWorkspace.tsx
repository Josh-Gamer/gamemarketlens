import { useEffect, useLayoutEffect, useRef, useState } from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";
import { Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "./components/ui/dialog";
import { SessionConfirmation } from "./SessionConfirmation";

import { isAbortError } from "./api";
import type { AutomaticReportHistoryReadData } from "./automaticReportHistory";
import type { RegenerationBrowserCapability, ReportRegenerationBrowserPublicPairing } from "./automaticReportRegeneration";
import { useReportWorkflow, localReportSummary, type ReportHistoryDetail,
  type WorkflowReply, type ReportCapture } from "./reportWorkflow";
import {
  automaticResearchReportExport,
  type AutomaticReportPresentationData as AutomaticReportResultData
} from "./automaticResearchReport";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { needsReportStatus, ProductEnvelopeMessages as EnvelopeMessages, RegenerationReadback,
  usePendingRegeneration } from "./ProductEnvelopeMessages";
import {
  isSteamBrowserCaptureMessage,
  STEAM_CAPTURE_PROTOCOL,
  STEAM_HANDOFF_PROTOCOL,
  type SteamBrowserPairingMarker
} from "./steamBrowserHandoff";
import styles from "./AutomaticReportRegenerationWorkspace.module.css";
// Regeneration keeps the transport-specific parent descriptor private to its adapter.
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import { useUiCopy, UiElement, UiText } from "./i18n/InterfaceLanguage";

type RegenerationStatus =
  | "idle"
  | "creating"
  | "running"
  | "preparing"
  | "waiting_for_capture"
  | "capture_received"
  | "generating"
  | "completed"
  | "tracked"
  | "failed"
  | "expired"
  | "replayed"
  | "stale"
  | "unavailable"
  | "cancelled";

const RESULT_ID_PREFIX = "saved-report-regeneration-current";

function capabilityForParent(parent: ReportHistoryDetail): RegenerationBrowserCapability {
  return parent.summary.operation === "research_report_igdb_steam_store_browser_page_run"
    ? "steam_store_profile" : "player_feedback";
}

function classifyFailure(envelope: WorkflowReply<unknown>): RegenerationStatus {
  const categories = envelope.errors.map((error) => error.category);
  if (categories.includes("research_report_regeneration_intent_expired") ||
      categories.includes("source_browser_handoff_expired")) return "expired";
  if (categories.includes("research_report_regeneration_intent_replayed") ||
      categories.includes("source_browser_handoff_replayed")) return "replayed";
  if (categories.includes("research_report_regeneration_intent_stale") ||
      categories.includes("source_browser_handoff_stale")) return "stale";
  if (categories.includes("research_report_regeneration_unavailable")) {
    return "unavailable";
  }
  return needsReportStatus(envelope.errors) ? "tracked" : "failed";
}

function statusText(status: RegenerationStatus): string {
  const messages: Record<RegenerationStatus, string> = {
    idle: "Ready to create one single-use same-scope regeneration intent.",
    creating: "Creating one single-use regeneration intent.",
    running: "Running the fresh same-scope report.",
    preparing: "Preparing a new browser handoff.",
    waiting_for_capture: "Waiting for the WebExtension to send the current Steam page.",
    capture_received: "Browser capture received.",
    generating: "Generating the fresh same-scope report from the submitted page.",
    completed: "Same-scope regeneration completed.",
    tracked: "Check recent requests",
    failed: "Same-scope regeneration failed safely. The same intent cannot be retried.",
    expired: "The intent or browser pairing expired. Start a new regeneration attempt.",
    replayed: "The single-use intent or browser pairing was already used or cancelled.",
    stale: "The parent report or exact regeneration scope is no longer current.",
    unavailable: "Same-scope regeneration is unavailable for this saved report.",
    cancelled: "The browser-assisted regeneration was cancelled."
  };
  return messages[status];
}

function revealCompletedResult(sequence: number, isCurrent: () => boolean): void {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (!isCurrent()) return;
    const surface = document.getElementById(`${RESULT_ID_PREFIX}-result-surface`);
    const heading = document.getElementById(`${RESULT_ID_PREFIX}-result-heading`);
    if (!surface?.isConnected || !heading?.isConnected ||
        surface.closest("[hidden]") || heading.closest("[hidden]")) return;
    surface.scrollIntoView({ behavior: "auto", block: "start" });
    heading.focus({ preventScroll: true });
  }));
}

export function AutomaticReportRegenerationWorkspace({
  parent: suppliedParent, selectedParentId, active = true
}: {
  parent: ReportHistoryDetail | AutomaticReportHistoryReadData | null;
  selectedParentId: string | null;
  active?: boolean;
}) {
  const t = useUiCopy();
  const workflow = useReportWorkflow();
  const { kind: workflowKind, current: workflowCurrent, canGenerate, inFlight: workflowInFlight, createReportRegenerationIntent, runReportRegenerationIntent, beginReportRegenerationBrowserHandoff,
    submitReportRegenerationBrowserHandoff, cancelReportRegenerationBrowserHandoff } = workflow;
  const parent: ReportHistoryDetail | null = !suppliedParent ? null : "kind" in suppliedParent ? suppliedParent
    : { kind: "local", value: suppliedParent, summary: localReportSummary(suppliedParent.history) };
  const pendingTask = usePendingRegeneration(workflow, parent);
  const eligibility = !parent ? null : parent.kind === "local" ? parent.value.regeneration_eligibility
    : { status: parent.value.metadata_version === 2 && parent.value.lineage_version === 2 ? "candidate" : "legacy_unavailable",
      execution_kind: null };
  const canRequest = eligibility?.status === "available" || eligibility?.status === "candidate";
  const [dialogOpen, setDialogOpen] = useState(false);
  const [status, setStatus] = useState<RegenerationStatus>("idle");
  const [envelope, setEnvelope] = useState<WorkflowReply<unknown> | null>(null);
  const [publicPairing, setPublicPairing] =
    useState<ReportRegenerationBrowserPublicPairing | null>(null);
  const [pairingMarker, setPairingMarker] = useState<SteamBrowserPairingMarker | null>(null);
  const [currentResult, setCurrentResult] = useState<{
    parentReportId: string;
    data: AutomaticReportResultData;
    capture?: ReportCapture;
  } | null>(null);
  const [activeTab, setActiveTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const mounted = useRef(true);
  const sequence = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const intentId = useRef<string | null>(null);
  const pairingToken = useRef<string | null>(null);
  const activeCapability = useRef<RegenerationBrowserCapability | null>(null);
  const activeParentReportId = useRef<string | null>(null);
  const captureConsumed = useRef(false);
  const selectedIdentity = useRef<string | null>(null);
  const dialogOpener = useRef<HTMLButtonElement | null>(null);
  const dialogRevision = useRef<number | null>(null);
  const restoreDialogFocus = useRef(false);
  const statusHeading = useRef<HTMLHeadingElement | null>(null);
  const evidenceOpener = useRef<HTMLButtonElement | null>(null);
  const activeScope = useRef<string | null>(null);
  activeScope.current = !active ? null : parent?.summary.id === selectedParentId ? selectedParentId
    : !selectedParentId && currentResult?.capture?.kind === "local" ? currentResult.parentReportId : null;
  const isInFlight = (revision: number) => mounted.current && workflowInFlight() &&
    activeScope.current !== null && activeScope.current === selectedIdentity.current && revision === sequence.current;
  const isCurrent = (revision: number) => isInFlight(revision) && workflowCurrent();
  function focusStatus(revision = sequence.current): void {
    requestAnimationFrame(() => {
      const heading = statusHeading.current;
      if (isCurrent(revision) && heading?.isConnected && !heading.closest("[hidden]")) heading.focus();
    });
  }

  const busy = [
    "creating", "running", "preparing", "capture_received", "generating"
  ].includes(status);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      sequence.current += 1;
      controller.current?.abort();
      intentId.current = null;
      pairingToken.current = null;
      activeCapability.current = null;
      activeParentReportId.current = null;
      captureConsumed.current = true;
    };
  }, []);

  const scopeIdentity = activeScope.current;
  useEffect(() => {
    if (selectedIdentity.current !== scopeIdentity) {
      sequence.current += 1;
      controller.current?.abort();
      controller.current = null;
      intentId.current = null;
      pairingToken.current = null;
      activeCapability.current = null;
      activeParentReportId.current = null;
      captureConsumed.current = true;
      setDialogOpen(false);
      setEnvelope(null);
      setPublicPairing(null);
      setPairingMarker(null);
      setCurrentResult(null);
      setActiveTab("report");
      setInspectedClaimId(null);
      setStatus("idle");
    }
    selectedIdentity.current = scopeIdentity;
  }, [scopeIdentity]);

  useEffect(() => {
    if (!pairingMarker) return;
    const revision = sequence.current;
    const delay = Math.max(0, Date.parse(pairingMarker.expiresAt) - Date.now());
    const timer = window.setTimeout(() => {
      if (captureConsumed.current || !isInFlight(revision)) return;
      sequence.current += 1;
      controller.current?.abort();
      controller.current = null;
      pairingToken.current = null;
      activeCapability.current = null;
      activeParentReportId.current = null;
      captureConsumed.current = true;
      setPublicPairing(null);
      setPairingMarker(null);
      setStatus("expired");
      focusStatus();
    }, delay);
    return () => window.clearTimeout(timer);
  }, [pairingMarker]);

  useLayoutEffect(() => {
    if (!pairingMarker || !publicPairing || !parent || status !== "waiting_for_capture") return;
    const activeSequence = sequence.current;
    const capability = activeCapability.current;
    const parentReportId = activeParentReportId.current;
    const handleCapture = (event: MessageEvent<unknown>) => {
      if (!isCurrent(activeSequence) || parent.summary.id !== parentReportId ||
          event.source !== window || event.origin !== window.location.origin ||
          captureConsumed.current || capability === null ||
          !isSteamBrowserCaptureMessage(event.data, pairingMarker)) return;
      const token = pairingToken.current;
      if (!token || Date.now() >= Date.parse(pairingMarker.expiresAt)) return;
      captureConsumed.current = true;
      setStatus("capture_received");
      focusStatus(activeSequence);
      const capture = { ...event.data };
      const activePairing = publicPairing;
      const requestController = new AbortController();
      controller.current = requestController;
      pairingToken.current = null;
      activeCapability.current = null;
      activeParentReportId.current = null;
      setPublicPairing(null);
      setPairingMarker(null);
      setStatus("generating");
      void (async () => {
        try {
          const resultEnvelope = await submitReportRegenerationBrowserHandoff(
            parent, activePairing, token, capture, capability, requestController.signal
          );
          if (!isCurrent(activeSequence)) return;
          setEnvelope(resultEnvelope);
          if (resultEnvelope.data) {
            setCurrentResult({ parentReportId: parent.summary.id, data: resultEnvelope.data, capture: resultEnvelope.capture });
            setActiveTab("report"); setInspectedClaimId(null); evidenceOpener.current = null;
            setStatus("completed");
            revealCompletedResult(activeSequence, () => isCurrent(activeSequence));
          } else { setStatus(classifyFailure(resultEnvelope)); focusStatus(activeSequence); }
        } catch (error) {
          if (!isAbortError(error) && isCurrent(activeSequence)) { setStatus("failed"); focusStatus(activeSequence); }
        } finally { capture.page_html = ""; }
      })();
    };
    window.addEventListener("message", handleCapture);
    return () => window.removeEventListener("message", handleCapture);
  }, [pairingMarker, publicPairing, status]);

  function openDialog(opener: HTMLButtonElement): void {
    if (!isCurrent(sequence.current) || busy || workflow.pendingRegeneration(parent)) return;
    dialogRevision.current = sequence.current;
    dialogOpener.current = opener;
    restoreDialogFocus.current = false;
    setEnvelope(null);
    setDialogOpen(true);
  }

  function cancelDialog(): void {
    if (busy || dialogRevision.current === null || !isCurrent(dialogRevision.current)) return;
    restoreDialogFocus.current = true;
    setDialogOpen(false);
  }

  function finishDialogExit(): void {
    const opener = dialogOpener.current;
    const revision = dialogRevision.current;
    if (restoreDialogFocus.current && revision !== null && isCurrent(revision) &&
        opener?.isConnected && !opener.closest("[hidden]")) opener.focus();
    restoreDialogFocus.current = false;
  }

  async function confirmRegeneration(): Promise<void> {
    if (!parent || busy || !canRequest || workflow.pendingRegeneration(parent) || dialogRevision.current === null ||
        !isCurrent(dialogRevision.current)) return;
    if ((parent.kind === "protected" || eligibility?.execution_kind === "browser_assisted") &&
        document.getElementById("gmi-steam-page-handoff-marker")) {
      setDialogOpen(false);
      setStatus("failed");
      setEnvelope({ data: null, warnings: [], errors: [{
        category: "source_browser_handoff_stale",
        message: "Finish or cancel the active Steam browser handoff first.", field: null
      }] });
      focusStatus();
      return;
    }
    restoreDialogFocus.current = false;
    setDialogOpen(false);
    controller.current?.abort();
    const requestController = new AbortController();
    controller.current = requestController;
    const activeSequence = ++sequence.current;
    setEnvelope(null);
    setStatus("creating");
    focusStatus(activeSequence);
    try {
      const intentEnvelope = await createReportRegenerationIntent(parent, requestController.signal);
      if (!isCurrent(activeSequence)) return;
      if (!intentEnvelope.data) {
        setEnvelope(intentEnvelope); setStatus(classifyFailure(intentEnvelope)); return;
      }
      setEnvelope(null);
      intentId.current = intentEnvelope.data.regeneration_intent_id;
      if (intentEnvelope.data.execution_kind === "direct") {
        setStatus("running");
        const resultEnvelope = await runReportRegenerationIntent(
          parent, intentEnvelope.data.regeneration_intent_id, requestController.signal
        );
        if (!isCurrent(activeSequence)) return;
        intentId.current = null;
        setEnvelope(resultEnvelope);
        if (!resultEnvelope.data) { setStatus(classifyFailure(resultEnvelope)); return; }
        setCurrentResult({
          parentReportId: parent.summary.id, data: resultEnvelope.data, capture: resultEnvelope.capture
        });
        setActiveTab("report"); setInspectedClaimId(null); evidenceOpener.current = null;
        setStatus("completed");
        revealCompletedResult(activeSequence, () => isCurrent(activeSequence));
        return;
      }
      setStatus("preparing");
      const capability = capabilityForParent(parent);
      activeCapability.current = capability;
      activeParentReportId.current = parent.summary.id;
      const pairingEnvelope = await beginReportRegenerationBrowserHandoff(
        intentEnvelope.data.regeneration_intent_id, capability, requestController.signal
      );
      if (!isCurrent(activeSequence)) return;
      intentId.current = null;
      if (!pairingEnvelope.data) {
        setEnvelope(pairingEnvelope); setStatus(classifyFailure(pairingEnvelope)); return;
      }
      setEnvelope(null);
      const { pairing_token: token, ...safePairing } = pairingEnvelope.data;
      pairingToken.current = token;
      captureConsumed.current = false;
      setPublicPairing(safePairing);
      setPairingMarker({
        pairingId: safePairing.pairing_id, bridgeNonce: safePairing.bridge_nonce, expiresAt: safePairing.expires_at,
        selected: {
          igdbId: safePairing.research_object.igdb_id,
          selectedTitle: safePairing.research_object.selected_title,
          steamAppId: safePairing.research_object.steam_app_id,
          steamExpectedTitle: safePairing.research_object.steam_expected_title,
          researchObjectRevision: safePairing.research_object.research_object_revision
        }
      });
      setStatus("waiting_for_capture");
      focusStatus(activeSequence);
    } catch (error) {
      if (!isAbortError(error) && isCurrent(activeSequence)) setStatus("failed");
    }
  }

  async function cancelBrowserHandoff(): Promise<void> {
    const pairing = publicPairing;
    const token = pairingToken.current;
    const capability = activeCapability.current;
    if (!pairing || !token || !capability || !isCurrent(sequence.current)) return;
    const activeSequence = ++sequence.current;
    controller.current?.abort();
    const requestController = new AbortController();
    controller.current = requestController;
    pairingToken.current = null;
    activeCapability.current = null;
    activeParentReportId.current = null;
    captureConsumed.current = true;
    setPublicPairing(null);
    setPairingMarker(null);
    setStatus("cancelled");
    try {
      const cancelEnvelope = await cancelReportRegenerationBrowserHandoff(
        pairing, token, capability, requestController.signal
      );
      if (!isCurrent(activeSequence)) return;
      setEnvelope(cancelEnvelope);
      if (!cancelEnvelope.data) setStatus(classifyFailure(cancelEnvelope));
      focusStatus(activeSequence);
    } catch (error) {
      if (!isAbortError(error) && isCurrent(activeSequence)) { setStatus("failed"); focusStatus(activeSequence); }
    }
  }

  function inspectEvidence(claimId: string, opener: HTMLButtonElement): void {
    if (!isCurrent(sequence.current)) return;
    evidenceOpener.current = opener;
    setInspectedClaimId(claimId);
  }

  function closeInspector(): void {
    setInspectedClaimId(null);
    const opener = evidenceOpener.current;
    const revision = sequence.current;
    evidenceOpener.current = null;
    globalThis.setTimeout(() => {
      if (isCurrent(revision) && opener?.isConnected && !opener.closest("[hidden]")) opener.focus();
    }, 0);
  }

  const result = currentResult?.parentReportId === scopeIdentity ? currentResult?.data ?? null : null;

  if (!parent && !result) return null;

  return <section
    aria-busy={busy || status === "waiting_for_capture"}
    aria-labelledby="saved-report-regeneration-heading"
    className={styles.workspace}
  >
    {parent ? <Card className={[cardStyles.panel, styles.controlPanel].join(" ")} component="section">
      <div className={styles.headingRow}>
        <div>
          <Typography component="h3" id="saved-report-regeneration-heading" variant="h3"><UiText text={"Regenerate the same scope"} /></Typography>
          <Typography component="p"><UiText text={"Use the exact saved request scope and reacquire every source freshly. Availability and report contents may differ; the configured provider/model and possible provider cost apply. Success creates a new report ID, and the saved parent is never edited."} /></Typography>
        </div>
        {canRequest ? <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={!active || busy || !!pendingTask || status === "waiting_for_capture" || !canGenerate()}
          onClick={(event) => openDialog(event.currentTarget)}
          type="button"
          variant="contained"
        ><UiText text={"Regenerate same scope"} /></Button> : null}
      </div>
      {eligibility?.status === "candidate" ? <p className={styles.notice}><UiText text={"The server checks current availability and the exact saved scope when you confirm."} /></p> : null}
      {eligibility?.status === "legacy_unavailable" ? <p className={styles.notice}><UiText text={"This legacy saved report has no metadata-v2 same-scope descriptor. Regenerate from the ordinary research route instead."} /></p> : null}
      {eligibility?.status === "cleanup_pending" ? <p className={styles.notice}><UiText text={"History cleanup is pending, so a new regeneration intent cannot be created yet."} /></p> : null}
      <details className={styles.disclosure}>
        <summary><UiText text={"What will stay the same?"} /></summary>
        <dl className={styles.scopeGrid}>
          <div><dt><UiText text={"Report family"} /></dt><dd>{parent.summary.family}</dd></div>
          <div><dt><UiText text={"Generation operation"} /></dt><dd>{parent.summary.operation}</dd></div>
          <div><dt><UiText text={"Execution"} /></dt><dd><UiText text={eligibility?.execution_kind ?? (parent.kind === "protected" ? "Confirmed by the server" : "Unavailable")} /></dd></div>
          <div><dt><UiText text={"Parent generation"} /></dt><dd>{parent.summary.generation}</dd></div>
        </dl>
        <p><UiText text={"The backend privately binds the exact persisted descriptor and scope digest. No editable source ID, title, language, provider member, or Steam binding is accepted here."} /></p>
      </details>
      <Typography
        component="h4"
        ref={statusHeading}
        tabIndex={-1}
        variant="h3"
      ><UiText text={"Regeneration status"} /></Typography>
      <p aria-live="polite" className={styles.status} role="status">
        <UiText text={statusText(status === "idle" && pendingTask ? "tracked" : status)} />
      </p>
      {!busy && pendingTask && (!pendingTask.status ||
        !envelope?.errors.some(error => error.recovery_request_id === pendingTask.requestId)) &&
        <RegenerationReadback row={pendingTask} />}
      <UiElement as={EnvelopeMessages} textProps={["label"]}
        errors={envelope?.errors ?? []}
        label="Same-scope regeneration messages"
        warnings={envelope?.warnings ?? []}
      />
      {pairingMarker && publicPairing && (workflowKind === "local" || (workflowCurrent() && !captureConsumed.current && Date.now() < Date.parse(pairingMarker.expiresAt))) ? <div className={styles.handoffPanel}>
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
        <p><UiText text={"Complete any provider access manually in Steam, then use the existing GameMarketLens WebExtension action to send the current page."} /></p>
        <dl className={styles.scopeGrid}>
          <div><dt><UiText text={"Steam AppID"} /></dt><dd>{pairingMarker.selected.steamAppId}</dd></div>
          <div><dt><UiText text={"Research revision"} /></dt><dd>{pairingMarker.selected.researchObjectRevision}</dd></div>
          <div><dt><UiText text={"Pairing"} /></dt><dd>{pairingMarker.pairingId}</dd></div>
          <div><dt><UiText text={"Expires"} /></dt><dd>{pairingMarker.expiresAt}</dd></div>
        </dl>
        <div className={styles.actions}>
          <Button
            onClick={() => window.open(
              `https://store.steampowered.com/app/${pairingMarker.selected.steamAppId}/`,
              "_blank",
              "noopener,noreferrer"
            )}
            type="button"
            variant="contained"
          ><UiText text={"Open Steam page"} /></Button>
          <Button onClick={() => void cancelBrowserHandoff()} type="button" variant="outlined"><UiText text={"Cancel browser handoff"} /></Button>
        </div>
      </div> : null}
    </Card> : null}

    {result ? <div className={styles.resultRegion}>
      <AutomaticResearchReportResult
        activeTab={activeTab}
        data={result}
        capture={currentResult?.capture}
        downloadsEnabled={active && !busy}
        idPrefix={RESULT_ID_PREFIX}
        inspectedClaimId={inspectedClaimId}
        label={t("{value1} — {value2}", { value1: automaticResearchReportExport(result).research_object.title, value2: t(currentResult?.capture?.kind === "protected" && status !== "completed" ? "Previous successful result" : "Current generated result") })}
        onCloseInspector={closeInspector}
        onInspect={inspectEvidence}
        onTabChange={(tab) => {
          setInspectedClaimId(null);
          evidenceOpener.current = null;
          setActiveTab(tab);
        }}
      />
      <p className={styles.refreshGuidance}>
        {status !== "tracked" && (currentResult?.capture?.kind === "protected" && status !== "completed"
          ? <UiText text={"The previous successful result remains available. This attempt has not produced a new result. "} />
          : <UiText text={"This is the current regenerated result. "} />)}
        <UiText text={"Choose Refresh in Recent reports to update the saved-report list; no child report is opened automatically."} />
      </p>
    </div> : null}

    <SessionConfirmation open={dialogOpen} onInvalidate={() => {
      setDialogOpen(false); dialogRevision.current = null; restoreDialogFocus.current = false; dialogOpener.current = null;
    }}><Dialog
      aria-describedby="same-scope-regeneration-description"
      aria-labelledby="same-scope-regeneration-title"
      disableRestoreFocus
      fullWidth
      maxWidth="sm"
      onClose={cancelDialog}
      open={dialogOpen && workflowCurrent()}
      style={workflowCurrent() ? undefined : { display: "none" }}
      slotProps={{ transition: { onExited: finishDialogExit } }}
    >
      <DialogTitle id="same-scope-regeneration-title"><UiText text={"Regenerate this exact scope?"} /></DialogTitle>
      <DialogContent>
        <DialogContentText component="div" id="same-scope-regeneration-description">
          <p><UiText text={"This creates one short-lived, single-use intent. Confirmation sends exactly one intent-creation request; cancelling this dialog sends none."} /></p>
          <p><UiText text={"Every source in the exact saved scope will be reacquired. Source availability and report contents may differ, and the configured report provider/model path and possible provider cost apply."} /></p>
          <p><UiText text={"The saved parent remains immutable and the scope cannot be edited. A successful durable result is saved as a new child with a new report ID; if history saving fails, the current result remains available."} /></p>
          <p><UiText text={"Browser-assisted report families require a brand-new WebExtension handoff."} /></p>
          {parent ? <dl className={styles.scopeGrid}>
            <div><dt><UiText text={"Title"} /></dt><dd>{parent.summary.title}</dd></div>
            <div><dt><UiText text={"Family"} /></dt><dd>{parent.summary.family}</dd></div>
            <div><dt><UiText text={"Execution"} /></dt><dd>{eligibility?.execution_kind ?? <UiText text={"Confirmed by the server"} />}</dd></div>
          </dl> : null}
        </DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button disabled={busy} onClick={cancelDialog} type="button"><UiText text={"Cancel"} /></Button>
        <Button
          disabled={busy || !!pendingTask || !parent || !canGenerate()}
          onClick={() => void confirmRegeneration()}
          type="button"
          variant="contained"
        ><UiText text={"Confirm regeneration"} /></Button>
      </DialogActions>
    </Dialog></SessionConfirmation>
  </section>;
}

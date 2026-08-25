import { useEffect, useLayoutEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";

import { isAbortError } from "./api";
import type { AutomaticReportHistoryReadData } from "./automaticReportHistory";
import {
  beginReportRegenerationBrowserHandoff,
  cancelReportRegenerationBrowserHandoff,
  createReportRegenerationIntent,
  runReportRegenerationIntent,
  submitReportRegenerationBrowserHandoff,
  type RegenerationBrowserCapability,
  type ReportRegenerationBrowserPublicPairing
} from "./automaticReportRegeneration";
import {
  automaticResearchReportExport,
  type AutomaticReportResultData
} from "./automaticResearchReport";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { EnvelopeMessages } from "./EnvelopeMessages";
import {
  isSteamBrowserCaptureMessage,
  STEAM_CAPTURE_PROTOCOL,
  STEAM_HANDOFF_PROTOCOL,
  type SteamBrowserPairingMarker
} from "./steamBrowserHandoff";
import type { ApiEnvelope } from "./types";
import styles from "./AutomaticReportRegenerationWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

type RegenerationStatus =
  | "idle"
  | "creating"
  | "running"
  | "preparing"
  | "waiting_for_capture"
  | "capture_received"
  | "generating"
  | "completed"
  | "failed"
  | "expired"
  | "replayed"
  | "stale"
  | "unavailable"
  | "cancelled";

const RESULT_ID_PREFIX = "saved-report-regeneration-current";

function capabilityForParent(
  parent: AutomaticReportHistoryReadData
): RegenerationBrowserCapability {
  return parent.history.generation_operation ===
    "research_report_igdb_steam_store_browser_page_run"
    ? "steam_store_profile"
    : "player_feedback";
}

function classifyFailure(envelope: ApiEnvelope<unknown>): RegenerationStatus {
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
  return "failed";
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
  parent,
  selectedParentId
}: {
  parent: AutomaticReportHistoryReadData | null;
  selectedParentId: string | null;
}) {
  const [dialogOpen, setDialogOpen] = useState(false);
  const [status, setStatus] = useState<RegenerationStatus>("idle");
  const [envelope, setEnvelope] = useState<ApiEnvelope<unknown> | null>(null);
  const [publicPairing, setPublicPairing] =
    useState<ReportRegenerationBrowserPublicPairing | null>(null);
  const [pairingMarker, setPairingMarker] = useState<SteamBrowserPairingMarker | null>(null);
  const [currentResult, setCurrentResult] = useState<{
    parentReportId: string;
    data: AutomaticReportResultData;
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
  const restoreDialogFocus = useRef(false);
  const statusHeading = useRef<HTMLHeadingElement | null>(null);
  const evidenceOpener = useRef<HTMLButtonElement | null>(null);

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

  useEffect(() => {
    if (!selectedParentId) return;
    if (selectedIdentity.current && selectedIdentity.current !== selectedParentId) {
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
    selectedIdentity.current = selectedParentId;
  }, [selectedParentId]);

  useEffect(() => {
    if (!pairingMarker) return;
    const delay = Math.max(0, Date.parse(pairingMarker.expiresAt) - Date.now());
    const timer = window.setTimeout(() => {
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
      requestAnimationFrame(() => statusHeading.current?.focus());
    }, delay);
    return () => window.clearTimeout(timer);
  }, [pairingMarker]);

  useLayoutEffect(() => {
    if (!pairingMarker || !publicPairing || status !== "waiting_for_capture") return;
    const activeSequence = sequence.current;
    const capability = activeCapability.current;
    const parentReportId = activeParentReportId.current;
    const handleCapture = (event: MessageEvent<unknown>) => {
      if (event.source !== window || event.origin !== window.location.origin ||
          captureConsumed.current || capability === null ||
          !isSteamBrowserCaptureMessage(event.data, pairingMarker)) return;
      const token = pairingToken.current;
      if (!token || Date.now() >= Date.parse(pairingMarker.expiresAt)) return;
      captureConsumed.current = true;
      setStatus("capture_received");
      requestAnimationFrame(() => {
        if (mounted.current && activeSequence === sequence.current) {
          statusHeading.current?.scrollIntoView({ behavior: "auto", block: "start" });
          statusHeading.current?.focus({ preventScroll: true });
        }
      });
      const capture = event.data;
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
        const resultEnvelope = await submitReportRegenerationBrowserHandoff(
          activePairing,
          token,
          capture,
          capability,
          requestController.signal
        );
        if (!mounted.current || activeSequence !== sequence.current) return;
        setEnvelope(resultEnvelope);
        if (resultEnvelope.data) {
          setCurrentResult({
            parentReportId: parentReportId ?? "",
            data: resultEnvelope.data
          });
          setActiveTab("report");
          setInspectedClaimId(null);
          evidenceOpener.current = null;
          setStatus("completed");
          revealCompletedResult(
            activeSequence,
            () => mounted.current && activeSequence === sequence.current
          );
        } else {
          setStatus(classifyFailure(resultEnvelope));
          requestAnimationFrame(() => statusHeading.current?.focus());
        }
      })();
    };
    window.addEventListener("message", handleCapture);
    return () => window.removeEventListener("message", handleCapture);
  }, [pairingMarker, publicPairing, status]);

  function openDialog(opener: HTMLButtonElement): void {
    dialogOpener.current = opener;
    restoreDialogFocus.current = false;
    setEnvelope(null);
    setDialogOpen(true);
  }

  function cancelDialog(): void {
    if (busy) return;
    restoreDialogFocus.current = true;
    setDialogOpen(false);
  }

  function finishDialogExit(): void {
    if (restoreDialogFocus.current) dialogOpener.current?.focus();
    restoreDialogFocus.current = false;
  }

  async function confirmRegeneration(): Promise<void> {
    if (!parent || busy || parent.regeneration_eligibility.status !== "available") return;
    if (parent.regeneration_eligibility.execution_kind === "browser_assisted" &&
        document.getElementById("gmi-steam-page-handoff-marker")) {
      setDialogOpen(false);
      setStatus("failed");
      setEnvelope({
        data: null,
        warnings: [],
        errors: [{
          category: "source_browser_handoff_stale",
          message: "Finish or cancel the active Steam browser handoff first.",
          field: null
        }]
      });
      requestAnimationFrame(() => statusHeading.current?.focus());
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
    requestAnimationFrame(() => statusHeading.current?.focus());
    try {
      const intentEnvelope = await createReportRegenerationIntent(
        parent, requestController.signal
      );
      if (!mounted.current || activeSequence !== sequence.current) return;
      if (!intentEnvelope.data) {
        setEnvelope(intentEnvelope);
        setStatus(classifyFailure(intentEnvelope));
        return;
      }
      setEnvelope(null);
      intentId.current = intentEnvelope.data.regeneration_intent_id;
      if (intentEnvelope.data.execution_kind === "direct") {
        setStatus("running");
        const resultEnvelope = await runReportRegenerationIntent(
          intentEnvelope.data.regeneration_intent_id,
          requestController.signal
        );
        intentId.current = null;
        if (!mounted.current || activeSequence !== sequence.current) return;
        setEnvelope(resultEnvelope);
        if (!resultEnvelope.data) {
          setStatus(classifyFailure(resultEnvelope));
          return;
        }
        setCurrentResult({
          parentReportId: parent.history.report_id,
          data: resultEnvelope.data
        });
        setActiveTab("report");
        setInspectedClaimId(null);
        evidenceOpener.current = null;
        setStatus("completed");
        revealCompletedResult(
          activeSequence,
          () => mounted.current && activeSequence === sequence.current
        );
        return;
      }
      setStatus("preparing");
      const capability = capabilityForParent(parent);
      activeCapability.current = capability;
      activeParentReportId.current = parent.history.report_id;
      const pairingEnvelope = await beginReportRegenerationBrowserHandoff(
        intentEnvelope.data.regeneration_intent_id,
        capability,
        requestController.signal
      );
      intentId.current = null;
      if (!mounted.current || activeSequence !== sequence.current) return;
      if (!pairingEnvelope.data) {
        setEnvelope(pairingEnvelope);
        setStatus(classifyFailure(pairingEnvelope));
        return;
      }
      setEnvelope(null);
      const { pairing_token: token, ...safePairing } = pairingEnvelope.data;
      pairingToken.current = token;
      captureConsumed.current = false;
      setPublicPairing(safePairing);
      setPairingMarker({
        pairingId: safePairing.pairing_id,
        bridgeNonce: safePairing.bridge_nonce,
        expiresAt: safePairing.expires_at,
        selected: {
          igdbId: safePairing.research_object.igdb_id,
          selectedTitle: safePairing.research_object.selected_title,
          steamAppId: safePairing.research_object.steam_app_id,
          steamExpectedTitle: safePairing.research_object.steam_expected_title,
          researchObjectRevision: safePairing.research_object.research_object_revision
        }
      });
      setStatus("waiting_for_capture");
      requestAnimationFrame(() => statusHeading.current?.focus());
    } catch (error) {
      if (!isAbortError(error) && mounted.current &&
          activeSequence === sequence.current) setStatus("failed");
    }
  }

  async function cancelBrowserHandoff(): Promise<void> {
    const pairing = publicPairing;
    const token = pairingToken.current;
    const capability = activeCapability.current;
    if (!pairing || !token || !capability) return;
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
    const cancelEnvelope = await cancelReportRegenerationBrowserHandoff(
      pairing, token, capability, requestController.signal
    );
    if (!mounted.current || activeSequence !== sequence.current) return;
    setEnvelope(cancelEnvelope);
    if (!cancelEnvelope.data) setStatus(classifyFailure(cancelEnvelope));
    requestAnimationFrame(() => statusHeading.current?.focus());
  }

  function inspectEvidence(claimId: string, opener: HTMLButtonElement): void {
    evidenceOpener.current = opener;
    setInspectedClaimId(claimId);
  }

  function closeInspector(): void {
    setInspectedClaimId(null);
    const opener = evidenceOpener.current;
    evidenceOpener.current = null;
    globalThis.setTimeout(() => opener?.isConnected && opener.focus(), 0);
  }

  const eligibility = parent?.regeneration_eligibility ?? null;
  const result = currentResult?.data ?? null;

  if (!parent && !result) return null;

  return <section
    aria-busy={busy || status === "waiting_for_capture"}
    aria-labelledby="saved-report-regeneration-heading"
    className={styles.workspace}
  >
    {parent ? <Card className={[cardStyles.panel, styles.controlPanel].join(" ")} component="section">
      <div className={styles.headingRow}>
        <div>
          <Typography component="h3" id="saved-report-regeneration-heading" variant="h3">
            Regenerate the same scope
          </Typography>
          <Typography component="p">
            Use the exact saved request scope and reacquire every source freshly. Availability and report contents may differ; the configured provider/model and possible provider cost apply. Success creates a new report ID, and the saved parent is never edited.
          </Typography>
        </div>
        {eligibility?.status === "available" ? <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={busy || status === "waiting_for_capture"}
          onClick={(event) => openDialog(event.currentTarget)}
          type="button"
          variant="contained"
        >Regenerate same scope</Button> : null}
      </div>
      {eligibility?.status === "legacy_unavailable" ? <p className={styles.notice}>
        This legacy saved report has no metadata-v2 same-scope descriptor. Regenerate from the ordinary research route instead.
      </p> : null}
      {eligibility?.status === "cleanup_pending" ? <p className={styles.notice}>
        History cleanup is pending, so a new regeneration intent cannot be created yet.
      </p> : null}
      <details className={styles.disclosure}>
        <summary>What will stay the same?</summary>
        <dl className={styles.scopeGrid}>
          <div><dt>Report family</dt><dd>{parent.history.report_family}</dd></div>
          <div><dt>Generation operation</dt><dd>{parent.history.generation_operation}</dd></div>
          <div><dt>Execution</dt><dd>{eligibility?.execution_kind ?? "Unavailable"}</dd></div>
          <div><dt>Parent generation</dt><dd>{parent.history.lineage.generation_number}</dd></div>
        </dl>
        <p>The backend privately binds the exact persisted descriptor and scope digest. No editable source ID, title, language, provider member, or Steam binding is accepted here.</p>
      </details>
      <Typography
        component="h4"
        ref={statusHeading}
        tabIndex={-1}
        variant="h3"
      >Regeneration status</Typography>
      <p aria-live="polite" className={styles.status} role="status">
        {statusText(status)}
      </p>
      <EnvelopeMessages
        errors={envelope?.errors ?? []}
        label="Same-scope regeneration messages"
        warnings={envelope?.warnings ?? []}
      />
      {pairingMarker && publicPairing ? <div className={styles.handoffPanel}>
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
        <p>Complete any provider access manually in Steam, then use the existing GMI WebExtension action to send the current page.</p>
        <dl className={styles.scopeGrid}>
          <div><dt>Steam AppID</dt><dd>{pairingMarker.selected.steamAppId}</dd></div>
          <div><dt>Research revision</dt><dd>{pairingMarker.selected.researchObjectRevision}</dd></div>
          <div><dt>Pairing</dt><dd>{pairingMarker.pairingId}</dd></div>
          <div><dt>Expires</dt><dd>{pairingMarker.expiresAt}</dd></div>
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
          >Open Steam page</Button>
          <Button onClick={() => void cancelBrowserHandoff()} type="button" variant="outlined">
            Cancel browser handoff
          </Button>
        </div>
      </div> : null}
    </Card> : null}

    {result ? <div className={styles.resultRegion}>
      <AutomaticResearchReportResult
        activeTab={activeTab}
        data={result}
        idPrefix={RESULT_ID_PREFIX}
        inspectedClaimId={inspectedClaimId}
        label={`${automaticResearchReportExport(result).research_object.title} — Current generated result`}
        onCloseInspector={closeInspector}
        onInspect={inspectEvidence}
        onTabChange={(tab) => {
          setInspectedClaimId(null);
          evidenceOpener.current = null;
          setActiveTab(tab);
        }}
      />
      <p className={styles.refreshGuidance}>
        This is the current regenerated result. Choose Refresh in Recent reports to update the latest-five list; no child report is opened automatically.
      </p>
    </div> : null}

    <Dialog
      aria-describedby="same-scope-regeneration-description"
      aria-labelledby="same-scope-regeneration-title"
      disableRestoreFocus
      fullWidth
      maxWidth="sm"
      onClose={cancelDialog}
      open={dialogOpen}
      slotProps={{ transition: { onExited: finishDialogExit } }}
    >
      <DialogTitle id="same-scope-regeneration-title">Regenerate this exact scope?</DialogTitle>
      <DialogContent>
        <DialogContentText component="div" id="same-scope-regeneration-description">
          <p>This creates one short-lived, single-use intent. Confirmation sends exactly one intent-creation request; cancelling this dialog sends none.</p>
          <p>Every source in the exact saved scope will be reacquired. Source availability and report contents may differ, and the configured report provider/model path and possible provider cost apply.</p>
          <p>The saved parent remains immutable and the scope cannot be edited. A successful durable result is saved as a new child with a new report ID; if history saving fails, the current result remains available.</p>
          <p>Browser-assisted report families require a brand-new WebExtension handoff.</p>
          {parent ? <dl className={styles.scopeGrid}>
            <div><dt>Title</dt><dd>{parent.history.research_object.title}</dd></div>
            <div><dt>Family</dt><dd>{parent.history.report_family}</dd></div>
            <div><dt>Execution</dt><dd>{parent.regeneration_eligibility.execution_kind}</dd></div>
          </dl> : null}
        </DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button disabled={busy} onClick={cancelDialog} type="button">Cancel</Button>
        <Button
          disabled={busy || !parent}
          onClick={() => void confirmRegeneration()}
          type="button"
          variant="contained"
        >Confirm regeneration</Button>
      </DialogActions>
    </Dialog>
  </section>;
}

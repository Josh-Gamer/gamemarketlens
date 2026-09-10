import { lazy, useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Container from "@mui/material/Container";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";

import { getHealth } from "./api";
import type { AdvancedTool } from "./advancedTools";
import { EnvelopeMessages } from "./EnvelopeMessages";
import type { GameResearchDiagnosticsSnapshot } from "./gameResearchDiagnostics";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import type { ManualIntakeHandoffRequest } from "./manualIntake";
import type { ManualResearchGameScope } from "./manualResearchScope";
import { StatusChip } from "./components/StatusChip";
import { buildSavedProjectContextHandoff } from "./savedContextHandoff";
import shellStyles from "./styles/app-shell.module.css";

import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import dialogStyles from "./styles/shared/dialog.module.css";
import type {
  ApiEnvelope, CustomWorkspaceStateDescriptor, HealthData,
  ManualIntakeFileHandoff, ProjectDetail, SavedProjectContextHandoff
} from "./types";

type BackendHealthStatus = "checking" | "available" | "unavailable";
type AppDestination = "advanced" | "research" | "saved-work";
type HandoffConfirmation =
  | { kind: "saved_context"; handoff: SavedProjectContextHandoff }
  | { kind: "manual_intake"; handoff: ManualIntakeFileHandoff };

const AdvancedToolsEntry = lazy(() => import("./lazy/AdvancedToolsEntry"));
const SavedWorkEntry = lazy(() => import("./lazy/SavedWorkEntry"));

function BackendHealthSummary({
  healthEnvelope,
  status
}: {
  healthEnvelope: ApiEnvelope<HealthData> | null;
  status: BackendHealthStatus;
}) {
  const health = healthEnvelope?.data;
  const label = status === "checking"
    ? "Checking backend"
    : status === "available"
      ? "Backend available"
      : "Backend unavailable";
  return <div className={shellStyles.healthSummary}>
    <StatusChip label={label} tone={status === "available" ? "success" : status === "unavailable" ? "error" : "neutral"} />
    {health ? <details className={shellStyles.healthDetails}>
      <summary>Backend details</summary>
      <dl className={shellStyles.metaList}>
        <div className={shellStyles.metaItem}><dt>Runtime</dt><dd>{health.runtime}</dd></div>
        <div className={shellStyles.metaItem}><dt>Capabilities</dt><dd>{health.capabilities.join(", ")}</dd></div>
      </dl>
    </details> : null}
    <EnvelopeMessages errors={healthEnvelope?.errors ?? []} label="Backend health messages" warnings={healthEnvelope?.warnings ?? []} />
  </div>;
}

export default function LegacyWorkbenchApp() {
  const [destination, setDestination] = useState<AppDestination>("research");
  const [advancedTool, setAdvancedTool] = useState<AdvancedTool>("overview");
  const [advancedVisited, setAdvancedVisited] = useState(false);
  const [savedWorkVisited, setSavedWorkVisited] = useState(false);
  const [savedWorkOverviewRevision, setSavedWorkOverviewRevision] = useState(0);
  const [navigationAnnouncement, setNavigationAnnouncement] = useState("Research a game is open.");
  const [focusRevision, setFocusRevision] = useState(0);
  const [destinationFocusRequest, setDestinationFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [gameResearchDiagnostics, setGameResearchDiagnostics] =
    useState<GameResearchDiagnosticsSnapshot | null>(null);
  const [manualResearchGameScope, setManualResearchGameScope] =
    useState<ManualResearchGameScope | null>(null);
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
  const [manualIntakeHandoffAppliedRevision, setManualIntakeHandoffAppliedRevision] = useState(0);
  const [handoffConfirmation, setHandoffConfirmation] = useState<HandoffConfirmation | null>(null);
  const [customState, setCustomState] = useState<CustomWorkspaceStateDescriptor>({ hasContent: false, busy: false, saveBlocking: false });
  const nextDestinationFocusRevision = useRef(0);
  const nextHandoffId = useRef(0);
  const nextManualResearchScopeRevision = useRef(0);
  const lastManualResearchSourceRevision = useRef<string | null>(null);
  const handoffRequestFocus = useRef<HTMLElement | null>(null);
  const confirmReplacementButton = useRef<HTMLButtonElement>(null);
  const savedWorkOpener = useRef<HTMLButtonElement>(null);
  const advancedOpener = useRef<HTMLButtonElement>(null);
  const pendingFocus = useRef<{ element: HTMLElement | null; fallbackId: string; scroll: boolean } | null>(null);

  useEffect(() => {
    let current = true;
    async function loadHealth() {
      const health = await getHealth();
      if (!current) return;
      setHealthEnvelope(health);
      setBackendHealthStatus(health.data?.status === "ok" ? "available" : "unavailable");
    }
    void loadHealth();
    return () => { current = false; };
  }, []);

  const handleCustomStateDescriptor = useCallback((descriptor: CustomWorkspaceStateDescriptor) => {
    setCustomState((current) => current.hasContent === descriptor.hasContent && current.busy === descriptor.busy &&
      current.saveBlocking === descriptor.saveBlocking ? current : descriptor);
  }, []);
  const handleGameResearchDiagnosticsChange = useCallback((
    snapshot: GameResearchDiagnosticsSnapshot
  ) => setGameResearchDiagnostics(snapshot), []);

  const useGameForManualResearch = useCallback((title: string, sourceRevision: string) => {
    if (lastManualResearchSourceRevision.current === sourceRevision) {
      openAdvancedTool("manual-research");
      return;
    }
    nextManualResearchScopeRevision.current += 1;
    lastManualResearchSourceRevision.current = sourceRevision;
    setManualResearchGameScope({
      title,
      scopeRevision: nextManualResearchScopeRevision.current
    });
    openAdvancedTool("manual-research");
  }, []);

  const acknowledgeHandoff = useCallback((handoffId: number) => {
    setPendingHandoff((current) => current?.handoffId === handoffId ? null : current);
  }, []);
  const acknowledgeManualIntakeHandoff = useCallback((handoffId: number) => {
    setPendingManualIntakeHandoff((current) => current?.handoffId === handoffId ? null : current);
    setManualIntakeHandoffAppliedRevision((current) => current + 1);
  }, []);

  useEffect(() => {
    if (handoffConfirmation) confirmReplacementButton.current?.focus();
  }, [handoffConfirmation]);

  function rememberHandoffFocus(fallbackId: string): void {
    const fallback = document.getElementById(fallbackId);
    const active = document.activeElement instanceof HTMLElement && document.activeElement !== document.body
      ? document.activeElement
      : null;
    handoffRequestFocus.current = fallback?.isConnected ? fallback : active;
  }
  function requestContextHandoff(project: ProjectDetail): void {
    if (customState.saveBlocking) return;
    rememberHandoffFocus("project-context-handoff-trigger");
    const handoff = buildSavedProjectContextHandoff(project, ++nextHandoffId.current);
    if (customState.hasContent) setHandoffConfirmation({ kind: "saved_context", handoff });
    else { setPendingHandoff(handoff); openAdvancedTool("custom-analysis"); }
  }
  function requestManualIntakeHandoff(
    request: ManualIntakeHandoffRequest,
    focusTarget?: HTMLElement
  ): void {
    if (customState.saveBlocking) return;
    if (focusTarget?.isConnected) handoffRequestFocus.current = focusTarget;
    else rememberHandoffFocus("manual-intake-handoff-trigger");
    const handoff: ManualIntakeFileHandoff = {
      handoffId: ++nextHandoffId.current,
      competitorFile: request.competitorFile,
      feedbackFile: request.feedbackFile,
      competitorCount: request.competitorCount,
      feedbackCount: request.feedbackCount,
      title: request.title,
      businessQuestion: request.businessQuestion
    };
    if (customState.hasContent) setHandoffConfirmation({ kind: "manual_intake", handoff });
    else { setPendingManualIntakeHandoff(handoff); openAdvancedTool("custom-analysis"); }
  }
  function cancelHandoff(): void {
    const focusTarget = handoffRequestFocus.current;
    setHandoffConfirmation(null);
    globalThis.setTimeout(() => { if (focusTarget?.isConnected) focusTarget.focus(); }, 0);
  }
  function confirmHandoff(): void {
    if (!handoffConfirmation || customState.saveBlocking) return;
    if (handoffConfirmation.kind === "saved_context") setPendingHandoff(handoffConfirmation.handoff);
    else setPendingManualIntakeHandoff(handoffConfirmation.handoff);
    setHandoffConfirmation(null); openAdvancedTool("custom-analysis"); handoffRequestFocus.current = null;
  }

  function scheduleNavigationFocus(
    element: HTMLElement | null,
    fallbackId: string,
    scroll = false
  ): void {
    pendingFocus.current = { element, fallbackId, scroll };
    setFocusRevision((current) => current + 1);
  }

  useEffect(() => {
    const request = pendingFocus.current;
    if (!request) return;
    pendingFocus.current = null;
    const requested = request.element;
    const target = requested?.isConnected && !requested.closest("[hidden]")
      ? requested
      : document.getElementById(request.fallbackId);
    if (!target || target.closest("[hidden]")) return;
    if (request.scroll) target.scrollIntoView?.({ block: "start" });
    target.focus({ preventScroll: request.scroll });
  }, [focusRevision]);

  function requestDestinationFocus(
    fallbackId: string,
    preferredElement?: HTMLElement | null
  ): void {
    setDestinationFocusRequest({
      fallbackId,
      preferredElement,
      revision: ++nextDestinationFocusRevision.current
    });
  }

  function openAdvancedTools(): void {
    setAdvancedVisited(true);
    setDestination("advanced");
    setAdvancedTool("overview");
    setNavigationAnnouncement("Advanced tools opened. Choose one secondary workflow.");
    requestDestinationFocus("advanced-tools-heading");
  }
  function openSavedWork(): void {
    setSavedWorkVisited(true);
    setDestination("saved-work");
    setSavedWorkOverviewRevision((current) => current + 1);
    setNavigationAnnouncement("Saved work opened. Choose one retained-work category.");
    requestDestinationFocus("saved-work-heading");
  }
  function backToResearch(opener: HTMLElement | null): void {
    setDestination("research");
    setNavigationAnnouncement("Research a game is open. Current workspace state was preserved.");
    scheduleNavigationFocus(opener, "research-heading");
  }
  function openAdvancedTool(tool: AdvancedTool, opener?: HTMLElement | null): void {
    setAdvancedVisited(true);
    setDestination("advanced");
    setAdvancedTool(tool);
    if (tool === "overview") {
      setNavigationAnnouncement("Advanced tools overview opened. Current tool state was preserved.");
      requestDestinationFocus("advanced-tools-heading", opener);
      return;
    }
    const focusTargets: Record<Exclude<AdvancedTool, "overview">, string> = {
      "manual-research": "manual-intake-heading",
      "custom-analysis": "custom-form-heading",
      "examples-and-demos": "examples-demos-heading",
      "exact-igdb-compatibility": "exact-igdb-compatibility-heading",
      "game-identity-diagnostics": "game-identity-diagnostics-heading"
    };
    const labels: Record<Exclude<AdvancedTool, "overview">, string> = {
      "manual-research": "Manual research",
      "custom-analysis": "Custom analysis",
      "examples-and-demos": "Examples and technical demos",
      "exact-igdb-compatibility": "Exact-ID IGDB compatibility",
      "game-identity-diagnostics": "Game identity diagnostics"
    };
    setNavigationAnnouncement(`${labels[tool]} opened.`);
    requestDestinationFocus(focusTargets[tool]);
  }

  return <Container className={shellStyles.appShell} component="main" maxWidth={false}>
    <header className={shellStyles.header}>
      <div className={shellStyles.headerLead}>
        <div className={shellStyles.brandTitle}>
          <img
            alt=""
            aria-hidden="true"
            className={shellStyles.brandMark}
            draggable="false"
            height="48"
            src="/gmi-mark.svg"
            tabIndex={-1}
            width="48"
          />
          <Typography className={shellStyles.title} component="h1" variant="h1">Game Market Intelligence Agent</Typography>
        </div>
        <Typography className={shellStyles.slogan} component="p">Research one game through a traceable, current-response path.</Typography>
        <Typography className={shellStyles.trustLine} component="p">Select one game, then generate its supported IGDB, Wikidata, or combined profile. Selections with an exact IGDB member may also bind Steam for a bounded English/Simplified-Chinese player-feedback report.</Typography>
      </div>
      <div className={shellStyles.headerActions}>
        <nav aria-label="Product destinations" className={shellStyles.headerNavigation}>
          <Button
            aria-current={destination === "saved-work" ? "page" : undefined}
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            id="saved-work-button"
            onClick={openSavedWork}
            ref={savedWorkOpener}
            type="button"
          >Saved work</Button>
          <Button
            aria-current={destination === "advanced" ? "page" : undefined}
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            id="advanced-tools-button"
            onClick={openAdvancedTools}
            ref={advancedOpener}
            type="button"
          >Advanced tools</Button>
        </nav>
        <BackendHealthSummary healthEnvelope={healthEnvelope} status={backendHealthStatus} />
      </div>
    </header>
    {handoffConfirmation ? <Dialog
      aria-describedby="replace-custom-description"
      aria-labelledby="replace-custom-heading"
      disableRestoreFocus
      onClose={(_, reason) => { if (reason === "escapeKeyDown") cancelHandoff(); }}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle className={dialogStyles.title} component="h2" id="replace-custom-heading">
        Replace the current Custom Analysis draft?
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText className={dialogStyles.description} id="replace-custom-description">
          {handoffConfirmation.kind === "saved_context" ? <>
            Applying saved context from <strong>{handoffConfirmation.handoff.projectTitle}</strong> will replace the current draft{customState.busy ? " and cancel active work" : ""}.
          </> : <>Using the approved Manual Intake mappings will replace the current draft{customState.busy ? " and cancel active work" : ""}.</>}
        </DialogContentText>
        {handoffConfirmation.kind === "saved_context" ? <ul className={dialogStyles.boundaries}>
          <li>Cancel any active preview or run.</li>
          <li>Clear selected files, preview state, completed results, and current-response downloads.</li>
          <li>Copy only the display-safe title and project context. Fresh files and a new successful preview will still be required.</li>
        </ul> : <ul className={dialogStyles.boundaries}>
          <li>Cancel any active preview or run and ignore any late response from that work.</li>
          <li>Clear the current title and context, selected files, preview state, completed result, downloads, and metadata save state.</li>
          <li>Transfer fresh in-memory <code>competitors.csv</code> and <code>player_feedback.csv</code>.</li>
          {handoffConfirmation.handoff.title ? <li>
            Copy the confirmed game title and research objective. These values are user-supplied scope, not evidence or external verification.
          </li> : <li>No confirmed game setup will be copied; the title must be entered manually.</li>}
          <li>Review Inputs must be run explicitly before analysis, and Run remains disabled until that review succeeds.</li>
        </ul>}
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={customState.saveBlocking}
          onClick={confirmHandoff}
          ref={confirmReplacementButton}
          type="button"
          variant="contained"
        >
          Confirm replacement
        </Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelHandoff}
          type="button"
        >
          Cancel
        </Button>
      </DialogActions>
    </Dialog> : null}
    <section aria-labelledby="research-heading" className={shellStyles.primaryRoute} hidden={destination !== "research"}>
      <Card className={[cardStyles.panel, shellStyles.primaryLead].join(" ")} component="section">
        <Typography className={shellStyles.eyebrow} component="p">Primary research</Typography>
        <Typography component="h2" id="research-heading" tabIndex={-1} variant="h2">Research a game</Typography>
        <Typography component="p">
          Search provider-neutral matches and explicitly select one game, then generate its supported profile or bind a known Steam AppID when the selection includes an exact IGDB member.
        </Typography>
      </Card>
    </section>

    <GameResearchWorkspace
      active={destination === "research"}
      onDiagnosticsChange={handleGameResearchDiagnosticsChange}
      onUseManualResearch={useGameForManualResearch}
    />

    {savedWorkVisited ? <LazyWorkspaceBoundary
      active={destination === "saved-work"}
      boundaryId="saved-work"
      label="Saved work"
      onReturn={() => backToResearch(savedWorkOpener.current)}
      returnLabel="Back to research"
    >
      <SavedWorkEntry
        active={destination === "saved-work"}
        focusRequest={destinationFocusRequest}
        handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
        onBackToResearch={() => backToResearch(savedWorkOpener.current)}
        onNavigationAnnouncement={setNavigationAnnouncement}
        onRequestContextHandoff={requestContextHandoff}
        overviewRevision={savedWorkOverviewRevision}
      />
    </LazyWorkspaceBoundary> : null}

    {advancedVisited ? <LazyWorkspaceBoundary
      active={destination === "advanced"}
      boundaryId="advanced-tools"
      label="Advanced tools"
      onReturn={() => backToResearch(advancedOpener.current)}
      returnLabel="Back to research"
    >
      <AdvancedToolsEntry
        active={destination === "advanced"}
        diagnosticsSnapshot={gameResearchDiagnostics}
        focusRequest={destinationFocusRequest}
        handoffAppliedRevision={manualIntakeHandoffAppliedRevision}
        handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="A metadata save is in progress; Manual research handoff is temporarily unavailable."
        manualResearchGameScope={manualResearchGameScope}
        onBackToResearch={() => backToResearch(advancedOpener.current)}
        onManualIntakeHandoffApplied={acknowledgeManualIntakeHandoff}
        onNavigationAnnouncement={setNavigationAnnouncement}
        onRequestManualIntakeHandoff={requestManualIntakeHandoff}
        onSavedContextHandoffApplied={acknowledgeHandoff}
        onSelectTool={openAdvancedTool}
        onStateDescriptorChange={handleCustomStateDescriptor}
        pendingManualIntakeHandoff={pendingManualIntakeHandoff}
        pendingSavedContextHandoff={pendingHandoff}
        tool={advancedTool}
      />
    </LazyWorkspaceBoundary> : null}

    <p
      aria-live="polite"
      className={shellStyles.navigationStatus}
      data-state={navigationAnnouncement ? "populated" : "empty"}
      role="status"
    >{navigationAnnouncement}</p>
  </Container>;
}

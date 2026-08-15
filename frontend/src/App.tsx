import { useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Container from "@mui/material/Container";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";

import { getHealth, listExamples, runExample } from "./api";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { CustomAnalysisWorkspace } from "./CustomAnalysisWorkspace";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { ExactIgdbCompatibilityWorkspace } from "./ExactIgdbCompatibilityWorkspace";
import {
  GameIdentityDiagnostics,
  GameResearchWorkspace,
  type GameResearchDiagnosticsSnapshot
} from "./GameMatchTechnicalPreviewWorkspace";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type { ManualIntakeHandoffRequest } from "./manualIntake";
import type { ManualResearchGameScope } from "./manualResearchScope";
import { SavedWorkWorkspace } from "./SavedWorkWorkspace";
import { StatusChip } from "./components/StatusChip";
import { buildSavedProjectContextHandoff } from "./savedContextHandoff";
import shellStyles from "./styles/app-shell.module.css";

import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import dialogStyles from "./styles/shared/dialog.module.css";
import type {
  ApiEnvelope, CustomWorkspaceStateDescriptor, ExampleRunData, ExampleSummary,
  ExamplesData, HealthData, ManualIntakeFileHandoff, ProjectDetail,
  SavedProjectContextHandoff
} from "./types";

type BackendHealthStatus = "checking" | "available" | "unavailable";
type ExamplesCatalogueStatus = "idle" | "loading" | "ready" | "failed";
type ExampleRunStatus = "idle" | "running" | "completed" | "failed";
type AppDestination = "advanced" | "research" | "saved-work";
type AdvancedTool =
  | "custom-analysis"
  | "examples-and-demos"
  | "exact-igdb-compatibility"
  | "game-identity-diagnostics"
  | "manual-research"
  | "overview";
type DemoTool =
  | "analysis-examples"
  | "automatic-report-demo"
  | "overview";
type HandoffConfirmation =
  | { kind: "saved_context"; handoff: SavedProjectContextHandoff }
  | { kind: "manual_intake"; handoff: ManualIntakeFileHandoff };

function exampleRunStatusLabel(status: ExampleRunStatus): string {
  if (status === "running") return "Running";
  if (status === "completed") return "Completed";
  if (status === "failed") return "Failed";
  return "Ready to run";
}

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
function ExampleList({ examples, selectedExampleId, status, onRun }: {
  examples: ExampleSummary[]; selectedExampleId: string | null; status: ExampleRunStatus; onRun: (example: ExampleSummary) => void;
}) {
  return <Card aria-labelledby="examples-heading" className={cardStyles.panel} component="section">
    <div className={shellStyles.sectionHeading}>
      <Typography component="h2" id="examples-heading" tabIndex={-1} variant="h2">Analysis examples</Typography>
      <StatusChip label={String(examples.length)} tone="neutral" />
    </div>
    <div className={shellStyles.exampleList}>{examples.map((example) => <Card
      className={[
        cardStyles.panel,
        cardStyles.compact,
        shellStyles.exampleCard,
        selectedExampleId === example.id ? shellStyles.exampleCardSelected : ""
      ].join(" ")}
      component="article"
      key={example.id}
    >
      <div>
        <Typography component="h3" variant="h3">{example.label}</Typography>
        <Typography className={shellStyles.exampleDescription} component="p">{example.description}</Typography>
        <Typography className={shellStyles.servicePath} component="span">{example.service_path}</Typography>
      </div>
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={status === "running"}
        onClick={() => onRun(example)}
        type="button"
        variant="contained"
      >
        Run {example.label}
      </Button>
    </Card>)}</div>
  </Card>;
}
function ExampleResult({ catalogueStatus, runStatus, envelope, tab, setTab }: {
  catalogueStatus: ExamplesCatalogueStatus;
  runStatus: ExampleRunStatus;
  envelope: ApiEnvelope<ExampleRunData> | null;
  tab: ResultTab;
  setTab: (tab: ResultTab) => void;
}) {
  if (catalogueStatus === "loading" || runStatus === "running") {
    return <Card className={[cardStyles.panel, shellStyles.resultLoading].join(" ")} component="section">
      <Typography>{runStatus === "running" ? "Running example" : "Loading catalogue"}</Typography>
    </Card>;
  }
  if (envelope?.data) {
    const data = envelope.data;
    return <CompletedResultPanel activeTab={tab} data={data}
      errors={envelope.errors} identity={{ eyebrow: data.example.id, title: data.example.label,
        markdownFilename: `${data.example.id}-report.md`, jsonFilename: `${data.example.id}-export.json`, idPrefix: "example-result" }}
      onTabChange={setTab} warnings={envelope.warnings} />;
  }
  return <Card className={cardStyles.panel} component="section">
    <div className={shellStyles.emptyState}>
      <StatusChip
        label={catalogueStatus === "failed" ? "Catalogue unavailable" : exampleRunStatusLabel(runStatus)}
        tone={catalogueStatus === "failed" || runStatus === "failed" ? "error" : "neutral"}
      />
    </div>
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Example run messages" warnings={envelope?.warnings ?? []} />
  </Card>;
}

export default function App() {
  const [destination, setDestination] = useState<AppDestination>("research");
  const [advancedTool, setAdvancedTool] = useState<AdvancedTool>("overview");
  const [demoTool, setDemoTool] = useState<DemoTool>("overview");
  const [manualResearchVisited, setManualResearchVisited] = useState(false);
  const [savedWorkOverviewRevision, setSavedWorkOverviewRevision] = useState(0);
  const [navigationAnnouncement, setNavigationAnnouncement] = useState("Research a game is open.");
  const [focusRevision, setFocusRevision] = useState(0);
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [examplesCatalogueStatus, setExamplesCatalogueStatus] = useState<ExamplesCatalogueStatus>("idle");
  const [exampleRunStatus, setExampleRunStatus] = useState<ExampleRunStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [gameResearchDiagnostics, setGameResearchDiagnostics] =
    useState<GameResearchDiagnosticsSnapshot | null>(null);
  const [manualResearchGameScope, setManualResearchGameScope] =
    useState<ManualResearchGameScope | null>(null);
  const [exampleTab, setExampleTab] = useState<ResultTab>("review");
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
  const [manualIntakeHandoffAppliedRevision, setManualIntakeHandoffAppliedRevision] = useState(0);
  const [handoffConfirmation, setHandoffConfirmation] = useState<HandoffConfirmation | null>(null);
  const [customState, setCustomState] = useState<CustomWorkspaceStateDescriptor>({ hasContent: false, busy: false, saveBlocking: false });
  const nextHandoffId = useRef(0);
  const nextManualResearchScopeRevision = useRef(0);
  const lastManualResearchSourceRevision = useRef<string | null>(null);
  const handoffRequestFocus = useRef<HTMLElement | null>(null);
  const confirmReplacementButton = useRef<HTMLButtonElement>(null);
  const examplesLoadStarted = useRef(false);
  const savedWorkOpener = useRef<HTMLButtonElement>(null);
  const advancedOpener = useRef<HTMLButtonElement>(null);
  const advancedToolOpener = useRef<HTMLElement | null>(null);
  const demoToolOpener = useRef<HTMLElement | null>(null);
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

  useEffect(() => {
    if (
      destination !== "advanced" ||
      advancedTool !== "examples-and-demos" ||
      demoTool !== "analysis-examples" ||
      examplesLoadStarted.current
    ) return;
    examplesLoadStarted.current = true;
    setExamplesCatalogueStatus("loading");
    async function loadCatalogue() {
      const catalogue = await listExamples();
      setExamplesEnvelope(catalogue);
      setExamplesCatalogueStatus(catalogue.data ? "ready" : "failed");
    }
    void loadCatalogue();
  }, [advancedTool, demoTool, destination]);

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

  async function handleRun(example: ExampleSummary) {
    setSelectedExampleId(example.id); setRunEnvelope(null); setExampleTab("review"); setExampleRunStatus("running");
    const envelope = await runExample(example.id);
    setRunEnvelope(envelope); setExampleRunStatus(envelope.data ? "completed" : "failed");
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

  function openAdvancedTools(): void {
    setDestination("advanced");
    setAdvancedTool("overview");
    setDemoTool("overview");
    setNavigationAnnouncement("Advanced tools opened. Choose one secondary workflow.");
    scheduleNavigationFocus(null, "advanced-tools-heading");
  }
  function openSavedWork(): void {
    setDestination("saved-work");
    setSavedWorkOverviewRevision((current) => current + 1);
    setNavigationAnnouncement("Saved work opened. Choose one retained-work category.");
  }
  function backToResearch(opener: HTMLElement | null): void {
    setDestination("research");
    setNavigationAnnouncement("Research a game is open. Current workspace state was preserved.");
    scheduleNavigationFocus(opener, "research-heading");
  }
  function openAdvancedTool(tool: Exclude<AdvancedTool, "overview">, opener?: HTMLElement): void {
    advancedToolOpener.current = opener ?? null;
    setDestination("advanced");
    setAdvancedTool(tool);
    setDemoTool("overview");
    if (tool === "manual-research") setManualResearchVisited(true);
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
    scheduleNavigationFocus(null, focusTargets[tool]);
  }
  function backToAdvancedTools(): void {
    setAdvancedTool("overview");
    setDemoTool("overview");
    setNavigationAnnouncement("Advanced tools overview opened. Current tool state was preserved.");
    scheduleNavigationFocus(
      advancedToolOpener.current,
      "advanced-tools-heading"
    );
  }
  function openDemo(tool: Exclude<DemoTool, "overview">, opener: HTMLElement): void {
    demoToolOpener.current = opener;
    setDemoTool(tool);
    setNavigationAnnouncement(
      tool === "analysis-examples"
        ? "Analysis examples opened."
        : "Automatic report technical demo opened."
    );
    scheduleNavigationFocus(
      null,
      tool === "analysis-examples"
        ? "examples-heading"
        : "automatic-report-demo-heading"
    );
  }
  function backToExamplesAndDemos(): void {
    setDemoTool("overview");
    setNavigationAnnouncement("Examples and technical demos opened.");
    scheduleNavigationFocus(
      demoToolOpener.current,
      "examples-demos-heading"
    );
  }
  const examples = examplesEnvelope?.data?.examples ?? [];
  const manualSurface = destination === "advanced" && advancedTool === "manual-research"
      ? "advanced"
      : "hidden";
  const automaticReportSurface = destination === "advanced" && advancedTool === "examples-and-demos" && demoTool === "automatic-report-demo"
      ? "examples"
      : "hidden";
  const advancedToolOpen = destination === "advanced" && advancedTool !== "overview";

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

    <section
      aria-labelledby="advanced-tools-heading"
      className={shellStyles.advancedOverview}
      hidden={destination !== "advanced" || advancedTool !== "overview"}
      id="advanced-tools-overview"
    >
      <div className={shellStyles.advancedHeading}>
        <div>
          <Typography className={shellStyles.eyebrow} component="p">Secondary workflows</Typography>
          <Typography component="h2" id="advanced-tools-heading" tabIndex={-1} variant="h2">Advanced tools</Typography>
          <Typography component="p">Open a focused workflow without changing the current research selection or report.</Typography>
        </div>
        <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={() => backToResearch(advancedOpener.current)} type="button">
          Back to research
        </Button>
      </div>
      <div className={shellStyles.toolGrid}>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Game identity diagnostics</Typography>
          <Typography component="p">Inspect the current ordinary aggregate request, provider records, matches, capability codes, and selection without sending requests or changing state.</Typography>
          <Button id="advanced-tool-game-identity-diagnostics" onClick={(event) => openAdvancedTool("game-identity-diagnostics", event.currentTarget)} type="button">Open Game identity diagnostics</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Exact-ID IGDB compatibility</Typography>
          <Typography component="p">Use the retained provider-specific exact-ID resolver and G4 profile path without changing ordinary research state.</Typography>
          <Button id="advanced-tool-exact-igdb-compatibility" onClick={(event) => openAdvancedTool("exact-igdb-compatibility", event.currentTarget)} type="button">Open Exact-ID IGDB compatibility</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Manual research</Typography>
          <Typography component="p">Add and review analyst-supplied competitor or player-feedback material for the existing Custom Analysis workflow. It does not refine the automatic profile report.</Typography>
          <Button id="advanced-tool-manual-research" onClick={(event) => openAdvancedTool("manual-research", event.currentTarget)} type="button">Open Manual research</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Custom analysis</Typography>
          <Typography component="p">Run the existing fresh-file competitor and player-feedback analysis workflow.</Typography>
          <Button id="advanced-tool-custom-analysis" onClick={(event) => openAdvancedTool("custom-analysis", event.currentTarget)} type="button">Open Custom analysis</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Examples and technical demos</Typography>
          <Typography component="p">Open checked-in analysis examples or the synthetic automatic-report foundation.</Typography>
          <Button id="advanced-tool-examples-and-demos" onClick={(event) => openAdvancedTool("examples-and-demos", event.currentTarget)} type="button">Open Examples and technical demos</Button>
        </Card>
      </div>
    </section>

    <nav aria-label="Advanced tool navigation" className={shellStyles.navigationActions} hidden={!advancedToolOpen}>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToAdvancedTools} type="button">
        Back to Advanced tools
      </Button>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={() => backToResearch(advancedOpener.current)} type="button">
        Back to research
      </Button>
    </nav>

    <GameResearchWorkspace
      active={destination === "research"}
      onDiagnosticsChange={handleGameResearchDiagnosticsChange}
      onUseManualResearch={useGameForManualResearch}
    />

    <SavedWorkWorkspace
      active={destination === "saved-work"}
      handoffDisabled={customState.saveBlocking}
      handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
      onBackToResearch={() => backToResearch(savedWorkOpener.current)}
      onNavigationAnnouncement={setNavigationAnnouncement}
      onRequestContextHandoff={requestContextHandoff}
      overviewRevision={savedWorkOverviewRevision}
    />

    <GameIdentityDiagnostics
      active={destination === "advanced" && advancedTool === "game-identity-diagnostics"}
      snapshot={gameResearchDiagnostics}
    />

    <ExactIgdbCompatibilityWorkspace
      active={destination === "advanced" && advancedTool === "exact-igdb-compatibility"}
    />

    <ManualIntakeWorkspace
      draftDiscoveryEnabled={manualResearchVisited}
      handoffAppliedRevision={manualIntakeHandoffAppliedRevision}
      handoffDisabled={customState.saveBlocking}
      handoffDisabledReason="A metadata save is in progress; Manual research handoff is temporarily unavailable."
      manualResearchGameScope={manualResearchGameScope}
      onRequestHandoff={requestManualIntakeHandoff}
      surface={manualSurface}
    />

    <AutomaticResearchReportWorkspace
      surface={automaticReportSurface}
    />

    <section aria-labelledby="custom-form-heading" hidden={destination !== "advanced" || advancedTool !== "custom-analysis"}>
      <CustomAnalysisWorkspace manualIntakeHandoff={pendingManualIntakeHandoff} onHandoffApplied={acknowledgeHandoff}
        onManualIntakeHandoffApplied={acknowledgeManualIntakeHandoff} onStateDescriptorChange={handleCustomStateDescriptor}
        savedContextHandoff={pendingHandoff} />
    </section>

    <section
      aria-labelledby="examples-demos-heading"
      className={shellStyles.demoOverview}
      hidden={destination !== "advanced" || advancedTool !== "examples-and-demos" || demoTool !== "overview"}
    >
      <Typography component="h2" id="examples-demos-heading" tabIndex={-1} variant="h2">Examples and technical demos</Typography>
      <Typography component="p">Choose one checked-in proof. Opening this overview runs nothing and loads no catalogue.</Typography>
      <div className={shellStyles.demoActions}>
        <Button id="demo-tool-analysis-examples" onClick={(event) => openDemo("analysis-examples", event.currentTarget)} type="button">
          Analysis examples
        </Button>
        <Button id="demo-tool-automatic-report-demo" onClick={(event) => openDemo("automatic-report-demo", event.currentTarget)} type="button">
          Automatic report technical demo
        </Button>
      </div>
    </section>

    <nav
      aria-label="Examples and technical demos navigation"
      className={shellStyles.navigationActions}
      hidden={destination !== "advanced" || advancedTool !== "examples-and-demos" || demoTool === "overview"}
    >
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToExamplesAndDemos} type="button">
        Back to Examples and technical demos
      </Button>
    </nav>

    <section
      aria-labelledby="examples-heading"
      hidden={destination !== "advanced" || advancedTool !== "examples-and-demos" || demoTool !== "analysis-examples"}
    >
      <div className={shellStyles.layout}><aside className={shellStyles.sidebar}>
        <ExampleList examples={examples} onRun={(example) => void handleRun(example)} selectedExampleId={selectedExampleId} status={exampleRunStatus} />
        <EnvelopeMessages errors={examplesEnvelope?.errors ?? []} label="Examples catalogue messages" warnings={examplesEnvelope?.warnings ?? []} />
      </aside><ExampleResult catalogueStatus={examplesCatalogueStatus} envelope={runEnvelope} runStatus={exampleRunStatus}
        setTab={setExampleTab} tab={exampleTab} /></div>
    </section>

    <p
      aria-live="polite"
      className={shellStyles.navigationStatus}
      data-state={navigationAnnouncement ? "populated" : "empty"}
      role="status"
    >{navigationAnnouncement}</p>
  </Container>;
}

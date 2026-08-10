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
import type {
  SelectedAutomaticReportResearchObject,
  SelectedIgdbSteamAutomaticReportResearchObject
} from "./automaticResearchReport";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { CustomAnalysisWorkspace } from "./CustomAnalysisWorkspace";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { GameMatchTechnicalPreviewWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type { ManualIntakeHandoffRequest } from "./manualIntake";
import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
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
type AppDestination = "advanced" | "research";
type AdvancedTool =
  | "custom-analysis"
  | "examples-and-demos"
  | "manual-research"
  | "overview"
  | "saved-analysis-records";
type DemoTool =
  | "analysis-examples"
  | "automatic-report-demo"
  | "game-match-preview"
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
  const [projectsVisited, setProjectsVisited] = useState(false);
  const [navigationAnnouncement, setNavigationAnnouncement] = useState("Research a game is open.");
  const [focusRevision, setFocusRevision] = useState(0);
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [examplesCatalogueStatus, setExamplesCatalogueStatus] = useState<ExamplesCatalogueStatus>("idle");
  const [exampleRunStatus, setExampleRunStatus] = useState<ExampleRunStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [selectedAutomaticReportResearchObject, setSelectedAutomaticReportResearchObject] =
    useState<SelectedAutomaticReportResearchObject | null>(null);
  const [selectedIgdbSteamResearchObject, setSelectedIgdbSteamResearchObject] =
    useState<SelectedIgdbSteamAutomaticReportResearchObject | null>(null);
  const [exampleTab, setExampleTab] = useState<ResultTab>("review");
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
  const [manualIntakeHandoffAppliedRevision, setManualIntakeHandoffAppliedRevision] = useState(0);
  const [handoffConfirmation, setHandoffConfirmation] = useState<HandoffConfirmation | null>(null);
  const [customState, setCustomState] = useState<CustomWorkspaceStateDescriptor>({ hasContent: false, busy: false, saveBlocking: false });
  const nextHandoffId = useRef(0);
  const nextCompositeResearchRevision = useRef(0);
  const selectedAutomaticReportResearchObjectRef =
    useRef<SelectedAutomaticReportResearchObject | null>(null);
  const handoffRequestFocus = useRef<HTMLElement | null>(null);
  const confirmReplacementButton = useRef<HTMLButtonElement>(null);
  const examplesLoadStarted = useRef(false);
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
  const handleSelectedAutomaticReportResearchObjectChange = useCallback((
    next: SelectedAutomaticReportResearchObject | null
  ) => {
    const current = selectedAutomaticReportResearchObjectRef.current;
    const sameSelection = current?.sourceGameId === next?.sourceGameId &&
      current?.title === next?.title &&
      current?.selectionRevision === next?.selectionRevision;
    selectedAutomaticReportResearchObjectRef.current = next;
    setSelectedAutomaticReportResearchObject(next);
    if (!sameSelection) {
      nextCompositeResearchRevision.current = Math.max(
        nextCompositeResearchRevision.current + 1,
        next?.selectionRevision ?? 0
      );
      setSelectedIgdbSteamResearchObject(null);
    }
  }, []);
  const confirmSteamBinding = useCallback((steamAppId: number, steamExpectedTitle: string) => {
    const selected = selectedAutomaticReportResearchObjectRef.current;
    if (!selected) return;
    nextCompositeResearchRevision.current = Math.max(
      nextCompositeResearchRevision.current + 1,
      selected.selectionRevision
    );
    setSelectedIgdbSteamResearchObject({
      igdbId: selected.sourceGameId,
      selectedTitle: selected.title,
      steamAppId,
      steamExpectedTitle,
      researchObjectRevision: nextCompositeResearchRevision.current
    });
  }, []);
  const clearSteamBinding = useCallback(() => {
    nextCompositeResearchRevision.current += 1;
    setSelectedIgdbSteamResearchObject(null);
  }, []);
  const handleAutomaticReportRunStart = useCallback(() => {
    setNavigationAnnouncement("");
  }, []);

  const acknowledgeHandoff = useCallback((handoffId: number) => {
    setPendingHandoff((current) => current?.handoffId === handoffId ? null : current);
  }, []);
  const acknowledgeManualIntakeHandoff = useCallback((handoffId: number) => {
    setPendingManualIntakeHandoff((current) => current?.handoffId === handoffId ? null : current);
    handleSelectedAutomaticReportResearchObjectChange(null);
    setManualIntakeHandoffAppliedRevision((current) => current + 1);
  }, [handleSelectedAutomaticReportResearchObjectChange]);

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
  function backToResearch(): void {
    setDestination("research");
    setNavigationAnnouncement("Research a game is open. Current workspace state was preserved.");
    scheduleNavigationFocus(advancedOpener.current, "research-heading");
  }
  function openAdvancedTool(tool: Exclude<AdvancedTool, "overview">, opener?: HTMLElement): void {
    advancedToolOpener.current = opener ?? null;
    setDestination("advanced");
    setAdvancedTool(tool);
    setDemoTool("overview");
    if (tool === "manual-research") setManualResearchVisited(true);
    if (tool === "saved-analysis-records") setProjectsVisited(true);
    const focusTargets: Record<Exclude<AdvancedTool, "overview">, string> = {
      "manual-research": "manual-intake-heading",
      "custom-analysis": "custom-form-heading",
      "saved-analysis-records": "project-list-heading",
      "examples-and-demos": "examples-demos-heading"
    };
    const labels: Record<Exclude<AdvancedTool, "overview">, string> = {
      "manual-research": "Manual research",
      "custom-analysis": "Custom analysis",
      "saved-analysis-records": "Saved analysis records",
      "examples-and-demos": "Examples and technical demos"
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
        : tool === "automatic-report-demo"
          ? "Automatic report technical demo opened."
          : "Game match technical preview opened."
    );
    scheduleNavigationFocus(
      null,
      tool === "analysis-examples"
        ? "examples-heading"
        : tool === "automatic-report-demo"
          ? "automatic-report-demo-heading"
          : "game-match-technical-preview-heading"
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
  function continueToProfileReport(): void {
    setNavigationAnnouncement("Profile report scope opened. Generation was not started.");
    scheduleNavigationFocus(null, "automatic-report-scope-heading", true);
  }
  function continueToManualResearch(): void {
    openAdvancedTool("manual-research");
  }

  const examples = examplesEnvelope?.data?.examples ?? [];
  const manualSurface = destination === "research"
    ? "primary"
    : destination === "advanced" && advancedTool === "manual-research"
      ? "advanced"
      : "hidden";
  const automaticReportSurface = destination === "research"
    ? "selected"
    : destination === "advanced" && advancedTool === "examples-and-demos" && demoTool === "automatic-report-demo"
      ? "examples"
      : "hidden";
  const advancedToolOpen = destination === "advanced" && advancedTool !== "overview";

  return <Container className={shellStyles.appShell} component="main" maxWidth={false}>
    <header className={shellStyles.header}>
      <div className={shellStyles.headerLead}>
        <Typography className={shellStyles.title} component="h1" variant="h1">Game Market Intelligence</Typography>
        <Typography className={shellStyles.slogan} component="p">Research one game through a traceable, current-response path.</Typography>
        <Typography className={shellStyles.trustLine} component="p">Confirm the game, then generate the one-source profile or bind Steam to generate a Steam-backed report that attempts bounded recent English and Simplified Chinese player-feedback samples.</Typography>
      </div>
      <div className={shellStyles.headerActions}>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          id="advanced-tools-button"
          onClick={openAdvancedTools}
          ref={advancedOpener}
          type="button"
        >Advanced tools</Button>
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
          Search and explicitly confirm an IGDB game, then generate the existing one-source profile or bind a known Steam AppID for a limited current-response report.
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
        <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToResearch} type="button">
          Back to research
        </Button>
      </div>
      <div className={shellStyles.toolGrid}>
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
          <Typography component="h3" variant="h3">Saved analysis records</Typography>
          <Typography component="p">Review existing Custom Analysis metadata and separately saved decision context. This is not automatic-report history.</Typography>
          <Button id="advanced-tool-saved-analysis-records" onClick={(event) => openAdvancedTool("saved-analysis-records", event.currentTarget)} type="button">Open Saved analysis records</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Examples and technical demos</Typography>
          <Typography component="p">Open checked-in examples, the synthetic automatic-report foundation, or the isolated provider-neutral match preview.</Typography>
          <Button id="advanced-tool-examples-and-demos" onClick={(event) => openAdvancedTool("examples-and-demos", event.currentTarget)} type="button">Open Examples and technical demos</Button>
        </Card>
      </div>
    </section>

    <nav aria-label="Advanced tool navigation" className={shellStyles.navigationActions} hidden={!advancedToolOpen}>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToAdvancedTools} type="button">
        Back to Advanced tools
      </Button>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToResearch} type="button">
        Back to research
      </Button>
    </nav>

    <ManualIntakeWorkspace
      active={destination === "research"}
      draftDiscoveryEnabled={manualResearchVisited}
      handoffAppliedRevision={manualIntakeHandoffAppliedRevision}
      handoffDisabled={customState.saveBlocking}
      handoffDisabledReason="A metadata save is in progress; Manual research handoff is temporarily unavailable."
      onOpenAutomaticReport={continueToProfileReport}
      onOpenManualResearch={continueToManualResearch}
      onRequestHandoff={requestManualIntakeHandoff}
      onSelectedAutomaticReportResearchObjectChange={handleSelectedAutomaticReportResearchObjectChange}
      selectedAutomaticReportResearchObject={selectedAutomaticReportResearchObject}
      surface={manualSurface}
    />

    <AutomaticResearchReportWorkspace
      onClearSteamBinding={clearSteamBinding}
      onConfirmSteamBinding={confirmSteamBinding}
      onReportRunStart={handleAutomaticReportRunStart}
      selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
      selectedResearchObject={selectedAutomaticReportResearchObject}
      surface={automaticReportSurface}
    />

    <GameMatchTechnicalPreviewWorkspace
      active={destination === "advanced" &&
        advancedTool === "examples-and-demos" && demoTool === "game-match-preview"}
    />

    <section aria-labelledby="custom-form-heading" hidden={destination !== "advanced" || advancedTool !== "custom-analysis"}>
      <CustomAnalysisWorkspace manualIntakeHandoff={pendingManualIntakeHandoff} onHandoffApplied={acknowledgeHandoff}
        onManualIntakeHandoffApplied={acknowledgeManualIntakeHandoff} onStateDescriptorChange={handleCustomStateDescriptor}
        savedContextHandoff={pendingHandoff} />
    </section>

    <section aria-labelledby="project-list-heading" hidden={destination !== "advanced" || advancedTool !== "saved-analysis-records"}>
      {projectsVisited ? <ProjectRecordsWorkspace handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
        onRequestContextHandoff={requestContextHandoff} /> : null}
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
        <Button id="demo-tool-game-match-preview" onClick={(event) => openDemo("game-match-preview", event.currentTarget)} type="button">
          Game match technical preview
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

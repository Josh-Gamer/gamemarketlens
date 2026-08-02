import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import Box from "@mui/material/Box";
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
import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { CustomAnalysisWorkspace } from "./CustomAnalysisWorkspace";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type { ManualIntakeHandoffRequest } from "./manualIntake";
import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
import { StatusChip } from "./components/StatusChip";
import { buildSavedProjectContextHandoff } from "./savedContextHandoff";
import shellStyles from "./styles/app-shell.module.css";
import navigationStyles from "./styles/navigation.module.css";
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
type AppMode = "examples" | "custom" | "manual" | "projects" | "report";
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
      <Typography component="h2" id="examples-heading" variant="h2">Examples</Typography>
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
  const [mode, setMode] = useState<AppMode>("manual");
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [examplesCatalogueStatus, setExamplesCatalogueStatus] = useState<ExamplesCatalogueStatus>("idle");
  const [exampleRunStatus, setExampleRunStatus] = useState<ExampleRunStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [selectedAutomaticReportResearchObject, setSelectedAutomaticReportResearchObject] =
    useState<SelectedAutomaticReportResearchObject | null>(null);
  const [exampleTab, setExampleTab] = useState<ResultTab>("review");
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
  const [manualIntakeHandoffAppliedRevision, setManualIntakeHandoffAppliedRevision] = useState(0);
  const [handoffConfirmation, setHandoffConfirmation] = useState<HandoffConfirmation | null>(null);
  const [customState, setCustomState] = useState<CustomWorkspaceStateDescriptor>({ hasContent: false, busy: false, saveBlocking: false });
  const nextHandoffId = useRef(0);
  const handoffRequestFocus = useRef<HTMLElement | null>(null);
  const confirmReplacementButton = useRef<HTMLButtonElement>(null);
  const examplesLoadStarted = useRef(false);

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
    if (mode !== "examples" || examplesLoadStarted.current) return;
    examplesLoadStarted.current = true;
    setExamplesCatalogueStatus("loading");
    async function loadCatalogue() {
      const catalogue = await listExamples();
      setExamplesEnvelope(catalogue);
      setExamplesCatalogueStatus(catalogue.data ? "ready" : "failed");
    }
    void loadCatalogue();
  }, [mode]);

  const handleCustomStateDescriptor = useCallback((descriptor: CustomWorkspaceStateDescriptor) => {
    setCustomState((current) => current.hasContent === descriptor.hasContent && current.busy === descriptor.busy &&
      current.saveBlocking === descriptor.saveBlocking ? current : descriptor);
  }, []);
  const acknowledgeHandoff = useCallback((handoffId: number) => {
    setPendingHandoff((current) => current?.handoffId === handoffId ? null : current);
  }, []);
  const acknowledgeManualIntakeHandoff = useCallback((handoffId: number) => {
    setPendingManualIntakeHandoff((current) => current?.handoffId === handoffId ? null : current);
    setSelectedAutomaticReportResearchObject(null);
    setManualIntakeHandoffAppliedRevision((current) => current + 1);
  }, []);

  useEffect(() => {
    if (handoffConfirmation) confirmReplacementButton.current?.focus();
  }, [handoffConfirmation]);

  function rememberHandoffFocus(fallbackId: string): void {
    handoffRequestFocus.current = document.activeElement instanceof HTMLElement && document.activeElement !== document.body
      ? document.activeElement : document.getElementById(fallbackId);
  }
  function requestContextHandoff(project: ProjectDetail): void {
    if (customState.saveBlocking) return;
    rememberHandoffFocus("project-context-handoff-trigger");
    const handoff = buildSavedProjectContextHandoff(project, ++nextHandoffId.current);
    if (customState.hasContent) setHandoffConfirmation({ kind: "saved_context", handoff });
    else { setPendingHandoff(handoff); setMode("custom"); }
  }
  function requestManualIntakeHandoff(request: ManualIntakeHandoffRequest): void {
    if (customState.saveBlocking) return;
    rememberHandoffFocus("manual-intake-handoff-trigger");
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
    else { setPendingManualIntakeHandoff(handoff); setMode("custom"); }
  }
  function cancelHandoff(): void {
    const focusTarget = handoffRequestFocus.current;
    setHandoffConfirmation(null);
    queueMicrotask(() => { if (focusTarget?.isConnected) focusTarget.focus(); });
  }
  function confirmHandoff(): void {
    if (!handoffConfirmation || customState.saveBlocking) return;
    if (handoffConfirmation.kind === "saved_context") setPendingHandoff(handoffConfirmation.handoff);
    else setPendingManualIntakeHandoff(handoffConfirmation.handoff);
    setHandoffConfirmation(null); setMode("custom"); handoffRequestFocus.current = null;
  }

  async function handleRun(example: ExampleSummary) {
    setSelectedExampleId(example.id); setRunEnvelope(null); setExampleTab("review"); setExampleRunStatus("running");
    const envelope = await runExample(example.id);
    setRunEnvelope(envelope); setExampleRunStatus(envelope.data ? "completed" : "failed");
  }
  function modeKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight" && event.key !== "Home" && event.key !== "End") return;
    event.preventDefault();
    const modes: AppMode[] = ["manual", "report", "custom", "projects", "examples"];
    const currentIndex = modes.indexOf(mode);
    let next: AppMode;
    if (event.key === "Home") next = modes[0];
    else if (event.key === "End") next = modes[modes.length - 1];
    else {
      const offset = event.key === "ArrowRight" ? 1 : -1;
      next = modes[(currentIndex + offset + modes.length) % modes.length];
    }
    setMode(next); document.getElementById(`mode-${next}`)?.focus();
  }
  const examples = examplesEnvelope?.data?.examples ?? [];
  return <Container className={shellStyles.appShell} component="main" maxWidth={false}>
    <header className={shellStyles.header}>
      <div className={shellStyles.headerLead}>
        <Typography className={shellStyles.title} component="h1" variant="h1">Game Market Intelligence</Typography>
        <Typography className={shellStyles.slogan} component="p">Start with a game. Build an evidence-backed brief.</Typography>
        <Typography className={shellStyles.trustLine} component="p">Confirm the title first. Nothing becomes evidence without review.</Typography>
      </div>
      <BackendHealthSummary healthEnvelope={healthEnvelope} status={backendHealthStatus} />
    </header>
    <Box aria-label="Workspace navigation" className={navigationStyles.navigation} component="nav">
      <div aria-label="Analysis modes" className={navigationStyles.tabList} role="tablist">
        {(["manual", "report", "custom", "projects", "examples"] as AppMode[]).map((item) => <Button
          aria-controls={`mode-panel-${item}`}
          aria-selected={mode === item}
          className={[
            navigationStyles.tabButton,
            mode === item ? navigationStyles.active : ""
          ].join(" ")}
          id={`mode-${item}`}
          key={item}
          onClick={() => setMode(item)}
          onKeyDown={modeKeyDown}
          role="tab"
          tabIndex={mode === item ? 0 : -1}
          type="button"
        >
          {item === "manual" ? "Research Workspace" : item === "report" ? "Automatic Report" : item === "custom" ? "Custom Analysis" : item === "projects" ? "Project Records" : "Examples"}
        </Button>)}
      </div>
    </Box>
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
    <section aria-labelledby="mode-manual" hidden={mode !== "manual"} id="mode-panel-manual" role="tabpanel">
      <ManualIntakeWorkspace active={mode === "manual"}
        handoffAppliedRevision={manualIntakeHandoffAppliedRevision}
        handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="A metadata save is in progress; Manual Intake handoff is temporarily unavailable."
        onExploreExamples={() => setMode("examples")}
        onOpenAutomaticReport={() => setMode("report")}
        onRequestHandoff={requestManualIntakeHandoff}
        onSelectedAutomaticReportResearchObjectChange={
          setSelectedAutomaticReportResearchObject
        }
        selectedAutomaticReportResearchObject={selectedAutomaticReportResearchObject} />
    </section>
    <section aria-labelledby="mode-report" hidden={mode !== "report"} id="mode-panel-report" role="tabpanel">
      <AutomaticResearchReportWorkspace
        active={mode === "report"}
        selectedResearchObject={selectedAutomaticReportResearchObject}
      />
    </section>
    <section aria-labelledby="mode-custom" hidden={mode !== "custom"} id="mode-panel-custom" role="tabpanel">
      <CustomAnalysisWorkspace manualIntakeHandoff={pendingManualIntakeHandoff} onHandoffApplied={acknowledgeHandoff}
        onManualIntakeHandoffApplied={acknowledgeManualIntakeHandoff} onStateDescriptorChange={handleCustomStateDescriptor}
        savedContextHandoff={pendingHandoff} />
    </section>
    <section aria-labelledby="mode-projects" hidden={mode !== "projects"} id="mode-panel-projects" role="tabpanel">
      {mode === "projects" ? <ProjectRecordsWorkspace handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
        onRequestContextHandoff={requestContextHandoff} /> : null}
    </section>
    <section aria-labelledby="mode-examples" hidden={mode !== "examples"} id="mode-panel-examples" role="tabpanel">
      <div className={shellStyles.layout}><aside className={shellStyles.sidebar}>
        <ExampleList examples={examples} onRun={(example) => void handleRun(example)} selectedExampleId={selectedExampleId} status={exampleRunStatus} />
        <EnvelopeMessages errors={examplesEnvelope?.errors ?? []} label="Examples catalogue messages" warnings={examplesEnvelope?.warnings ?? []} />
      </aside><ExampleResult catalogueStatus={examplesCatalogueStatus} envelope={runEnvelope} runStatus={exampleRunStatus}
        setTab={setExampleTab} tab={exampleTab} /></div>
    </section>
  </Container>;
}

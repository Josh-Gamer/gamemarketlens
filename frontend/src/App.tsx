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

type ViewStatus = "idle" | "loading_catalogue" | "ready" | "running" | "completed" | "failed";
type AppMode = "examples" | "custom" | "manual" | "projects";
type HandoffConfirmation =
  | { kind: "saved_context"; handoff: SavedProjectContextHandoff }
  | { kind: "manual_intake"; handoff: ManualIntakeFileHandoff };
function statusLabel(status: ViewStatus): string {
  if (status === "loading_catalogue") return "Loading catalogue";
  if (status === "ready") return "Ready";
  if (status === "running") return "Running";
  if (status === "completed") return "Completed";
  if (status === "failed") return "Failed";
  return "Idle";
}
function HealthPanel({ healthEnvelope }: { healthEnvelope: ApiEnvelope<HealthData> | null }) {
  const health = healthEnvelope?.data;
  return <Card
    aria-labelledby="health-heading"
    className={[cardStyles.panel, shellStyles.health].join(" ")}
    component="section"
  >
    <div className={shellStyles.sectionHeading}>
      <Typography component="h2" id="health-heading" variant="h2">Backend</Typography>
      <StatusChip
        label={health?.status ? `Backend ${health.status}` : "Backend unavailable"}
        tone={health?.status === "ok" ? "success" : "neutral"}
      />
    </div>
    {health ? <dl className={shellStyles.metaList}>
      <div className={shellStyles.metaItem}><dt>Runtime</dt><dd>{health.runtime}</dd></div>
      <div className={shellStyles.metaItem}><dt>Capabilities</dt><dd>{health.capabilities.join(", ")}</dd></div>
    </dl> : null}
    <EnvelopeMessages errors={healthEnvelope?.errors ?? []} label="Backend health messages" warnings={healthEnvelope?.warnings ?? []} />
  </Card>;
}
function ExampleList({ examples, selectedExampleId, status, onRun }: {
  examples: ExampleSummary[]; selectedExampleId: string | null; status: ViewStatus; onRun: (example: ExampleSummary) => void;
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
function ExampleResult({ status, envelope, tab, setTab }: {
  status: ViewStatus; envelope: ApiEnvelope<ExampleRunData> | null; tab: ResultTab; setTab: (tab: ResultTab) => void;
}) {
  if (status === "loading_catalogue" || status === "running") {
    return <Card className={[cardStyles.panel, shellStyles.resultLoading].join(" ")} component="section">
      <Typography>{status === "running" ? "Running example" : "Loading catalogue"}</Typography>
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
      <StatusChip label={statusLabel(status)} tone={status === "failed" ? "error" : "neutral"} />
    </div>
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Example run messages" warnings={envelope?.warnings ?? []} />
  </Card>;
}

export default function App() {
  const [mode, setMode] = useState<AppMode>("examples");
  const [status, setStatus] = useState<ViewStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [exampleTab, setExampleTab] = useState<ResultTab>("review");
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
  const [manualIntakeHandoffAppliedRevision, setManualIntakeHandoffAppliedRevision] = useState(0);
  const [handoffConfirmation, setHandoffConfirmation] = useState<HandoffConfirmation | null>(null);
  const [customState, setCustomState] = useState<CustomWorkspaceStateDescriptor>({ hasContent: false, busy: false, saveBlocking: false });
  const nextHandoffId = useRef(0);
  const handoffRequestFocus = useRef<HTMLElement | null>(null);
  const confirmReplacementButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let current = true;
    async function load() {
      setStatus("loading_catalogue");
      const [health, catalogue] = await Promise.all([getHealth(), listExamples()]);
      if (!current) return;
      setHealthEnvelope(health); setExamplesEnvelope(catalogue); setStatus(catalogue.data ? "ready" : "failed");
    }
    void load(); return () => { current = false; };
  }, []);

  const handleCustomStateDescriptor = useCallback((descriptor: CustomWorkspaceStateDescriptor) => {
    setCustomState((current) => current.hasContent === descriptor.hasContent && current.busy === descriptor.busy &&
      current.saveBlocking === descriptor.saveBlocking ? current : descriptor);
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
    setSelectedExampleId(example.id); setRunEnvelope(null); setExampleTab("review"); setStatus("running");
    const envelope = await runExample(example.id);
    setRunEnvelope(envelope); setStatus(envelope.data ? "completed" : "failed");
  }
  function modeKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight" && event.key !== "Home" && event.key !== "End") return;
    event.preventDefault();
    const modes: AppMode[] = ["examples", "custom", "manual", "projects"];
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
        <Typography className={shellStyles.eyebrow} component="p">Local analysis workspace</Typography>
        <Typography className={shellStyles.title} component="h1" variant="h1">Game Market Intelligence</Typography>
      </div>
      <StatusChip label={statusLabel(status)} tone={status === "failed" ? "error" : "success"} />
    </header>
    <Box aria-label="Workspace navigation" className={navigationStyles.navigation} component="nav">
      <div aria-label="Analysis modes" className={navigationStyles.tabList} role="tablist">
        {(["examples", "custom", "manual", "projects"] as AppMode[]).map((item) => <Button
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
          {item === "examples" ? "Examples" : item === "custom" ? "Custom Analysis" : item === "manual" ? "Manual Intake" : "Project Records"}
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
    <HealthPanel healthEnvelope={healthEnvelope} />
    <section aria-labelledby="mode-examples" hidden={mode !== "examples"} id="mode-panel-examples" role="tabpanel">
      <div className={shellStyles.layout}><aside className={shellStyles.sidebar}>
        <ExampleList examples={examples} onRun={(example) => void handleRun(example)} selectedExampleId={selectedExampleId} status={status} />
        <EnvelopeMessages errors={examplesEnvelope?.errors ?? []} label="Examples catalogue messages" warnings={examplesEnvelope?.warnings ?? []} />
      </aside><ExampleResult envelope={runEnvelope} setTab={setExampleTab} status={status} tab={exampleTab} /></div>
    </section>
    <section aria-labelledby="mode-custom" hidden={mode !== "custom"} id="mode-panel-custom" role="tabpanel">
      <CustomAnalysisWorkspace manualIntakeHandoff={pendingManualIntakeHandoff} onHandoffApplied={acknowledgeHandoff}
        onManualIntakeHandoffApplied={acknowledgeManualIntakeHandoff} onStateDescriptorChange={handleCustomStateDescriptor}
        savedContextHandoff={pendingHandoff} />
    </section>
    <section aria-labelledby="mode-manual" hidden={mode !== "manual"} id="mode-panel-manual" role="tabpanel">
      <ManualIntakeWorkspace active={mode === "manual"}
        handoffAppliedRevision={manualIntakeHandoffAppliedRevision}
        handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="A metadata save is in progress; Manual Intake handoff is temporarily unavailable."
        onRequestHandoff={requestManualIntakeHandoff} />
    </section>
    <section aria-labelledby="mode-projects" hidden={mode !== "projects"} id="mode-panel-projects" role="tabpanel">
      {mode === "projects" ? <ProjectRecordsWorkspace handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
        onRequestContextHandoff={requestContextHandoff} /> : null}
    </section>
  </Container>;
}

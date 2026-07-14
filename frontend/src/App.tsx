import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { getHealth, listExamples, runExample } from "./api";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { CustomAnalysisWorkspace } from "./CustomAnalysisWorkspace";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type { ManualIntakeFiles } from "./manualIntake";
import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
import { buildSavedProjectContextHandoff } from "./savedContextHandoff";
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
  return <section aria-labelledby="health-heading" className="panel">
    <div className="section-heading"><h2 id="health-heading">Backend</h2>
      <span className={health?.status === "ok" ? "pill ok" : "pill muted"}>{health?.status ? `Backend ${health.status}` : "Backend unavailable"}</span></div>
    {health ? <dl className="meta-list"><div><dt>Runtime</dt><dd>{health.runtime}</dd></div>
      <div><dt>Capabilities</dt><dd>{health.capabilities.join(", ")}</dd></div></dl> : null}
    <EnvelopeMessages errors={healthEnvelope?.errors ?? []} label="Backend health messages" warnings={healthEnvelope?.warnings ?? []} />
  </section>;
}
function ExampleList({ examples, selectedExampleId, status, onRun }: {
  examples: ExampleSummary[]; selectedExampleId: string | null; status: ViewStatus; onRun: (example: ExampleSummary) => void;
}) {
  return <section aria-labelledby="examples-heading" className="panel examples-panel">
    <div className="section-heading"><h2 id="examples-heading">Examples</h2><span className="pill muted">{examples.length}</span></div>
    <div className="example-list">{examples.map((example) => <article className={selectedExampleId === example.id ? "example-card selected" : "example-card"} key={example.id}>
      <div><h3>{example.label}</h3><p>{example.description}</p><span>{example.service_path}</span></div>
      <button className="primary-button" disabled={status === "running"} onClick={() => onRun(example)} type="button">Run {example.label}</button>
    </article>)}</div>
  </section>;
}
function ExampleResult({ status, envelope, tab, setTab }: {
  status: ViewStatus; envelope: ApiEnvelope<ExampleRunData> | null; tab: ResultTab; setTab: (tab: ResultTab) => void;
}) {
  if (status === "loading_catalogue" || status === "running") {
    return <section className="panel result-panel">{status === "running" ? "Running example" : "Loading catalogue"}</section>;
  }
  if (envelope?.data) {
    const data = envelope.data;
    return <CompletedResultPanel activeTab={tab} data={data}
      errors={envelope.errors} identity={{ eyebrow: data.example.id, title: data.example.label,
        markdownFilename: `${data.example.id}-report.md`, jsonFilename: `${data.example.id}-export.json`, idPrefix: "example-result" }}
      onTabChange={setTab} warnings={envelope.warnings} />;
  }
  return <section className="panel result-panel">
    <div className="empty-state"><span className={status === "failed" ? "pill danger" : "pill muted"}>{statusLabel(status)}</span></div>
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Example run messages" warnings={envelope?.warnings ?? []} />
  </section>;
}

export default function App() {
  const [mode, setMode] = useState<AppMode>("examples");
  const [status, setStatus] = useState<ViewStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [exampleTab, setExampleTab] = useState<ResultTab>("markdown");
  const [pendingHandoff, setPendingHandoff] = useState<SavedProjectContextHandoff | null>(null);
  const [pendingManualIntakeHandoff, setPendingManualIntakeHandoff] = useState<ManualIntakeFileHandoff | null>(null);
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
  function requestManualIntakeHandoff(files: ManualIntakeFiles): void {
    if (customState.saveBlocking) return;
    rememberHandoffFocus("manual-intake-handoff-trigger");
    const handoff: ManualIntakeFileHandoff = { handoffId: ++nextHandoffId.current, ...files };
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
    setSelectedExampleId(example.id); setRunEnvelope(null); setExampleTab("markdown"); setStatus("running");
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
  return <main className="app-shell">
    <header className="app-header"><div><p className="eyebrow">Local analysis workspace</p><h1>Game Market Intelligence</h1></div>
      <span className={status === "failed" ? "pill danger" : "pill ok"}>{statusLabel(status)}</span></header>
    <div aria-label="Analysis modes" className="mode-switch" role="tablist">
      {(["examples", "custom", "manual", "projects"] as AppMode[]).map((item) => <button aria-controls={`mode-panel-${item}`} aria-selected={mode === item}
        className={mode === item ? "mode-tab active" : "mode-tab"} id={`mode-${item}`} key={item} onClick={() => setMode(item)}
        onKeyDown={modeKeyDown} role="tab" tabIndex={mode === item ? 0 : -1} type="button">{item === "examples" ? "Examples" : item === "custom" ? "Custom Analysis" : item === "manual" ? "Manual Intake" : "Project Records"}</button>)}
    </div>
    {handoffConfirmation ? <div className="dialog-backdrop" onKeyDown={(event) => { if (event.key === "Escape") cancelHandoff(); }}>
      <section aria-describedby="replace-custom-description" aria-labelledby="replace-custom-heading" aria-modal="true" className="handoff-dialog" role="alertdialog">
        <h2 id="replace-custom-heading">Replace the current Custom Analysis draft?</h2>
        <p id="replace-custom-description">{handoffConfirmation.kind === "saved_context" ? <>
          Applying saved context from <strong>{handoffConfirmation.handoff.projectTitle}</strong> will replace the current draft{customState.busy ? " and cancel active work" : ""}.
        </> : <>Using the approved Manual Intake mappings will replace the current draft{customState.busy ? " and cancel active work" : ""}.</>}</p>
        {handoffConfirmation.kind === "saved_context" ? <ul><li>Cancel any active preview or run.</li><li>Clear selected files, preview state, completed results, and current-response downloads.</li>
          <li>Copy only the display-safe title and project context. Fresh files and a new successful preview will still be required.</li></ul>
          : <ul><li>Cancel any active preview or run.</li><li>Clear current title/context, selected files, preview state, completed results, downloads, and metadata save state.</li>
            <li>Transfer only fresh in-memory <code>competitors.csv</code> and <code>player_feedback.csv</code>. Review Inputs must be run explicitly before analysis.</li></ul>}
        <div className="dialog-actions">
          <button className="primary-button" disabled={customState.saveBlocking} onClick={confirmHandoff} ref={confirmReplacementButton} type="button">Confirm replacement</button>
          <button onClick={cancelHandoff} type="button">Cancel</button>
        </div>
      </section>
    </div> : null}
    <div className="global-health"><HealthPanel healthEnvelope={healthEnvelope} /></div>
    <section aria-labelledby="mode-examples" hidden={mode !== "examples"} id="mode-panel-examples" role="tabpanel">
      <div className="layout"><aside className="sidebar">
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
      <ManualIntakeWorkspace handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="A metadata save is in progress; Manual Intake handoff is temporarily unavailable."
        onRequestHandoff={requestManualIntakeHandoff} />
    </section>
    <section aria-labelledby="mode-projects" hidden={mode !== "projects"} id="mode-panel-projects" role="tabpanel">
      {mode === "projects" ? <ProjectRecordsWorkspace handoffDisabled={customState.saveBlocking}
        handoffDisabledReason="Finish the in-progress metadata save before replacing Custom Analysis context."
        onRequestContextHandoff={requestContextHandoff} /> : null}
    </section>
  </main>;
}

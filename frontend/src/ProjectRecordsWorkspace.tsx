import { useEffect, useRef, useState } from "react";

import {
  deleteProject,
  listProjects,
  showProject,
  showProjectDecisionContext
} from "./projectRecordsApi";
import { isAbortError } from "./api";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { HistoricalDecisionContextView } from "./HistoricalDecisionContextView";
import type {
  ApiEnvelope,
  ProjectDecisionContextData,
  ProjectDeleteData,
  ProjectDetail,
  ProjectListData,
  ProjectShowData,
  ProjectSummary
} from "./types";

function ProjectList({ projects, selectedId, disabled, onSelect }: {
  projects: ProjectSummary[];
  selectedId: string | null;
  disabled: boolean;
  onSelect: (projectId: string) => void;
}) {
  if (projects.length === 0) {
    return <div className="empty-state project-empty">No Custom Analysis records were found.</div>;
  }
  return <div className="project-list">{projects.map((project) =>
    <button className={selectedId === project.project_id ? "project-card selected" : "project-card"}
      disabled={disabled} key={project.project_id} onClick={() => onSelect(project.project_id)} type="button">
      <strong>{project.title}</strong><span>{project.run_count} completed run{project.run_count === 1 ? "" : "s"}</span>
      <small>Updated {project.updated_at}</small>
    </button>)}</div>;
}

function MetadataList({ values }: { values: Record<string, string> }) {
  const entries = Object.entries(values);
  if (entries.length === 0) return <span>Not stored</span>;
  return <dl className="compact-meta">{entries.map(([key, value]) =>
    <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>;
}

function ProjectDetailPanel({ project, decisionLoading, decisionLoadingRunId, onOpenDecision }: {
  project: ProjectDetail;
  decisionLoading: boolean;
  decisionLoadingRunId: string | null;
  onOpenDecision: (runId: string, opener: HTMLButtonElement) => void;
}) {
  return <div className="project-detail-stack">
    <section aria-labelledby="project-context-heading" className="project-section">
      <h3 id="project-context-heading">Project context</h3>
      <dl className="meta-list"><div><dt>Target market</dt><dd>{project.context.target_market}</dd></div>
        <div><dt>Platforms</dt><dd>{project.context.platforms.join(", ")}</dd></div>
        <div><dt>Genre</dt><dd>{project.context.genre}</dd></div>
        <div><dt>Audience</dt><dd>{project.context.audience}</dd></div>
        <div><dt>Business question</dt><dd>{project.context.business_question}</dd></div></dl>
    </section>
    <section aria-labelledby="project-inputs-heading" className="project-section">
      <h3 id="project-inputs-heading">Reference-only inputs</h3>
      {project.inputs.length === 0 ? <p>Not stored</p> : <div className="record-grid">{project.inputs.map((input) =>
        <article className="record-card" key={input.reference_id}><h4>{input.display_label}</h4>
          <p>{input.kind}</p><MetadataList values={input.last_known_safe_metadata} /></article>)}</div>}
    </section>
    <section aria-labelledby="project-runs-heading" className="project-section">
      <h3 id="project-runs-heading">Completed run metadata</h3>
      {project.runs.length === 0 ? <p>No completed run metadata is stored.</p> : <div className="record-grid">{project.runs.map((run) =>
        <article className="record-card" key={run.run_id}><h4>{run.run_id}</h4>
          <dl className="compact-meta"><div><dt>Created</dt><dd>{run.created_at}</dd></div>
            <div><dt>Provider mode</dt><dd>{run.provider_mode}</dd></div>
            <div><dt>Public JSON schema</dt><dd>{run.public_json_schema_version}</dd></div>
            <div><dt>Provider</dt><dd>{run.provider}</dd></div><div><dt>Model</dt><dd>{run.model}</dd></div>
            <div><dt>Prompt version</dt><dd>{run.prompt_version}</dd></div></dl>
          {run.input_review_metadata ? <div className="review-metadata"><h5>Input review metadata</h5>
            <p>Competitors: {run.input_review_metadata.competitor_record_count} {run.input_review_metadata.competitor_input_kind} records</p>
            <p>Feedback: {run.input_review_metadata.feedback_record_count} {run.input_review_metadata.feedback_input_kind} records</p>
            <p>Competitor source metadata: {run.input_review_metadata.competitor_source_type_status}</p>
            <p>Feedback source metadata: {run.input_review_metadata.feedback_source_metadata_status}</p>
            <p>Supplied context: {run.input_review_metadata.supplied_project_context_fields.join(", ") || "None"}</p>
            <p>Missing context: {run.input_review_metadata.missing_project_context_fields.join(", ") || "None"}</p>
          </div> : <p className="boundary-note">Input review metadata was not stored for this older record.</p>}
          {run.decision_continuity_available ? <div className="saved-decision-availability">
            <p><strong>Saved decision available</strong></p>
            <button aria-label={`Open saved decision for run ${run.run_id}`}
              disabled={decisionLoading && decisionLoadingRunId === run.run_id}
              onClick={(event) => onOpenDecision(run.run_id, event.currentTarget)}
              type="button">{decisionLoading && decisionLoadingRunId === run.run_id
                ? "Opening saved decision" : "Open saved decision"}</button>
          </div> : <p className="boundary-note">No saved decision context for this run.</p>}
        </article>)}</div>}
    </section>
  </div>;
}

interface ProjectRecordsWorkspaceProps {
  active?: boolean;
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onRequestContextHandoff?: (project: ProjectDetail) => void;
}

export function ProjectRecordsWorkspace({
  active = true,
  handoffDisabled = false,
  handoffDisabledReason,
  onRequestContextHandoff
}: ProjectRecordsWorkspaceProps) {
  const [listEnvelope, setListEnvelope] = useState<ApiEnvelope<ProjectListData> | null>(null);
  const [detailEnvelope, setDetailEnvelope] = useState<ApiEnvelope<ProjectShowData> | null>(null);
  const [deleteEnvelope, setDeleteEnvelope] = useState<ApiEnvelope<ProjectDeleteData> | null>(null);
  const [decisionEnvelope, setDecisionEnvelope] =
    useState<ApiEnvelope<ProjectDecisionContextData> | null>(null);
  const [selectedDecisionRunId, setSelectedDecisionRunId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [loadingDecision, setLoadingDecision] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const mounted = useRef(true);
  const activeWorkspace = useRef(active);
  const wasActive = useRef(active);
  const listHasSettled = useRef(false);
  const listSequence = useRef(0);
  const detailSequence = useRef(0);
  const decisionSequence = useRef(0);
  const deleteSequence = useRef(0);
  const listController = useRef<AbortController | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const decisionController = useRef<AbortController | null>(null);
  const deleteController = useRef<AbortController | null>(null);
  const activeProjectId = useRef<string | null>(null);
  const activeDecisionIdentity = useRef<string | null>(null);
  const decisionOpener = useRef<HTMLButtonElement | null>(null);
  const projectListHeading = useRef<HTMLHeadingElement>(null);
  const historicalHeading = useRef<HTMLHeadingElement>(null);
  const decisionStatus = useRef<HTMLDivElement>(null);
  activeWorkspace.current = active;

  function invalidateDecisionView(restoreFocus = false): void {
    decisionSequence.current += 1;
    decisionController.current?.abort();
    activeDecisionIdentity.current = null;
    setDecisionEnvelope(null);
    setSelectedDecisionRunId(null);
    setLoadingDecision(false);
    if (restoreFocus) {
      const opener = decisionOpener.current;
      globalThis.setTimeout(() => opener?.isConnected && opener.focus(), 0);
    }
  }

  async function refreshProjects() {
    const sequence = ++listSequence.current;
    listController.current?.abort();
    const controller = new AbortController();
    listController.current = controller;
    setLoadingList(true); setDeleteEnvelope(null);
    try {
      const envelope = await listProjects(controller.signal);
      if (!mounted.current || !activeWorkspace.current || sequence !== listSequence.current) return;
      listHasSettled.current = true;
      setListEnvelope(envelope);
      const available = new Set(envelope.data?.projects.map((project) => project.project_id) ?? []);
      const currentProjectId = activeProjectId.current;
      if (currentProjectId && !available.has(currentProjectId)) {
        activeProjectId.current = null;
        setSelectedId(null);
        setDetailEnvelope(null);
        setConfirmDelete(false);
        invalidateDecisionView();
      }
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current && sequence === listSequence.current) setLoadingList(false);
    }
  }

  useEffect(() => {
    mounted.current = true;
    void refreshProjects();
    return () => {
      mounted.current = false;
      listSequence.current += 1; detailSequence.current += 1;
      decisionSequence.current += 1; deleteSequence.current += 1;
      listController.current?.abort(); detailController.current?.abort();
      decisionController.current?.abort(); deleteController.current?.abort();
    };
  }, []);

  useEffect(() => {
    const previouslyActive = wasActive.current;
    wasActive.current = active;
    if (active) {
      if (!previouslyActive && !listHasSettled.current) void refreshProjects();
      return;
    }
    listSequence.current += 1; detailSequence.current += 1;
    decisionSequence.current += 1; deleteSequence.current += 1;
    listController.current?.abort(); detailController.current?.abort();
    decisionController.current?.abort(); deleteController.current?.abort();
    setLoadingList(false); setLoadingDetail(false);
    setLoadingDecision(false); setDeleting(false);
  }, [active]);

  async function openProject(projectId: string) {
    const sequence = ++detailSequence.current;
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    activeProjectId.current = projectId;
    invalidateDecisionView();
    setSelectedId(projectId); setConfirmDelete(false); setDeleteEnvelope(null); setDetailEnvelope(null); setLoadingDetail(true);
    try {
      const envelope = await showProject(projectId, controller.signal);
      if (mounted.current && activeWorkspace.current && sequence === detailSequence.current &&
          activeProjectId.current === projectId) setDetailEnvelope(envelope);
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current && sequence === detailSequence.current &&
          activeProjectId.current === projectId) setLoadingDetail(false);
    }
  }

  async function openDecisionContext(runId: string, opener: HTMLButtonElement) {
    const projectId = activeProjectId.current;
    if (!projectId) return;
    decisionController.current?.abort();
    const controller = new AbortController();
    decisionController.current = controller;
    const sequence = ++decisionSequence.current;
    const identity = `${projectId}:${runId}`;
    activeDecisionIdentity.current = identity;
    decisionOpener.current = opener;
    setSelectedDecisionRunId(runId);
    setDecisionEnvelope(null);
    setLoadingDecision(true);
    try {
      const envelope = await showProjectDecisionContext(projectId, runId, controller.signal);
      if (!mounted.current || !activeWorkspace.current || sequence !== decisionSequence.current ||
          activeProjectId.current !== projectId || activeDecisionIdentity.current !== identity) return;
      const guardedEnvelope = envelope.data && (
        envelope.data.project.project_id !== projectId || envelope.data.run.run_id !== runId
      ) ? {
          data: null,
          warnings: [],
          errors: [{
            category: "invalid_backend_response",
            message: "The saved decision response did not match the requested run.",
            field: null
          }]
        } satisfies ApiEnvelope<ProjectDecisionContextData> : envelope;
      setDecisionEnvelope(guardedEnvelope);
      if (!guardedEnvelope.data) {
        globalThis.setTimeout(() => decisionStatus.current?.focus(), 0);
      }
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current && sequence === decisionSequence.current &&
          activeProjectId.current === projectId && activeDecisionIdentity.current === identity) {
        setLoadingDecision(false);
      }
    }
  }

  async function removeProject() {
    if (!selectedId || !confirmDelete) return;
    const projectId = selectedId;
    const sequence = ++deleteSequence.current;
    deleteController.current?.abort();
    const controller = new AbortController();
    deleteController.current = controller;
    setDeleting(true); setDeleteEnvelope(null);
    try {
      const envelope = await deleteProject(projectId, controller.signal);
      if (!mounted.current || !activeWorkspace.current || sequence !== deleteSequence.current) return;
      setDeleteEnvelope(envelope);
      if (envelope.data) {
        detailSequence.current += 1; detailController.current?.abort();
        activeProjectId.current = null;
        invalidateDecisionView();
        setSelectedId(null); setDetailEnvelope(null); setConfirmDelete(false);
        await refreshProjects();
        projectListHeading.current?.focus();
      }
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current && sequence === deleteSequence.current) setDeleting(false);
    }
  }

  const projects = listEnvelope?.data?.projects ?? [];
  const project = detailEnvelope?.data?.project ?? null;
  const guardedProject = !loadingDetail && project?.project_id === selectedId ? project : null;
  const decisionData = decisionEnvelope?.data ?? null;
  const guardedDecision = !loadingDecision && decisionData &&
    decisionData.project.project_id === selectedId &&
    decisionData.run.run_id === selectedDecisionRunId
    ? decisionData
    : null;

  useEffect(() => {
    if (guardedDecision) historicalHeading.current?.focus();
  }, [guardedDecision]);

  return <div className="layout project-workspace">
    <aside className="sidebar"><section aria-labelledby="project-list-heading" className="panel">
      <div className="section-heading"><h2 id="project-list-heading" ref={projectListHeading} tabIndex={-1}>Custom Analysis records</h2>
        <button disabled={loadingList || deleting} onClick={() => void refreshProjects()} type="button">{loadingList ? "Loading" : "Refresh"}</button></div>
      <p className="boundary-note">These records store display-safe supplied-input metadata and optional analyst decision continuity. They do not store raw inputs or full report exports and are separate from automatic-report history. Decision context is requested only when you explicitly open it; the browser never receives the backend storage root.</p>
      <ProjectList disabled={deleting} onSelect={(id) => void openProject(id)} projects={projects} selectedId={selectedId} />
      <EnvelopeMessages errors={listEnvelope?.errors ?? []} label="Custom Analysis record list messages" warnings={listEnvelope?.warnings ?? []} />
    </section></aside>
    <section aria-labelledby="project-detail-heading" className="panel result-panel">
      <div className="section-heading"><div><p className="eyebrow">Display-safe metadata</p><h2 id="project-detail-heading">{guardedProject?.title ?? "Custom Analysis record detail"}</h2></div>
        {guardedProject ? <span className="pill muted">{guardedProject.runs.length} run{guardedProject.runs.length === 1 ? "" : "s"}</span> : null}</div>
      {loadingDetail ? <div className="empty-state">Loading project metadata</div> : guardedProject ?
        <ProjectDetailPanel decisionLoading={loadingDecision} decisionLoadingRunId={selectedDecisionRunId} onOpenDecision={(runId, opener) => void openDecisionContext(runId, opener)} project={guardedProject} /> :
        <div className="empty-state">Select a Custom Analysis record to inspect it.</div>}
      <EnvelopeMessages errors={detailEnvelope?.errors ?? []} label="Custom Analysis record detail messages" warnings={detailEnvelope?.warnings ?? []} />
      {loadingDecision ? <div className="empty-state" role="status">Opening saved decision context</div> : null}
      {decisionEnvelope && !decisionEnvelope.data ? <div ref={decisionStatus} tabIndex={-1}>
        <EnvelopeMessages errors={decisionEnvelope.errors} label="Saved decision messages" warnings={decisionEnvelope.warnings} />
      </div> : null}
      {guardedDecision ? <HistoricalDecisionContextView data={guardedDecision} headingRef={historicalHeading}
        onClose={() => invalidateDecisionView(true)} /> : null}
      {guardedProject && onRequestContextHandoff && !deleting ? <section aria-labelledby="project-handoff-heading" className="handoff-panel">
        <h3 id="project-handoff-heading">Continue with fresh files</h3>
        <p>Copy only this record's display-safe title and project context into a new editable Custom Analysis draft.</p>
        <button className="primary-button" disabled={handoffDisabled || loadingDecision} id="project-context-handoff-trigger" onClick={() => onRequestContextHandoff(guardedProject)} type="button">Use context in Custom Analysis</button>
        {handoffDisabled && handoffDisabledReason ? <p className="boundary-note" role="status">{handoffDisabledReason}</p> : null}
      </section> : null}
      {guardedProject ? <section aria-labelledby="delete-project-heading" className="delete-panel"><h3 id="delete-project-heading">Delete Custom Analysis record</h3>
        <p>This removes the storage-owned record directory, including run metadata and any saved decision context. Original input files are not deleted, and secure erase is not guaranteed.</p>
        <label><input checked={confirmDelete} disabled={deleting} onChange={(event) => setConfirmDelete(event.target.checked)} type="checkbox" /> Confirm deletion of Custom Analysis record {guardedProject.title}</label>
        <button className="danger-button" disabled={!confirmDelete || deleting} onClick={() => void removeProject()} type="button">{deleting ? "Deleting" : "Delete Custom Analysis record"}</button>
      </section> : null}
      <EnvelopeMessages errors={deleteEnvelope?.errors ?? []} label="Project deletion messages" warnings={deleteEnvelope?.warnings ?? []} />
    </section>
  </div>;
}

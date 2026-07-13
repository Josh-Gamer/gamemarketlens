import { useEffect, useRef, useState } from "react";

import { deleteProject, isAbortError, listProjects, showProject } from "./api";
import { EnvelopeMessages } from "./EnvelopeMessages";
import type {
  ApiEnvelope,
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
    return <div className="empty-state project-empty">No saved project metadata records were found.</div>;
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

function ProjectDetailPanel({ project }: { project: ProjectDetail }) {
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
        </article>)}</div>}
    </section>
  </div>;
}

interface ProjectRecordsWorkspaceProps {
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onRequestContextHandoff?: (project: ProjectDetail) => void;
}

export function ProjectRecordsWorkspace({
  handoffDisabled = false,
  handoffDisabledReason,
  onRequestContextHandoff
}: ProjectRecordsWorkspaceProps) {
  const [listEnvelope, setListEnvelope] = useState<ApiEnvelope<ProjectListData> | null>(null);
  const [detailEnvelope, setDetailEnvelope] = useState<ApiEnvelope<ProjectShowData> | null>(null);
  const [deleteEnvelope, setDeleteEnvelope] = useState<ApiEnvelope<ProjectDeleteData> | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const mounted = useRef(true);
  const listSequence = useRef(0);
  const detailSequence = useRef(0);
  const deleteSequence = useRef(0);
  const listController = useRef<AbortController | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const deleteController = useRef<AbortController | null>(null);

  async function refreshProjects() {
    const sequence = ++listSequence.current;
    listController.current?.abort();
    const controller = new AbortController();
    listController.current = controller;
    setLoadingList(true); setDeleteEnvelope(null);
    try {
      const envelope = await listProjects(controller.signal);
      if (!mounted.current || sequence !== listSequence.current) return;
      setListEnvelope(envelope);
      const available = new Set(envelope.data?.projects.map((project) => project.project_id) ?? []);
      setSelectedId((current) => {
        if (current && available.has(current)) return current;
        setDetailEnvelope(null); setConfirmDelete(false); return null;
      });
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && sequence === listSequence.current) setLoadingList(false);
    }
  }

  useEffect(() => {
    mounted.current = true;
    void refreshProjects();
    return () => {
      mounted.current = false;
      listSequence.current += 1; detailSequence.current += 1; deleteSequence.current += 1;
      listController.current?.abort(); detailController.current?.abort(); deleteController.current?.abort();
    };
  }, []);

  async function openProject(projectId: string) {
    const sequence = ++detailSequence.current;
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    setSelectedId(projectId); setConfirmDelete(false); setDeleteEnvelope(null); setDetailEnvelope(null); setLoadingDetail(true);
    try {
      const envelope = await showProject(projectId, controller.signal);
      if (mounted.current && sequence === detailSequence.current) setDetailEnvelope(envelope);
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && sequence === detailSequence.current) setLoadingDetail(false);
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
      if (!mounted.current || sequence !== deleteSequence.current) return;
      setDeleteEnvelope(envelope);
      if (envelope.data) {
        detailSequence.current += 1; detailController.current?.abort();
        setSelectedId(null); setDetailEnvelope(null); setConfirmDelete(false);
        await refreshProjects();
      }
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && sequence === deleteSequence.current) setDeleting(false);
    }
  }

  const projects = listEnvelope?.data?.projects ?? [];
  const project = detailEnvelope?.data?.project ?? null;
  const guardedProject = !loadingDetail && project?.project_id === selectedId ? project : null;
  return <div className="layout project-workspace">
    <aside className="sidebar"><section aria-labelledby="project-list-heading" className="panel">
      <div className="section-heading"><h2 id="project-list-heading">Project Records</h2>
        <button disabled={loadingList || deleting} onClick={() => void refreshProjects()} type="button">{loadingList ? "Loading" : "Refresh"}</button></div>
      <p className="boundary-note">Metadata-only local records. The browser neither selects nor receives the backend storage root.</p>
      <ProjectList disabled={deleting} onSelect={(id) => void openProject(id)} projects={projects} selectedId={selectedId} />
      <EnvelopeMessages errors={listEnvelope?.errors ?? []} label="Project list messages" warnings={listEnvelope?.warnings ?? []} />
    </section></aside>
    <section aria-labelledby="project-detail-heading" className="panel result-panel">
      <div className="section-heading"><div><p className="eyebrow">Display-safe metadata</p><h2 id="project-detail-heading">{guardedProject?.title ?? "Project detail"}</h2></div>
        {guardedProject ? <span className="pill muted">{guardedProject.runs.length} run{guardedProject.runs.length === 1 ? "" : "s"}</span> : null}</div>
      {loadingDetail ? <div className="empty-state">Loading project metadata</div> : guardedProject ? <ProjectDetailPanel project={guardedProject} /> :
        <div className="empty-state">Select a project metadata record to inspect it.</div>}
      <EnvelopeMessages errors={detailEnvelope?.errors ?? []} label="Project detail messages" warnings={detailEnvelope?.warnings ?? []} />
      {guardedProject && onRequestContextHandoff && !deleting ? <section aria-labelledby="project-handoff-heading" className="handoff-panel">
        <h3 id="project-handoff-heading">Continue with fresh files</h3>
        <p>Copy only this record's display-safe title and project context into a new editable Custom Analysis draft.</p>
        <button className="primary-button" disabled={handoffDisabled} id="project-context-handoff-trigger" onClick={() => onRequestContextHandoff(guardedProject)} type="button">Use context in Custom Analysis</button>
        {handoffDisabled && handoffDisabledReason ? <p className="boundary-note" role="status">{handoffDisabledReason}</p> : null}
      </section> : null}
      {guardedProject ? <section aria-labelledby="delete-project-heading" className="delete-panel"><h3 id="delete-project-heading">Delete metadata record</h3>
        <p>This removes only storage-owned project and run metadata. Original input files are not deleted.</p>
        <label><input checked={confirmDelete} disabled={deleting} onChange={(event) => setConfirmDelete(event.target.checked)} type="checkbox" /> Confirm deletion of {guardedProject.title}</label>
        <button className="danger-button" disabled={!confirmDelete || deleting} onClick={() => void removeProject()} type="button">{deleting ? "Deleting" : "Delete project metadata"}</button>
      </section> : null}
      <EnvelopeMessages errors={deleteEnvelope?.errors ?? []} label="Project deletion messages" warnings={deleteEnvelope?.warnings ?? []} />
    </section>
  </div>;
}

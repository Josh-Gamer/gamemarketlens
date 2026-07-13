import { useEffect, useMemo, useRef, useState, type ChangeEvent } from "react";
import { isAbortError, previewCustom, runCustom } from "./api";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { EnvelopeMessages } from "./EnvelopeMessages";
import type {
  ApiError, ApiWarning, CustomFormValues, CustomPreviewData, CustomPreviewSuccess,
  CustomRequestSnapshot, CustomRunData, CustomWorkspaceStateDescriptor,
  SavedProjectContextHandoff
} from "./types";

const EMPTY_VALUES: CustomFormValues = {
  title: "", target_market: "", platforms: "", genre: "", audience: "", business_question: ""
};
const OPTIONAL_FIELDS = [
  ["target_market", "Target market"], ["platforms", "Platforms"], ["genre", "Genre"],
  ["audience", "Audience"], ["business_question", "Business question"]
] as const;
const FIELD_NAMES = new Set([
  "title", "target_market", "platforms", "genre", "audience", "business_question", "competitors", "feedback"
]);
const INVALIDATING_CATEGORIES = new Set(["input_recognition", "input_validation", "upload_limit", "project_context"]);
const MAX_FILE_BYTES = 1024 * 1024;
type PreviewStatus = "idle" | "locally_invalid" | "previewing" | "current" | "stale" | "failed";
type RunStatus = "idle" | "running" | "failed";
type FieldErrors = Record<string, string>;

function safeFilename(file: File): string {
  const leaf = file.name.replace(/\\/g, "/").split("/").pop() ?? "";
  return leaf.replace(/\s+/g, " ").trim() || "Selected file";
}
function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MiB`;
}
function validateFile(file: File | null, kind: "competitors" | "feedback"): string | null {
  if (!file) return kind === "competitors" ? "Choose a competitor CSV." : "Choose a feedback TXT or CSV.";
  if (file.size === 0) return "The selected file is empty.";
  if (file.size > MAX_FILE_BYTES) return "The selected file must be 1 MiB or smaller.";
  const name = file.name.toLowerCase();
  if (kind === "competitors" && !name.endsWith(".csv")) return "Choose a .csv file.";
  if (kind === "feedback" && !name.endsWith(".txt") && !name.endsWith(".csv")) return "Choose a .txt or .csv file.";
  return null;
}
function splitErrors(errors: ApiError[]): { fields: Record<string, ApiError[]>; operation: ApiError[] } {
  const fields: Record<string, ApiError[]> = {};
  const operation: ApiError[] = [];
  for (const error of errors) {
    if (error.field && FIELD_NAMES.has(error.field)) (fields[error.field] ??= []).push(error);
    else operation.push(error);
  }
  return { fields, operation };
}
function FieldMessages({ local, backend }: { local?: string; backend?: ApiError[] }) {
  if (!local && (!backend || backend.length === 0)) return null;
  return <div className="field-errors" role="alert">
    {local ? <span>{local}</span> : null}
    {backend?.map((error, index) => <span key={`${error.category}:${index}`}><strong>{error.category}</strong>: {error.message}</span>)}
  </div>;
}
function FactList({ items, empty = "None" }: { items: string[]; empty?: string }) {
  return <span>{items.length ? items.join(", ") : empty}</span>;
}
function PreviewPanel({ data, stale }: { data: CustomPreviewData; stale: boolean }) {
  const review = data.input_review;
  return <section aria-labelledby="preview-heading" className="panel preview-panel">
    <div className="section-heading"><h2 id="preview-heading">Input review</h2>
      <span className={stale ? "pill danger" : "pill ok"}>{stale ? "Inputs changed — review again" : "Current preview"}</span>
    </div>
    <p className="boundary-note">This preview is factual input recognition only. It is not evidence, analysis input, source scoring, validation scoring, acceptance scoring, or dataset readiness scoring.</p>
    <dl className="preview-grid">
      <div><dt>Project title</dt><dd>{review.project_title}</dd></div>
      <div><dt>Competitor input</dt><dd>{review.competitor.display_label} — {review.competitor.input_kind} — {review.competitor.record_count} records</dd></div>
      <div><dt>Required columns present</dt><dd><FactList items={review.competitor.required_columns.present} /></dd></div>
      <div><dt>Required columns missing</dt><dd><FactList items={review.competitor.required_columns.missing} /></dd></div>
      <div><dt>Competitor source labels</dt><dd>{review.competitor.source_label_coverage.present_count} of {review.competitor.source_label_coverage.total_count}</dd></div>
      <div><dt>Competitor source metadata</dt><dd>{review.competitor.source_metadata.status}</dd></div>
      <div><dt>Feedback input</dt><dd>{review.feedback.display_label} — {review.feedback.input_kind} — {review.feedback.record_count} records</dd></div>
      <div><dt>Feedback source labels</dt><dd>{review.feedback.source_label_coverage.present_count} of {review.feedback.source_label_coverage.total_count}</dd></div>
      <div><dt>Feedback metadata columns</dt><dd><FactList items={review.feedback.source_metadata.columns_recognized} /></dd></div>
      <div><dt>Feedback source metadata</dt><dd>{review.feedback.source_metadata.status}</dd></div>
      <div><dt>Supplied context</dt><dd><FactList items={review.context.supplied_fields} /></dd></div>
      <div><dt>Missing context</dt><dd><FactList items={review.context.missing_fields} /></dd></div>
    </dl>
    <p className="preview-lifecycle">Uploads are request-scoped. Analysis: no. Provider: no. Persistence: none.</p>
  </section>;
}

interface CustomAnalysisWorkspaceProps {
  savedContextHandoff: SavedProjectContextHandoff | null;
  onHandoffApplied: (handoffId: number) => void;
  onStateDescriptorChange: (descriptor: CustomWorkspaceStateDescriptor) => void;
}

export function CustomAnalysisWorkspace({
  savedContextHandoff,
  onHandoffApplied,
  onStateDescriptorChange
}: CustomAnalysisWorkspaceProps) {
  const [values, setValues] = useState<CustomFormValues>(EMPTY_VALUES);
  const [competitors, setCompetitors] = useState<File | null>(null);
  const [feedback, setFeedback] = useState<File | null>(null);
  const [revision, setRevision] = useState(0);
  const revisionRef = useRef(0);
  const [localErrors, setLocalErrors] = useState<FieldErrors>({});
  const [previewStatus, setPreviewStatus] = useState<PreviewStatus>("idle");
  const [previewSuccess, setPreviewSuccess] = useState<CustomPreviewSuccess | null>(null);
  const [previewWarnings, setPreviewWarnings] = useState<ApiWarning[]>([]);
  const [previewErrors, setPreviewErrors] = useState<ApiError[]>([]);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runErrors, setRunErrors] = useState<ApiError[]>([]);
  const [runWarnings, setRunWarnings] = useState<ApiWarning[]>([]);
  const [completed, setCompleted] = useState<{ data: CustomRunData; title: string; warnings: ApiWarning[] } | null>(null);
  const [resultTab, setResultTab] = useState<ResultTab>("markdown");
  const [savedReference, setSavedReference] = useState<SavedProjectContextHandoff | null>(null);
  const competitorInput = useRef<HTMLInputElement>(null);
  const feedbackInput = useRef<HTMLInputElement>(null);
  const savedReferenceNotice = useRef<HTMLElement>(null);
  const previewController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
  const previewRequestId = useRef(0);
  const runRequestId = useRef(0);
  const lastAppliedHandoffId = useRef(0);
  const busy = runStatus === "running";
  const stateDescriptor = useMemo<CustomWorkspaceStateDescriptor>(() => ({
    hasContent: Object.values(values).some((value) => value.trim() !== "") ||
      competitors !== null || feedback !== null || previewStatus !== "idle" || runStatus !== "idle" ||
      completed !== null || savedReference !== null,
    busy: previewStatus === "previewing" || runStatus === "running"
  }), [values, competitors, feedback, previewStatus, runStatus, completed, savedReference]);

  useEffect(() => {
    onStateDescriptorChange(stateDescriptor);
  }, [onStateDescriptorChange, stateDescriptor]);

  useEffect(() => {
    if (savedReference) savedReferenceNotice.current?.focus();
  }, [savedReference]);

  useEffect(() => () => {
    previewController.current?.abort(); runController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1;
  }, []);

  function invalidateDraft(): void {
    previewController.current?.abort();
    previewRequestId.current += 1;
    const next = revisionRef.current + 1;
    revisionRef.current = next; setRevision(next);
    setPreviewStatus(previewSuccess ? "stale" : "idle");
    setLocalErrors({});
    setPreviewWarnings([]); setPreviewErrors([]);
    setRunWarnings([]); setRunErrors([]); setRunStatus("idle");
  }
  function changeValue(field: keyof CustomFormValues, value: string): void {
    setValues((current) => ({ ...current, [field]: value })); invalidateDraft();
  }
  function changeFile(kind: "competitors" | "feedback", event: ChangeEvent<HTMLInputElement>): void {
    const file = event.target.files?.[0] ?? null;
    if (kind === "competitors") setCompetitors(file); else setFeedback(file);
    invalidateDraft();
  }
  function removeFile(kind: "competitors" | "feedback"): void {
    if (kind === "competitors") { setCompetitors(null); if (competitorInput.current) competitorInput.current.value = ""; }
    else { setFeedback(null); if (feedbackInput.current) feedbackInput.current.value = ""; }
    invalidateDraft();
  }
  function validate(): CustomRequestSnapshot | null {
    const errors: FieldErrors = {};
    if (!values.title.trim()) errors.title = "Title is required.";
    for (const [field] of OPTIONAL_FIELDS) if (values[field].length > 500) errors[field] = "Use 500 characters or fewer.";
    const competitorError = validateFile(competitors, "competitors");
    const feedbackError = validateFile(feedback, "feedback");
    if (competitorError) errors.competitors = competitorError;
    if (feedbackError) errors.feedback = feedbackError;
    setLocalErrors(errors);
    if (Object.keys(errors).length || !competitors || !feedback) { setPreviewStatus("locally_invalid"); return null; }
    return { revision: revisionRef.current, values: { ...values }, competitors, feedback };
  }
  async function reviewInputs(): Promise<void> {
    const snapshot = validate(); if (!snapshot) return;
    previewController.current?.abort();
    const controller = new AbortController(); previewController.current = controller;
    const requestId = ++previewRequestId.current;
    setPreviewStatus("previewing"); setPreviewWarnings([]); setPreviewErrors([]);
    setRunStatus("idle"); setRunWarnings([]); setRunErrors([]);
    try {
      const envelope = await previewCustom(snapshot, controller.signal);
      if (requestId !== previewRequestId.current || snapshot.revision !== revisionRef.current) return;
      setPreviewWarnings(envelope.warnings); setPreviewErrors(envelope.errors);
      if (envelope.data) {
        setPreviewSuccess({ revision: snapshot.revision, snapshot, data: envelope.data });
        setPreviewStatus("current");
      } else {
        setPreviewSuccess(null);
        setPreviewStatus("failed");
      }
    } catch (error) {
      if (requestId !== previewRequestId.current || snapshot.revision !== revisionRef.current) return;
      if (!isAbortError(error)) setPreviewStatus("failed");
    }
  }
  async function runAnalysis(): Promise<void> {
    if (!previewSuccess || previewSuccess.revision !== revisionRef.current || busy) return;
    runController.current?.abort();
    const controller = new AbortController(); runController.current = controller;
    const requestId = ++runRequestId.current;
    setRunStatus("running"); setRunErrors([]); setRunWarnings([]);
    try {
      const envelope = await runCustom(previewSuccess.snapshot, controller.signal);
      if (requestId !== runRequestId.current) return;
      if (envelope.data) {
      setRunWarnings(envelope.warnings);
        setCompleted({ data: envelope.data, title: previewSuccess.snapshot.values.title.trim(), warnings: envelope.warnings });
        setResultTab("markdown"); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
      } else {
        setRunStatus("failed"); setRunErrors(envelope.errors);
        if (envelope.errors.some((error) => INVALIDATING_CATEGORIES.has(error.category))) {
          const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next); setPreviewStatus("stale");
        }
      }
    } catch (error) {
      if (requestId !== runRequestId.current) return;
      if (!isAbortError(error)) setRunStatus("failed"); else setRunStatus("idle");
    }
  }
  function applySavedContext(handoff: SavedProjectContextHandoff): void {
    previewController.current?.abort(); runController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1;
    const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next);
    setValues({ ...handoff.values }); setCompetitors(null); setFeedback(null);
    if (competitorInput.current) competitorInput.current.value = "";
    if (feedbackInput.current) feedbackInput.current.value = "";
    setLocalErrors({}); setPreviewStatus("idle"); setPreviewSuccess(null);
    setPreviewWarnings([]); setPreviewErrors([]); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
    setCompleted(null); setResultTab("markdown"); setSavedReference(handoff);
  }

  useEffect(() => {
    if (!savedContextHandoff || savedContextHandoff.handoffId <= lastAppliedHandoffId.current) return;
    lastAppliedHandoffId.current = savedContextHandoff.handoffId;
    applySavedContext(savedContextHandoff);
    onHandoffApplied(savedContextHandoff.handoffId);
  }, [savedContextHandoff, onHandoffApplied]);

  function reset(): void {
    previewController.current?.abort(); runController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1;
    const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next);
    setValues(EMPTY_VALUES); setCompetitors(null); setFeedback(null);
    if (competitorInput.current) competitorInput.current.value = "";
    if (feedbackInput.current) feedbackInput.current.value = "";
    setLocalErrors({}); setPreviewStatus("idle"); setPreviewSuccess(null);
    setPreviewWarnings([]); setPreviewErrors([]); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
    setCompleted(null); setResultTab("markdown"); setSavedReference(null);
  }

  const currentPreview = previewSuccess?.revision === revision;
  const previewSplit = useMemo(() => splitErrors(previewErrors), [previewErrors]);
  const runSplit = useMemo(() => splitErrors(runErrors), [runErrors]);
  const fieldErrors = (field: string) => [...(previewSplit.fields[field] ?? []), ...(runSplit.fields[field] ?? [])];

  return <div className="custom-workspace">
    <div className="layout">
      <section aria-labelledby="custom-form-heading" className="panel custom-form-panel">
        <div className="section-heading"><h2 id="custom-form-heading">Custom analysis</h2><span className="pill muted">Revision {revision}</span></div>
        <p>Review fresh files before running analysis. Files stay request-scoped and are not retained.</p>
        {savedReference ? <section aria-labelledby="saved-reference-heading" className="saved-reference-notice" ref={savedReferenceNotice} tabIndex={-1}>
          <h3 id="saved-reference-heading">Saved reference — historical/display-only</h3>
          <p><strong>{savedReference.projectTitle}</strong> ({savedReference.projectId})</p>
          {savedReference.historicalReview ? <dl className="compact-meta">
            <div><dt>Saved input kinds</dt><dd>{savedReference.historicalReview.competitor_input_kind} competitors; {savedReference.historicalReview.feedback_input_kind} feedback</dd></div>
            <div><dt>Saved record counts</dt><dd>{savedReference.historicalReview.competitor_record_count} competitors; {savedReference.historicalReview.feedback_record_count} feedback</dd></div>
            <div><dt>Saved supplied context</dt><dd><FactList items={savedReference.historicalReview.supplied_project_context_fields} /></dd></div>
            <div><dt>Saved missing context</dt><dd><FactList items={savedReference.historicalReview.missing_project_context_fields} /></dd></div>
          </dl> : <p>Input review metadata was not stored for the most recent run of this older record.</p>}
          <p><strong>Historical reference only.</strong> It does not satisfy current preview requirements and is not analysis input.</p>
          <p>Only saved title and project context were copied. No previous files, preview, evidence, or analysis result was restored. Select a fresh competitor CSV and player-feedback TXT/CSV, then review the current inputs before running analysis.</p>
        </section> : null}
        <div className="form-grid">
          <label>Title <input aria-invalid={Boolean(localErrors.title || fieldErrors("title").length)} disabled={busy} value={values.title} onChange={(e) => changeValue("title", e.target.value)} /></label>
          <FieldMessages backend={fieldErrors("title")} local={localErrors.title} />
          {OPTIONAL_FIELDS.map(([field, label]) => <div className="field-group" key={field}>
            <label>{label}<textarea aria-invalid={Boolean(localErrors[field] || fieldErrors(field).length)} disabled={busy} value={values[field]} onChange={(e) => changeValue(field, e.target.value)} /></label>
            <span className={values[field].length > 500 ? "character-count over" : "character-count"}>{values[field].length}/500</span>
            {field === "platforms" ? <small>Use semicolon-separated values, for example: PC; Nintendo Switch.</small> : null}
            <FieldMessages backend={fieldErrors(field)} local={localErrors[field]} />
          </div>)}
          <div className="file-field"><label>Competitor CSV<input accept=".csv" disabled={busy} ref={competitorInput} type="file" onChange={(e) => changeFile("competitors", e)} /></label>
            <small>Required columns: name, genre, platforms, positioning, differentiators, source_label, source_url. Optional: source_type.</small>
            {competitors ? <div className="file-summary"><span>{safeFilename(competitors)} — {formatFileSize(competitors.size)}</span><button disabled={busy} type="button" onClick={() => removeFile("competitors")}>Remove competitor file</button></div> : null}
            <FieldMessages backend={fieldErrors("competitors")} local={localErrors.competitors} /></div>
          <div className="file-field"><label>Player feedback TXT or CSV<input accept=".txt,.csv" disabled={busy} ref={feedbackInput} type="file" onChange={(e) => changeFile("feedback", e)} /></label>
            <small>TXT: &lt;source label&gt;&lt;TAB&gt;&lt;feedback&gt;. CSV requires source_label and feedback; source_url and source_type are optional.</small>
            {feedback ? <div className="file-summary"><span>{safeFilename(feedback)} — {formatFileSize(feedback.size)}</span><button disabled={busy} type="button" onClick={() => removeFile("feedback")}>Remove feedback file</button></div> : null}
            <FieldMessages backend={fieldErrors("feedback")} local={localErrors.feedback} /></div>
        </div>
        <div className="workflow-actions">
          <button className="primary-button" disabled={busy || previewStatus === "previewing"} type="button" onClick={() => void reviewInputs()}>
            {previewStatus === "previewing" ? "Reviewing…" : previewSuccess ? "Review inputs again" : "Review inputs"}</button>
          {previewStatus === "previewing" ? <button type="button" onClick={() => { previewController.current?.abort(); previewRequestId.current += 1; setPreviewStatus(previewSuccess?.revision === revisionRef.current ? "current" : previewSuccess ? "stale" : "idle"); }}>Cancel review</button> : null}
          <button className="primary-button" disabled={!currentPreview || busy || previewStatus === "previewing"} type="button" onClick={() => void runAnalysis()}>
            {busy ? "Running…" : "Run analysis"}</button>
          {busy ? <button type="button" onClick={() => { runController.current?.abort(); runRequestId.current += 1; setRunStatus("idle"); }}>Cancel run</button> : null}
          <button type="button" onClick={reset}>Start new analysis</button>
        </div>
        <p aria-live="polite" className="workflow-status">Preview: {previewStatus}. Run: {runStatus}.</p>
        <EnvelopeMessages errors={previewSplit.operation} label="Custom preview messages" warnings={previewWarnings} />
        <EnvelopeMessages errors={runSplit.operation} label="Custom run messages" warnings={runWarnings} />
      </section>
      <div className="custom-results">
        {previewSuccess ? <PreviewPanel data={previewSuccess.data} stale={!currentPreview} /> : <section className="panel empty-state"><span className="pill muted">Review inputs to unlock Run</span></section>}
        {completed ? <CompletedResultPanel activeTab={resultTab} busy={busy} data={completed.data}
          errors={[]} identity={{ eyebrow: "Custom analysis", title: completed.title, markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json", idPrefix: "custom-result" }}
          onTabChange={setResultTab} warnings={completed.warnings} /> : null}
      </div>
    </div>
  </div>;
}

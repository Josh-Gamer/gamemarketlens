import { useEffect, useMemo, useRef, useState, type ChangeEvent } from "react";
import TextField from "@mui/material/TextField";

import {
  buildProjectCreateRequest,
  previewCustom,
  runCustom
} from "./customAnalysisApi";
import { isAbortError } from "./api";
import { createProjectMetadata } from "./projectRecordsApi";
import {
  CompletedResultPanel,
  type CompletedResultPanelHandle,
  type DecisionContinuityAvailability,
  type ResultTab
} from "./CompletedResultPanel";
import { EnvelopeMessages } from "./EnvelopeMessages";
import formStyles from "./styles/shared/form.module.css";
import type {
  ApiEnvelope, ApiError, ApiWarning, CustomFormValues, CustomPreviewData,
  CustomPreviewSuccess, CustomRequestSnapshot, CustomRunData,
  CustomWorkspaceStateDescriptor, ManualIntakeFileHandoff, ProjectCreateData,
  ProjectCreateRequest, SavedProjectContextHandoff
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
type SaveStatus = "idle" | "saving" | "saved" | "failed";
type SaveMode = "metadata_only" | "decision_continuity";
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
  manualIntakeHandoff: ManualIntakeFileHandoff | null;
  onHandoffApplied: (handoffId: number) => void;
  onManualIntakeHandoffApplied: (handoffId: number) => void;
  onStateDescriptorChange: (descriptor: CustomWorkspaceStateDescriptor) => void;
}

export function CustomAnalysisWorkspace({
  savedContextHandoff,
  manualIntakeHandoff,
  onHandoffApplied,
  onManualIntakeHandoffApplied,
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
  const [saveCapture, setSaveCapture] = useState<ProjectCreateRequest | null>(null);
  const [saveStatus, setSaveStatus] = useState<SaveStatus>("idle");
  const [saveEnvelope, setSaveEnvelope] = useState<ApiEnvelope<ProjectCreateData> | null>(null);
  const [includeDecisionContinuity, setIncludeDecisionContinuity] = useState(false);
  const [decisionContinuityAvailability, setDecisionContinuityAvailability] =
    useState<DecisionContinuityAvailability>({ available: false, shortlistedCount: 0 });
  const [frozenSaveMode, setFrozenSaveMode] = useState<SaveMode | null>(null);
  const [resultTab, setResultTab] = useState<ResultTab>("review");
  const [savedReference, setSavedReference] = useState<SavedProjectContextHandoff | null>(null);
  const [manualIntakeReference, setManualIntakeReference] = useState<ManualIntakeFileHandoff | null>(null);
  const competitorInput = useRef<HTMLInputElement>(null);
  const feedbackInput = useRef<HTMLInputElement>(null);
  const savedReferenceNotice = useRef<HTMLElement>(null);
  const manualIntakeNotice = useRef<HTMLElement>(null);
  const resultPanelRef = useRef<CompletedResultPanelHandle>(null);
  const previewController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
  const saveController = useRef<AbortController | null>(null);
  const previewRequestId = useRef(0);
  const runRequestId = useRef(0);
  const saveRequestId = useRef(0);
  const saveStatusRef = useRef<SaveStatus>("idle");
  const lastAppliedHandoffId = useRef(0);
  const lastAppliedManualIntakeHandoffId = useRef(0);
  const busy = runStatus === "running";
  const saveBlocking = saveStatus === "saving";
  const formBusy = busy || saveBlocking;
  const stateDescriptor = useMemo<CustomWorkspaceStateDescriptor>(() => ({
    hasContent: Object.values(values).some((value) => value.trim() !== "") ||
      competitors !== null || feedback !== null || previewStatus !== "idle" || runStatus !== "idle" ||
      completed !== null || saveCapture !== null || savedReference !== null || manualIntakeReference !== null,
    busy: previewStatus === "previewing" || runStatus === "running",
    saveBlocking
  }), [values, competitors, feedback, previewStatus, runStatus, completed, saveCapture, savedReference,
    manualIntakeReference, saveBlocking]);

  useEffect(() => {
    onStateDescriptorChange(stateDescriptor);
  }, [onStateDescriptorChange, stateDescriptor]);

  useEffect(() => {
    if (savedReference) savedReferenceNotice.current?.focus();
  }, [savedReference]);

  useEffect(() => {
    if (manualIntakeReference) manualIntakeNotice.current?.focus();
  }, [manualIntakeReference]);

  useEffect(() => {
    saveStatusRef.current = saveStatus;
  }, [saveStatus]);

  useEffect(() => {
    if (!decisionContinuityAvailability.available && frozenSaveMode === null) {
      setIncludeDecisionContinuity(false);
    }
  }, [decisionContinuityAvailability.available, frozenSaveMode]);

  useEffect(() => () => {
    previewController.current?.abort(); runController.current?.abort(); saveController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1; saveRequestId.current += 1;
  }, []);

  function invalidateDraft(): void {
    if (saveStatusRef.current === "saving") return;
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
    setManualIntakeReference(null);
    invalidateDraft();
  }
  function removeFile(kind: "competitors" | "feedback"): void {
    if (kind === "competitors") { setCompetitors(null); if (competitorInput.current) competitorInput.current.value = ""; }
    else { setFeedback(null); if (feedbackInput.current) feedbackInput.current.value = ""; }
    setManualIntakeReference(null);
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
    if (saveStatusRef.current === "saving") return;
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
    if (!previewSuccess || previewSuccess.revision !== revisionRef.current || busy || saveStatusRef.current === "saving") return;
    runController.current?.abort();
    const controller = new AbortController(); runController.current = controller;
    const requestId = ++runRequestId.current;
    setRunStatus("running"); setRunErrors([]); setRunWarnings([]);
    try {
      const envelope = await runCustom(previewSuccess.snapshot, controller.signal);
      if (requestId !== runRequestId.current) return;
      if (envelope.data) {
        const captureResult = buildProjectCreateRequest(
          globalThis.crypto.randomUUID(),
          previewSuccess.snapshot,
          previewSuccess.data,
          envelope.data
        );
        const nextSaveStatus: SaveStatus = captureResult.error ? "failed" : "idle";
        setRunWarnings(envelope.warnings);
        setCompleted({ data: envelope.data, title: previewSuccess.snapshot.values.title.trim(), warnings: envelope.warnings });
        setSaveCapture(captureResult.request); setSaveStatus(nextSaveStatus); saveStatusRef.current = nextSaveStatus;
        setIncludeDecisionContinuity(false);
        setDecisionContinuityAvailability({ available: false, shortlistedCount: 0 });
        setFrozenSaveMode(null);
        setSaveEnvelope(captureResult.error
          ? { data: null, warnings: [], errors: [captureResult.error] }
          : null);
        setResultTab("review"); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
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
  async function saveCompletedRecord(): Promise<void> {
    if (!saveCapture || saveStatusRef.current === "saving" || saveStatusRef.current === "saved" ||
        busy || previewStatus === "previewing") return;
    let request = saveCapture;
    let mode = frozenSaveMode;
    if (mode === null) {
      mode = includeDecisionContinuity ? "decision_continuity" : "metadata_only";
      if (mode === "decision_continuity") {
        const captured = resultPanelRef.current?.captureDecisionContinuity();
        if (!captured || captured.status !== "available") {
          const envelope: ApiEnvelope<ProjectCreateData> = {
            data: null,
            warnings: [],
            errors: [{
              category: "decision_continuity_unavailable",
              message: "Current shortlist and decision context could not be captured safely.",
              field: null
            }]
          };
          setSaveEnvelope(envelope);
          saveStatusRef.current = "failed";
          setSaveStatus("failed");
          return;
        }
        request = { ...saveCapture, decision_continuity_capture: captured.capture };
      }
      setSaveCapture(request);
      setFrozenSaveMode(mode);
    }
    saveController.current?.abort();
    const controller = new AbortController(); saveController.current = controller;
    const requestId = ++saveRequestId.current;
    saveStatusRef.current = "saving"; setSaveStatus("saving"); setSaveEnvelope(null);
    try {
      const envelope = await createProjectMetadata(request, controller.signal);
      if (requestId !== saveRequestId.current) return;
      const expectedRetention = mode === "decision_continuity"
        ? "decision_context_plaintext_json"
        : "metadata_only";
      if (envelope.data && envelope.data.retention !== expectedRetention) {
        setSaveEnvelope({
          data: null,
          warnings: [],
          errors: [{
            category: "invalid_backend_response",
            message: "The backend did not confirm the frozen save mode.",
            field: null
          }]
        });
        saveStatusRef.current = "failed"; setSaveStatus("failed");
        return;
      }
      setSaveEnvelope(envelope);
      const nextStatus: SaveStatus = envelope.data ? "saved" : "failed";
      saveStatusRef.current = nextStatus; setSaveStatus(nextStatus);
    } catch (error) {
      if (requestId !== saveRequestId.current || isAbortError(error)) return;
      saveStatusRef.current = "failed"; setSaveStatus("failed");
    }
  }

  function cancelSave(): void {
    if (saveStatusRef.current !== "saving") return;
    saveController.current?.abort();
    saveRequestId.current += 1;
    saveStatusRef.current = "failed";
    setSaveStatus("failed");
    setSaveEnvelope({
      data: null,
      warnings: [],
      errors: [{
        category: "request_canceled",
        message: "Save canceled. Retry will reuse the same capture ID and frozen payload.",
        field: null
      }]
    });
  }

  function applySavedContext(handoff: SavedProjectContextHandoff): void {
    if (saveStatusRef.current === "saving") return;
    previewController.current?.abort(); runController.current?.abort(); saveController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1; saveRequestId.current += 1;
    const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next);
    setValues({ ...handoff.values }); setCompetitors(null); setFeedback(null);
    if (competitorInput.current) competitorInput.current.value = "";
    if (feedbackInput.current) feedbackInput.current.value = "";
    setLocalErrors({}); setPreviewStatus("idle"); setPreviewSuccess(null);
    setPreviewWarnings([]); setPreviewErrors([]); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
    setCompleted(null); setSaveCapture(null); setSaveStatus("idle"); saveStatusRef.current = "idle"; setSaveEnvelope(null);
    setIncludeDecisionContinuity(false); setFrozenSaveMode(null);
    setDecisionContinuityAvailability({ available: false, shortlistedCount: 0 });
    setResultTab("review"); setManualIntakeReference(null); setSavedReference(handoff);
  }

  useEffect(() => {
    if (!savedContextHandoff || savedContextHandoff.handoffId <= lastAppliedHandoffId.current ||
        saveStatusRef.current === "saving") return;
    lastAppliedHandoffId.current = savedContextHandoff.handoffId;
    applySavedContext(savedContextHandoff);
    onHandoffApplied(savedContextHandoff.handoffId);
  }, [savedContextHandoff, onHandoffApplied, saveBlocking]);

  function applyManualIntakeFiles(handoff: ManualIntakeFileHandoff): void {
    if (saveStatusRef.current === "saving") return;
    previewController.current?.abort(); runController.current?.abort(); saveController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1; saveRequestId.current += 1;
    const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next);
    setValues({ ...EMPTY_VALUES, title: handoff.title, business_question: handoff.businessQuestion }); setCompetitors(handoff.competitorFile); setFeedback(handoff.feedbackFile);
    if (competitorInput.current) competitorInput.current.value = "";
    if (feedbackInput.current) feedbackInput.current.value = "";
    setLocalErrors({}); setPreviewStatus("idle"); setPreviewSuccess(null);
    setPreviewWarnings([]); setPreviewErrors([]); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
    setCompleted(null); setSaveCapture(null); setSaveStatus("idle"); saveStatusRef.current = "idle"; setSaveEnvelope(null);
    setIncludeDecisionContinuity(false); setFrozenSaveMode(null);
    setDecisionContinuityAvailability({ available: false, shortlistedCount: 0 });
    setResultTab("review"); setSavedReference(null); setManualIntakeReference(handoff);
  }

  useEffect(() => {
    if (!manualIntakeHandoff || manualIntakeHandoff.handoffId <= lastAppliedManualIntakeHandoffId.current ||
        saveStatusRef.current === "saving") return;
    lastAppliedManualIntakeHandoffId.current = manualIntakeHandoff.handoffId;
    applyManualIntakeFiles(manualIntakeHandoff);
    onManualIntakeHandoffApplied(manualIntakeHandoff.handoffId);
  }, [manualIntakeHandoff, onManualIntakeHandoffApplied, saveBlocking]);

  function reset(): void {
    if (saveStatusRef.current === "saving") return;
    previewController.current?.abort(); runController.current?.abort(); saveController.current?.abort();
    previewRequestId.current += 1; runRequestId.current += 1; saveRequestId.current += 1;
    const next = revisionRef.current + 1; revisionRef.current = next; setRevision(next);
    setValues(EMPTY_VALUES); setCompetitors(null); setFeedback(null);
    if (competitorInput.current) competitorInput.current.value = "";
    if (feedbackInput.current) feedbackInput.current.value = "";
    setLocalErrors({}); setPreviewStatus("idle"); setPreviewSuccess(null);
    setPreviewWarnings([]); setPreviewErrors([]); setRunStatus("idle"); setRunErrors([]); setRunWarnings([]);
    setCompleted(null); setSaveCapture(null); setSaveStatus("idle"); saveStatusRef.current = "idle"; setSaveEnvelope(null);
    setIncludeDecisionContinuity(false); setFrozenSaveMode(null);
    setDecisionContinuityAvailability({ available: false, shortlistedCount: 0 });
    setResultTab("review"); setSavedReference(null); setManualIntakeReference(null);
  }

  const currentPreview = previewSuccess?.revision === revision;
  const previewSplit = useMemo(() => splitErrors(previewErrors), [previewErrors]);
  const runSplit = useMemo(() => splitErrors(runErrors), [runErrors]);
  const fieldErrors = (field: string) => [...(previewSplit.fields[field] ?? []), ...(runSplit.fields[field] ?? [])];
  const titleBackendErrors = fieldErrors("title");
  const titleHasErrors = Boolean(localErrors.title || titleBackendErrors.length);
  const titleHelperText = titleHasErrors ? <>
    {localErrors.title ? <span>{localErrors.title}</span> : null}
    {titleBackendErrors.map((error, index) => <span key={`${error.category}:${index}`}>
      <strong>{error.category}</strong>: {error.message}
    </span>)}
  </> : undefined;

  const effectiveSaveMode = frozenSaveMode ?? (
    includeDecisionContinuity ? "decision_continuity" : "metadata_only"
  );
  const continuitySelected = effectiveSaveMode === "decision_continuity";

  return <div className="custom-workspace">
    <div className="layout">
      <section aria-labelledby="custom-form-heading" className="panel custom-form-panel">
        <div className="section-heading"><h2 id="custom-form-heading" tabIndex={-1}>Custom analysis</h2><span className="pill muted">Revision {revision}</span></div>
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
        {manualIntakeReference ? <section aria-labelledby="manual-intake-reference-heading" className="saved-reference-notice" ref={manualIntakeNotice} tabIndex={-1}>
          <h3 id="manual-intake-reference-heading">Manual Intake files — fresh current-run inputs</h3>
          <p><strong>{manualIntakeReference.competitorCount} competitor and {manualIntakeReference.feedbackCount} feedback mappings</strong> were serialized into <code>competitors.csv</code> and <code>player_feedback.csv</code>.</p>
          {manualIntakeReference.title ? <>
            <p><strong>Copied game title:</strong> {manualIntakeReference.title}</p>
            {manualIntakeReference.businessQuestion ? <p><strong>Copied research objective:</strong> {manualIntakeReference.businessQuestion}</p> : null}
            <p>The copied title and research objective are user-supplied scope, not evidence or external verification.</p>
          </> : <p>No confirmed game setup was copied. Enter the title manually before reviewing inputs.</p>}
          <p>The browser constructed these new File objects from explicit structured workbench input. Nothing was written to disk, and analyst-only notes were excluded.</p>
          <p>The files are not accepted evidence yet. Review Inputs must succeed before Run is enabled; backend ingestion and normalization remain the authority for <code>cmp-*</code> and <code>fb-*</code> evidence.</p>
        </section> : null}
        <div className="form-grid">
          <TextField
            className={formStyles.titleField}
            disabled={formBusy}
            error={titleHasErrors}
            helperText={titleHelperText}
            id="custom-analysis-title"
            label="Title"
            onChange={(event) => changeValue("title", event.target.value)}
            slotProps={{ formHelperText: { className: formStyles.helperText, role: "alert" } }}
            value={values.title}
          />
          {OPTIONAL_FIELDS.map(([field, label]) => <div className="field-group" key={field}>
            <label>{label}<textarea aria-invalid={Boolean(localErrors[field] || fieldErrors(field).length)} disabled={formBusy} value={values[field]} onChange={(e) => changeValue(field, e.target.value)} /></label>
            <span className={values[field].length > 500 ? "character-count over" : "character-count"}>{values[field].length}/500</span>
            {field === "platforms" ? <small>Use semicolon-separated values, for example: PC; Nintendo Switch.</small> : null}
            <FieldMessages backend={fieldErrors(field)} local={localErrors[field]} />
          </div>)}
          <div className="file-field"><label>Competitor CSV<input accept=".csv" disabled={formBusy} ref={competitorInput} type="file" onChange={(e) => changeFile("competitors", e)} /></label>
            <small>Required columns: name, genre, platforms, positioning, differentiators, source_label, source_url. Optional: source_type.</small>
            {competitors ? <div className="file-summary"><span>{safeFilename(competitors)} — {formatFileSize(competitors.size)}</span><button disabled={formBusy} type="button" onClick={() => removeFile("competitors")}>Remove competitor file</button></div> : null}
            <FieldMessages backend={fieldErrors("competitors")} local={localErrors.competitors} /></div>
          <div className="file-field"><label>Player feedback TXT or CSV<input accept=".txt,.csv" disabled={formBusy} ref={feedbackInput} type="file" onChange={(e) => changeFile("feedback", e)} /></label>
            <small>TXT: &lt;source label&gt;&lt;TAB&gt;&lt;feedback&gt;. CSV requires source_label and feedback; source_url and source_type are optional.</small>
            {feedback ? <div className="file-summary"><span>{safeFilename(feedback)} — {formatFileSize(feedback.size)}</span><button disabled={formBusy} type="button" onClick={() => removeFile("feedback")}>Remove feedback file</button></div> : null}
            <FieldMessages backend={fieldErrors("feedback")} local={localErrors.feedback} /></div>
        </div>
        <div className="workflow-actions">
          <button className="primary-button" disabled={formBusy || previewStatus === "previewing"} type="button" onClick={() => void reviewInputs()}>
            {previewStatus === "previewing" ? "Reviewing…" : previewSuccess ? "Review inputs again" : "Review inputs"}</button>
          {previewStatus === "previewing" ? <button type="button" onClick={() => { previewController.current?.abort(); previewRequestId.current += 1; setPreviewStatus(previewSuccess?.revision === revisionRef.current ? "current" : previewSuccess ? "stale" : "idle"); }}>Cancel review</button> : null}
          <button className="primary-button" disabled={!currentPreview || formBusy || previewStatus === "previewing"} type="button" onClick={() => void runAnalysis()}>
            {busy ? "Running…" : "Run analysis"}</button>
          {busy ? <button type="button" onClick={() => { runController.current?.abort(); runRequestId.current += 1; setRunStatus("idle"); }}>Cancel run</button> : null}
          <button disabled={saveBlocking} type="button" onClick={reset}>Start new analysis</button>
        </div>
        <p aria-live="polite" className="workflow-status">Preview: {previewStatus}. Run: {runStatus}.</p>
        <EnvelopeMessages errors={previewSplit.operation} label="Custom preview messages" warnings={previewWarnings} />
        <EnvelopeMessages errors={runSplit.operation} label="Custom run messages" warnings={runWarnings} />
      </section>
      <div className="custom-results">
        {previewSuccess ? <PreviewPanel data={previewSuccess.data} stale={!currentPreview} /> : <section className="panel empty-state"><span className="pill muted">Review inputs to unlock Run</span></section>}
        {completed ? <>
          <CompletedResultPanel activeTab={resultTab} busy={busy} data={completed.data}
            errors={[]} identity={{ eyebrow: "Custom analysis", title: completed.title, markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json", idPrefix: "custom-result" }}
            onDecisionContinuityAvailabilityChange={setDecisionContinuityAvailability}
            onTabChange={setResultTab} ref={resultPanelRef} warnings={completed.warnings} />
          <section aria-labelledby="save-metadata-heading" className="panel save-panel">
            <div className="section-heading"><h2 id="save-metadata-heading">Save completed analysis</h2>
              <span className={saveStatus === "saved" ? "pill ok" : saveStatus === "failed" ? "pill danger" : "pill muted"}>{saveStatus}</span>
            </div>
            <p>{continuitySelected
              ? "This save includes display-safe run metadata plus the current shortlisted decision context."
              : "This saves title/context, display-safe input labels, input-review facts, and safe run metadata only."}</p>
            <label className="save-option">
              <input aria-describedby={continuitySelected
                ? "decision-continuity-help decision-continuity-disclosure"
                : "decision-continuity-help"}
                checked={continuitySelected}
                disabled={!decisionContinuityAvailability.available || frozenSaveMode !== null ||
                  saveStatus === "saving" || saveStatus === "saved"}
                onChange={(event) => setIncludeDecisionContinuity(event.target.checked)}
                type="checkbox" />
              Include current shortlist and decision context
            </label>
            <p className="boundary-note" id="decision-continuity-help">
              {decisionContinuityAvailability.available
                ? `${decisionContinuityAvailability.shortlistedCount} shortlisted item${decisionContinuityAvailability.shortlistedCount === 1 ? "" : "s"} available.`
                : "Select at least one item in an available Structured Review to enable continuity capture."}
            </p>
            {continuitySelected ? <div className="privacy-disclosure" id="decision-continuity-disclosure">
              <p><strong>Plaintext local retention.</strong> Saved decision context is stored as plaintext JSON under the configured local Project Records storage root. There is no application-layer encryption.</p>
              <p>It may contain analyst notes (sensitive commercial judgment), generated analysis text, source URLs, and referenced normalized evidence. It is retained until explicit project or internal run deletion; there is no automatic TTL.</p>
              <p>Backups or cloud-synced folders are outside application control, and secure erase is not guaranteed. Raw upload files and full report exports are not stored.</p>
            </div> : null}
            <div className="workflow-actions">
              <button className="primary-button" disabled={!saveCapture || saveStatus === "saving" ||
                saveStatus === "saved" || busy || previewStatus === "previewing" ||
                (continuitySelected && frozenSaveMode === null && !decisionContinuityAvailability.available)}
                type="button" onClick={() => void saveCompletedRecord()}>
                {saveStatus === "saving" ? "Saving…" : saveStatus === "failed"
                  ? saveCapture ? `Retry ${continuitySelected ? "decision context" : "metadata"} save`
                    : continuitySelected ? "Decision context unavailable" : "Metadata unavailable"
                  : saveStatus === "saved"
                    ? continuitySelected ? "Decision context saved" : "Metadata saved"
                    : `Save ${continuitySelected ? "decision context" : "metadata record"}`}
              </button>
              {saveStatus === "saving" ? <button type="button" onClick={cancelSave}>Cancel save</button> : null}
            </div>
            {saveStatus === "saving" ? <p aria-live="polite">{continuitySelected
              ? "Decision-context save in progress. Editing, reset, and saved-context replacement are temporarily unavailable."
              : "Metadata save in progress. Editing, reset, and saved-context replacement are temporarily unavailable."}</p> : null}
            {saveStatus === "saved" && saveEnvelope?.data ? <div className="save-success" role="status">
              <p><strong>{saveEnvelope.data.retention === "decision_context_plaintext_json" ? "Decision context saved." : "Metadata saved."}</strong> Project ID: <code>{saveEnvelope.data.project.project_id}</code></p>
              {saveEnvelope.data.retention === "decision_context_plaintext_json"
                ? <ul><li>Raw files not retained.</li><li>Full Markdown/JSON exports not retained.</li></ul>
                : <ul><li>Files not retained.</li><li>Generated outputs not retained.</li></ul>}
              <p>Refresh Project Records to inspect this record.</p>
            </div> : null}
            {saveStatus === "failed" ? <>
              <p role="alert">{saveCapture
                ? continuitySelected
                  ? "The decision-context save did not complete. The current result and triage remain available; retry reuses the same capture ID and frozen payload."
                  : "Metadata was not saved. The completed result and downloads remain available; retry uses the same capture."
                : "Metadata cannot be saved because the completed run returned inconsistent safe metadata. The completed result and downloads remain available."}</p>
              <EnvelopeMessages errors={saveEnvelope?.errors ?? []}
                label={continuitySelected ? "Decision-context save messages" : "Metadata save messages"}
                warnings={saveEnvelope?.warnings ?? []} />
            </> : null}
          </section>
        </> : null}
      </div>
    </div>
  </div>;
}

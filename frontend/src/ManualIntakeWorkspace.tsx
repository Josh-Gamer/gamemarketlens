import { useEffect, useMemo, useRef, useState } from "react";
import {
  MAX_FEEDBACK_BATCH_RECORDS,
  buildManualIntakeFiles,
  competitorCandidateIsComplete,
  createCompetitorCandidate,
  createFeedbackCandidate,
  feedbackCandidateIsComplete,
  manualIntakeReadiness,
  parseFeedbackBatch,
  type CompetitorMappingCandidate,
  type FeedbackBatchParseError,
  type FeedbackMappingCandidate,
  type ManualIntakeFiles,
  type ManualIntakeReviewState
} from "./manualIntake";

const REVIEW_OPTIONS: ReadonlyArray<[ManualIntakeReviewState, string]> = [
  ["candidate", "Candidate"],
  ["approved_for_mapping", "Approved for mapping"],
  ["deferred", "Deferred"],
  ["excluded", "Excluded"]
];

type NoteUpdate = Partial<Pick<
  CompetitorMappingCandidate,
  "provenance_note" | "boundary_reuse_note" | "review_note" | "decision_reason"
>>;

function reviewStateLabel(state: ManualIntakeReviewState): string {
  return REVIEW_OPTIONS.find(([value]) => value === state)?.[1] ?? state;
}

function CandidateNotes({
  prefix,
  candidate,
  onChange
}: {
  prefix: string;
  candidate: CompetitorMappingCandidate | FeedbackMappingCandidate;
  onChange: (update: NoteUpdate) => void;
}) {
  return <div className="candidate-notes">
    <label><span>Provenance note</span><textarea aria-label={`${prefix} provenance note`} value={candidate.provenance_note}
      onChange={(event) => onChange({ provenance_note: event.target.value })} /></label>
    <label><span>Boundary / reuse note</span><textarea aria-label={`${prefix} boundary or reuse note`} value={candidate.boundary_reuse_note}
      onChange={(event) => onChange({ boundary_reuse_note: event.target.value })} /></label>
    <label><span>Review note</span><textarea aria-label={`${prefix} review note`} value={candidate.review_note}
      onChange={(event) => onChange({ review_note: event.target.value })} /></label>
    <label><span>Deferral / exclusion reason</span><textarea aria-label={`${prefix} deferral or exclusion reason`} value={candidate.decision_reason}
      onChange={(event) => onChange({ decision_reason: event.target.value })} /></label>
    <p className="analyst-note-boundary">Analyst-only notes stay in this volatile workbench and are never included in generated files.</p>
  </div>;
}

function ReviewStateControl({
  prefix,
  state,
  onChange
}: {
  prefix: string;
  state: ManualIntakeReviewState;
  onChange: (state: ManualIntakeReviewState) => void;
}) {
  return <label><span>Review state</span>
    <select aria-label={`${prefix} review state`} value={state}
      onChange={(event) => onChange(event.target.value as ManualIntakeReviewState)}>
      {REVIEW_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
  </label>;
}

function CompetitorCandidateCard({
  candidate,
  index,
  onChange,
  onRemove
}: {
  candidate: CompetitorMappingCandidate;
  index: number;
  onChange: (update: Partial<CompetitorMappingCandidate>) => void;
  onRemove: () => void;
}) {
  const prefix = `Competitor candidate ${index + 1}`;
  const approvedAndIncomplete = candidate.review_state === "approved_for_mapping" && !competitorCandidateIsComplete(candidate);
  return <fieldset className="candidate-card">
    <legend>{prefix}</legend>
    <div className="candidate-card-heading"><span className={candidate.review_state === "approved_for_mapping" ? "pill ok" : "pill muted"}>
      {reviewStateLabel(candidate.review_state)}</span>
      <button type="button" onClick={onRemove}>Remove {prefix.toLowerCase()}</button></div>
    <div className="candidate-fields">
      <label><span>Name</span><input aria-invalid={approvedAndIncomplete && !candidate.name.trim()} aria-label={`${prefix} name`} value={candidate.name}
        onChange={(event) => onChange({ name: event.target.value })} /></label>
      <label><span>Genre</span><input aria-invalid={approvedAndIncomplete && !candidate.genre.trim()} aria-label={`${prefix} genre`} value={candidate.genre}
        onChange={(event) => onChange({ genre: event.target.value })} /></label>
      <label><span>Platforms (one value per line)</span><textarea aria-invalid={approvedAndIncomplete && !candidate.platforms.trim()} aria-label={`${prefix} platforms`} value={candidate.platforms}
        onChange={(event) => onChange({ platforms: event.target.value })} /></label>
      <label><span>Positioning</span><textarea aria-invalid={approvedAndIncomplete && !candidate.positioning.trim()} aria-label={`${prefix} positioning`} value={candidate.positioning}
        onChange={(event) => onChange({ positioning: event.target.value })} /></label>
      <label><span>Differentiators (one value per line)</span><textarea aria-invalid={approvedAndIncomplete && !candidate.differentiators.trim()} aria-label={`${prefix} differentiators`} value={candidate.differentiators}
        onChange={(event) => onChange({ differentiators: event.target.value })} /></label>
      <label><span>Source label</span><input aria-invalid={approvedAndIncomplete && !candidate.source_label.trim()} aria-label={`${prefix} source label`} value={candidate.source_label}
        onChange={(event) => onChange({ source_label: event.target.value })} /></label>
      <label><span>Source URL</span><input aria-invalid={approvedAndIncomplete && !candidate.source_url.trim()} aria-label={`${prefix} source URL`} value={candidate.source_url}
        onChange={(event) => onChange({ source_url: event.target.value })} /></label>
      <label><span>Source type (optional)</span><input aria-label={`${prefix} source type`} value={candidate.source_type}
        onChange={(event) => onChange({ source_type: event.target.value })} /></label>
      <ReviewStateControl prefix={prefix} state={candidate.review_state}
        onChange={(review_state) => onChange({ review_state })} />
    </div>
    {approvedAndIncomplete ? <p className="candidate-error" role="alert">Complete every required competitor mapping field before handoff.</p> : null}
    <CandidateNotes candidate={candidate} prefix={prefix} onChange={onChange} />
  </fieldset>;
}

function FeedbackCandidateCard({
  candidate,
  index,
  onChange,
  onRemove
}: {
  candidate: FeedbackMappingCandidate;
  index: number;
  onChange: (update: Partial<FeedbackMappingCandidate>) => void;
  onRemove: () => void;
}) {
  const prefix = `Feedback candidate ${index + 1}`;
  const approvedAndIncomplete = candidate.review_state === "approved_for_mapping" && !feedbackCandidateIsComplete(candidate);
  return <fieldset className="candidate-card">
    <legend>{prefix}</legend>
    <div className="candidate-card-heading"><span className={candidate.review_state === "approved_for_mapping" ? "pill ok" : "pill muted"}>
      {reviewStateLabel(candidate.review_state)}</span>
      <button type="button" onClick={onRemove}>Remove {prefix.toLowerCase()}</button></div>
    <div className="candidate-fields">
      <label><span>Source label</span><input aria-invalid={approvedAndIncomplete && !candidate.source_label.trim()} aria-label={`${prefix} source label`} id={`${candidate.id}-source-label`} value={candidate.source_label}
        onChange={(event) => onChange({ source_label: event.target.value })} /></label>
      <label><span>Source URL (optional)</span><input aria-label={`${prefix} source URL`} value={candidate.source_url}
        onChange={(event) => onChange({ source_url: event.target.value })} /></label>
      <label><span>Source type (optional)</span><input aria-label={`${prefix} source type`} value={candidate.source_type}
        onChange={(event) => onChange({ source_type: event.target.value })} /></label>
      <label className="candidate-wide"><span>Feedback</span><textarea aria-invalid={approvedAndIncomplete && !candidate.feedback.trim()} aria-label={`${prefix} feedback`} value={candidate.feedback}
        onChange={(event) => onChange({ feedback: event.target.value })} /></label>
      <ReviewStateControl prefix={prefix} state={candidate.review_state}
        onChange={(review_state) => onChange({ review_state })} />
    </div>
    {approvedAndIncomplete ? <p className="candidate-error" role="alert">Complete the source label and feedback before handoff.</p> : null}
    <CandidateNotes candidate={candidate} prefix={prefix} onChange={onChange} />
  </fieldset>;
}

interface ManualIntakeWorkspaceProps {
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onRequestHandoff: (files: ManualIntakeFiles) => void;
}

export function ManualIntakeWorkspace({
  handoffDisabled = false,
  handoffDisabledReason,
  onRequestHandoff
}: ManualIntakeWorkspaceProps) {
  const [competitors, setCompetitors] = useState<CompetitorMappingCandidate[]>([]);
  const [feedback, setFeedback] = useState<FeedbackMappingCandidate[]>([]);
  const [statusMessage, setStatusMessage] = useState("No approved mappings have been prepared.");
  const [batchText, setBatchText] = useState("");
  const [batchErrors, setBatchErrors] = useState<FeedbackBatchParseError[]>([]);
  const [batchStatusMessage, setBatchStatusMessage] = useState("");
  const [batchFocusTarget, setBatchFocusTarget] = useState<"errors" | string | null>(null);
  const nextCompetitorId = useRef(0);
  const nextFeedbackId = useRef(0);
  const batchErrorSummary = useRef<HTMLDivElement>(null);
  const readiness = useMemo(() => manualIntakeReadiness(competitors, feedback), [competitors, feedback]);

  useEffect(() => {
    if (!batchFocusTarget) return;
    const target = batchFocusTarget === "errors"
      ? batchErrorSummary.current
      : document.getElementById(`${batchFocusTarget}-source-label`);
    target?.focus();
    setBatchFocusTarget(null);
  }, [batchFocusTarget]);

  function createFeedbackBatchCandidates(): void {
    const result = parseFeedbackBatch(batchText);
    if (!result.success) {
      setBatchErrors(result.errors);
      setBatchStatusMessage("");
      setBatchFocusTarget("errors");
      return;
    }

    const firstIdNumber = nextFeedbackId.current + 1;
    const candidates = result.records.map((record, index) => ({
      ...createFeedbackCandidate(`feedback-${firstIdNumber + index}`),
      source_label: record.source_label,
      feedback: record.feedback
    }));
    nextFeedbackId.current += candidates.length;
    setFeedback((current) => [...current, ...candidates]);
    setBatchText("");
    setBatchErrors([]);
    setBatchStatusMessage(`Created ${candidates.length} feedback candidate${candidates.length === 1 ? "" : "s"}.`);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    setBatchFocusTarget(candidates[0].id);
  }

  function updateCompetitor(id: string, update: Partial<CompetitorMappingCandidate>): void {
    setCompetitors((current) => current.map((candidate) => candidate.id === id ? { ...candidate, ...update } : candidate));
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
  }
  function updateFeedback(id: string, update: Partial<FeedbackMappingCandidate>): void {
    setFeedback((current) => current.map((candidate) => candidate.id === id ? { ...candidate, ...update } : candidate));
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
  }
  function requestHandoff(): void {
    if (!readiness.ready || handoffDisabled) return;
    const files = buildManualIntakeFiles(competitors, feedback);
    setStatusMessage(`Prepared ${files.competitorCount} competitor and ${files.feedbackCount} feedback mapping for Custom Analysis.`);
    onRequestHandoff(files);
  }
  function resetWorkspace(): void {
    setCompetitors([]); setFeedback([]);
    setBatchText(""); setBatchErrors([]); setBatchStatusMessage(""); setBatchFocusTarget(null);
    nextCompetitorId.current = 0; nextFeedbackId.current = 0;
    setStatusMessage("Manual Intake workspace reset. Volatile candidates, batch text, and notes were discarded.");
  }

  const handoffReason = handoffDisabled ? handoffDisabledReason
    : readiness.approvedCompetitorCount === 0 || readiness.approvedFeedbackCount === 0
      ? "Approve at least one competitor candidate and one feedback candidate for mapping."
      : !readiness.allApprovedRowsComplete
        ? "Complete every required field on approved candidates."
        : "Approved mappings are ready for a new Custom Analysis draft.";

  return <div className="manual-intake-workspace">
    <section aria-labelledby="manual-intake-heading" className="panel manual-intake-intro">
      <div className="section-heading"><div><p className="eyebrow">Ephemeral human review helper</p><h2 id="manual-intake-heading">Manual Intake</h2></div>
        <span className="pill muted">Memory only</span></div>
      <p>Organize manually entered mapping candidates, then explicitly approve only the rows that should become fresh in-memory Custom Analysis files.</p>
      <p className="boundary-note"><strong>Candidates are not accepted evidence.</strong> Approval only permits mapping. The existing backend ingestion and normalization path remains the only authority that can create <code>cmp-*</code> or <code>fb-*</code> evidence.</p>
      <ul className="boundary-list"><li>No browser or filesystem retention.</li><li>No backend request from this workbench.</li>
        <li>No external file reading, URL fetch or validation, scoring, ranking, or automatic approval.</li>
        <li>Refresh, reset, or browser close may discard every candidate and analyst note.</li></ul>
    </section>
    <div className="manual-intake-columns">
      <section aria-labelledby="competitor-candidates-heading" className="panel">
        <div className="section-heading"><h2 id="competitor-candidates-heading">Competitor mapping candidates</h2>
          <span className="pill muted">{competitors.length}</span></div>
        <button className="primary-button" type="button" onClick={() => setCompetitors((current) => [
          ...current, createCompetitorCandidate(`competitor-${++nextCompetitorId.current}`)
        ])}>Add competitor candidate</button>
        <div className="candidate-list">{competitors.map((candidate, index) => <CompetitorCandidateCard candidate={candidate} index={index} key={candidate.id}
          onChange={(update) => updateCompetitor(candidate.id, update)} onRemove={() => setCompetitors((current) => current.filter((item) => item.id !== candidate.id))} />)}</div>
      </section>
      <section aria-labelledby="feedback-candidates-heading" className="panel">
        <div className="section-heading"><h2 id="feedback-candidates-heading">Player-feedback mapping candidates</h2>
          <span className="pill muted">{feedback.length}</span></div>
        <section aria-labelledby="feedback-batch-heading" className="feedback-batch-panel">
          <h3 id="feedback-batch-heading">Create feedback candidates in a batch</h3>
          <p id="feedback-batch-help">Paste or enter one non-empty record per line in the exact format <code>&lt;source label&gt;&lt;TAB&gt;&lt;feedback&gt;</code>. A real tab is required; duplicates and input order are preserved. Maximum {MAX_FEEDBACK_BATCH_RECORDS} records.</p>
          <label className="feedback-batch-field" htmlFor="feedback-batch-text"><span>Feedback batch</span>
            <textarea aria-describedby={batchErrors.length ? "feedback-batch-help feedback-batch-errors" : "feedback-batch-help"}
              aria-errormessage={batchErrors.length ? "feedback-batch-errors" : undefined} aria-invalid={batchErrors.length > 0}
              id="feedback-batch-text" value={batchText} onChange={(event) => setBatchText(event.target.value)} /></label>
          <button className="primary-button" disabled={batchText.trim() === ""} type="button" onClick={createFeedbackBatchCandidates}>Create feedback candidates</button>
          {batchErrors.length ? <div className="feedback-batch-errors" id="feedback-batch-errors" ref={batchErrorSummary} role="alert" tabIndex={-1}>
            <h4>Feedback batch was not created</h4>
            <p>Fix every listed line and submit the complete batch again.</p>
            <ul>{batchErrors.map((error, index) => <li key={`${error.code}:${error.lineNumber}:${index}`}>
              Line {error.lineNumber}: {error.message}</li>)}</ul>
          </div> : null}
          <p aria-live="polite" className="workflow-status" role="status">{batchStatusMessage}</p>
        </section>
        <button className="primary-button" type="button" onClick={() => setFeedback((current) => [
          ...current, createFeedbackCandidate(`feedback-${++nextFeedbackId.current}`)
        ])}>Add feedback candidate</button>
        <div className="candidate-list">{feedback.map((candidate, index) => <FeedbackCandidateCard candidate={candidate} index={index} key={candidate.id}
          onChange={(update) => updateFeedback(candidate.id, update)} onRemove={() => setFeedback((current) => current.filter((item) => item.id !== candidate.id))} />)}</div>
      </section>
    </div>
    <section aria-labelledby="manual-handoff-heading" className="panel manual-handoff-panel">
      <div><h2 id="manual-handoff-heading">Approved mapping handoff</h2>
        <p>{readiness.approvedCompetitorCount} approved competitor; {readiness.approvedFeedbackCount} approved feedback.</p>
        <p>{handoffReason}</p></div>
      <div className="workflow-actions"><button className="primary-button" disabled={!readiness.ready || handoffDisabled}
        id="manual-intake-handoff-trigger" type="button" onClick={requestHandoff}>Use approved mappings in Custom Analysis</button>
        <button type="button" onClick={resetWorkspace}>Reset Manual Intake</button></div>
      <p aria-live="polite" className="workflow-status">{statusMessage}</p>
    </section>
  </div>;
}

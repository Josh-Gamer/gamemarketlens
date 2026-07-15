import { useEffect, useMemo, useRef, useState } from "react";
import {
  MANUAL_INTAKE_FILTER_OPTIONS,
  MAX_FEEDBACK_BATCH_RECORDS,
  buildManualIntakeFiles,
  competitorCandidateMatchesFilter,
  createCompetitorCandidate,
  createFeedbackCandidate,
  feedbackCandidateMatchesFilter,
  manualIntakeFilterCounts,
  manualIntakeReadiness,
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  parseFeedbackBatch,
  type CompetitorMappingCandidate,
  type FeedbackBatchParseError,
  type FeedbackMappingCandidate,
  type ManualIntakeCandidateFilter,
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
  const option = REVIEW_OPTIONS.find(([value]) => value === state);
  return option?.[1] ?? state;
}

function candidateFilterLabel(filter: ManualIntakeCandidateFilter): string {
  return MANUAL_INTAKE_FILTER_OPTIONS.find((option) => option.key === filter)?.label ?? filter;
}

function mappingReadinessMessage(
  state: ManualIntakeReviewState,
  missingFields: string[]
): string {
  if (state === "candidate") return "Not selected for mapping.";
  if (state === "approved_for_mapping") {
    return missingFields.length
      ? `Approved for mapping — missing: ${missingFields.join(", ")}.`
      : "Approved for mapping — ready for handoff.";
  }
  if (state === "deferred") return "Deferred — not included in handoff.";
  return "Excluded — not included in handoff.";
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
    <label><span>Provenance note (optional)</span><textarea aria-label={`${prefix} provenance note`} value={candidate.provenance_note}
      onChange={(event) => onChange({ provenance_note: event.target.value })} /></label>
    <label><span>Boundary / reuse note (optional)</span><textarea aria-label={`${prefix} boundary or reuse note`} value={candidate.boundary_reuse_note}
      onChange={(event) => onChange({ boundary_reuse_note: event.target.value })} /></label>
    <label><span>Review note (optional)</span><textarea aria-label={`${prefix} review note`} value={candidate.review_note}
      onChange={(event) => onChange({ review_note: event.target.value })} /></label>
    <label><span>Deferral / exclusion reason (optional; for Deferred or Excluded decisions only)</span>
      <textarea aria-label={`${prefix} deferral or exclusion reason`} value={candidate.decision_reason}
        onChange={(event) => onChange({ decision_reason: event.target.value })} /></label>
    <p className="analyst-note-boundary">Analyst-only notes are optional, stay in this volatile workbench, and are excluded from generated files. Changing review state does not clear existing note values.</p>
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
    <small>Approved for mapping controls inclusion in the generated CSV only. It is not evidence acceptance.</small>
  </label>;
}

function CompetitorCandidateCard({
  candidate,
  index,
  isCollapsed,
  onChange,
  onRemove,
  onToggle
}: {
  candidate: CompetitorMappingCandidate;
  index: number;
  isCollapsed: boolean;
  onChange: (update: Partial<CompetitorMappingCandidate>) => void;
  onRemove: () => void;
  onToggle: () => void;
}) {
  const prefix = `Competitor candidate ${index + 1}`;
  const detailsId = `${candidate.id}-details`;
  const missingFields = missingCompetitorMappingFields(candidate);
  const approvedAndIncomplete =
    candidate.review_state === "approved_for_mapping" && missingFields.length > 0;
  const primaryLabel = candidate.name.trim() || "Unnamed competitor";
  return <fieldset className={isCollapsed ? "candidate-card collapsed" : "candidate-card"}>
    <legend>{prefix}</legend>
    <div className="candidate-card-heading"><span className={candidate.review_state === "approved_for_mapping" ? "pill ok" : "pill muted"}>
      {reviewStateLabel(candidate.review_state)}</span>
      <div className="candidate-card-actions">
        <button aria-controls={detailsId} aria-expanded={!isCollapsed}
          aria-label={`${isCollapsed ? "Expand" : "Collapse"} ${prefix.toLowerCase()}`}
          type="button" onClick={onToggle}>{isCollapsed ? "Expand" : "Collapse"}</button>
        <button type="button" onClick={onRemove}>Remove {prefix.toLowerCase()}</button>
      </div>
    </div>
    {isCollapsed ? <div aria-label={`${prefix} summary`} className="candidate-card-summary" role="group">
      <strong>{primaryLabel}</strong>
      <span>Original card: {prefix}</span>
      <span>Candidate type: Competitor</span>
      <span>Review state: {reviewStateLabel(candidate.review_state)}</span>
      <span>Mapping readiness: {mappingReadinessMessage(candidate.review_state, missingFields)}</span>
    </div> : null}
    <div className="candidate-card-details" hidden={isCollapsed} id={detailsId}>
      <div className="candidate-fields">
        <label><span>Name (required)</span><input aria-invalid={approvedAndIncomplete && missingFields.includes("Name")} aria-label={`${prefix} name`} value={candidate.name}
          onChange={(event) => onChange({ name: event.target.value })} /></label>
        <label><span>Genre (required)</span><input aria-invalid={approvedAndIncomplete && missingFields.includes("Genre")} aria-label={`${prefix} genre`} value={candidate.genre}
          onChange={(event) => onChange({ genre: event.target.value })} /></label>
        <label><span>Platforms (required; one value per line)</span><textarea aria-invalid={approvedAndIncomplete && missingFields.includes("Platforms")} aria-label={`${prefix} platforms`} value={candidate.platforms}
          onChange={(event) => onChange({ platforms: event.target.value })} /></label>
        <label><span>Positioning (required)</span><textarea aria-invalid={approvedAndIncomplete && missingFields.includes("Positioning")} aria-label={`${prefix} positioning`} value={candidate.positioning}
          onChange={(event) => onChange({ positioning: event.target.value })} /></label>
        <label><span>Differentiators (required; one value per line)</span><textarea aria-invalid={approvedAndIncomplete && missingFields.includes("Differentiators")} aria-label={`${prefix} differentiators`} value={candidate.differentiators}
          onChange={(event) => onChange({ differentiators: event.target.value })} /></label>
        <label><span>Source label (required)</span><input aria-invalid={approvedAndIncomplete && missingFields.includes("Source label")} aria-label={`${prefix} source label`} value={candidate.source_label}
          onChange={(event) => onChange({ source_label: event.target.value })} /></label>
        <label><span>Source URL (required)</span><input aria-invalid={approvedAndIncomplete && missingFields.includes("Source URL")} aria-label={`${prefix} source URL`} value={candidate.source_url}
          onChange={(event) => onChange({ source_url: event.target.value })} />
          <small>Required for competitor mapping metadata. The URL is not fetched or validated.</small></label>
        <label><span>Source type (optional)</span><input aria-label={`${prefix} source type`} value={candidate.source_type}
          onChange={(event) => onChange({ source_type: event.target.value })} /></label>
        <ReviewStateControl prefix={prefix} state={candidate.review_state}
          onChange={(review_state) => onChange({ review_state })} />
      </div>
      <p className={approvedAndIncomplete ? "candidate-readiness incomplete" : "candidate-readiness"}>
        {mappingReadinessMessage(candidate.review_state, missingFields)}
      </p>
      <CandidateNotes candidate={candidate} prefix={prefix} onChange={onChange} />
    </div>
  </fieldset>;
}

function FeedbackCandidateCard({
  candidate,
  index,
  isCollapsed,
  onChange,
  onRemove,
  onToggle
}: {
  candidate: FeedbackMappingCandidate;
  index: number;
  isCollapsed: boolean;
  onChange: (update: Partial<FeedbackMappingCandidate>) => void;
  onRemove: () => void;
  onToggle: () => void;
}) {
  const prefix = `Feedback candidate ${index + 1}`;
  const detailsId = `${candidate.id}-details`;
  const missingFields = missingFeedbackMappingFields(candidate);
  const approvedAndIncomplete =
    candidate.review_state === "approved_for_mapping" && missingFields.length > 0;
  const primaryLabel = candidate.source_label.trim() || "Unnamed feedback source";
  return <fieldset className={isCollapsed ? "candidate-card collapsed" : "candidate-card"}>
    <legend>{prefix}</legend>
    <div className="candidate-card-heading"><span className={candidate.review_state === "approved_for_mapping" ? "pill ok" : "pill muted"}>
      {reviewStateLabel(candidate.review_state)}</span>
      <div className="candidate-card-actions">
        <button aria-controls={detailsId} aria-expanded={!isCollapsed}
          aria-label={`${isCollapsed ? "Expand" : "Collapse"} ${prefix.toLowerCase()}`}
          type="button" onClick={onToggle}>{isCollapsed ? "Expand" : "Collapse"}</button>
        <button type="button" onClick={onRemove}>Remove {prefix.toLowerCase()}</button>
      </div>
    </div>
    {isCollapsed ? <div aria-label={`${prefix} summary`} className="candidate-card-summary" role="group">
      <strong>{primaryLabel}</strong>
      <span>Original card: {prefix}</span>
      <span>Candidate type: Feedback</span>
      <span>Review state: {reviewStateLabel(candidate.review_state)}</span>
      <span>Mapping readiness: {mappingReadinessMessage(candidate.review_state, missingFields)}</span>
    </div> : null}
    <div className="candidate-card-details" hidden={isCollapsed} id={detailsId}>
      <div className="candidate-fields">
        <label><span>Source label (required)</span><input aria-invalid={approvedAndIncomplete && missingFields.includes("Source label")} aria-label={`${prefix} source label`} id={`${candidate.id}-source-label`} value={candidate.source_label}
          onChange={(event) => onChange({ source_label: event.target.value })} /></label>
        <label><span>Source URL (optional)</span><input aria-label={`${prefix} source URL`} value={candidate.source_url}
          onChange={(event) => onChange({ source_url: event.target.value })} /></label>
        <label><span>Source type (optional)</span><input aria-label={`${prefix} source type`} value={candidate.source_type}
          onChange={(event) => onChange({ source_type: event.target.value })} /></label>
        <label className="candidate-wide"><span>Feedback (required)</span><textarea aria-invalid={approvedAndIncomplete && missingFields.includes("Feedback")} aria-label={`${prefix} feedback`} value={candidate.feedback}
          onChange={(event) => onChange({ feedback: event.target.value })} /></label>
        <ReviewStateControl prefix={prefix} state={candidate.review_state}
          onChange={(review_state) => onChange({ review_state })} />
      </div>
      <p className={approvedAndIncomplete ? "candidate-readiness incomplete" : "candidate-readiness"}>
        {mappingReadinessMessage(candidate.review_state, missingFields)}
      </p>
      <CandidateNotes candidate={candidate} prefix={prefix} onChange={onChange} />
    </div>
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
  const [collapsedCandidateIds, setCollapsedCandidateIds] = useState<Set<string>>(() => new Set());
  const [activeFilter, setActiveFilter] = useState<ManualIntakeCandidateFilter>("all");
  const [filterActionMessage, setFilterActionMessage] = useState("");
  const [filterFocusRequest, setFilterFocusRequest] = useState(0);
  const [statusMessage, setStatusMessage] = useState("No approved mappings have been prepared.");
  const [batchText, setBatchText] = useState("");
  const [batchErrors, setBatchErrors] = useState<FeedbackBatchParseError[]>([]);
  const [batchStatusMessage, setBatchStatusMessage] = useState("");
  const [batchFocusTarget, setBatchFocusTarget] = useState<"errors" | string | null>(null);
  const nextCompetitorId = useRef(0);
  const nextFeedbackId = useRef(0);
  const batchErrorSummary = useRef<HTMLDivElement>(null);
  const filterSummaryRef = useRef<HTMLParagraphElement>(null);
  const readiness = useMemo(() => manualIntakeReadiness(competitors, feedback), [competitors, feedback]);
  const filterCounts = useMemo(
    () => manualIntakeFilterCounts(competitors, feedback),
    [competitors, feedback]
  );
  const visibleCompetitors = useMemo(
    () => competitors
      .map((candidate, index) => ({ candidate, index }))
      .filter(({ candidate }) => competitorCandidateMatchesFilter(candidate, activeFilter)),
    [activeFilter, competitors]
  );
  const visibleFeedback = useMemo(
    () => feedback
      .map((candidate, index) => ({ candidate, index }))
      .filter(({ candidate }) => feedbackCandidateMatchesFilter(candidate, activeFilter)),
    [activeFilter, feedback]
  );
  const activeFilterLabel = candidateFilterLabel(activeFilter);
  const filterSummary = `Showing ${filterCounts[activeFilter]} of ${filterCounts.all} candidates: ${activeFilterLabel}.`;

  useEffect(() => {
    if (!batchFocusTarget) return;
    const target = batchFocusTarget === "errors"
      ? batchErrorSummary.current
      : document.getElementById(`${batchFocusTarget}-source-label`);
    target?.focus();
    setBatchFocusTarget(null);
  }, [batchFocusTarget]);

  useEffect(() => {
    if (filterFocusRequest === 0) return;
    filterSummaryRef.current?.focus();
  }, [filterFocusRequest]);

  function announceFilterAction(message: string): void {
    setFilterActionMessage(message);
    setFilterFocusRequest((current) => current + 1);
  }

  function announceHiddenCandidates(
    candidateType: "competitor" | "feedback",
    count: number
  ): void {
    const candidateNoun = `${candidateType} candidate${count === 1 ? "" : "s"}`;
    const rowNoun = `row${count === 1 ? "" : "s"}`;
    announceFilterAction(
      `Created ${count} ${candidateNoun}. The current ${activeFilterLabel} filter hides the new Candidate ${rowNoun}.`
    );
  }

  function setCandidatesCollapsed(ids: string[], collapsed: boolean): void {
    setCollapsedCandidateIds((current) => {
      const next = new Set(current);
      let changed = false;
      for (const id of ids) {
        if (collapsed && !next.has(id)) {
          next.add(id);
          changed = true;
        } else if (!collapsed && next.delete(id)) {
          changed = true;
        }
      }
      return changed ? next : current;
    });
  }

  function toggleCandidate(id: string): void {
    setCollapsedCandidateIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function removeCompetitorCandidate(id: string): void {
    setCompetitors((current) => current.filter((candidate) => candidate.id !== id));
    setCandidatesCollapsed([id], false);
  }

  function removeFeedbackCandidate(id: string): void {
    setFeedback((current) => current.filter((candidate) => candidate.id !== id));
    setCandidatesCollapsed([id], false);
  }

  function addCompetitorCandidate(): void {
    const candidate = createCompetitorCandidate(`competitor-${++nextCompetitorId.current}`);
    setCandidatesCollapsed([candidate.id], false);
    setCompetitors((current) => [...current, candidate]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (competitorCandidateMatchesFilter(candidate, activeFilter)) {
      setFilterActionMessage("");
    } else {
      announceHiddenCandidates("competitor", 1);
    }
  }

  function addFeedbackCandidate(): void {
    const candidate = createFeedbackCandidate(`feedback-${++nextFeedbackId.current}`);
    setCandidatesCollapsed([candidate.id], false);
    setFeedback((current) => [...current, candidate]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (feedbackCandidateMatchesFilter(candidate, activeFilter)) {
      setFilterActionMessage("");
    } else {
      announceHiddenCandidates("feedback", 1);
    }
  }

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
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setFeedback((current) => [...current, ...candidates]);
    setBatchText("");
    setBatchErrors([]);
    setBatchStatusMessage(`Created ${candidates.length} feedback candidate${candidates.length === 1 ? "" : "s"}.`);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (feedbackCandidateMatchesFilter(candidates[0], activeFilter)) {
      setFilterActionMessage("");
      setBatchFocusTarget(candidates[0].id);
    } else {
      setBatchFocusTarget(null);
      announceHiddenCandidates("feedback", candidates.length);
    }
  }

  function updateCompetitor(id: string, update: Partial<CompetitorMappingCandidate>): void {
    const candidateIndex = competitors.findIndex((candidate) => candidate.id === id);
    const candidate = competitors[candidateIndex];
    if (!candidate) return;
    const nextCandidate = { ...candidate, ...update };
    const leavesFilter =
      competitorCandidateMatchesFilter(candidate, activeFilter) &&
      !competitorCandidateMatchesFilter(nextCandidate, activeFilter);
    setCompetitors((current) =>
      current.map((item) => item.id === id ? nextCandidate : item)
    );
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter) {
      announceFilterAction(
        `Competitor candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter.`
      );
    }
  }

  function updateFeedback(id: string, update: Partial<FeedbackMappingCandidate>): void {
    const candidateIndex = feedback.findIndex((candidate) => candidate.id === id);
    const candidate = feedback[candidateIndex];
    if (!candidate) return;
    const nextCandidate = { ...candidate, ...update };
    const leavesFilter =
      feedbackCandidateMatchesFilter(candidate, activeFilter) &&
      !feedbackCandidateMatchesFilter(nextCandidate, activeFilter);
    setFeedback((current) =>
      current.map((item) => item.id === id ? nextCandidate : item)
    );
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter) {
      announceFilterAction(
        `Feedback candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter.`
      );
    }
  }
  function requestHandoff(): void {
    if (!readiness.ready || handoffDisabled) return;
    const files = buildManualIntakeFiles(competitors, feedback);
    setStatusMessage(`Prepared ${files.competitorCount} competitor and ${files.feedbackCount} feedback mapping for Custom Analysis.`);
    onRequestHandoff(files);
  }
  function resetWorkspace(): void {
    setCompetitors([]); setFeedback([]); setCollapsedCandidateIds(new Set<string>());
    setActiveFilter("all"); setFilterActionMessage(""); setFilterFocusRequest(0);
    setBatchText(""); setBatchErrors([]); setBatchStatusMessage(""); setBatchFocusTarget(null);
    nextCompetitorId.current = 0; nextFeedbackId.current = 0;
    setStatusMessage("Manual Intake workspace reset. Volatile candidates, batch text, notes, and card density state were discarded.");
  }

  const handoffReason = handoffDisabled ? handoffDisabledReason
    : readiness.approvedCompetitorCount === 0 || readiness.approvedFeedbackCount === 0
      ? "Approve at least one competitor candidate and one feedback candidate for mapping."
      : !readiness.allApprovedRowsComplete
        ? "Complete the required fields listed below on approved candidates."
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
    <section aria-labelledby="manual-intake-filter-heading" className="panel manual-intake-filter-panel">
      <div className="section-heading"><div><p className="eyebrow">Shared presentation filter</p>
        <h2 id="manual-intake-filter-heading">Candidate review view</h2></div></div>
      <div aria-label="Manual Intake candidate filters" className="manual-intake-filter-buttons" role="group">
        {MANUAL_INTAKE_FILTER_OPTIONS.map((option) => <button
          aria-pressed={activeFilter === option.key}
          className={activeFilter === option.key ? "candidate-filter-button active" : "candidate-filter-button"}
          key={option.key}
          onClick={() => { setActiveFilter(option.key); setFilterActionMessage(""); }}
          type="button">
          <span>{option.label}</span><span className="candidate-filter-count">{filterCounts[option.key]}</span>
        </button>)}
      </div>
      <p className="filter-boundary-note">Approved with blockers is a focused view of incomplete Approved for mapping rows. It is not a review state.</p>
      <p aria-live="polite" className="candidate-filter-summary" ref={filterSummaryRef} role="status" tabIndex={-1}>
        {filterSummary}{filterActionMessage ? ` ${filterActionMessage}` : ""}
      </p>
    </section>
    <div className="manual-intake-columns">
      <section aria-labelledby="competitor-candidates-heading" className="panel">
        <div className="section-heading"><h2 id="competitor-candidates-heading">Competitor mapping candidates</h2>
          <span className="pill muted">{visibleCompetitors.length} of {competitors.length}</span></div>
        <p className="mapping-requirements"><strong>Required mapping fields:</strong> Name, Genre, Platforms, Positioning, Differentiators, Source label, and Source URL. <strong>Optional:</strong> Source type.</p>
        <button className="primary-button" type="button" onClick={addCompetitorCandidate}>Add competitor candidate</button>
        <div aria-label="Competitor card density controls" className="candidate-density-actions" role="group">
          <button aria-label="Collapse visible competitor cards" disabled={visibleCompetitors.length === 0}
            type="button" onClick={() => setCandidatesCollapsed(
              visibleCompetitors.map(({ candidate }) => candidate.id), true
            )}>Collapse visible cards</button>
          <button aria-label="Expand visible competitor cards" disabled={visibleCompetitors.length === 0}
            type="button" onClick={() => setCandidatesCollapsed(
              visibleCompetitors.map(({ candidate }) => candidate.id), false
            )}>Expand visible cards</button>
        </div>
        <div className="candidate-list">{visibleCompetitors.length ? visibleCompetitors.map(({ candidate, index }) =>
          <CompetitorCandidateCard candidate={candidate} index={index}
            isCollapsed={collapsedCandidateIds.has(candidate.id)} key={candidate.id}
            onChange={(update) => updateCompetitor(candidate.id, update)}
            onRemove={() => removeCompetitorCandidate(candidate.id)}
            onToggle={() => toggleCandidate(candidate.id)} />
        ) : competitors.length ? <p className="candidate-filter-empty">No competitor candidates match the current filter.</p> : null}</div>
      </section>
      <section aria-labelledby="feedback-candidates-heading" className="panel">
        <div className="section-heading"><h2 id="feedback-candidates-heading">Player-feedback mapping candidates</h2>
          <span className="pill muted">{visibleFeedback.length} of {feedback.length}</span></div>
        <p className="mapping-requirements"><strong>Required mapping fields:</strong> Source label and Feedback. <strong>Optional:</strong> Source URL and Source type.</p>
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
        <button className="primary-button" type="button" onClick={addFeedbackCandidate}>Add feedback candidate</button>
        <div aria-label="Feedback card density controls" className="candidate-density-actions" role="group">
          <button aria-label="Collapse visible feedback cards" disabled={visibleFeedback.length === 0}
            type="button" onClick={() => setCandidatesCollapsed(
              visibleFeedback.map(({ candidate }) => candidate.id), true
            )}>Collapse visible cards</button>
          <button aria-label="Expand visible feedback cards" disabled={visibleFeedback.length === 0}
            type="button" onClick={() => setCandidatesCollapsed(
              visibleFeedback.map(({ candidate }) => candidate.id), false
            )}>Expand visible cards</button>
        </div>
        <div className="candidate-list">{visibleFeedback.length ? visibleFeedback.map(({ candidate, index }) =>
          <FeedbackCandidateCard candidate={candidate} index={index}
            isCollapsed={collapsedCandidateIds.has(candidate.id)} key={candidate.id}
            onChange={(update) => updateFeedback(candidate.id, update)}
            onRemove={() => removeFeedbackCandidate(candidate.id)}
            onToggle={() => toggleCandidate(candidate.id)} />
        ) : feedback.length ? <p className="candidate-filter-empty">No player-feedback candidates match the current filter.</p> : null}</div>
      </section>
    </div>
    <section aria-labelledby="manual-handoff-heading" className="panel manual-handoff-panel">
      <div><h2 id="manual-handoff-heading">Approved mapping handoff</h2>
        <p>{readiness.approvedCompetitorCount} approved competitor; {readiness.approvedFeedbackCount} approved feedback.</p>
        <p>{handoffReason}</p>
        {readiness.approvedMappingBlockers.length ? <ul aria-label="Approved candidate mapping blockers" className="handoff-blockers">
          {readiness.approvedMappingBlockers.map((blocker) => <li
            key={[blocker.candidateType, blocker.candidateNumber].join(":")}>
            {blocker.candidateType} candidate {blocker.candidateNumber}: {blocker.missingFields.join(", ")}
          </li>)}
        </ul> : null}</div>
      <div className="workflow-actions"><button className="primary-button" disabled={!readiness.ready || handoffDisabled}
        id="manual-intake-handoff-trigger" type="button" onClick={requestHandoff}>Use approved mappings in Custom Analysis</button>
        <button type="button" onClick={resetWorkspace}>Reset Manual Intake</button></div>
      <p aria-live="polite" className="workflow-status">{statusMessage}</p>
    </section>
  </div>;
}

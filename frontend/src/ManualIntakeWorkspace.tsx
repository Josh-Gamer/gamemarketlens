import { useEffect, useMemo, useRef, useState } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Typography from "@mui/material/Typography";

import { StatusChip } from "./components/StatusChip";
import candidateCardStyles from "./styles/manual-intake-candidate-cards.module.css";
import workspaceStyles from "./styles/manual-intake-workspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import {
  CompetitorBatchEntryPanel,
  FeedbackBatchEntryPanel
} from "./ManualIntakeBatchEntryPanels";
import {
  CompetitorCandidateCard,
  FeedbackCandidateCard
} from "./ManualIntakeCandidateCards";
import {
  MANUAL_INTAKE_FILTER_OPTIONS,
  buildManualIntakeFiles,
  competitorCandidateMatchesFilter,
  createCompetitorCandidate,
  createCompetitorCandidateFromBatchRecord,
  createFeedbackCandidate,
  feedbackCandidateMatchesFilter,
  manualIntakeFilterCounts,
  manualIntakeReadiness,
  parseCompetitorBatch,
  parseFeedbackBatch,
  type CompetitorBatchParseError,
  type CompetitorMappingCandidate,
  type FeedbackBatchParseError,
  type FeedbackMappingCandidate,
  type ManualIntakeCandidateFilter,
  type ManualIntakeFiles
} from "./manualIntake";

function candidateFilterLabel(filter: ManualIntakeCandidateFilter): string {
  return MANUAL_INTAKE_FILTER_OPTIONS.find((option) => option.key === filter)?.label ?? filter;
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
  const [competitorBatchText, setCompetitorBatchText] = useState("");
  const [competitorBatchErrors, setCompetitorBatchErrors] = useState<
    CompetitorBatchParseError[]
  >([]);
  const [competitorBatchStatusMessage, setCompetitorBatchStatusMessage] = useState("");
  const [competitorBatchFocusTarget, setCompetitorBatchFocusTarget] = useState<
    "errors" | string | null
  >(null);
  const [batchText, setBatchText] = useState("");
  const [batchErrors, setBatchErrors] = useState<FeedbackBatchParseError[]>([]);
  const [batchStatusMessage, setBatchStatusMessage] = useState("");
  const [batchFocusTarget, setBatchFocusTarget] = useState<"errors" | string | null>(null);
  const nextCompetitorId = useRef(0);
  const nextFeedbackId = useRef(0);
  const competitorBatchErrorSummary = useRef<HTMLDivElement>(null);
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
    if (!competitorBatchFocusTarget) return;
    const target = competitorBatchFocusTarget === "errors"
      ? competitorBatchErrorSummary.current
      : document.getElementById(`${competitorBatchFocusTarget}-name`);
    target?.focus();
    setCompetitorBatchFocusTarget(null);
  }, [competitorBatchFocusTarget]);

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

  function createCompetitorBatchCandidates(): void {
    const result = parseCompetitorBatch(competitorBatchText);
    if (!result.success) {
      setCompetitorBatchErrors(result.errors);
      setCompetitorBatchStatusMessage("");
      setCompetitorBatchFocusTarget("errors");
      return;
    }

    const firstIdNumber = nextCompetitorId.current + 1;
    const candidates = result.records.map((record, index) =>
      createCompetitorCandidateFromBatchRecord(
        record,
        `competitor-${firstIdNumber + index}`
      )
    );
    nextCompetitorId.current += candidates.length;
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setCompetitors((current) => [...current, ...candidates]);
    setCompetitorBatchText("");
    setCompetitorBatchErrors([]);
    setCompetitorBatchStatusMessage(
      `Created ${candidates.length} competitor candidate${candidates.length === 1 ? "" : "s"}.`
    );
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (competitorCandidateMatchesFilter(candidates[0], activeFilter)) {
      setFilterActionMessage("");
      setCompetitorBatchFocusTarget(candidates[0].id);
    } else {
      setCompetitorBatchFocusTarget(null);
      announceHiddenCandidates("competitor", candidates.length);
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
    setCompetitorBatchText(""); setCompetitorBatchErrors([]);
    setCompetitorBatchStatusMessage(""); setCompetitorBatchFocusTarget(null);
    setBatchText(""); setBatchErrors([]); setBatchStatusMessage(""); setBatchFocusTarget(null);
    nextCompetitorId.current = 0; nextFeedbackId.current = 0;
    setStatusMessage("Manual Intake workspace reset. Volatile candidates, both batch surfaces, notes, and card density state were discarded.");
  }

  const handoffReason = handoffDisabled
    ? handoffDisabledReason ?? "Custom Analysis is temporarily unavailable for handoff."
    : readiness.approvedCompetitorCount === 0 || readiness.approvedFeedbackCount === 0
      ? "Approve at least one competitor candidate and one feedback candidate for mapping."
      : !readiness.allApprovedRowsComplete
        ? "Complete the required fields listed below on approved candidates."
        : "Approved mappings are ready for a new Custom Analysis draft.";
  const competitorDensityReason = visibleCompetitors.length === 0
    ? competitors.length === 0
      ? "Add a competitor candidate to enable visible-card controls."
      : "No competitor cards are visible under the current filter."
    : "These controls affect only competitor cards visible under the current filter.";
  const feedbackDensityReason = visibleFeedback.length === 0
    ? feedback.length === 0
      ? "Add a feedback candidate to enable visible-card controls."
      : "No feedback cards are visible under the current filter."
    : "These controls affect only feedback cards visible under the current filter.";

  return <div className={workspaceStyles.workspace}>
    <Card
      aria-labelledby="manual-intake-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.intro].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.sectionHeading}>
          <div className={workspaceStyles.headingLead}>
            <Typography className={workspaceStyles.eyebrow} component="p">
              Ephemeral human review helper
            </Typography>
            <Typography component="h2" id="manual-intake-heading" variant="h2">
              Manual Intake
            </Typography>
          </div>
          <StatusChip label="Memory only" tone="info" />
        </div>
        <Typography className={workspaceStyles.introCopy} component="p">
          Organize manually entered mapping candidates, then explicitly approve only the rows that
          should become fresh in-memory Custom Analysis files.
        </Typography>
        <Typography className={workspaceStyles.boundaryNote} component="p">
          <strong>Candidates are not accepted evidence.</strong> Approval only permits mapping. The
          existing backend ingestion and normalization path remains the only authority that can
          create <code>cmp-*</code> or <code>fb-*</code> evidence.
        </Typography>
        <ul className={workspaceStyles.boundaryList}>
          <li>No browser or filesystem retention.</li>
          <li>No backend request from this workbench.</li>
          <li>No external file reading, URL fetch or validation, scoring, ranking, or automatic approval.</li>
          <li>Refresh, reset, or browser close may discard every candidate and analyst note.</li>
        </ul>
      </CardContent>
    </Card>
    <Card
      aria-labelledby="manual-intake-filter-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.filterPanel].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.sectionHeading}>
          <div className={workspaceStyles.headingLead}>
            <Typography className={workspaceStyles.eyebrow} component="p">
              Shared presentation filter
            </Typography>
            <Typography component="h2" id="manual-intake-filter-heading" variant="h2">
              Candidate review view
            </Typography>
          </div>
        </div>
        <div
          aria-label="Manual Intake candidate filters"
          className={workspaceStyles.filterButtons}
          role="group"
        >
          {MANUAL_INTAKE_FILTER_OPTIONS.map((option) => <Button
            aria-label={option.label}
            aria-pressed={activeFilter === option.key}
            className={[
              buttonStyles.button,
              workspaceStyles.filterButton,
              activeFilter === option.key ? workspaceStyles.activeFilterButton : ""
            ].filter(Boolean).join(" ")}
            key={option.key}
            onClick={() => { setActiveFilter(option.key); setFilterActionMessage(""); }}
            type="button"
            variant={activeFilter === option.key ? "contained" : "outlined"}
          >
            <span>{option.label}</span>
            <span aria-hidden="true" className={workspaceStyles.filterCount}>
              {filterCounts[option.key]}
            </span>
          </Button>)}
        </div>
        <Typography className={workspaceStyles.filterBoundaryNote} component="p">
          Approved with blockers is a focused view of incomplete Approved for mapping rows. It is
          not a review state.
        </Typography>
        <Typography
          aria-label="Manual Intake filter summary"
          aria-live="polite"
          className={workspaceStyles.filterSummary}
          component="p"
          ref={filterSummaryRef}
          role="status"
          tabIndex={-1}
        >
          {filterSummary}{filterActionMessage ? ` ${filterActionMessage}` : ""}
        </Typography>
      </CardContent>
    </Card>
    <div className={workspaceStyles.columns}>
      <Card
        aria-labelledby="competitor-candidates-heading"
        className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.candidateSection].join(" ")}
        component="section"
      >
        <CardContent className={workspaceStyles.cardContent}>
          <div className={workspaceStyles.sectionHeading}>
            <Typography component="h2" id="competitor-candidates-heading" variant="h2">
              Competitor mapping candidates
            </Typography>
            <StatusChip label={`${visibleCompetitors.length} of ${competitors.length}`} />
          </div>
          <Typography className={workspaceStyles.mappingRequirements} component="p">
            <strong>Required mapping fields:</strong> Name, Genre, Platforms, Positioning,
            Differentiators, Source label, and Source URL. <strong>Optional:</strong> Source type.
          </Typography>
          <CompetitorBatchEntryPanel
            errorSummaryRef={competitorBatchErrorSummary}
            errors={competitorBatchErrors}
            onSubmit={createCompetitorBatchCandidates}
            onTextChange={(value) => {
              setCompetitorBatchText(value);
              if (competitorBatchStatusMessage) setCompetitorBatchStatusMessage("");
            }}
            statusMessage={competitorBatchStatusMessage}
            text={competitorBatchText}
          />
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            onClick={addCompetitorCandidate}
            type="button"
            variant="contained"
          >
            Add competitor candidate
          </Button>
          <div
            aria-label="Competitor card density controls"
            className={workspaceStyles.densityActions}
            role="group"
          >
            <Button
              aria-describedby="competitor-density-reason"
              aria-label="Collapse visible competitor cards"
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={visibleCompetitors.length === 0}
              onClick={() => setCandidatesCollapsed(
                visibleCompetitors.map(({ candidate }) => candidate.id), true
              )}
              type="button"
            >
              Collapse visible cards
            </Button>
            <Button
              aria-describedby="competitor-density-reason"
              aria-label="Expand visible competitor cards"
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={visibleCompetitors.length === 0}
              onClick={() => setCandidatesCollapsed(
                visibleCompetitors.map(({ candidate }) => candidate.id), false
              )}
              type="button"
            >
              Expand visible cards
            </Button>
          </div>
          <Typography className={workspaceStyles.densityReason} component="p" id="competitor-density-reason">
            {competitorDensityReason}
          </Typography>
          <div className={candidateCardStyles.list}>{visibleCompetitors.length ? visibleCompetitors.map(({ candidate, index }) =>
            <CompetitorCandidateCard candidate={candidate} index={index}
              isCollapsed={collapsedCandidateIds.has(candidate.id)} key={candidate.id}
              onChange={(update) => updateCompetitor(candidate.id, update)}
              onRemove={() => removeCompetitorCandidate(candidate.id)}
              onToggle={() => toggleCandidate(candidate.id)} />
          ) : competitors.length ? <Typography className={workspaceStyles.emptyState} component="p">
            No competitor candidates match the current filter.
          </Typography> : null}</div>
        </CardContent>
      </Card>
      <Card
        aria-labelledby="feedback-candidates-heading"
        className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.candidateSection].join(" ")}
        component="section"
      >
        <CardContent className={workspaceStyles.cardContent}>
          <div className={workspaceStyles.sectionHeading}>
            <Typography component="h2" id="feedback-candidates-heading" variant="h2">
              Player-feedback mapping candidates
            </Typography>
            <StatusChip label={`${visibleFeedback.length} of ${feedback.length}`} />
          </div>
          <Typography className={workspaceStyles.mappingRequirements} component="p">
            <strong>Required mapping fields:</strong> Source label and Feedback.
            <strong> Optional:</strong> Source URL and Source type.
          </Typography>
          <FeedbackBatchEntryPanel
            errorSummaryRef={batchErrorSummary}
            errors={batchErrors}
            onSubmit={createFeedbackBatchCandidates}
            onTextChange={setBatchText}
            statusMessage={batchStatusMessage}
            text={batchText}
          />
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            onClick={addFeedbackCandidate}
            type="button"
            variant="contained"
          >
            Add feedback candidate
          </Button>
          <div
            aria-label="Feedback card density controls"
            className={workspaceStyles.densityActions}
            role="group"
          >
            <Button
              aria-describedby="feedback-density-reason"
              aria-label="Collapse visible feedback cards"
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={visibleFeedback.length === 0}
              onClick={() => setCandidatesCollapsed(
                visibleFeedback.map(({ candidate }) => candidate.id), true
              )}
              type="button"
            >
              Collapse visible cards
            </Button>
            <Button
              aria-describedby="feedback-density-reason"
              aria-label="Expand visible feedback cards"
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={visibleFeedback.length === 0}
              onClick={() => setCandidatesCollapsed(
                visibleFeedback.map(({ candidate }) => candidate.id), false
              )}
              type="button"
            >
              Expand visible cards
            </Button>
          </div>
          <Typography className={workspaceStyles.densityReason} component="p" id="feedback-density-reason">
            {feedbackDensityReason}
          </Typography>
          <div className={candidateCardStyles.list}>{visibleFeedback.length ? visibleFeedback.map(({ candidate, index }) =>
            <FeedbackCandidateCard candidate={candidate} index={index}
              isCollapsed={collapsedCandidateIds.has(candidate.id)} key={candidate.id}
              onChange={(update) => updateFeedback(candidate.id, update)}
              onRemove={() => removeFeedbackCandidate(candidate.id)}
              onToggle={() => toggleCandidate(candidate.id)} />
          ) : feedback.length ? <Typography className={workspaceStyles.emptyState} component="p">
            No player-feedback candidates match the current filter.
          </Typography> : null}</div>
        </CardContent>
      </Card>
    </div>
    <Card
      aria-labelledby="manual-handoff-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.handoffPanel].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.handoffLayout}>
          <div className={workspaceStyles.handoffContent}>
            <div className={workspaceStyles.handoffHeader}>
              <Typography component="h2" id="manual-handoff-heading" variant="h2">
                Approved mapping handoff
              </Typography>
              <StatusChip
                label={readiness.ready && !handoffDisabled ? "Ready for handoff" : "Not ready for handoff"}
                tone={readiness.ready && !handoffDisabled ? "success" : "warning"}
              />
            </div>
            <div className={workspaceStyles.countChips} aria-label="Approved mapping counts">
              <StatusChip
                label={`${readiness.approvedCompetitorCount} approved competitor${readiness.approvedCompetitorCount === 1 ? "" : "s"}`}
              />
              <StatusChip
                label={`${readiness.approvedFeedbackCount} approved feedback`}
              />
            </div>
            <Typography className={workspaceStyles.handoffReason} component="p" id="manual-intake-handoff-reason">
              {handoffReason}
            </Typography>
            {readiness.approvedMappingBlockers.length ? <ul
              aria-label="Approved candidate mapping blockers"
              className={workspaceStyles.blockers}
            >
              {readiness.approvedMappingBlockers.map((blocker) => <li
                key={[blocker.candidateType, blocker.candidateNumber].join(":")}
              >
                {blocker.candidateType} candidate {blocker.candidateNumber}: {blocker.missingFields.join(", ")}
              </li>)}
            </ul> : null}
          </div>
          <div className={workspaceStyles.handoffActions}>
            <Button
              aria-describedby="manual-intake-handoff-reason"
              className={[buttonStyles.button, buttonStyles.primary].join(" ")}
              disabled={!readiness.ready || handoffDisabled}
              id="manual-intake-handoff-trigger"
              onClick={requestHandoff}
              type="button"
              variant="contained"
            >
              Use approved mappings in Custom Analysis
            </Button>
            <Button
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              onClick={resetWorkspace}
              type="button"
            >
              Reset Manual Intake
            </Button>
          </div>
        </div>
        <Typography
          aria-label="Manual Intake workflow status"
          aria-live="polite"
          className={workspaceStyles.workflowStatus}
          component="p"
          role="status"
        >
          {statusMessage}
        </Typography>
      </CardContent>
    </Card>
  </div>;
}

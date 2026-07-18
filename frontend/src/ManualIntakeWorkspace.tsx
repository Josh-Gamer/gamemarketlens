import { useEffect, useMemo, useRef, useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";

import { StatusChip } from "./components/StatusChip";
import candidateCardStyles from "./styles/manual-intake-candidate-cards.module.css";
import workspaceStyles from "./styles/manual-intake-workspace.module.css";
import alertStyles from "./styles/shared/alert.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import dialogStyles from "./styles/shared/dialog.module.css";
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
  planSelectedReviewAction,
  type CompetitorBatchParseError,
  type CompetitorMappingCandidate,
  type FeedbackBatchParseError,
  type FeedbackMappingCandidate,
  type ManualIntakeCandidateFilter,
  type ManualIntakeFiles,
  type ManualIntakeMappingBlocker,
  type ManualIntakeReviewState,
  type ManualIntakeSelectedReviewActionPlan
} from "./manualIntake";

function candidateFilterLabel(filter: ManualIntakeCandidateFilter): string {
  return MANUAL_INTAKE_FILTER_OPTIONS.find((option) => option.key === filter)?.label ?? filter;
}

const SELECTED_REVIEW_OPTIONS: ReadonlyArray<readonly [ManualIntakeReviewState, string]> = [
  ["candidate", "Candidate"],
  ["approved_for_mapping", "Approved for mapping"],
  ["deferred", "Deferred"],
  ["excluded", "Excluded"]
];

function reviewStateLabel(state: ManualIntakeReviewState): string {
  return SELECTED_REVIEW_OPTIONS.find(([value]) => value === state)?.[1] ?? state;
}

interface ManualIntakeCandidateCollections {
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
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
  const [candidateCollections, setCandidateCollections] =
    useState<ManualIntakeCandidateCollections>({ competitors: [], feedback: [] });
  const { competitors, feedback } = candidateCollections;
  function setCompetitors(
    update: CompetitorMappingCandidate[] |
      ((current: CompetitorMappingCandidate[]) => CompetitorMappingCandidate[])
  ): void {
    setCandidateCollections((current) => ({
      ...current,
      competitors: typeof update === "function" ? update(current.competitors) : update
    }));
  }
  function setFeedback(
    update: FeedbackMappingCandidate[] |
      ((current: FeedbackMappingCandidate[]) => FeedbackMappingCandidate[])
  ): void {
    setCandidateCollections((current) => ({
      ...current,
      feedback: typeof update === "function" ? update(current.feedback) : update
    }));
  }
  const [collapsedCandidateIds, setCollapsedCandidateIds] = useState<Set<string>>(() => new Set());
  const [selectedCandidateIds, setSelectedCandidateIds] = useState<Set<string>>(() => new Set());
  const [selectedReviewTarget, setSelectedReviewTarget] =
    useState<ManualIntakeReviewState | "">("");
  const [selectedReviewConfirmation, setSelectedReviewConfirmation] =
    useState<ManualIntakeSelectedReviewActionPlan | null>(null);
  const [selectedReviewBlockers, setSelectedReviewBlockers] =
    useState<ManualIntakeMappingBlocker[]>([]);
  const [selectedReviewStatus, setSelectedReviewStatus] =
    useState("No selected review action has been applied.");
  const [selectedReviewFocusTarget, setSelectedReviewFocusTarget] =
    useState<"blockers" | "status" | null>(null);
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
  const selectedReviewApplyRef = useRef<HTMLButtonElement>(null);
  const selectedReviewBlockerRef = useRef<HTMLDivElement>(null);
  const selectedReviewStatusRef = useRef<HTMLParagraphElement>(null);
  const readiness = useMemo(() => manualIntakeReadiness(competitors, feedback), [competitors, feedback]);
  const selectedCounts = useMemo(() => {
    const selectedCompetitorCount = competitors.reduce(
      (count, candidate) => count + Number(selectedCandidateIds.has(candidate.id)), 0
    );
    const selectedFeedbackCount = feedback.reduce(
      (count, candidate) => count + Number(selectedCandidateIds.has(candidate.id)), 0
    );
    return {
      selectedCompetitorCount,
      selectedFeedbackCount,
      totalSelectedCount: selectedCompetitorCount + selectedFeedbackCount
    };
  }, [competitors, feedback, selectedCandidateIds]);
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

  useEffect(() => {
    if (!selectedReviewFocusTarget) return;
    const target = selectedReviewFocusTarget === "blockers"
      ? selectedReviewBlockerRef.current
      : selectedReviewStatusRef.current;
    target?.focus();
    setSelectedReviewFocusTarget(null);
  }, [selectedReviewFocusTarget]);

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

  function setCandidateSelected(id: string, selected: boolean): void {
    setSelectedCandidateIds((current) => {
      const next = new Set(current);
      if (selected) next.add(id);
      else next.delete(id);
      return next;
    });
    setSelectedReviewBlockers([]);
  }

  function removeCandidateSelection(id: string): void {
    setSelectedCandidateIds((current) => {
      if (!current.has(id)) return current;
      const next = new Set(current);
      next.delete(id);
      return next;
    });
    setSelectedReviewBlockers([]);
  }

  function selectAllVisibleCandidates(): void {
    const visibleIds = [
      ...visibleCompetitors.map(({ candidate }) => candidate.id),
      ...visibleFeedback.map(({ candidate }) => candidate.id)
    ];
    setSelectedCandidateIds(new Set(visibleIds));
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus(
      `Selected all ${visibleIds.length} visible candidate${visibleIds.length === 1 ? "" : "s"}.`
    );
  }

  function clearSelectedCandidates(): void {
    setSelectedCandidateIds(new Set<string>());
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus("Selection cleared. No candidate review states were changed.");
  }

  function changeActiveFilter(filter: ManualIntakeCandidateFilter): void {
    setActiveFilter(filter);
    setFilterActionMessage("");
    if (selectedCandidateIds.size > 0) {
      setSelectedCandidateIds(new Set<string>());
      setSelectedReviewBlockers([]);
      setSelectedReviewStatus(
        `Selection cleared because the filter changed to ${candidateFilterLabel(filter)}.`
      );
    }
  }

  function requestSelectedReviewAction(): void {
    if (!selectedReviewTarget || selectedCounts.totalSelectedCount === 0) return;
    const result = planSelectedReviewAction(
      competitors,
      feedback,
      selectedCandidateIds,
      selectedReviewTarget
    );
    if (result.success) {
      setSelectedReviewBlockers([]);
      setSelectedReviewConfirmation(result.plan);
      return;
    }
    setSelectedReviewConfirmation(null);
    setSelectedReviewBlockers(result.blockers);
    if (result.reason === "approved_blocked") {
      setSelectedReviewStatus(
        "Approved for mapping was not applied. Complete every missing field listed in the selected-candidate blockers."
      );
      setSelectedReviewFocusTarget("blockers");
      return;
    }
    setSelectedReviewStatus(
      "Selected review action was not applied because the selection no longer matches the current candidates."
    );
    setSelectedReviewFocusTarget("status");
  }

  function cancelSelectedReviewAction(): void {
    setSelectedReviewConfirmation(null);
    setSelectedReviewStatus("Selected review action cancelled. No candidate review states were changed.");
    queueMicrotask(() => {
      if (selectedReviewApplyRef.current?.isConnected) selectedReviewApplyRef.current.focus();
    });
  }

  function confirmSelectedReviewAction(): void {
    if (!selectedReviewConfirmation) return;
    const plan = selectedReviewConfirmation;
    setCandidateCollections({ competitors: plan.competitors, feedback: plan.feedback });
    setSelectedCandidateIds(new Set<string>());
    setSelectedReviewTarget("");
    setSelectedReviewConfirmation(null);
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus(
      `Applied ${reviewStateLabel(plan.targetState)} to ${plan.totalSelectedCount} selected candidates: ${plan.selectedCompetitorCount} competitor and ${plan.selectedFeedbackCount} feedback.`
    );
    setSelectedReviewFocusTarget("status");
  }

  function removeCompetitorCandidate(id: string): void {
    const wasSelected = selectedCandidateIds.has(id);
    setCompetitors((current) => current.filter((candidate) => candidate.id !== id));
    setCandidatesCollapsed([id], false);
    removeCandidateSelection(id);
    if (wasSelected) {
      setSelectedReviewStatus("Selection updated because a selected competitor candidate was removed.");
    }
  }

  function removeFeedbackCandidate(id: string): void {
    const wasSelected = selectedCandidateIds.has(id);
    setFeedback((current) => current.filter((candidate) => candidate.id !== id));
    setCandidatesCollapsed([id], false);
    removeCandidateSelection(id);
    if (wasSelected) {
      setSelectedReviewStatus("Selection updated because a selected feedback candidate was removed.");
    }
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
    setSelectedReviewBlockers([]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter) {
      const wasSelected = selectedCandidateIds.has(id);
      removeCandidateSelection(id);
      if (wasSelected) {
        setSelectedReviewStatus(
          `Selection updated because Competitor candidate ${candidateIndex + 1} left the current filter.`
        );
      }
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
    setSelectedReviewBlockers([]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter) {
      const wasSelected = selectedCandidateIds.has(id);
      removeCandidateSelection(id);
      if (wasSelected) {
        setSelectedReviewStatus(
          `Selection updated because Feedback candidate ${candidateIndex + 1} left the current filter.`
        );
      }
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
    setCandidateCollections({ competitors: [], feedback: [] });
    setCollapsedCandidateIds(new Set<string>());
    setSelectedCandidateIds(new Set<string>());
    setSelectedReviewTarget("");
    setSelectedReviewConfirmation(null);
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus("Manual Intake selection and selected review action state were reset.");
    setSelectedReviewFocusTarget(null);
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
  const selectedReviewActionReason = selectedCounts.totalSelectedCount === 0
    ? "Select at least one candidate visible under the current filter."
    : !selectedReviewTarget
      ? "Choose a target review state before applying the selected action."
      : `Apply ${reviewStateLabel(selectedReviewTarget)} to ${selectedCounts.totalSelectedCount} selected candidates after confirmation.`;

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
            onClick={() => changeActiveFilter(option.key)}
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
    <section
      aria-labelledby="selected-review-actions-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.selectedReviewPanel].join(" ")}
    >
      <div className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.sectionHeading}>
          <div className={workspaceStyles.headingLead}>
            <p className={workspaceStyles.eyebrow}>
              Visible-only explicit selection
            </p>
            <h2 id="selected-review-actions-heading">Selected review actions</h2>
          </div>
          <span className={workspaceStyles.selectedReviewCountBadge}>
            {selectedCounts.totalSelectedCount} selected
          </span>
        </div>
        <div
          aria-label="Selected candidate counts"
          className={workspaceStyles.countChips}
        >
          <span className={workspaceStyles.selectedReviewCountBadge}>
            {selectedCounts.selectedCompetitorCount} selected competitor{selectedCounts.selectedCompetitorCount === 1 ? "" : "s"}
          </span>
          <span className={workspaceStyles.selectedReviewCountBadge}>
            {selectedCounts.selectedFeedbackCount} selected feedback
          </span>
        </div>
        <p className={workspaceStyles.filterBoundaryNote}>
          Selection is limited to cards visible under the current review filter. Changing the
          filter clears selection. Review-state changes remain separate from the filter itself.
        </p>
        <div className={workspaceStyles.selectedReviewControls}>
          <div className={workspaceStyles.selectedReviewSelectionActions}>
            <button
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={visibleCompetitors.length + visibleFeedback.length === 0}
              onClick={selectAllVisibleCandidates}
              type="button"
            >
              Select all visible
            </button>
            <button
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={selectedCounts.totalSelectedCount === 0}
              onClick={clearSelectedCandidates}
              type="button"
            >
              Clear selection
            </button>
          </div>
          <label className={workspaceStyles.selectedReviewTarget}>
            <span>Target review state</span>
            <select
              aria-describedby="selected-review-action-reason"
              aria-label="Target review state"
              id="selected-review-target"
              onChange={(event) => {
                setSelectedReviewTarget(event.currentTarget.value as ManualIntakeReviewState | "");
                setSelectedReviewBlockers([]);
              }}
              value={selectedReviewTarget}
            >
              <option value="">Choose a target review state</option>
              {SELECTED_REVIEW_OPTIONS.map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <button
            aria-describedby="selected-review-action-reason"
            className={[buttonStyles.button, buttonStyles.primary, workspaceStyles.selectedReviewApply].join(" ")}
            disabled={selectedCounts.totalSelectedCount === 0 || !selectedReviewTarget}
            onClick={requestSelectedReviewAction}
            ref={selectedReviewApplyRef}
            type="button"
          >
            Apply selected review state
          </button>
        </div>
        <p
          className={workspaceStyles.selectedReviewReason}
          id="selected-review-action-reason"
        >
          {selectedReviewActionReason}
        </p>
        {selectedReviewBlockers.length ? <Alert
          aria-labelledby="selected-review-blockers-heading"
          className={[
            alertStyles.alert,
            alertStyles.warning,
            workspaceStyles.selectedReviewBlocker
          ].join(" ")}
          ref={selectedReviewBlockerRef}
          role="alert"
          severity="warning"
          tabIndex={-1}
          variant="outlined"
        >
          <Typography component="h3" id="selected-review-blockers-heading" variant="h3">
            Selected candidates cannot be Approved for mapping
          </Typography>
          <ul className={workspaceStyles.blockers}>
            {selectedReviewBlockers.map((blocker) => <li
              key={[blocker.candidateType, blocker.candidateNumber].join(":")}
            >
              {blocker.candidateType} candidate {blocker.candidateNumber}: {blocker.missingFields.join(", ")}
            </li>)}
          </ul>
        </Alert> : null}
        <p
          aria-label="Selected review action status"
          aria-live="polite"
          className={workspaceStyles.selectedReviewStatus}
          ref={selectedReviewStatusRef}
          role="status"
          tabIndex={-1}
        >
          {selectedReviewStatus}
        </p>
      </div>
    </section>
    {selectedReviewConfirmation ? <Dialog
      aria-describedby="selected-review-confirmation-description"
      aria-labelledby="selected-review-confirmation-heading"
      disableRestoreFocus
      onClose={cancelSelectedReviewAction}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle
        className={dialogStyles.title}
        component="h2"
        id="selected-review-confirmation-heading"
      >
        Apply selected review state?
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText
          className={dialogStyles.description}
          id="selected-review-confirmation-description"
        >
          Confirm the atomic review-state change for the explicitly selected visible candidates.
        </DialogContentText>
        <ul className={dialogStyles.boundaries}>
          <li>Selected competitors: {selectedReviewConfirmation.selectedCompetitorCount}</li>
          <li>Selected feedback: {selectedReviewConfirmation.selectedFeedbackCount}</li>
          <li>Total selected: {selectedReviewConfirmation.totalSelectedCount}</li>
          <li>Target state: {reviewStateLabel(selectedReviewConfirmation.targetState)}</li>
          <li>Candidate fields, analyst notes, IDs, array order, and card density stay unchanged.</li>
        </ul>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelSelectedReviewAction}
          type="button"
        >
          Cancel
        </Button>
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmSelectedReviewAction}
          type="button"
          variant="contained"
        >
          Confirm selected review state
        </Button>
      </DialogActions>
    </Dialog> : null}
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
              onSelectionChange={(selected) => setCandidateSelected(candidate.id, selected)}
              onToggle={() => toggleCandidate(candidate.id)}
              selected={selectedCandidateIds.has(candidate.id)} />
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
              onSelectionChange={(selected) => setCandidateSelected(candidate.id, selected)}
              onToggle={() => toggleCandidate(candidate.id)}
              selected={selectedCandidateIds.has(candidate.id)} />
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

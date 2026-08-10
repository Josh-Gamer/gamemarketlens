import { useEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import { fetchSteamNewsCandidates, isAbortError } from "./api";
import { StatusChip } from "./components/StatusChip";
import { ProgressiveGameIdentityPanel } from "./ProgressiveGameIdentityPanel";
import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import {
  RESEARCH_OBJECTIVE_MAX_CODE_UNITS,
  validateResearchObjective,
  type ConfirmedGameIdentity
} from "./gameIdentity";
import { SteamNewsSourceCandidatePanel } from "./SteamNewsSourceCandidatePanel";
import {
  currentSteamNewsCompetitorLink,
  parseSteamNewsAppIds,
  planSteamNewsCompetitorDraft,
  setSteamNewsReviewState,
  type SteamNewsCompetitorLink,
  type SteamNewsReviewState
} from "./steamNewsSourceCandidates";
import type {
  ApiError,
  ApiWarning,
  SteamNewsCandidateFetchData,
  SteamNewsSourceCandidate
} from "./types";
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
  competitorCandidateMatchesFind,
  createCompetitorCandidate,
  createCompetitorCandidateFromBatchRecord,
  createFeedbackCandidate,
  feedbackCandidateMatchesFilter,
  feedbackCandidateMatchesFind,
  manualIntakeFilterCounts,
  manualIntakeReadiness,
  normalizeManualIntakeFindQuery,
  parseCompetitorBatch,
  parseFeedbackBatch,
  planSelectedReviewAction,
  type CompetitorBatchParseError,
  type CompetitorMappingCandidate,
  type FeedbackBatchParseError,
  type FeedbackMappingCandidate,
  type ManualIntakeCandidateFilter,
  type ManualIntakeHandoffRequest,
  type ManualIntakeHandoffBlocker,
  type ManualIntakeMappingBlocker,
  type ManualIntakeReviewState,
  type ManualIntakeSelectedReviewActionPlan
} from "./manualIntake";
import {
  resolveManualIntakeHandoffBlocker,
  type ManualIntakeBlockerNavigationTarget
} from "./manualIntakeBlockerNavigation";
import {
  MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT,
  readCompetitorCandidateFile,
  readFeedbackCandidateFile,
  safeManualIntakeFilename,
  type ManualIntakeFileImportError,
  type ManualIntakeFileImportWarning
} from "./manualIntakeFileImport";
import {
  MANUAL_INTAKE_DRAFT_MAX_BYTES,
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  browserManualIntakeDraftStorage,
  createFirstManualIntakeDraft,
  createUpdatedManualIntakeDraft,
  manualIntakeDraftAuthority,
  manualIntakeDraftContentFromLastIssued,
  manualIntakeDraftMatchesAuthority,
  manualIntakeLastIssuedFromNextSequence,
  planManualIntakeSequenceAllocation,
  readManualIntakeDraft,
  removeManualIntakeDraft,
  writeManualIntakeDraft,
  type ManualIntakeDraft,
  type ManualIntakeDraftAuthority,
  type ManualIntakeDraftStorage,
  type ManualIntakeDraftStorageReadResult
} from "./manualIntakeDraft";
import {
  MANUAL_INTAKE_SORT_OPTIONS,
  sortCompetitorCandidateRows,
  sortFeedbackCandidateRows,
  type ManualIntakeSortMode
} from "./manualIntakeSorting";
import {
  deriveManualIntakeWorkspaceScopeState,
  manualIntakeAssociationAfterCandidateCommit,
  manualIntakeAssociationForIdentity,
  type ManualIntakeConfirmedIdentityInstance,
  type ManualIntakeWorkspaceAssociation
} from "./manualIntakeWorkspaceScope";

function candidateFilterLabel(filter: ManualIntakeCandidateFilter): string {
  return MANUAL_INTAKE_FILTER_OPTIONS.find((option) => option.key === filter)?.label ?? filter;
}

function isMappingFieldControl(
  target: HTMLElement | null
): target is HTMLInputElement | HTMLTextAreaElement {
  return (
    (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) &&
    target.isConnected &&
    !target.disabled &&
    target.closest("[hidden]") === null
  );
}

function blockerNavigationStatus(
  target: ManualIntakeBlockerNavigationTarget,
  filterChanged: boolean,
  findCleared: boolean,
  selectionCleared: boolean,
  hadSelection: boolean
): string {
  const filterStatus = filterChanged
    ? "The view changed to Approved with blockers."
    : "The review filter was preserved.";
  const findStatus = findCleared
    ? "The candidate find was cleared."
    : "The candidate find was preserved.";
  const selectionStatus = selectionCleared
    ? "Selection was cleared."
    : hadSelection
      ? "Selection was preserved."
      : "No selection needed clearing.";
  return (
    `Opened ${target.candidateType} candidate ${target.candidateNumber} and focused ` +
    `${target.firstMissingField}. ${filterStatus} ${findStatus} ${selectionStatus} ` +
    "Both sort modes were preserved; no review states or candidate fields were changed."
  );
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

function fileImportErrorText(error: ManualIntakeFileImportError): string {
  const location = [
    error.dataRecordNumber === undefined ? "" : `data record ${error.dataRecordNumber}`,
    error.physicalLine === undefined ? "" : `physical line ${error.physicalLine}`,
    error.column === undefined ? "" : `column ${error.column}`,
    error.field === undefined ? "" : `field ${error.field}`
  ].filter(Boolean).join(", ");
  return location ? `${error.message} (${location})` : error.message;
}

type ManualIntakeImportFocusTarget =
  | { kind: "candidate"; family: "competitor" | "feedback"; id: string }
  | { kind: "error"; family: "competitor" | "feedback" }
  | { kind: "filter_summary" };

interface ManualIntakeCandidateCollections {
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
}

interface ManualIntakeWorkspaceProps {
  active?: boolean;
  draftDiscoveryEnabled?: boolean;
  handoffAppliedRevision?: number;
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onExploreExamples?: () => void;
  onOpenAutomaticReport?: () => void;
  onOpenManualResearch?: () => void;
  onRequestHandoff: (handoff: ManualIntakeHandoffRequest, focusTarget?: HTMLElement) => void;
  onSelectedAutomaticReportResearchObjectChange?: (
    selected: SelectedAutomaticReportResearchObject | null
  ) => void;
  selectedAutomaticReportResearchObject?: SelectedAutomaticReportResearchObject | null;
  surface?: "advanced" | "combined" | "hidden" | "primary";
}

type ManualIntakeDraftConflictReason = "changed" | "cleared" | "invalid" | "moved";
type ManualIntakeDraftUiState =
  | "checking"
  | "storage_unavailable"
  | "absent"
  | "invalid_unavailable"
  | "valid_unloaded"
  | "valid_loaded_current"
  | "valid_loaded_dirty"
  | "stale_conflict";
type ManualIntakeDraftDialog =
  | { kind: "privacy"; action: "first" | "later" }
  | { kind: "restore"; target: ManualIntakeDraftAuthority }
  | { kind: "replace"; target: ManualIntakeDraftAuthority; includesPrivacy: boolean }
  | {
    kind: "clear";
    target:
      | { kind: "valid"; authority: ManualIntakeDraftAuthority }
      | { kind: "invalid"; raw: string };
  };

function draftUiState(
  snapshot: ManualIntakeDraftStorageReadResult | null,
  authority: ManualIntakeDraftAuthority | null,
  dirty: boolean,
  conflict: ManualIntakeDraftConflictReason | null
): ManualIntakeDraftUiState {
  if (snapshot === null) return "checking";
  if (snapshot.kind === "unavailable") return "storage_unavailable";
  if (conflict) return "stale_conflict";
  if (snapshot.kind === "absent") return "absent";
  if (snapshot.kind === "invalid") return "invalid_unavailable";
  if (!authority) return "valid_unloaded";
  if (!manualIntakeDraftMatchesAuthority(snapshot.draft, authority)) return "stale_conflict";
  return dirty ? "valid_loaded_dirty" : "valid_loaded_current";
}

function sameDraftTarget(
  draft: ManualIntakeDraft,
  target: ManualIntakeDraftAuthority
): boolean {
  return manualIntakeDraftMatchesAuthority(draft, target);
}

export function ManualIntakeWorkspace({
  active = true,
  draftDiscoveryEnabled = true,
  handoffAppliedRevision = 0,
  handoffDisabled = false,
  handoffDisabledReason,
  onExploreExamples,
  onOpenAutomaticReport,
  onOpenManualResearch,
  onRequestHandoff,
  onSelectedAutomaticReportResearchObjectChange = () => undefined,
  selectedAutomaticReportResearchObject = null,
  surface = "combined"
}: ManualIntakeWorkspaceProps) {
  const [candidateCollections, setCandidateCollectionsState] =
    useState<ManualIntakeCandidateCollections>({ competitors: [], feedback: [] });
  const candidateCollectionsRef = useRef(candidateCollections);
  const { competitors, feedback } = candidateCollections;
  const [draftSnapshot, setDraftSnapshot] =
    useState<ManualIntakeDraftStorageReadResult | null>(null);
  const [loadedDraftAuthority, setLoadedDraftAuthority] =
    useState<ManualIntakeDraftAuthority | null>(null);
  const [draftDirty, setDraftDirty] = useState(false);
  const [draftConflict, setDraftConflict] =
    useState<ManualIntakeDraftConflictReason | null>(null);
  const [draftConsentGranted, setDraftConsentGranted] = useState(false);
  const [draftDialog, setDraftDialog] = useState<ManualIntakeDraftDialog | null>(null);
  const [draftStatusMessage, setDraftStatusMessage] =
    useState("Checking for a saved browser draft.");
  const draftStorageRef = useRef<ManualIntakeDraftStorage | null>(null);
  const loadedDraftAuthorityRef = useRef<ManualIntakeDraftAuthority | null>(null);
  const draftDialogTriggerRef = useRef<HTMLElement | null>(null);
  const draftSummaryRef = useRef<HTMLParagraphElement>(null);
  const draftHeadingRef = useRef<HTMLHeadingElement>(null);
  const currentDraftUiState = draftUiState(
    draftSnapshot,
    loadedDraftAuthority,
    draftDirty,
    draftConflict
  );
  const workspaceHasCandidates = competitors.length > 0 || feedback.length > 0;
  const [manualToolsOpen, setManualToolsOpen] = useState(false);
  const [reviewMappingsOpen, setReviewMappingsOpen] = useState(false);
  const [draftRecoveryOpen, setDraftRecoveryOpen] = useState(false);
  const [identityResetRevision, setIdentityResetRevision] = useState(0);
  const confirmationEpochRef = useRef(0);
  const [confirmedIdentityInstance, setConfirmedIdentityInstance] =
    useState<ManualIntakeConfirmedIdentityInstance | null>(null);
  const confirmedIdentityInstanceRef = useRef<ManualIntakeConfirmedIdentityInstance | null>(null);
  const confirmedGameIdentity = confirmedIdentityInstance?.identity ?? null;
  const [workspaceAssociation, setWorkspaceAssociation] =
    useState<ManualIntakeWorkspaceAssociation | null>(null);
  const workspaceAssociationRef = useRef<ManualIntakeWorkspaceAssociation | null>(null);
  const [associationDialogTarget, setAssociationDialogTarget] =
    useState<ManualIntakeWorkspaceAssociation | null>(null);
  const [researchObjective, setResearchObjective] = useState("");
  const [steamNewsAppIdInput, setSteamNewsAppIdInput] = useState("");
  const [steamNewsInputError, setSteamNewsInputError] = useState("");
  const [steamNewsLoading, setSteamNewsLoading] = useState(false);
  const [steamNewsData, setSteamNewsData] = useState<SteamNewsCandidateFetchData | null>(null);
  const [steamNewsWarnings, setSteamNewsWarnings] = useState<ApiWarning[]>([]);
  const [steamNewsErrors, setSteamNewsErrors] = useState<ApiError[]>([]);
  const [steamNewsReviewStates, setSteamNewsReviewStates] =
    useState<Record<string, SteamNewsReviewState>>({});
  const [steamNewsCreatedCompetitorIds, setSteamNewsCreatedCompetitorIds] =
    useState<Record<string, string>>({});
  const [steamNewsStatus, setSteamNewsStatus] =
    useState("No Steam News source candidates have been fetched.");
  const steamNewsAbortControllerRef = useRef<AbortController | null>(null);
  const steamNewsRequestGenerationRef = useRef(0);
  const steamNewsInputRef = useRef<HTMLInputElement>(null);
  const steamNewsLinkedCompetitors = useMemo(() => {
    const links: Record<string, SteamNewsCompetitorLink> = {};
    for (const group of steamNewsData?.app_results ?? []) {
      for (const candidate of group.candidates) {
        const link = currentSteamNewsCompetitorLink(
          candidate.candidate_id,
          steamNewsCreatedCompetitorIds,
          competitors
        );
        if (link) links[candidate.candidate_id] = link;
      }
    }
    return links;
  }, [competitors, steamNewsCreatedCompetitorIds, steamNewsData]);

  function replaceLoadedDraftAuthority(authority: ManualIntakeDraftAuthority | null): void {
    loadedDraftAuthorityRef.current = authority;
    setLoadedDraftAuthority(authority);
  }

  function markPersistedWorkspaceDirty(): void {
    if (loadedDraftAuthorityRef.current) setDraftDirty(true);
  }

  function replaceWorkspaceAssociation(
    association: ManualIntakeWorkspaceAssociation | null
  ): void {
    if (workspaceAssociationRef.current === association) return;
    workspaceAssociationRef.current = association;
    setWorkspaceAssociation(association);
  }

  function handleConfirmedIdentityChange(identity: ConfirmedGameIdentity | null): void {
    if (!identity) {
      confirmedIdentityInstanceRef.current = null;
      setConfirmedIdentityInstance(null);
      return;
    }
    const confirmationEpoch = confirmationEpochRef.current + 1;
    confirmationEpochRef.current = confirmationEpoch;
    const instance = { confirmationEpoch, identity };
    confirmedIdentityInstanceRef.current = instance;
    setConfirmedIdentityInstance(instance);
  }

  function commitCandidateCollections(
    update: ManualIntakeCandidateCollections |
      ((current: ManualIntakeCandidateCollections) => ManualIntakeCandidateCollections),
    options: { markDraftDirty?: boolean; restoreAsUnbound?: boolean } = {}
  ): void {
    const current = candidateCollectionsRef.current;
    const next = typeof update === "function" ? update(current) : update;
    if (options.markDraftDirty !== false) markPersistedWorkspaceDirty();
    const association = options.restoreAsUnbound
      ? null
      : manualIntakeAssociationAfterCandidateCommit(
        { competitors: current.competitors.length, feedback: current.feedback.length },
        { competitors: next.competitors.length, feedback: next.feedback.length },
        workspaceAssociationRef.current,
        confirmedIdentityInstanceRef.current
      );
    candidateCollectionsRef.current = next;
    setCandidateCollectionsState(next);
    replaceWorkspaceAssociation(association);
  }

  function setCompetitors(
    update: CompetitorMappingCandidate[] |
      ((current: CompetitorMappingCandidate[]) => CompetitorMappingCandidate[])
  ): void {
    commitCandidateCollections((current) => ({
      ...current,
      competitors: typeof update === "function" ? update(current.competitors) : update
    }));
  }
  function setFeedback(
    update: FeedbackMappingCandidate[] |
      ((current: FeedbackMappingCandidate[]) => FeedbackMappingCandidate[])
  ): void {
    commitCandidateCollections((current) => ({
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
  const [competitorSortMode, setCompetitorSortMode] =
    useState<ManualIntakeSortMode>("original");
  const [feedbackSortMode, setFeedbackSortMode] =
    useState<ManualIntakeSortMode>("original");
  const [findQuery, setFindQuery] = useState("");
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
  const [competitorImportFile, setCompetitorImportFile] = useState<File | null>(null);
  const [feedbackImportFile, setFeedbackImportFile] = useState<File | null>(null);
  const [competitorImportErrors, setCompetitorImportErrors] =
    useState<ManualIntakeFileImportError[]>([]);
  const [feedbackImportErrors, setFeedbackImportErrors] =
    useState<ManualIntakeFileImportError[]>([]);
  const [competitorImportStatus, setCompetitorImportStatus] = useState("");
  const [feedbackImportStatus, setFeedbackImportStatus] = useState("");
  const [activeImport, setActiveImport] =
    useState<"competitor" | "feedback" | null>(null);
  const [fileImportFocusTarget, setFileImportFocusTarget] =
    useState<ManualIntakeImportFocusTarget | null>(null);
  const nextCompetitorId = useRef(0);
  const nextFeedbackId = useRef(0);
  const fileImportRequestId = useRef(0);
  const fileImportActiveRef = useRef(false);
  const competitorBatchErrorSummary = useRef<HTMLDivElement>(null);
  const batchErrorSummary = useRef<HTMLDivElement>(null);
  const competitorImportInputRef = useRef<HTMLInputElement>(null);
  const feedbackImportInputRef = useRef<HTMLInputElement>(null);
  const competitorImportErrorSummary = useRef<HTMLDivElement>(null);
  const feedbackImportErrorSummary = useRef<HTMLDivElement>(null);
  const findInputRef = useRef<HTMLInputElement>(null);
  const filterSummaryRef = useRef<HTMLParagraphElement>(null);
  const handoffHeadingRef = useRef<HTMLHeadingElement>(null);
  const scopeSummaryRef = useRef<HTMLDivElement>(null);
  const associationDialogTriggerRef = useRef<HTMLButtonElement>(null);
  const selectedReviewApplyRef = useRef<HTMLButtonElement>(null);
  const selectedReviewBlockerRef = useRef<HTMLDivElement>(null);
  const selectedReviewStatusRef = useRef<HTMLParagraphElement>(null);
  const readiness = useMemo(() => manualIntakeReadiness(competitors, feedback), [competitors, feedback]);
  const workspaceScopeState = useMemo(
    () => deriveManualIntakeWorkspaceScopeState(
      { competitors: competitors.length, feedback: feedback.length },
      workspaceAssociation,
      confirmedIdentityInstance
    ),
    [competitors.length, confirmedIdentityInstance, feedback.length, workspaceAssociation]
  );
  const currentAssociation = workspaceScopeState.kind === "current";
  const associationReviewRequired =
    workspaceScopeState.kind === "association_review_required";
  const normalizedFindQuery = useMemo(() => normalizeManualIntakeFindQuery(findQuery), [findQuery]);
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
  const filterMatchedCompetitors = useMemo(
    () => competitors
      .map((candidate, index) => ({ candidate, index }))
      .filter(({ candidate }) => competitorCandidateMatchesFilter(candidate, activeFilter)),
    [activeFilter, competitors]
  );
  const filterMatchedFeedback = useMemo(
    () => feedback
      .map((candidate, index) => ({ candidate, index }))
      .filter(({ candidate }) => feedbackCandidateMatchesFilter(candidate, activeFilter)),
    [activeFilter, feedback]
  );
  const visibleCompetitors = useMemo(
    () => sortCompetitorCandidateRows(
      filterMatchedCompetitors.filter(({ candidate }) =>
        competitorCandidateMatchesFind(candidate, normalizedFindQuery)
      ),
      competitorSortMode
    ),
    [competitorSortMode, filterMatchedCompetitors, normalizedFindQuery]
  );
  const visibleFeedback = useMemo(
    () => sortFeedbackCandidateRows(
      filterMatchedFeedback.filter(({ candidate }) =>
        feedbackCandidateMatchesFind(candidate, normalizedFindQuery)
      ),
      feedbackSortMode
    ),
    [feedbackSortMode, filterMatchedFeedback, normalizedFindQuery]
  );
  const activeFilterLabel = candidateFilterLabel(activeFilter);
  const fileImportViewRef = useRef({ activeFilter, normalizedFindQuery, activeFilterLabel });
  fileImportViewRef.current = { activeFilter, normalizedFindQuery, activeFilterLabel };
  const reviewFilteredCandidateCount = filterMatchedCompetitors.length + filterMatchedFeedback.length;
  const visibleCandidateCount = visibleCompetitors.length + visibleFeedback.length;
  const filterSummary = normalizedFindQuery === ""
    ? `Showing ${filterCounts[activeFilter]} of ${filterCounts.all} candidates: ${activeFilterLabel}.`
    : `Find active: ${visibleCandidateCount} matched under ${activeFilterLabel}; ` +
      `${reviewFilteredCandidateCount} match the review filter; ` +
      `${filterCounts.all} candidates in the workspace.`;
  const previousHandoffAppliedRevisionRef = useRef(handoffAppliedRevision);

  useEffect(() => {
    if (handoffAppliedRevision === previousHandoffAppliedRevisionRef.current) return;
    previousHandoffAppliedRevisionRef.current = handoffAppliedRevision;
    setIdentityResetRevision((current) => current + 1);
    confirmedIdentityInstanceRef.current = null;
    setConfirmedIdentityInstance(null);
    setResearchObjective("");
  }, [handoffAppliedRevision]);

  useEffect(() => {
    if (!draftDiscoveryEnabled) return;
    const storage = browserManualIntakeDraftStorage();
    draftStorageRef.current = storage;
    const initial = storage ? readManualIntakeDraft(storage) : { kind: "unavailable" } as const;
    setDraftSnapshot(initial);
    setDraftConflict(null);
    if (initial.kind === "valid") {
      setDraftStatusMessage(
        `Saved draft available — not restored. Revision ${initial.draft.revision}; ` +
        `${initial.draft.competitors.length} competitors and ${initial.draft.feedback.length} feedback candidates.`
      );
    } else if (initial.kind === "invalid") {
      setDraftStatusMessage(
        "Saved draft unavailable. It is invalid or unsupported; clear it explicitly before saving a new draft."
      );
    } else if (initial.kind === "absent") {
      setDraftStatusMessage("No saved draft.");
    } else {
      setDraftStatusMessage(
        "Browser draft storage unavailable. Manual Intake remains usable in this page session."
      );
    }

    if (!storage) return;
    const availableStorage = storage;
    function handleStorage(event: StorageEvent): void {
      if (
        event.key !== MANUAL_INTAKE_DRAFT_STORAGE_KEY ||
        event.storageArea !== availableStorage
      ) return;
      const latest = readManualIntakeDraft(availableStorage);
      setDraftSnapshot(latest);
      const authority = loadedDraftAuthorityRef.current;
      if (!authority) {
        setDraftConflict(null);
        if (latest.kind === "valid") {
          setDraftStatusMessage(
            `Saved draft available — not restored. Revision ${latest.draft.revision}; ` +
            `${latest.draft.competitors.length} competitors and ${latest.draft.feedback.length} feedback candidates.`
          );
        } else if (latest.kind === "absent") {
          setDraftStatusMessage("No saved draft.");
        } else if (latest.kind === "invalid") {
          setDraftStatusMessage(
            "Saved draft unavailable after another tab changed it. Clear it explicitly before saving a new draft."
          );
        } else {
          setDraftStatusMessage(
            "Browser draft storage unavailable. Manual Intake remains usable in this page session."
          );
        }
        return;
      }
      if (latest.kind === "absent") {
        setDraftConflict("cleared");
        setDraftStatusMessage(
          "Saved draft was cleared in another tab. Ordinary Save is blocked; current memory is preserved."
        );
      } else if (latest.kind === "invalid") {
        setDraftConflict("invalid");
        setDraftStatusMessage(
          "Saved draft became unavailable after another tab changed it. Ordinary Save is blocked."
        );
      } else if (latest.kind === "valid") {
        if (manualIntakeDraftMatchesAuthority(latest.draft, authority)) {
          setDraftConflict(null);
          setDraftStatusMessage(
            draftDirty
              ? `Saved revision ${authority.revision} — unsaved changes.`
              : `Saved revision ${authority.revision}.`
          );
        } else {
          setDraftConflict("changed");
          setDraftStatusMessage(
            "Saved draft changed in another tab. Ordinary Save is blocked by best-effort conflict detection."
          );
        }
      } else {
        setDraftStatusMessage(
          "Browser draft storage unavailable. Manual Intake remains usable in this page session."
        );
      }
    }
    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, [draftDiscoveryEnabled]);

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

  useEffect(() => {
    if (!fileImportFocusTarget) return;
    const target = fileImportFocusTarget.kind === "filter_summary"
      ? filterSummaryRef.current
      : fileImportFocusTarget.kind === "error"
        ? fileImportFocusTarget.family === "competitor"
          ? competitorImportErrorSummary.current
          : feedbackImportErrorSummary.current
        : document.getElementById(
          `${fileImportFocusTarget.id}-${fileImportFocusTarget.family === "competitor" ? "name" : "source-label"}`
        );
    target?.focus();
    setFileImportFocusTarget(null);
  }, [fileImportFocusTarget]);

  useEffect(() => () => {
    fileImportRequestId.current += 1;
    fileImportActiveRef.current = false;
    steamNewsRequestGenerationRef.current += 1;
    steamNewsAbortControllerRef.current?.abort();
    steamNewsAbortControllerRef.current = null;
  }, []);

  function announceFilterAction(message: string): void {
    setFilterActionMessage(message);
    setFilterFocusRequest((current) => current + 1);
  }

  function changeFindQuery(value: string): void {
    const nextNormalizedQuery = normalizeManualIntakeFindQuery(value);
    setFindQuery(value);
    setFilterActionMessage("");
    if (nextNormalizedQuery !== normalizedFindQuery && selectedCandidateIds.size > 0) {
      setSelectedCandidateIds(new Set<string>());
      setSelectedReviewBlockers([]);
      setSelectedReviewStatus(
        "Selection cleared because the candidate find changed. No review states were changed."
      );
    }
  }

  function clearFind(): void {
    changeFindQuery("");
    queueMicrotask(() => findInputRef.current?.focus());
  }

  function announceHiddenCandidates(
    candidateType: "competitor" | "feedback",
    count: number,
    hiddenByFilter: number,
    hiddenByFind: number,
    hiddenByBoth: number,
    visible: number
  ): void {
    const candidateNoun = `${candidateType} candidate${count === 1 ? "" : "s"}`;
    const rowNoun = `row${count === 1 ? "" : "s"}`;
    let message = `Created ${count} ${candidateNoun}.`;
    if (hiddenByFilter === count) {
      message += ` The current ${activeFilterLabel} filter hides the new Candidate ${rowNoun}.`;
    } else if (hiddenByFind === count) {
      message += ` The active find hides the new Candidate ${rowNoun}.`;
    } else if (hiddenByBoth === count) {
      message += ` The current ${activeFilterLabel} filter and active find both hide the new Candidate ${rowNoun}.`;
    } else {
      const details = [
        visible > 0 ? `${visible} visible` : "",
        hiddenByFilter > 0 ? `${hiddenByFilter} hidden by the ${activeFilterLabel} filter` : "",
        hiddenByFind > 0 ? `${hiddenByFind} hidden by the active find` : "",
        hiddenByBoth > 0 ? `${hiddenByBoth} hidden by both` : ""
      ].filter(Boolean).join("; ");
      message += ` New Candidate rows: ${details}.`;
    }
    if (visible === 0) announceFilterAction(message);
    else setFilterActionMessage(message);
  }

  function createdCandidateVisibility<T extends { id: string }>(
    candidates: T[],
    matchesFilter: (candidate: T) => boolean,
    matchesFind: (candidate: T) => boolean
  ): {
    visible: number;
    hiddenByFilter: number;
    hiddenByFind: number;
    hiddenByBoth: number;
    firstVisibleId: string | null;
  } {
    let visible = 0;
    let hiddenByFilter = 0;
    let hiddenByFind = 0;
    let hiddenByBoth = 0;
    let firstVisibleId: string | null = null;
    for (const candidate of candidates) {
      const filterMatch = matchesFilter(candidate);
      const findMatch = matchesFind(candidate);
      if (filterMatch && findMatch) {
        visible += 1;
        firstVisibleId ??= candidate.id;
      } else if (!filterMatch && !findMatch) hiddenByBoth += 1;
      else if (!filterMatch) hiddenByFilter += 1;
      else hiddenByFind += 1;
    }
    return { visible, hiddenByFilter, hiddenByFind, hiddenByBoth, firstVisibleId };
  }

  function clearNativeSelectedFile(family: "competitor" | "feedback"): void {
    if (family === "competitor") {
      setCompetitorImportFile(null);
      if (competitorImportInputRef.current) competitorImportInputRef.current.value = "";
    } else {
      setFeedbackImportFile(null);
      if (feedbackImportInputRef.current) feedbackImportInputRef.current.value = "";
    }
  }

  function invalidateFileImports(): void {
    fileImportRequestId.current += 1;
    fileImportActiveRef.current = false;
    setActiveImport(null);
    clearNativeSelectedFile("competitor");
    clearNativeSelectedFile("feedback");
    setCompetitorImportErrors([]);
    setFeedbackImportErrors([]);
    setCompetitorImportStatus("");
    setFeedbackImportStatus("");
    setFileImportFocusTarget(null);
  }

  function clearSteamNewsSourceCandidates(
    focusInput: boolean,
    message = "Fetched Steam News source candidates cleared. Current competitor and feedback rows were preserved."
  ): void {
    steamNewsRequestGenerationRef.current += 1;
    steamNewsAbortControllerRef.current?.abort();
    steamNewsAbortControllerRef.current = null;
    setSteamNewsLoading(false);
    setSteamNewsAppIdInput("");
    setSteamNewsInputError("");
    setSteamNewsData(null);
    setSteamNewsWarnings([]);
    setSteamNewsErrors([]);
    setSteamNewsReviewStates({});
    setSteamNewsCreatedCompetitorIds({});
    setSteamNewsStatus(message);
    if (focusInput) queueMicrotask(() => steamNewsInputRef.current?.focus());
  }

  function changeSteamNewsAppIdInput(value: string): void {
    setSteamNewsAppIdInput(value);
    setSteamNewsInputError("");
  }

  async function requestSteamNewsCandidates(): Promise<void> {
    if (steamNewsLoading) return;
    const parsed = parseSteamNewsAppIds(steamNewsAppIdInput);
    if (!parsed.success) {
      setSteamNewsInputError(parsed.message);
      setSteamNewsStatus("Steam News fetch was not started. Existing source candidates were preserved.");
      queueMicrotask(() => steamNewsInputRef.current?.focus());
      return;
    }
    const generation = steamNewsRequestGenerationRef.current + 1;
    steamNewsRequestGenerationRef.current = generation;
    const controller = new AbortController();
    steamNewsAbortControllerRef.current = controller;
    setSteamNewsInputError("");
    setSteamNewsLoading(true);
    setSteamNewsStatus(`Fetching ${parsed.appIds.length} bounded Steam News AppID request${parsed.appIds.length === 1 ? "" : "s"}.`);
    try {
      const envelope = await fetchSteamNewsCandidates(parsed.appIds, controller.signal);
      if (generation !== steamNewsRequestGenerationRef.current) return;
      setSteamNewsWarnings([...envelope.warnings]);
      setSteamNewsErrors([...envelope.errors]);
      if (!envelope.data) {
        setSteamNewsStatus(
          "Steam News fetch did not return a usable group. The previous completed source response was preserved."
        );
        return;
      }
      const reviewStates: Record<string, SteamNewsReviewState> = {};
      for (const group of envelope.data.app_results) {
        for (const candidate of group.candidates) {
          reviewStates[candidate.candidate_id] = "candidate";
        }
      }
      setSteamNewsData(envelope.data);
      setSteamNewsReviewStates(reviewStates);
      setSteamNewsCreatedCompetitorIds({});
      setSteamNewsStatus(
        `Fetched ${envelope.data.total_candidate_count} current-response source candidate${envelope.data.total_candidate_count === 1 ? "" : "s"}. Review is required before any metadata-only draft creation.`
      );
    } catch (error) {
      if (generation !== steamNewsRequestGenerationRef.current || isAbortError(error)) return;
      setSteamNewsErrors([{
        category: "network_error",
        message: "The local backend is unavailable. Start the local backend and try again.",
        field: null
      }]);
      setSteamNewsStatus(
        "Steam News fetch failed safely. The previous completed source response was preserved."
      );
    } finally {
      if (generation === steamNewsRequestGenerationRef.current) {
        steamNewsAbortControllerRef.current = null;
        setSteamNewsLoading(false);
      }
    }
  }

  function cancelSteamNewsFetch(): void {
    if (!steamNewsAbortControllerRef.current) return;
    steamNewsRequestGenerationRef.current += 1;
    steamNewsAbortControllerRef.current.abort();
    steamNewsAbortControllerRef.current = null;
    setSteamNewsLoading(false);
    setSteamNewsStatus(
      "Steam News fetch cancelled. The previous completed source response and mapping rows were preserved."
    );
    queueMicrotask(() => steamNewsInputRef.current?.focus());
  }

  function changeSteamNewsReviewState(
    candidateId: string,
    state: SteamNewsReviewState
  ): void {
    if (steamNewsLoading) return;
    const exists = steamNewsData?.app_results.some((group) =>
      group.candidates.some((candidate) => candidate.candidate_id === candidateId)
    );
    if (!exists) return;
    setSteamNewsReviewStates((current) =>
      setSteamNewsReviewState(current, candidateId, state)
    );
    setSteamNewsStatus(
      `Source candidate review state changed to ${state}. No network request or competitor-row change occurred.`
    );
  }

  function createSteamNewsCompetitorDraft(candidate: SteamNewsSourceCandidate): void {
    if (steamNewsLoading || currentSteamNewsCompetitorLink(
      candidate.candidate_id,
      steamNewsCreatedCompetitorIds,
      competitors
    )) return;
    const allocation = planManualIntakeSequenceAllocation(nextCompetitorId.current, 1);
    if (!allocation) {
      setSteamNewsStatus(
        "Competitor candidate draft was not created because its safe ID limit was reached."
      );
      return;
    }
    const competitor = planSteamNewsCompetitorDraft(
      candidate,
      `competitor-${allocation.first}`
    );
    nextCompetitorId.current = allocation.last;
    setCandidatesCollapsed([competitor.id], false);
    setReviewMappingsOpen(true);
    setCompetitors((current) => [...current, competitor]);
    setSteamNewsCreatedCompetitorIds((current) => ({
      ...current,
      [candidate.candidate_id]: competitor.id
    }));
    setSteamNewsStatus(
      `Created competitor candidate ${competitors.length + 1} with source metadata only. Five evidence-bearing facts remain blank and require analyst completion.`
    );
    setFileImportFocusTarget({
      kind: "candidate",
      family: "competitor",
      id: competitor.id
    });
  }

  async function copySteamNewsSourceUrl(candidate: SteamNewsSourceCandidate): Promise<void> {
    try {
      await navigator.clipboard.writeText(candidate.source_url);
      setSteamNewsStatus("Source URL copied. Candidate review and mapping state were unchanged.");
    } catch {
      setSteamNewsStatus(
        "Source URL could not be copied. Candidate review and mapping state were unchanged."
      );
    }
  }

  function selectImportFile(
    family: "competitor" | "feedback",
    file: File | null
  ): void {
    if (fileImportActiveRef.current) return;
    if (family === "competitor") {
      setCompetitorImportFile(file);
      setCompetitorImportErrors([]);
      setCompetitorImportStatus("");
    } else {
      setFeedbackImportFile(file);
      setFeedbackImportErrors([]);
      setFeedbackImportStatus("");
    }
  }

  function removeSelectedImportFile(family: "competitor" | "feedback"): void {
    if (fileImportActiveRef.current) return;
    clearNativeSelectedFile(family);
    if (family === "competitor") {
      setCompetitorImportErrors([]);
      setCompetitorImportStatus("");
    } else {
      setFeedbackImportErrors([]);
      setFeedbackImportStatus("");
    }
    queueMicrotask(() => {
      const input = family === "competitor"
        ? competitorImportInputRef.current
        : feedbackImportInputRef.current;
      input?.focus();
    });
  }

  function displayFileImportFailure(
    family: "competitor" | "feedback",
    errors: ManualIntakeFileImportError[]
  ): void {
    clearNativeSelectedFile(family);
    fileImportActiveRef.current = false;
    setActiveImport(null);
    if (family === "competitor") {
      setCompetitorImportErrors(errors);
      setCompetitorImportStatus("");
    } else {
      setFeedbackImportErrors(errors);
      setFeedbackImportStatus("");
    }
    setFileImportFocusTarget({ kind: "error", family });
  }

  function fileImportSuccessSummary(
    family: "competitor" | "feedback",
    count: number,
    visibility: {
      visible: number;
      hiddenByFilter: number;
      hiddenByFind: number;
      hiddenByBoth: number;
    },
    warnings: ManualIntakeFileImportWarning[],
    filterLabel: string
  ): string {
    const noun = family === "competitor"
      ? count === 1 ? "competitor candidate" : "competitor candidates"
      : count === 1 ? "feedback candidate" : "feedback candidates";
    const warningText = warnings.length ? ` ${warnings.map((warning) => warning.message).join(" ")}` : "";
    return `Imported ${count} ${noun}: ${visibility.visible} visible; ` +
      `${visibility.hiddenByFilter} hidden by the ${filterLabel} filter; ` +
      `${visibility.hiddenByFind} hidden by the active find; ` +
      `${visibility.hiddenByBoth} hidden by both. Import appends candidates. ` +
      `Duplicates are not removed.${warningText}`;
  }

  function finishSuccessfulFileImport(family: "competitor" | "feedback"): void {
    clearNativeSelectedFile(family);
    fileImportActiveRef.current = false;
    setActiveImport(null);
    if (family === "competitor") setCompetitorImportErrors([]);
    else setFeedbackImportErrors([]);
  }

  async function importCompetitorCandidates(): Promise<void> {
    if (!competitorImportFile || fileImportActiveRef.current) return;
    fileImportActiveRef.current = true;
    const requestId = fileImportRequestId.current + 1;
    fileImportRequestId.current = requestId;
    setActiveImport("competitor");
    setCompetitorImportErrors([]);
    setCompetitorImportStatus("Reading the selected competitor file locally. No network request is made.");
    const result = await readCompetitorCandidateFile(competitorImportFile);
    if (requestId !== fileImportRequestId.current) return;
    if (!result.success) {
      displayFileImportFailure("competitor", result.errors);
      return;
    }
    const allocation = planManualIntakeSequenceAllocation(
      nextCompetitorId.current,
      result.records.length
    );
    if (!allocation) {
      displayFileImportFailure("competitor", [{
        code: "id_limit",
        family: "competitor",
        safeFilename: result.safeFilename,
        message: `${result.safeFilename}: import would exceed the safe competitor ID limit.`
      }]);
      return;
    }
    const candidates: CompetitorMappingCandidate[] = result.records.map((record, index) => ({
      id: `competitor-${allocation.first + index}`,
      ...record
    }));
    nextCompetitorId.current = allocation.last;
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setReviewMappingsOpen(true);
    setCompetitors((current) => [...current, ...candidates]);
    const currentView = fileImportViewRef.current;
    const visibility = createdCandidateVisibility(
      candidates,
      (candidate) => competitorCandidateMatchesFilter(candidate, currentView.activeFilter),
      (candidate) => competitorCandidateMatchesFind(candidate, currentView.normalizedFindQuery)
    );
    const summary = fileImportSuccessSummary(
      "competitor",
      candidates.length,
      visibility,
      result.warnings,
      currentView.activeFilterLabel
    );
    finishSuccessfulFileImport("competitor");
    setCompetitorImportStatus(summary);
    setFilterActionMessage(summary);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    setFileImportFocusTarget(visibility.firstVisibleId
      ? { kind: "candidate", family: "competitor", id: visibility.firstVisibleId }
      : { kind: "filter_summary" });
  }

  async function importFeedbackCandidates(): Promise<void> {
    if (!feedbackImportFile || fileImportActiveRef.current) return;
    fileImportActiveRef.current = true;
    const requestId = fileImportRequestId.current + 1;
    fileImportRequestId.current = requestId;
    setActiveImport("feedback");
    setFeedbackImportErrors([]);
    setFeedbackImportStatus("Reading the selected feedback file locally. No network request is made.");
    const result = await readFeedbackCandidateFile(feedbackImportFile);
    if (requestId !== fileImportRequestId.current) return;
    if (!result.success) {
      displayFileImportFailure("feedback", result.errors);
      return;
    }
    const allocation = planManualIntakeSequenceAllocation(
      nextFeedbackId.current,
      result.records.length
    );
    if (!allocation) {
      displayFileImportFailure("feedback", [{
        code: "id_limit",
        family: "feedback",
        safeFilename: result.safeFilename,
        message: `${result.safeFilename}: import would exceed the safe feedback ID limit.`
      }]);
      return;
    }
    const candidates: FeedbackMappingCandidate[] = result.records.map((record, index) => ({
      id: `feedback-${allocation.first + index}`,
      ...record
    }));
    nextFeedbackId.current = allocation.last;
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setReviewMappingsOpen(true);
    setFeedback((current) => [...current, ...candidates]);
    const currentView = fileImportViewRef.current;
    const visibility = createdCandidateVisibility(
      candidates,
      (candidate) => feedbackCandidateMatchesFilter(candidate, currentView.activeFilter),
      (candidate) => feedbackCandidateMatchesFind(candidate, currentView.normalizedFindQuery)
    );
    const summary = fileImportSuccessSummary(
      "feedback",
      candidates.length,
      visibility,
      result.warnings,
      currentView.activeFilterLabel
    );
    finishSuccessfulFileImport("feedback");
    setFeedbackImportStatus(summary);
    setFilterActionMessage(summary);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    setFileImportFocusTarget(visibility.firstVisibleId
      ? { kind: "candidate", family: "feedback", id: visibility.firstVisibleId }
      : { kind: "filter_summary" });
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

  function stopBlockerNavigation(): void {
    setStatusMessage(
      "Mapping blocker navigation stopped because the candidate or target field is no longer available. " +
      "No filter, find, sort, collapse, selection, candidate field, or review state was changed."
    );
    try {
      handoffHeadingRef.current?.focus({ preventScroll: true });
    } catch {
      // The clicked blocker remains the browser fallback if heading focus is unavailable.
    }
  }

  function openApprovedMappingBlocker(blocker: ManualIntakeHandoffBlocker): void {
    const resolution = resolveManualIntakeHandoffBlocker(blocker, competitors, feedback);
    if (!resolution.ok) {
      stopBlockerNavigation();
      return;
    }
    const target = resolution.target;
    const targetMatchesFilter = target.candidateType === "Competitor"
      ? competitorCandidateMatchesFilter(target.candidate, activeFilter)
      : feedbackCandidateMatchesFilter(target.candidate, activeFilter);
    const targetMatchesFind = target.candidateType === "Competitor"
      ? competitorCandidateMatchesFind(target.candidate, normalizedFindQuery)
      : feedbackCandidateMatchesFind(target.candidate, normalizedFindQuery);
    const filterChanged = !targetMatchesFilter;
    const findCleared = !targetMatchesFind;
    const viewChanged = filterChanged || findCleared;
    const hadSelection = selectedCandidateIds.size > 0;
    const selectionCleared = viewChanged && hadSelection;
    const targetWasCollapsed = collapsedCandidateIds.has(target.candidateId);
    const previousFilter = activeFilter;
    const previousFindQuery = findQuery;
    const previousFilterActionMessage = filterActionMessage;
    const previousSelectedCandidateIds = selectedCandidateIds;
    const previousSelectedReviewBlockers = selectedReviewBlockers;
    const previousSelectedReviewStatus = selectedReviewStatus;
    const previousCollapsedCandidateIds = collapsedCandidateIds;
    const previousReviewMappingsOpen = reviewMappingsOpen;

    flushSync(() => {
      setReviewMappingsOpen(true);
      if (filterChanged) setActiveFilter("approved_with_blockers");
      if (findCleared) setFindQuery("");
      if (viewChanged) {
        setFilterActionMessage("");
        if (hadSelection) setSelectedCandidateIds(new Set<string>());
        setSelectedReviewBlockers([]);
        if (hadSelection) {
          setSelectedReviewStatus(
            "Selection cleared because mapping-blocker navigation changed the candidate view. " +
            "No review states were changed."
          );
        }
      }
      if (targetWasCollapsed) {
        const nextCollapsedCandidateIds = new Set(collapsedCandidateIds);
        nextCollapsedCandidateIds.delete(target.candidateId);
        setCollapsedCandidateIds(nextCollapsedCandidateIds);
      }
    });

    const rollbackView = (): void => {
      flushSync(() => {
        if (filterChanged) setActiveFilter(previousFilter);
        if (findCleared) setFindQuery(previousFindQuery);
        if (viewChanged) {
          setFilterActionMessage(previousFilterActionMessage);
          if (hadSelection) setSelectedCandidateIds(previousSelectedCandidateIds);
          setSelectedReviewBlockers(previousSelectedReviewBlockers);
          if (hadSelection) setSelectedReviewStatus(previousSelectedReviewStatus);
        }
        if (targetWasCollapsed) setCollapsedCandidateIds(previousCollapsedCandidateIds);
        setReviewMappingsOpen(previousReviewMappingsOpen);
      });
    };

    const renderedTarget = document.getElementById(target.targetControlId);
    if (
      !isMappingFieldControl(renderedTarget) ||
      typeof renderedTarget.scrollIntoView !== "function"
    ) {
      rollbackView();
      stopBlockerNavigation();
      return;
    }
    try {
      renderedTarget.scrollIntoView({ behavior: "auto", block: "start" });
      renderedTarget.focus({ preventScroll: true });
    } catch {
      rollbackView();
      stopBlockerNavigation();
      return;
    }
    if (document.activeElement !== renderedTarget) {
      rollbackView();
      stopBlockerNavigation();
      return;
    }
    setStatusMessage(blockerNavigationStatus(
      target,
      filterChanged,
      findCleared,
      selectionCleared,
      hadSelection
    ));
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
    commitCandidateCollections({ competitors: plan.competitors, feedback: plan.feedback });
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
    const allocation = planManualIntakeSequenceAllocation(nextCompetitorId.current, 1);
    if (!allocation) {
      setStatusMessage("Competitor candidate was not created because its safe ID limit was reached.");
      return;
    }
    const candidate = createCompetitorCandidate(`competitor-${allocation.first}`);
    nextCompetitorId.current = allocation.last;
    setCandidatesCollapsed([candidate.id], false);
    setReviewMappingsOpen(true);
    setCompetitors((current) => [...current, candidate]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    const visibility = createdCandidateVisibility(
      [candidate],
      (item) => competitorCandidateMatchesFilter(item, activeFilter),
      (item) => competitorCandidateMatchesFind(item, normalizedFindQuery)
    );
    if (visibility.visible === 1) setFilterActionMessage("");
    else announceHiddenCandidates("competitor", 1,
      visibility.hiddenByFilter, visibility.hiddenByFind, visibility.hiddenByBoth, 0);
  }

  function addFeedbackCandidate(): void {
    const allocation = planManualIntakeSequenceAllocation(nextFeedbackId.current, 1);
    if (!allocation) {
      setStatusMessage("Feedback candidate was not created because its safe ID limit was reached.");
      return;
    }
    const candidate = createFeedbackCandidate(`feedback-${allocation.first}`);
    nextFeedbackId.current = allocation.last;
    setCandidatesCollapsed([candidate.id], false);
    setReviewMappingsOpen(true);
    setFeedback((current) => [...current, candidate]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    const visibility = createdCandidateVisibility(
      [candidate],
      (item) => feedbackCandidateMatchesFilter(item, activeFilter),
      (item) => feedbackCandidateMatchesFind(item, normalizedFindQuery)
    );
    if (visibility.visible === 1) setFilterActionMessage("");
    else announceHiddenCandidates("feedback", 1,
      visibility.hiddenByFilter, visibility.hiddenByFind, visibility.hiddenByBoth, 0);
  }

  function createCompetitorBatchCandidates(): void {
    const result = parseCompetitorBatch(competitorBatchText);
    if (!result.success) {
      setCompetitorBatchErrors(result.errors);
      setCompetitorBatchStatusMessage("");
      setCompetitorBatchFocusTarget("errors");
      return;
    }

    const allocation = planManualIntakeSequenceAllocation(
      nextCompetitorId.current,
      result.records.length
    );
    if (!allocation) {
      setCompetitorBatchErrors([]);
      setCompetitorBatchStatusMessage(
        "Candidates were not created because the safe competitor ID limit would be exceeded."
      );
      return;
    }
    const candidates = result.records.map((record, index) =>
      createCompetitorCandidateFromBatchRecord(
        record,
        `competitor-${allocation.first + index}`
      )
    );
    nextCompetitorId.current = allocation.last;
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setReviewMappingsOpen(true);
    setCompetitors((current) => [...current, ...candidates]);
    setCompetitorBatchText("");
    setCompetitorBatchErrors([]);
    setCompetitorBatchStatusMessage(
      `Created ${candidates.length} competitor candidate${candidates.length === 1 ? "" : "s"}.`
    );
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    const visibility = createdCandidateVisibility(
      candidates,
      (candidate) => competitorCandidateMatchesFilter(candidate, activeFilter),
      (candidate) => competitorCandidateMatchesFind(candidate, normalizedFindQuery)
    );
    setCompetitorBatchFocusTarget(visibility.firstVisibleId);
    if (visibility.visible === candidates.length) setFilterActionMessage("");
    else announceHiddenCandidates(
      "competitor",
      candidates.length,
      visibility.hiddenByFilter,
      visibility.hiddenByFind,
      visibility.hiddenByBoth,
      visibility.visible
    );
  }

  function createFeedbackBatchCandidates(): void {
    const result = parseFeedbackBatch(batchText);
    if (!result.success) {
      setBatchErrors(result.errors);
      setBatchStatusMessage("");
      setBatchFocusTarget("errors");
      return;
    }

    const allocation = planManualIntakeSequenceAllocation(
      nextFeedbackId.current,
      result.records.length
    );
    if (!allocation) {
      setBatchErrors([]);
      setBatchStatusMessage(
        "Candidates were not created because the safe feedback ID limit would be exceeded."
      );
      return;
    }
    const candidates = result.records.map((record, index) => ({
      ...createFeedbackCandidate(`feedback-${allocation.first + index}`),
      source_label: record.source_label,
      feedback: record.feedback
    }));
    nextFeedbackId.current = allocation.last;
    setCandidatesCollapsed(candidates.map((candidate) => candidate.id), false);
    setReviewMappingsOpen(true);
    setFeedback((current) => [...current, ...candidates]);
    setBatchText("");
    setBatchErrors([]);
    setBatchStatusMessage(`Created ${candidates.length} feedback candidate${candidates.length === 1 ? "" : "s"}.`);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    const visibility = createdCandidateVisibility(
      candidates,
      (candidate) => feedbackCandidateMatchesFilter(candidate, activeFilter),
      (candidate) => feedbackCandidateMatchesFind(candidate, normalizedFindQuery)
    );
    setBatchFocusTarget(visibility.firstVisibleId);
    if (visibility.visible === candidates.length) setFilterActionMessage("");
    else announceHiddenCandidates(
      "feedback",
      candidates.length,
      visibility.hiddenByFilter,
      visibility.hiddenByFind,
      visibility.hiddenByBoth,
      visibility.visible
    );
  }

  function updateCompetitor(id: string, update: Partial<CompetitorMappingCandidate>): void {
    const candidateIndex = competitors.findIndex((candidate) => candidate.id === id);
    const candidate = competitors[candidateIndex];
    if (!candidate) return;
    const nextCandidate = { ...candidate, ...update };
    const currentlyMatchesFilter = competitorCandidateMatchesFilter(candidate, activeFilter);
    const currentlyMatchesFind = competitorCandidateMatchesFind(candidate, normalizedFindQuery);
    const leavesFilter = currentlyMatchesFilter && currentlyMatchesFind &&
      !competitorCandidateMatchesFilter(nextCandidate, activeFilter);
    const leavesFind = normalizedFindQuery !== "" && currentlyMatchesFilter && currentlyMatchesFind &&
      !competitorCandidateMatchesFind(nextCandidate, normalizedFindQuery);
    setCompetitors((current) =>
      current.map((item) => item.id === id ? nextCandidate : item)
    );
    setSelectedReviewBlockers([]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter || leavesFind) {
      const wasSelected = selectedCandidateIds.has(id);
      removeCandidateSelection(id);
      const departure = leavesFilter && leavesFind
        ? "the current filter and find"
        : leavesFilter ? "the current filter" : "the current find";
      if (wasSelected) {
        setSelectedReviewStatus(
          `Selection updated because Competitor candidate ${candidateIndex + 1} left ${departure}.`
        );
      }
      const message = leavesFilter && leavesFind
        ? `Competitor candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter or the current find.`
        : leavesFilter
          ? `Competitor candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter.`
          : `Competitor candidate ${candidateIndex + 1} no longer matches the current find.`;
      announceFilterAction(message);
    }
  }

  function updateFeedback(id: string, update: Partial<FeedbackMappingCandidate>): void {
    const candidateIndex = feedback.findIndex((candidate) => candidate.id === id);
    const candidate = feedback[candidateIndex];
    if (!candidate) return;
    const nextCandidate = { ...candidate, ...update };
    const currentlyMatchesFilter = feedbackCandidateMatchesFilter(candidate, activeFilter);
    const currentlyMatchesFind = feedbackCandidateMatchesFind(candidate, normalizedFindQuery);
    const leavesFilter = currentlyMatchesFilter && currentlyMatchesFind &&
      !feedbackCandidateMatchesFilter(nextCandidate, activeFilter);
    const leavesFind = normalizedFindQuery !== "" && currentlyMatchesFilter && currentlyMatchesFind &&
      !feedbackCandidateMatchesFind(nextCandidate, normalizedFindQuery);
    setFeedback((current) =>
      current.map((item) => item.id === id ? nextCandidate : item)
    );
    setSelectedReviewBlockers([]);
    setStatusMessage("Workbench changed. Prepare a new handoff when the approved rows are ready.");
    if (leavesFilter || leavesFind) {
      const wasSelected = selectedCandidateIds.has(id);
      removeCandidateSelection(id);
      const departure = leavesFilter && leavesFind
        ? "the current filter and find"
        : leavesFilter ? "the current filter" : "the current find";
      if (wasSelected) {
        setSelectedReviewStatus(
          `Selection updated because Feedback candidate ${candidateIndex + 1} left ${departure}.`
        );
      }
      const message = leavesFilter && leavesFind
        ? `Feedback candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter or the current find.`
        : leavesFilter
          ? `Feedback candidate ${candidateIndex + 1} no longer matches the ${activeFilterLabel} filter.`
          : `Feedback candidate ${candidateIndex + 1} no longer matches the current find.`;
      announceFilterAction(message);
    }
  }

  function rememberDraftDialogTrigger(fallbackId: string): void {
    draftDialogTriggerRef.current =
      document.activeElement instanceof HTMLElement && document.activeElement !== document.body
        ? document.activeElement
        : document.getElementById(fallbackId);
  }

  function focusDraftDialogTrigger(): void {
    const focusTarget = draftDialogTriggerRef.current;
    queueMicrotask(() => {
      if (
        focusTarget?.isConnected &&
        !(focusTarget instanceof HTMLButtonElement && focusTarget.disabled)
      ) {
        focusTarget.focus();
      } else {
        draftHeadingRef.current?.focus();
      }
    });
  }

  function cancelDraftDialog(): void {
    setDraftDialog(null);
    focusDraftDialogTrigger();
  }

  function currentDraftStorage(): ManualIntakeDraftStorage | null {
    const storage = draftStorageRef.current ?? browserManualIntakeDraftStorage();
    draftStorageRef.current = storage;
    if (!storage) {
      setDraftSnapshot({ kind: "unavailable" });
      setDraftStatusMessage(
        "Browser draft storage unavailable. Manual Intake remains usable in this page session."
      );
    }
    return storage;
  }

  function currentDraftContent() {
    return manualIntakeDraftContentFromLastIssued(
      competitors,
      feedback,
      nextCompetitorId.current,
      nextFeedbackId.current
    );
  }

  function reportDraftBuildFailure(code: string, byteLength: number): void {
    if (code === "oversized") {
      setDraftStatusMessage(
        `Draft not saved: ${byteLength} UTF-8 bytes exceeds the ${MANUAL_INTAKE_DRAFT_MAX_BYTES}-byte limit.`
      );
      return;
    }
    setDraftStatusMessage(
      "Draft not saved because its validated contract or safe integer limits could not be satisfied."
    );
  }

  function acceptSavedDraft(draft: ManualIntakeDraft, byteLength: number): void {
    setDraftSnapshot({ kind: "valid", draft, byteLength });
    replaceLoadedDraftAuthority(manualIntakeDraftAuthority(draft));
    setDraftDirty(false);
    setDraftConflict(null);
    setDraftStatusMessage(`Saved revision ${draft.revision}.`);
    queueMicrotask(() => draftSummaryRef.current?.focus());
  }

  function performFirstDraftSave(): void {
    const storage = currentDraftStorage();
    if (!storage) return;
    const latest = readManualIntakeDraft(storage);
    setDraftSnapshot(latest);
    if (latest.kind !== "absent") {
      if (latest.kind === "valid") {
        setDraftStatusMessage(
          "A saved draft now exists. Restore, Replace, or Clear it before saving current memory."
        );
      } else if (latest.kind === "invalid") {
        setDraftStatusMessage(
          "Saved draft unavailable. Clear it explicitly before saving a new draft."
        );
      } else {
        setDraftStatusMessage(
          "Browser draft storage unavailable. Manual Intake remains usable in this page session."
        );
      }
      return;
    }
    const content = currentDraftContent();
    if (!content) {
      reportDraftBuildFailure("invalid_integer", 0);
      return;
    }
    let result;
    try {
      result = createFirstManualIntakeDraft(content);
    } catch {
      setDraftStatusMessage("Draft not saved because a safe draft identity could not be created.");
      return;
    }
    if (!result.ok) {
      reportDraftBuildFailure(result.code, result.byteLength);
      return;
    }
    const write = writeManualIntakeDraft(storage, result.serialized);
    if (!write.ok) {
      setDraftSnapshot({ kind: "unavailable" });
      setDraftStatusMessage(
        "Draft was not saved because browser storage is unavailable. Current memory is preserved."
      );
      return;
    }
    acceptSavedDraft(result.draft, result.byteLength);
  }

  function recordOrdinarySaveConflict(latest: ManualIntakeDraftStorageReadResult): void {
    setDraftSnapshot(latest);
    if (latest.kind === "absent") {
      setDraftConflict("cleared");
      setDraftStatusMessage(
        "Saved draft was cleared. Ordinary Save performed zero writes; use Save as new explicitly."
      );
    } else if (latest.kind === "invalid") {
      setDraftConflict("invalid");
      setDraftStatusMessage(
        "Saved draft is unavailable. Ordinary Save performed zero writes; Clear is required."
      );
    } else if (latest.kind === "valid") {
      setDraftConflict("changed");
      setDraftStatusMessage(
        "Saved draft changed. Ordinary Save performed zero writes under best-effort conflict detection."
      );
    } else {
      setDraftStatusMessage(
        "Browser draft storage unavailable. Ordinary Save performed zero writes."
      );
    }
  }

  function performLaterDraftSave(): void {
    const storage = currentDraftStorage();
    const authority = loadedDraftAuthorityRef.current;
    if (!storage || !authority) return;
    const latest = readManualIntakeDraft(storage);
    if (latest.kind !== "valid" || !manualIntakeDraftMatchesAuthority(latest.draft, authority)) {
      recordOrdinarySaveConflict(latest);
      return;
    }
    const content = currentDraftContent();
    if (!content) {
      reportDraftBuildFailure("invalid_integer", 0);
      return;
    }
    const result = createUpdatedManualIntakeDraft(latest.draft, content);
    if (!result.ok) {
      reportDraftBuildFailure(result.code, result.byteLength);
      return;
    }
    const write = writeManualIntakeDraft(storage, result.serialized);
    if (!write.ok) {
      setDraftSnapshot({ kind: "unavailable" });
      setDraftStatusMessage(
        "Draft was not saved because browser storage is unavailable. Current memory is preserved."
      );
      return;
    }
    acceptSavedDraft(result.draft, result.byteLength);
  }

  function requestDraftSave(): void {
    const action = currentDraftUiState === "absent"
      ? "first"
      : currentDraftUiState === "valid_loaded_dirty"
        ? "later"
        : null;
    if (!action || (action === "first" && !workspaceHasCandidates)) return;
    if (!draftConsentGranted) {
      rememberDraftDialogTrigger("manual-intake-draft-save");
      setDraftDialog({ kind: "privacy", action });
      return;
    }
    if (action === "first") performFirstDraftSave();
    else performLaterDraftSave();
  }

  function confirmDraftPrivacy(): void {
    if (draftDialog?.kind !== "privacy") return;
    const action = draftDialog.action;
    setDraftConsentGranted(true);
    setDraftDialog(null);
    focusDraftDialogTrigger();
    if (action === "first") performFirstDraftSave();
    else performLaterDraftSave();
  }

  function resetTransientStateForRestore(): void {
    invalidateFileImports();
    setCollapsedCandidateIds(new Set<string>());
    setSelectedCandidateIds(new Set<string>());
    setSelectedReviewTarget("");
    setSelectedReviewConfirmation(null);
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus("No selected review action has been applied.");
    setSelectedReviewFocusTarget(null);
    setActiveFilter("all");
    setCompetitorSortMode("original");
    setFeedbackSortMode("original");
    setFindQuery("");
    setFilterActionMessage("");
    setFilterFocusRequest(0);
    setCompetitorBatchText("");
    setCompetitorBatchErrors([]);
    setCompetitorBatchStatusMessage("");
    setCompetitorBatchFocusTarget(null);
    setBatchText("");
    setBatchErrors([]);
    setBatchStatusMessage("");
    setBatchFocusTarget(null);
  }

  function performDraftRestore(target: ManualIntakeDraftAuthority): void {
    const storage = currentDraftStorage();
    if (!storage) return;
    const latest = readManualIntakeDraft(storage);
    setDraftSnapshot(latest);
    if (latest.kind !== "valid" || !sameDraftTarget(latest.draft, target)) {
      setDraftConflict(latest.kind === "absent" ? "cleared" : latest.kind === "invalid" ? "invalid" : "moved");
      setDraftDialog(null);
      focusDraftDialogTrigger();
      setDraftStatusMessage(
        "Draft Restore stopped because the saved target changed. Current memory is preserved."
      );
      return;
    }
    const competitorLast = manualIntakeLastIssuedFromNextSequence(
      latest.draft.next_competitor_sequence
    );
    const feedbackLast = manualIntakeLastIssuedFromNextSequence(
      latest.draft.next_feedback_sequence
    );
    if (competitorLast === null || feedbackLast === null) {
      setDraftConflict("invalid");
      setDraftDialog(null);
      focusDraftDialogTrigger();
      setDraftStatusMessage("Saved draft unavailable. Current memory is preserved.");
      return;
    }
    clearSteamNewsSourceCandidates(
      false,
      "Successful browser draft restore cleared current-response Steam News source candidates."
    );
    setIdentityResetRevision((current) => current + 1);
    confirmedIdentityInstanceRef.current = null;
    setConfirmedIdentityInstance(null);
    setResearchObjective("");
    commitCandidateCollections({
      competitors: latest.draft.competitors,
      feedback: latest.draft.feedback
    }, { markDraftDirty: false, restoreAsUnbound: true });
    setReviewMappingsOpen(true);
    nextCompetitorId.current = competitorLast;
    nextFeedbackId.current = feedbackLast;
    resetTransientStateForRestore();
    replaceLoadedDraftAuthority(manualIntakeDraftAuthority(latest.draft));
    setDraftDirty(false);
    setDraftConflict(null);
    setDraftDialog(null);
    setDraftStatusMessage(
      `Draft restored. Saved revision ${latest.draft.revision}; ` +
      `${latest.draft.competitors.length} competitors and ${latest.draft.feedback.length} feedback candidates.`
    );
    setStatusMessage("Draft restored. Review mappings before preparing a fresh handoff.");
    queueMicrotask(() => draftSummaryRef.current?.focus());
  }

  function requestDraftRestore(): void {
    if (draftSnapshot?.kind !== "valid") return;
    const target = manualIntakeDraftAuthority(draftSnapshot.draft);
    if (!workspaceHasCandidates) {
      performDraftRestore(target);
      return;
    }
    rememberDraftDialogTrigger("manual-intake-draft-restore");
    setDraftDialog({ kind: "restore", target });
  }

  function requestDraftReplace(): void {
    if (
      draftSnapshot?.kind !== "valid" ||
      (currentDraftUiState !== "valid_unloaded" && currentDraftUiState !== "stale_conflict")
    ) return;
    rememberDraftDialogTrigger("manual-intake-draft-replace");
    setDraftDialog({
      kind: "replace",
      target: manualIntakeDraftAuthority(draftSnapshot.draft),
      includesPrivacy: !draftConsentGranted
    });
  }

  function performDraftReplace(target: ManualIntakeDraftAuthority): void {
    const storage = currentDraftStorage();
    if (!storage) return;
    const latest = readManualIntakeDraft(storage);
    setDraftSnapshot(latest);
    if (latest.kind !== "valid" || !sameDraftTarget(latest.draft, target)) {
      setDraftConflict(latest.kind === "absent" ? "cleared" : latest.kind === "invalid" ? "invalid" : "moved");
      setDraftDialog(null);
      focusDraftDialogTrigger();
      setDraftStatusMessage(
        latest.kind === "absent"
          ? "Saved draft was cleared. Replace performed zero writes; use Save as new explicitly."
          : "Replace stopped because the saved target changed. Current memory is preserved."
      );
      return;
    }
    const content = currentDraftContent();
    if (!content) {
      setDraftDialog(null);
      focusDraftDialogTrigger();
      reportDraftBuildFailure("invalid_integer", 0);
      return;
    }
    const result = createUpdatedManualIntakeDraft(latest.draft, content);
    if (!result.ok) {
      setDraftDialog(null);
      focusDraftDialogTrigger();
      reportDraftBuildFailure(result.code, result.byteLength);
      return;
    }
    const write = writeManualIntakeDraft(storage, result.serialized);
    setDraftDialog(null);
    if (!write.ok) {
      focusDraftDialogTrigger();
      setDraftSnapshot({ kind: "unavailable" });
      setDraftStatusMessage(
        "Draft was not replaced because browser storage is unavailable. Current memory is preserved."
      );
      return;
    }
    acceptSavedDraft(result.draft, result.byteLength);
  }

  function confirmDraftReplace(): void {
    if (draftDialog?.kind !== "replace") return;
    const { target, includesPrivacy } = draftDialog;
    if (includesPrivacy) setDraftConsentGranted(true);
    performDraftReplace(target);
  }

  function requestDraftClear(): void {
    if (draftSnapshot?.kind !== "valid" && draftSnapshot?.kind !== "invalid") return;
    rememberDraftDialogTrigger("manual-intake-draft-clear");
    setDraftDialog({
      kind: "clear",
      target: draftSnapshot.kind === "valid"
        ? { kind: "valid", authority: manualIntakeDraftAuthority(draftSnapshot.draft) }
        : { kind: "invalid", raw: draftSnapshot.raw }
    });
  }

  function confirmDraftClear(): void {
    if (draftDialog?.kind !== "clear") return;
    const storage = currentDraftStorage();
    if (!storage) return;
    const latest = readManualIntakeDraft(storage);
    setDraftSnapshot(latest);
    const matches = draftDialog.target.kind === "valid"
      ? latest.kind === "valid" && sameDraftTarget(latest.draft, draftDialog.target.authority)
      : latest.kind === "invalid" && latest.raw === draftDialog.target.raw;
    if (!matches) {
      setDraftDialog(null);
      focusDraftDialogTrigger();
      if (loadedDraftAuthorityRef.current) setDraftConflict("moved");
      setDraftStatusMessage(
        "Clear stopped because the saved target changed. Current memory and stored data are preserved."
      );
      return;
    }
    const remove = removeManualIntakeDraft(storage);
    setDraftDialog(null);
    if (!remove.ok) {
      focusDraftDialogTrigger();
      setDraftSnapshot({ kind: "unavailable" });
      setDraftStatusMessage(
        "Saved draft was not cleared because browser storage is unavailable. Current memory is preserved."
      );
      return;
    }
    setDraftSnapshot({ kind: "absent" });
    replaceLoadedDraftAuthority(null);
    setDraftDirty(false);
    setDraftConflict(null);
    setDraftStatusMessage(
      workspaceHasCandidates
        ? "No saved draft. Current workspace is unsaved."
        : "No saved draft."
    );
    queueMicrotask(() => draftHeadingRef.current?.focus());
  }

  function confirmActiveDraftDialog(): void {
    if (!draftDialog) return;
    if (draftDialog.kind === "privacy") {
      confirmDraftPrivacy();
    } else if (draftDialog.kind === "restore") {
      performDraftRestore(draftDialog.target);
    } else if (draftDialog.kind === "replace") {
      confirmDraftReplace();
    } else {
      confirmDraftClear();
    }
  }

  function continueWithoutDraftRestore(): void {
    if (currentDraftUiState !== "valid_unloaded") return;
    setDraftStatusMessage(
      "Continuing without Restore. The saved draft remains protected; ordinary Save stays blocked."
    );
  }

  function retryDraftStorage(): void {
    const storage = browserManualIntakeDraftStorage();
    draftStorageRef.current = storage;
    const latest = storage ? readManualIntakeDraft(storage) : { kind: "unavailable" } as const;
    setDraftSnapshot(latest);
    const authority = loadedDraftAuthorityRef.current;
    if (!authority) {
      setDraftConflict(null);
      if (latest.kind === "valid") {
        setDraftStatusMessage(
          `Saved draft available — not restored. Revision ${latest.draft.revision}; ` +
          `${latest.draft.competitors.length} competitors and ${latest.draft.feedback.length} feedback candidates.`
        );
      } else if (latest.kind === "absent") {
        setDraftStatusMessage("No saved draft.");
      } else if (latest.kind === "invalid") {
        setDraftStatusMessage(
          "Saved draft unavailable. Clear it explicitly before saving a new draft."
        );
      } else {
        setDraftStatusMessage(
          "Browser draft storage unavailable. Manual Intake remains usable in this page session."
        );
      }
      return;
    }
    if (latest.kind === "valid" && manualIntakeDraftMatchesAuthority(latest.draft, authority)) {
      setDraftConflict(null);
      setDraftStatusMessage(
        draftDirty
          ? `Saved revision ${authority.revision} — unsaved changes.`
          : `Saved revision ${authority.revision}.`
      );
    } else {
      recordOrdinarySaveConflict(latest);
    }
  }

  function requestSaveAsNewAfterClear(): void {
    if (draftConflict !== "cleared" || !workspaceHasCandidates) return;
    const storage = currentDraftStorage();
    if (!storage) return;
    const latest = readManualIntakeDraft(storage);
    setDraftSnapshot(latest);
    if (latest.kind !== "absent") {
      recordOrdinarySaveConflict(latest);
      return;
    }
    replaceLoadedDraftAuthority(null);
    setDraftDirty(false);
    setDraftConflict(null);
    if (!draftConsentGranted) {
      rememberDraftDialogTrigger("manual-intake-draft-save-new");
      setDraftDialog({ kind: "privacy", action: "first" });
      return;
    }
    performFirstDraftSave();
  }

  function openWorkspaceAssociationDialog(): void {
    const identity = confirmedIdentityInstanceRef.current;
    if (!identity || !workspaceHasCandidates) return;
    setAssociationDialogTarget(manualIntakeAssociationForIdentity(identity));
  }

  function cancelWorkspaceAssociation(): void {
    setAssociationDialogTarget(null);
    queueMicrotask(() => associationDialogTriggerRef.current?.focus());
  }

  function confirmWorkspaceAssociation(): void {
    if (!associationDialogTarget) return;
    const identity = confirmedIdentityInstanceRef.current;
    const collections = candidateCollectionsRef.current;
    const candidatesStillExist = collections.competitors.length + collections.feedback.length > 0;
    const targetStillCurrent = identity !== null &&
      identity.confirmationEpoch === associationDialogTarget.confirmationEpoch &&
      identity.identity.title === associationDialogTarget.title &&
      identity.identity.revision === associationDialogTarget.panelRevision;
    setAssociationDialogTarget(null);
    if (!candidatesStillExist || !targetStillCurrent || !identity) {
      setStatusMessage(
        "Mapping association stopped because the candidate workspace or confirmed game changed. Review the current scope before continuing."
      );
      queueMicrotask(() => scopeSummaryRef.current?.focus());
      return;
    }
    replaceWorkspaceAssociation(manualIntakeAssociationForIdentity(identity));
    setStatusMessage(
      `Current mappings are associated with ${identity.identity.title} for this page session. Candidate content and review state were unchanged.`
    );
    queueMicrotask(() => scopeSummaryRef.current?.focus());
  }

  function requestHandoff(fileOnly = false, focusTarget?: HTMLElement): void {
    if (!readiness.ready || handoffDisabled) return;
    if (confirmedGameIdentity && !currentAssociation && !fileOnly) return;
    const includeConfirmedScope = Boolean(confirmedGameIdentity && currentAssociation && !fileOnly);
    const files = buildManualIntakeFiles(competitors, feedback);
    const handoff: ManualIntakeHandoffRequest = {
      competitorFile: files.competitorFile,
      feedbackFile: files.feedbackFile,
      competitorCount: files.competitorCount,
      feedbackCount: files.feedbackCount,
      title: includeConfirmedScope ? confirmedGameIdentity?.title ?? "" : "",
      businessQuestion: includeConfirmedScope ? researchObjective.trim() : ""
    };
    const authority = loadedDraftAuthorityRef.current;
    const persistenceWarning = authority && draftDirty
      ? ` Handoff does not save current Manual Intake edits. Saved revision ${authority.revision} remains unchanged.`
      : !authority
        ? " Current Manual Intake edits remain unsaved. Handoff creates temporary in-memory Files only."
        : "";
    const scopeMessage = fileOnly
      ? " Continued explicitly with Files only; confirmed title and research objective were excluded."
      : "";
    setStatusMessage(
      `Prepared ${files.competitorCount} competitor and ${files.feedbackCount} feedback mapping for Custom Analysis.` +
      scopeMessage + persistenceWarning
    );
    onRequestHandoff(handoff, focusTarget);
  }
  function resetWorkspace(): void {
    invalidateFileImports();
    setIdentityResetRevision((current) => current + 1);
    confirmedIdentityInstanceRef.current = null;
    setConfirmedIdentityInstance(null);
    setResearchObjective("");
    clearSteamNewsSourceCandidates(
      false,
      "Manual Intake Reset cleared current-response Steam News source candidates."
    );
    commitCandidateCollections({ competitors: [], feedback: [] });
    setReviewMappingsOpen(false);
    setCollapsedCandidateIds(new Set<string>());
    setSelectedCandidateIds(new Set<string>());
    setSelectedReviewTarget("");
    setSelectedReviewConfirmation(null);
    setSelectedReviewBlockers([]);
    setSelectedReviewStatus("Manual Intake selection and selected review action state were reset.");
    setSelectedReviewFocusTarget(null);
    setActiveFilter("all");
    setCompetitorSortMode("original");
    setFeedbackSortMode("original");
    setFindQuery(""); setFilterActionMessage(""); setFilterFocusRequest(0);
    setCompetitorBatchText(""); setCompetitorBatchErrors([]);
    setCompetitorBatchStatusMessage(""); setCompetitorBatchFocusTarget(null);
    setBatchText(""); setBatchErrors([]); setBatchStatusMessage(""); setBatchFocusTarget(null);
    nextCompetitorId.current = 0; nextFeedbackId.current = 0;
    const authority = loadedDraftAuthorityRef.current;
    if (authority) {
      setDraftStatusMessage(
        `Current workspace reset. Saved revision ${authority.revision} remains unchanged and can be restored or cleared.`
      );
    }
    setStatusMessage(
      authority
        ? `Manual Intake workspace reset. Saved revision ${authority.revision} remains unchanged.`
        : "Manual Intake workspace reset. Current memory was discarded; saved browser draft state was not changed."
    );
  }

  const ordinaryHandoffReady = readiness.ready && !handoffDisabled &&
    (!confirmedGameIdentity || currentAssociation);
  const fileOnlyHandoffReady = readiness.ready && !handoffDisabled && associationReviewRequired;
  const handoffReason = handoffDisabled
    ? handoffDisabledReason ?? "Custom Analysis is temporarily unavailable for handoff."
    : readiness.approvedCompetitorCount === 0 || readiness.approvedFeedbackCount === 0
      ? "Approve at least one competitor candidate and one feedback candidate for mapping."
      : !readiness.allApprovedRowsComplete
        ? "Complete the required fields listed below on approved candidates."
        : associationReviewRequired
          ? `Association review is required before mappings can use ${confirmedGameIdentity?.title ?? "the current game"}. Associate them explicitly or continue file-only.`
          : "Approved mappings are ready for a new Custom Analysis draft.";
  const workspaceScopeLabel = workspaceScopeState.kind === "empty"
    ? "No mapping candidates yet."
    : workspaceScopeState.kind === "unbound"
      ? "Mappings are not associated with a confirmed game."
      : workspaceScopeState.kind === "current"
        ? `Mappings are associated with ${workspaceScopeState.association.title} for this page session.`
        : workspaceScopeState.kind === "previous"
          ? `Mappings were associated with a previous confirmed game: ${workspaceScopeState.association.title}.`
          : `Association review required for ${workspaceScopeState.identity.identity.title}.`;
  const activeVisibilityLabel = normalizedFindQuery === ""
    ? "current filter"
    : "current filter and find";
  const competitorDensityReason = visibleCompetitors.length === 0
    ? competitors.length === 0
      ? "Add a competitor candidate to enable visible-card controls."
      : `No competitor cards are visible under the ${activeVisibilityLabel}.`
    : `These controls affect only competitor cards visible under the ${activeVisibilityLabel}.`;
  const feedbackDensityReason = visibleFeedback.length === 0
    ? feedback.length === 0
      ? "Add a feedback candidate to enable visible-card controls."
      : `No feedback cards are visible under the ${activeVisibilityLabel}.`
    : `These controls affect only feedback cards visible under the ${activeVisibilityLabel}.`;
  const selectedReviewActionReason = selectedCounts.totalSelectedCount === 0
    ? `Select at least one candidate visible under the ${activeVisibilityLabel}.`
    : !selectedReviewTarget
      ? "Choose a target review state before applying the selected action."
      : `Apply ${reviewStateLabel(selectedReviewTarget)} to ${selectedCounts.totalSelectedCount} selected candidates after confirmation.`;
  const validDraft = draftSnapshot?.kind === "valid" ? draftSnapshot.draft : null;
  const draftStateLabel: Record<ManualIntakeDraftUiState, string> = {
    checking: "Checking",
    storage_unavailable: "Storage unavailable",
    absent: "No saved draft",
    invalid_unavailable: "Draft unavailable",
    valid_unloaded: "Saved — not restored",
    valid_loaded_current: "Saved",
    valid_loaded_dirty: "Unsaved changes",
    stale_conflict: "Conflict — action required"
  };
  const draftStateTone = currentDraftUiState === "valid_loaded_current"
    ? "success"
    : currentDraftUiState === "storage_unavailable" ||
        currentDraftUiState === "invalid_unavailable" ||
        currentDraftUiState === "stale_conflict"
      ? "warning"
      : "info";
  const draftSummary = validDraft
    ? `Revision ${validDraft.revision}; ${validDraft.competitors.length} competitor candidate${validDraft.competitors.length === 1 ? "" : "s"}; ${validDraft.feedback.length} feedback candidate${validDraft.feedback.length === 1 ? "" : "s"}; updated ${validDraft.updated_at}.`
    : currentDraftUiState === "checking"
      ? "Checking this origin for one supported Manual Intake browser draft."
      : currentDraftUiState === "storage_unavailable"
        ? "Browser draft storage cannot be read. Current page-session work remains available."
        : currentDraftUiState === "invalid_unavailable"
          ? "A saved value exists but its contract is invalid, unsupported, malformed, or oversized."
          : "No saved Manual Intake browser draft exists for this origin.";
  const draftActionReason = currentDraftUiState === "checking"
    ? "Draft actions are available after storage discovery completes."
    : currentDraftUiState === "storage_unavailable"
      ? "Retry storage discovery. Candidate editing remains available in current memory."
      : currentDraftUiState === "absent"
        ? workspaceHasCandidates
          ? "Save is explicit and requires this page session's retention acknowledgement."
          : "Add at least one candidate before the first Save."
        : currentDraftUiState === "invalid_unavailable"
          ? "Only explicit Clear is available; invalid data is never partially restored or overwritten."
          : currentDraftUiState === "valid_unloaded"
            ? "Restore, Replace, Clear, or Continue without restoring. Ordinary Save is blocked."
            : currentDraftUiState === "valid_loaded_current"
              ? "Current memory matches the saved revision; Save is disabled until content changes."
              : currentDraftUiState === "valid_loaded_dirty"
                ? "Save creates the next revision only after a confirm-time authority check."
                : "Ordinary Save is blocked. Resolve the changed, cleared, invalid, or moved target explicitly.";
  const canSaveDraft =
    (currentDraftUiState === "absent" && workspaceHasCandidates) ||
    currentDraftUiState === "valid_loaded_dirty";
  const canRestoreDraft = Boolean(validDraft) && (
    currentDraftUiState === "valid_unloaded" ||
    currentDraftUiState === "valid_loaded_dirty" ||
    currentDraftUiState === "stale_conflict"
  );
  const canReplaceDraft = Boolean(validDraft) && (
    currentDraftUiState === "valid_unloaded" || currentDraftUiState === "stale_conflict"
  );
  const canClearDraft =
    draftSnapshot?.kind === "valid" || draftSnapshot?.kind === "invalid";
  const canSaveAsNew =
    draftConflict === "cleared" && draftSnapshot?.kind === "absent" && workspaceHasCandidates;

  const showPrimary = surface === "combined" || surface === "primary";
  const showAdvanced = surface === "advanced" || surface === "combined";

  return <div className={workspaceStyles.workspace}>
    <div hidden={!showPrimary}>
    <ProgressiveGameIdentityPanel
      active={active && showPrimary}
      confirmedIdentity={confirmedGameIdentity}
      onConfirmedIdentityChange={handleConfirmedIdentityChange}
      onExploreExamples={surface === "combined" ? onExploreExamples : undefined}
      onOpenAutomaticReport={onOpenAutomaticReport}
      onOpenManualResearch={onOpenManualResearch}
      onOpenManualTools={surface === "combined" ? () => setManualToolsOpen(true) : undefined}
      onResearchObjectiveChange={setResearchObjective}
      onSelectedAutomaticReportResearchObjectChange={
        onSelectedAutomaticReportResearchObjectChange
      }
      researchObjective={researchObjective}
      resetRevision={identityResetRevision}
      selectedAutomaticReportResearchObject={selectedAutomaticReportResearchObject}
      showResearchObjective={surface === "combined"}
    />
    </div>
    {showAdvanced ? <div>
    {showAdvanced && associationDialogTarget ? <Dialog
      aria-describedby="manual-intake-association-description"
      aria-labelledby="manual-intake-association-heading"
      disableRestoreFocus
      onClose={(_, reason) => {
        if (reason === "escapeKeyDown") cancelWorkspaceAssociation();
      }}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle
        className={dialogStyles.title}
        component="h2"
        id="manual-intake-association-heading"
      >
        Associate current mappings with {associationDialogTarget.title}?
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText
          className={dialogStyles.description}
          id="manual-intake-association-description"
        >
          This page-session association includes all current competitor and feedback candidates.
        </DialogContentText>
        <ul className={dialogStyles.boundaries}>
          <li>Candidate values, review states, notes, IDs, and order will not change.</li>
          <li>This does not verify the game, sources, or mappings and creates no accepted evidence.</li>
          <li>No network request or browser/backend storage write is made.</li>
          <li>Reset Manual Intake remains available if this work should not be reused.</li>
        </ul>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmWorkspaceAssociation}
          type="button"
          variant="contained"
        >
          Associate mappings
        </Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelWorkspaceAssociation}
          type="button"
        >
          Cancel
        </Button>
      </DialogActions>
    </Dialog> : null}
    <section aria-labelledby="manual-intake-heading" className={workspaceStyles.boundarySection}>
      <div className={workspaceStyles.sectionHeading}>
        <div className={workspaceStyles.headingLead}>
          <Typography className={workspaceStyles.eyebrow} component="p">Research boundary</Typography>
          <Typography component="h2" id="manual-intake-heading" tabIndex={-1} variant="h2">Manual research</Typography>
        </div>
        <StatusChip label="Review required" tone="info" />
      </div>
      <div className={workspaceStyles.scopeSummary}>
        <Typography component="p">
          <strong>{confirmedGameIdentity
            ? `Current game: ${confirmedGameIdentity.title}`
            : "No game is currently confirmed."}</strong>
        </Typography>
        <Typography component="p">
          {confirmedGameIdentity
            ? "Manual research stays page-session scoped and feeds the existing Custom Analysis workflow only."
            : "You can still prepare a file-only Custom Analysis handoff without a confirmed game."}
        </Typography>
      </div>
      <div className={workspaceStyles.objectiveField}>
        <TextField
          error={Boolean(validateResearchObjective(researchObjective).error)}
          fullWidth
          helperText={validateResearchObjective(researchObjective).error ??
            "Optional user-supplied scope for Custom Analysis; never sent to identity providers."}
          label="Research objective"
          multiline
          onChange={(event) => setResearchObjective(event.target.value)}
          rows={3}
          slotProps={{ htmlInput: { maxLength: RESEARCH_OBJECTIVE_MAX_CODE_UNITS } }}
          value={researchObjective}
        />
        <p className={workspaceStyles.counter}>{researchObjective.length} / {RESEARCH_OBJECTIVE_MAX_CODE_UNITS}</p>
      </div>
      <Typography className={workspaceStyles.boundaryNote} component="p">
        <strong>Candidates and saved drafts are not accepted evidence.</strong> Approval only permits
        mapping. The backend ingestion and normalization path remains the only authority that can create
        <code> cmp-*</code> or <code>fb-*</code> evidence.
      </Typography>
      <details className={workspaceStyles.boundaryDetails}>
        <summary>Workspace and retention boundaries</summary>
        <ul className={workspaceStyles.boundaryList}>
          <li>Mapping candidates stay in page-session memory unless you explicitly save one browser draft.</li>
          <li>Confirmed game setup stays volatile and remains excluded from the browser draft.</li>
          <li>Only explicit Import actions read selected local files; Custom Analysis still does not read them.</li>
          <li>Reset and handoff never save, and source candidates never become accepted evidence automatically.</li>
        </ul>
      </details>
    </section>
    {currentDraftUiState === "valid_unloaded" ? <div
      aria-label="Saved Manual Intake draft notice"
      className={workspaceStyles.draftNotice}
      role="status"
    >
      <strong>Saved draft available — not restored</strong>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={() => setDraftRecoveryOpen(true)} type="button">
        Open save or recovery tools
      </Button>
    </div> : null}
    <section aria-labelledby="manual-tools-heading" className={[workspaceStyles.disclosureSection, workspaceStyles.manualDisclosure].join(" ")}>
      <div className={workspaceStyles.disclosureHeader}>
        <div>
          <Typography className={workspaceStyles.eyebrow} component="p">Add research inputs</Typography>
          <Typography component="h2" id="manual-tools-heading" variant="h2">Manual research tools</Typography>
          <Typography component="p">Add source candidates or mapping candidates only when you need them.</Typography>
        </div>
        <Button
          aria-controls="manual-tools-content manual-tools-continuation"
          aria-expanded={manualToolsOpen}
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={() => setManualToolsOpen((current) => !current)}
          type="button"
        >
          {manualToolsOpen ? "Hide manual research tools" : "Open manual research tools"}
        </Button>
      </div>
      <div
        className={workspaceStyles.disclosureContent}
        hidden={!manualToolsOpen}
        id="manual-tools-content"
      >
        <SteamNewsSourceCandidatePanel
          appIdInput={steamNewsAppIdInput}
          data={steamNewsData}
          errors={steamNewsErrors}
          inputError={steamNewsInputError}
          inputRef={steamNewsInputRef}
          linkedCompetitors={steamNewsLinkedCompetitors}
          loading={steamNewsLoading}
          onCancel={cancelSteamNewsFetch}
          onClear={() => clearSteamNewsSourceCandidates(true)}
          onCopySourceUrl={copySteamNewsSourceUrl}
          onCreateCompetitor={createSteamNewsCompetitorDraft}
          onFetch={requestSteamNewsCandidates}
          onInputChange={changeSteamNewsAppIdInput}
          onReviewState={changeSteamNewsReviewState}
          reviewStates={steamNewsReviewStates}
          statusMessage={steamNewsStatus}
          warnings={steamNewsWarnings}
        />
      </div>
    </section>
    <section aria-labelledby="draft-recovery-heading" className={[workspaceStyles.disclosureSection, workspaceStyles.draftDisclosure].join(" ")}>
      <div className={workspaceStyles.disclosureHeader}>
        <div>
          <Typography className={workspaceStyles.eyebrow} component="p">Save or recover workspace</Typography>
          <Typography component="h2" id="draft-recovery-heading" variant="h2">Browser draft controls</Typography>
          <Typography component="p">Nothing is saved or restored automatically.</Typography>
        </div>
        <Button
          aria-controls="draft-recovery-content"
          aria-expanded={draftRecoveryOpen}
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={() => setDraftRecoveryOpen((current) => !current)}
          type="button"
        >
          {draftRecoveryOpen ? "Hide save or recovery tools" : "Save or recover workspace"}
        </Button>
      </div>
      <div className={workspaceStyles.disclosureContent} hidden={!draftRecoveryOpen} id="draft-recovery-content">
    <Card
      aria-labelledby="manual-intake-draft-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.draftPanel].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.sectionHeading}>
          <div className={workspaceStyles.headingLead}>
            <Typography className={workspaceStyles.eyebrow} component="p">
              One explicit same-origin browser draft
            </Typography>
            <Typography
              component="h2"
              id="manual-intake-draft-heading"
              ref={draftHeadingRef}
              tabIndex={-1}
              variant="h2"
            >
              Saved browser draft
            </Typography>
          </div>
          <StatusChip label={draftStateLabel[currentDraftUiState]} tone={draftStateTone} />
        </div>
        <Typography className={workspaceStyles.draftBoundary} component="p">
          Save, Restore, Replace, and Clear are explicit localStorage actions. They make zero network
          requests, never create accepted evidence, and never change preview, handoff, or Project Records.
        </Typography>
        <Typography
          aria-label="Saved Manual Intake draft summary"
          className={workspaceStyles.draftSummary}
          component="p"
          ref={draftSummaryRef}
          tabIndex={-1}
        >
          {draftSummary}
        </Typography>
        <div
          aria-label="Saved Manual Intake draft actions"
          className={workspaceStyles.draftActions}
          role="group"
        >
          <Button
            aria-describedby="manual-intake-draft-action-reason"
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            disabled={!canSaveDraft}
            id="manual-intake-draft-save"
            onClick={requestDraftSave}
            type="button"
            variant="contained"
          >
            Save browser draft
          </Button>
          <Button
            aria-describedby="manual-intake-draft-action-reason"
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={!canRestoreDraft}
            id="manual-intake-draft-restore"
            onClick={requestDraftRestore}
            type="button"
          >
            Restore saved draft
          </Button>
          <Button
            aria-describedby="manual-intake-draft-action-reason"
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={!canReplaceDraft}
            id="manual-intake-draft-replace"
            onClick={requestDraftReplace}
            type="button"
          >
            Replace saved draft
          </Button>
          <Button
            aria-describedby="manual-intake-draft-action-reason"
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={!canClearDraft}
            id="manual-intake-draft-clear"
            onClick={requestDraftClear}
            type="button"
          >
            Clear saved draft
          </Button>
          {currentDraftUiState === "valid_unloaded" ? <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            id="manual-intake-draft-continue"
            onClick={continueWithoutDraftRestore}
            type="button"
          >
            Continue without restoring
          </Button> : null}
          {currentDraftUiState === "storage_unavailable" ? <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            id="manual-intake-draft-retry"
            onClick={retryDraftStorage}
            type="button"
          >
            Retry browser storage
          </Button> : null}
          {canSaveAsNew ? <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            id="manual-intake-draft-save-new"
            onClick={requestSaveAsNewAfterClear}
            type="button"
            variant="contained"
          >
            Save as new browser draft
          </Button> : null}
        </div>
        <Typography
          className={workspaceStyles.draftReason}
          component="p"
          id="manual-intake-draft-action-reason"
        >
          {draftActionReason}
        </Typography>
        {currentDraftUiState === "storage_unavailable" ||
        currentDraftUiState === "invalid_unavailable" ||
        currentDraftUiState === "stale_conflict" ? <Alert
          aria-live="assertive"
          className={[alertStyles.alert, alertStyles.warning, workspaceStyles.draftAlert].join(" ")}
          role="alert"
          severity="warning"
          variant="outlined"
        >
          {draftStatusMessage}
        </Alert> : <Typography
          aria-label="Manual Intake browser draft status"
          aria-live="polite"
          className={workspaceStyles.draftStatus}
          component="p"
          role="status"
        >
          {draftStatusMessage}
        </Typography>}
      </CardContent>
    </Card>
      </div>
    </section>
    {showAdvanced && draftDialog ? <Dialog
      aria-describedby="manual-intake-draft-dialog-description"
      aria-labelledby="manual-intake-draft-dialog-heading"
      disableRestoreFocus
      onClose={cancelDraftDialog}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle
        className={dialogStyles.title}
        component="h2"
        id="manual-intake-draft-dialog-heading"
      >
        {draftDialog.kind === "privacy"
          ? "Save a Manual Intake browser draft?"
          : draftDialog.kind === "restore"
            ? "Restore the saved browser draft?"
            : draftDialog.kind === "replace"
              ? "Replace the saved browser draft?"
              : "Clear the saved browser draft?"}
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText
          className={dialogStyles.description}
          id="manual-intake-draft-dialog-description"
        >
          {draftDialog.kind === "privacy"
            ? "Review the retention boundary before this page session writes current Manual Intake content."
            : draftDialog.kind === "restore"
              ? "Restoring replaces current workspace content with the confirm-time saved target."
              : draftDialog.kind === "replace"
                ? "Replacing overwrites the confirm-time saved target with current workspace content."
                : "Clearing removes only the exact confirm-time saved target and preserves current workspace content."}
        </DialogContentText>
        <ul className={dialogStyles.boundaries}>
          {draftDialog.kind === "privacy" ||
          (draftDialog.kind === "replace" && draftDialog.includesPrivacy) ? <>
            <li>
              The draft stores candidate IDs and order, review states, analyst notes, source labels,
              source URLs and types, competitor descriptions, and raw player-feedback text.
            </li>
            <li>
              It also stores safe next-ID sequences plus a draft UUID, revision, and created/updated timestamps.
            </li>
            <li>
              It remains in this browser profile under the current site origin. People, applications,
              extensions, or scripts with access to the same profile and origin may be able to read it.
            </li>
            <li>
              The app does not encrypt, synchronize, or automatically expire this localStorage value.
              The browser may clear it; localStorage is not a secure vault.
            </li>
            <li>
              Do not save secrets, tokens, private source URLs, or sensitive feedback that should not
              remain in this browser profile.
            </li>
          </> : null}
          {draftDialog.kind === "restore" ? <>
            <li>Current in-memory candidates and notes will be replaced; the saved revision stays unchanged.</li>
            <li>Filters, selection, card density, batch-entry text, and transient validation state reset.</li>
            <li>No preview, run, handoff, evidence, or Project Records action occurs.</li>
          </> : null}
          {draftDialog.kind === "replace" ? <>
            <li>The exact saved identity and created timestamp are preserved while revision increases by one.</li>
            <li>No revision history is retained; current memory replaces the one supported saved value.</li>
            <li>A confirm-time read must still match the target or Replace performs zero writes.</li>
          </> : null}
          {draftDialog.kind === "clear" ? <>
            <li>Current in-memory candidates, notes, and review states remain unchanged and unsaved.</li>
            <li>A confirm-time read must still match the target or Clear removes nothing.</li>
            <li>Clear does not reset, restore, hand off, or save current workspace content.</li>
          </> : null}
          <li>Every draft action makes zero network requests and creates no accepted evidence.</li>
        </ul>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelDraftDialog}
          type="button"
        >
          Cancel
        </Button>
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmActiveDraftDialog}
          type="button"
          variant="contained"
        >
          {draftDialog.kind === "privacy"
            ? "Save browser draft"
            : draftDialog.kind === "restore"
              ? "Restore saved draft"
              : draftDialog.kind === "replace"
                ? "Replace saved draft"
                : "Clear saved draft"}
        </Button>
      </DialogActions>
    </Dialog> : null}
    <div
      className={workspaceStyles.disclosureContinuation}
      hidden={!manualToolsOpen}
      id="manual-tools-continuation"
    >
    <Card
      aria-labelledby="manual-intake-file-import-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.importPanel].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.sectionHeading}>
          <div className={workspaceStyles.headingLead}>
            <Typography className={workspaceStyles.eyebrow} component="p">
              Explicit bounded local read
            </Typography>
            <Typography component="h2" id="manual-intake-file-import-heading" variant="h2">
              Candidate file import
            </Typography>
          </div>
          <StatusChip label="Local + explicit" tone="info" />
        </div>
        <Typography className={workspaceStyles.importBoundary} component="p">
          Select a small local file, then use its explicit Import action. Selection alone does not read
          the file, change candidates, mark the workspace dirty, or write browser storage.
        </Typography>
        <Typography className={workspaceStyles.importStandingNotice} component="p">
          <strong>Import appends candidates. Duplicates are not removed.</strong>
        </Typography>
        <div className={workspaceStyles.importGrid}>
          <section
            aria-busy={activeImport === "competitor"}
            aria-labelledby="manual-intake-competitor-import-heading"
            className={workspaceStyles.importer}
          >
            <Typography component="h3" id="manual-intake-competitor-import-heading" variant="h3">
              Competitor candidate file import
            </Typography>
            <label
              className={workspaceStyles.importLabel}
              htmlFor="manual-intake-competitor-import-file"
            >
              Competitor CSV file
            </label>
            <input
              accept=".csv"
              aria-describedby={competitorImportFile
                ? "manual-intake-competitor-import-help manual-intake-import-privacy manual-intake-competitor-import-selected"
                : "manual-intake-competitor-import-help manual-intake-import-privacy"}
              className={workspaceStyles.importInput}
              disabled={activeImport !== null}
              id="manual-intake-competitor-import-file"
              onChange={(event) => selectImportFile("competitor", event.target.files?.[0] ?? null)}
              ref={competitorImportInputRef}
              type="file"
            />
            <Typography
              className={workspaceStyles.importHelp}
              component="p"
              id="manual-intake-competitor-import-help"
            >
              CSV only, UTF-8, at most 1 MiB and 25 data records. Required headers are
              <code> name</code>, <code>genre</code>, <code>platforms</code>,
              <code> positioning</code>, <code>differentiators</code>,
              <code> source_label</code>, and <code>source_url</code>;
              <code> source_type</code> is optional.
            </Typography>
            {competitorImportFile ? <Typography
              className={workspaceStyles.importSelected}
              component="p"
              id="manual-intake-competitor-import-selected"
            >
              Selected: <strong>{safeManualIntakeFilename(competitorImportFile.name)}</strong>
            </Typography> : null}
            <div className={workspaceStyles.importActions}>
              <Button
                className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                disabled={!competitorImportFile || activeImport !== null}
                onClick={() => removeSelectedImportFile("competitor")}
                type="button"
              >
                Remove selected competitor file
              </Button>
              <Button
                className={[buttonStyles.button, buttonStyles.primary].join(" ")}
                disabled={!competitorImportFile || activeImport !== null}
                onClick={() => void importCompetitorCandidates()}
                type="button"
                variant="contained"
              >
                Import competitor candidates
              </Button>
            </div>
            {competitorImportErrors.length ? <Alert
              aria-live="assertive"
              className={[alertStyles.alert, alertStyles.error, workspaceStyles.importError].join(" ")}
              ref={competitorImportErrorSummary}
              role="alert"
              severity="error"
              tabIndex={-1}
              variant="outlined"
            >
              <strong>Competitor file import failed. No candidates were added.</strong>
              <ul>
                {competitorImportErrors
                  .slice(0, MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT)
                  .map((error, index) => <li key={`${error.code}-${index}`}>
                    {fileImportErrorText(error)}
                  </li>)}
              </ul>
              {competitorImportErrors.length > MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT
                ? <p>
                  {competitorImportErrors.length - MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT} more
                  errors are not shown.
                </p>
                : null}
            </Alert> : <Typography
              aria-label="Competitor candidate file import status"
              aria-live="polite"
              className={workspaceStyles.importStatus}
              component="p"
              role="status"
            >
              {competitorImportStatus}
            </Typography>}
          </section>
          <section
            aria-busy={activeImport === "feedback"}
            aria-labelledby="manual-intake-feedback-import-heading"
            className={workspaceStyles.importer}
          >
            <Typography component="h3" id="manual-intake-feedback-import-heading" variant="h3">
              Feedback candidate file import
            </Typography>
            <label
              className={workspaceStyles.importLabel}
              htmlFor="manual-intake-feedback-import-file"
            >
              Feedback TXT or CSV file
            </label>
            <input
              accept=".txt,.csv"
              aria-describedby={feedbackImportFile
                ? "manual-intake-feedback-import-help manual-intake-import-privacy manual-intake-feedback-import-selected"
                : "manual-intake-feedback-import-help manual-intake-import-privacy"}
              className={workspaceStyles.importInput}
              disabled={activeImport !== null}
              id="manual-intake-feedback-import-file"
              onChange={(event) => selectImportFile("feedback", event.target.files?.[0] ?? null)}
              ref={feedbackImportInputRef}
              type="file"
            />
            <Typography
              className={workspaceStyles.importHelp}
              component="p"
              id="manual-intake-feedback-import-help"
            >
              TXT or CSV, UTF-8, at most 1 MiB and 50 data records. TXT uses one record per line with
              a required source label before the first tab. CSV requires <code>source_label</code> and
              <code> feedback</code>; <code>source_url</code> and <code>source_type</code> are optional.
            </Typography>
            {feedbackImportFile ? <Typography
              className={workspaceStyles.importSelected}
              component="p"
              id="manual-intake-feedback-import-selected"
            >
              Selected: <strong>{safeManualIntakeFilename(feedbackImportFile.name)}</strong>
            </Typography> : null}
            <div className={workspaceStyles.importActions}>
              <Button
                className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                disabled={!feedbackImportFile || activeImport !== null}
                onClick={() => removeSelectedImportFile("feedback")}
                type="button"
              >
                Remove selected feedback file
              </Button>
              <Button
                className={[buttonStyles.button, buttonStyles.primary].join(" ")}
                disabled={!feedbackImportFile || activeImport !== null}
                onClick={() => void importFeedbackCandidates()}
                type="button"
                variant="contained"
              >
                Import feedback candidates
              </Button>
            </div>
            {feedbackImportErrors.length ? <Alert
              aria-live="assertive"
              className={[alertStyles.alert, alertStyles.error, workspaceStyles.importError].join(" ")}
              ref={feedbackImportErrorSummary}
              role="alert"
              severity="error"
              tabIndex={-1}
              variant="outlined"
            >
              <strong>Feedback file import failed. No candidates were added.</strong>
              <ul>
                {feedbackImportErrors
                  .slice(0, MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT)
                  .map((error, index) => <li key={`${error.code}-${index}`}>
                    {fileImportErrorText(error)}
                  </li>)}
              </ul>
              {feedbackImportErrors.length > MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT
                ? <p>
                  {feedbackImportErrors.length - MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT} more
                  errors are not shown.
                </p>
                : null}
            </Alert> : <Typography
              aria-label="Feedback candidate file import status"
              aria-live="polite"
              className={workspaceStyles.importStatus}
              component="p"
              role="status"
            >
              {feedbackImportStatus}
            </Typography>}
          </section>
        </div>
        <Typography
          className={workspaceStyles.importPrivacy}
          component="p"
          id="manual-intake-import-privacy"
        >
          The selected File is read locally only after its Import action and makes zero network requests.
          The raw File, filename, and file snapshot are not autosaved or stored. A later explicit Save or
          Replace may retain the resulting mapped candidate fields under the existing C1 draft disclosure;
          localStorage is not a secure vault.
        </Typography>
      </CardContent>
    </Card>
    <div className={workspaceStyles.inputColumns}>
      <section aria-labelledby="competitor-entry-heading" className={workspaceStyles.inputPanel}>
        <Typography component="h3" id="competitor-entry-heading" variant="h3">Competitor candidate entry</Typography>
        <Typography className={workspaceStyles.mappingRequirements} component="p">
          Paste a bounded batch or add one blank candidate to complete manually.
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
        <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={addCompetitorCandidate} type="button" variant="contained">
          Add competitor candidate
        </Button>
      </section>
      <section aria-labelledby="feedback-entry-heading" className={workspaceStyles.inputPanel}>
        <Typography component="h3" id="feedback-entry-heading" variant="h3">Feedback candidate entry</Typography>
        <Typography className={workspaceStyles.mappingRequirements} component="p">
          Paste a bounded batch or add one blank candidate to complete manually.
        </Typography>
        <FeedbackBatchEntryPanel
          errorSummaryRef={batchErrorSummary}
          errors={batchErrors}
          onSubmit={createFeedbackBatchCandidates}
          onTextChange={setBatchText}
          statusMessage={batchStatusMessage}
          text={batchText}
        />
        <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={addFeedbackCandidate} type="button" variant="contained">
          Add feedback candidate
        </Button>
      </section>
    </div>
    </div>
    <section aria-labelledby="review-mappings-heading" className={[workspaceStyles.disclosureSection, workspaceStyles.reviewDisclosure].join(" ")}>
      <div className={workspaceStyles.disclosureHeader}>
        <div>
          <Typography className={workspaceStyles.eyebrow} component="p">Review mappings</Typography>
          <Typography component="h2" id="review-mappings-heading" variant="h2">Review mapping candidates</Typography>
          <Typography component="p">
            {workspaceHasCandidates
              ? `${competitors.length} competitor and ${feedback.length} feedback candidate${competitors.length + feedback.length === 1 ? "" : "s"}.`
              : "No mapping candidates yet. Add research inputs when you are ready."}
          </Typography>
        </div>
        <Button
          aria-controls="review-mappings-content"
          aria-expanded={reviewMappingsOpen && workspaceHasCandidates}
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          disabled={!workspaceHasCandidates}
          onClick={() => setReviewMappingsOpen((current) => !current)}
          type="button"
        >
          {reviewMappingsOpen && workspaceHasCandidates ? "Hide review mappings" : "Open review mappings"}
        </Button>
      </div>
      <div className={workspaceStyles.disclosureContent}
        hidden={!reviewMappingsOpen || !workspaceHasCandidates} id="review-mappings-content">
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
        <div className={workspaceStyles.findControl}>
          <label className={workspaceStyles.findLabel} htmlFor="manual-intake-find">
            Find candidates
          </label>
          <div className={workspaceStyles.findInputRow}>
            <input
              aria-describedby="manual-intake-find-help"
              autoCapitalize="none"
              autoComplete="off"
              className={workspaceStyles.findInput}
              id="manual-intake-find"
              onChange={(event) => changeFindQuery(event.target.value)}
              ref={findInputRef}
              type="search"
              value={findQuery}
            />
            <Button
              className={[buttonStyles.button, buttonStyles.secondary, workspaceStyles.clearFindButton].join(" ")}
              disabled={findQuery === ""}
              onClick={clearFind}
              type="button"
            >
              Clear find
            </Button>
          </div>
          <Typography className={workspaceStyles.findHelp} component="p" id="manual-intake-find-help">
            Matches competitor name or source metadata and player-feedback source metadata or
            feedback text. Find only changes the visible review cards; order, decisions, readiness,
            and handoff stay unchanged.
          </Typography>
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
          <div className={workspaceStyles.sortControl}>
            <label className={workspaceStyles.sortLabel} htmlFor="manual-intake-competitor-sort">
              Sort competitor candidates
            </label>
            <select
              aria-describedby="manual-intake-competitor-sort-help"
              className={workspaceStyles.sortSelect}
              id="manual-intake-competitor-sort"
              onChange={(event) => setCompetitorSortMode(event.target.value as ManualIntakeSortMode)}
              value={competitorSortMode}
            >
              {MANUAL_INTAKE_SORT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
            <Typography className={workspaceStyles.sortHelp} component="p" id="manual-intake-competitor-sort-help">
              Sorting changes display order only. Original candidate numbers and generated File order remain unchanged.
            </Typography>
          </div>
          <Typography className={workspaceStyles.mappingRequirements} component="p">
            <strong>Required mapping fields:</strong> Name, Genre, Platforms, Positioning,
            Differentiators, Source label, and Source URL. <strong>Optional:</strong> Source type.
          </Typography>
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
            No competitor candidates match the {activeVisibilityLabel}.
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
          <div className={workspaceStyles.sortControl}>
            <label className={workspaceStyles.sortLabel} htmlFor="manual-intake-feedback-sort">
              Sort feedback candidates
            </label>
            <select
              aria-describedby="manual-intake-feedback-sort-help"
              className={workspaceStyles.sortSelect}
              id="manual-intake-feedback-sort"
              onChange={(event) => setFeedbackSortMode(event.target.value as ManualIntakeSortMode)}
              value={feedbackSortMode}
            >
              {MANUAL_INTAKE_SORT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
            <Typography className={workspaceStyles.sortHelp} component="p" id="manual-intake-feedback-sort-help">
              Sorting changes display order only. Original candidate numbers and generated File order remain unchanged.
            </Typography>
          </div>
          <Typography className={workspaceStyles.mappingRequirements} component="p">
            <strong>Required mapping fields:</strong> Source label and Feedback.
            <strong> Optional:</strong> Source URL and Source type.
          </Typography>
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
            No player-feedback candidates match the {activeVisibilityLabel}.
          </Typography> : null}</div>
        </CardContent>
      </Card>
    </div>
      </div>
    </section>
    <Card
      aria-labelledby="manual-handoff-heading"
      className={[cardStyles.panel, workspaceStyles.panel, workspaceStyles.handoffPanel].join(" ")}
      component="section"
    >
      <CardContent className={workspaceStyles.cardContent}>
        <div className={workspaceStyles.handoffLayout}>
          <div className={workspaceStyles.handoffContent}>
            <div className={workspaceStyles.handoffHeader}>
              <Typography
                component="h2"
                id="manual-handoff-heading"
                ref={handoffHeadingRef}
                tabIndex={-1}
                variant="h2"
              >
                Send to analysis
              </Typography>
              <StatusChip
                label={ordinaryHandoffReady
                  ? "Ready for handoff"
                  : fileOnlyHandoffReady ? "Scope decision required" : "Not ready for handoff"}
                tone={ordinaryHandoffReady ? "success" : "warning"}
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
            <div
              aria-label="Manual Intake workspace scope"
              aria-live="polite"
              className={workspaceStyles.scopeSummary}
              ref={scopeSummaryRef}
              role="status"
              tabIndex={-1}
            >
              <p><strong>{workspaceScopeLabel}</strong></p>
              <p>
                Associating mappings with a game is an analyst-controlled page-session scope decision.
                It does not verify sources or create evidence.
              </p>
              {associationReviewRequired && confirmedGameIdentity ? <Button
                aria-label={`Associate current mappings with ${confirmedGameIdentity.title}`}
                className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                onClick={openWorkspaceAssociationDialog}
                ref={associationDialogTriggerRef}
                type="button"
              >
                Associate current mappings with {confirmedGameIdentity.title}
              </Button> : null}
            </div>
            <div
              aria-label="Confirmed game setup handoff summary"
              className={workspaceStyles.setupHandoffSummary}
            >
              {confirmedGameIdentity && currentAssociation ? <>
                <p><strong>Confirmed game setup will be copied:</strong></p>
                <dl>
                  <div><dt>Game title</dt><dd>{confirmedGameIdentity.title}</dd></div>
                  {researchObjective.trim() ? <div>
                    <dt>Research objective</dt><dd>{researchObjective.trim()}</dd>
                  </div> : null}
                </dl>
                <p>Copied values are user-supplied scope, not evidence or external verification.</p>
              </> : confirmedGameIdentity ? <>
                <p><strong>Confirmed game setup will not be copied without an explicit association.</strong></p>
                <p>Associate the mappings with this confirmed game, or continue explicitly with Files only.</p>
              </> : <>
                <p><strong>No confirmed game setup will be copied.</strong></p>
                <p>Custom Analysis will require the title to be entered manually.</p>
              </>}
            </div>
            <Typography component="p" className={workspaceStyles.handoffReason} id="manual-intake-handoff-reason">
              {handoffReason}
            </Typography>
            {readiness.approvedMappingBlockers.length ? <ul
              aria-label="Approved candidate mapping blockers"
              className={workspaceStyles.blockers}
            >
              {readiness.approvedMappingBlockers.map((blocker) => <li
                key={[blocker.candidateType, blocker.candidateId].join(":")}
              >
                <button
                  className={workspaceStyles.blockerAction}
                  onClick={() => openApprovedMappingBlocker(blocker)}
                  type="button"
                >
                  {blocker.candidateType} candidate {blocker.candidateNumber}: {blocker.missingFields.join(", ")}.
                  {" "}Go to first missing field: {blocker.missingFields[0]}.
                </button>
              </li>)}
            </ul> : null}
          </div>
          <div className={workspaceStyles.handoffActions}>
            <Button
              aria-describedby="manual-intake-handoff-reason"
              className={[buttonStyles.button, buttonStyles.primary].join(" ")}
              disabled={!ordinaryHandoffReady}
              id="manual-intake-handoff-trigger"
              onClick={(event) => requestHandoff(false, event.currentTarget)}
              type="button"
              variant="contained"
            >
              Use approved mappings in Custom Analysis
            </Button>
            {associationReviewRequired ? <Button
              aria-describedby="manual-intake-handoff-reason"
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={!fileOnlyHandoffReady}
              onClick={(event) => requestHandoff(true, event.currentTarget)}
              type="button"
            >
              Continue file-only
            </Button> : null}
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
    </div> : null}
  </div>;
}

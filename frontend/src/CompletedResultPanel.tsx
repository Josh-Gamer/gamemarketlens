import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent
} from "react";
import { EnvelopeMessages } from "./EnvelopeMessages";
import {
  assessAnalystDecisionBriefAvailability,
  createAnalystDecisionBrief,
  type AnalystDecisionBriefUnavailableReason
} from "./analystDecisionBrief";
import {
  captureDecisionContinuity,
  type DecisionContinuityCaptureResult
} from "./decisionContinuity";
import {
  clearResultDecisionTriage,
  createEmptyResultDecisionTriageState,
  isResultDecisionNoteValid,
  setResultDecisionDisposition,
  setResultDecisionNote,
  setResultDecisionTriageSelection,
  type ResultDecisionDisposition,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import type { ResultShortlistKey } from "./resultShortlist";
import { StructuredResultReview } from "./StructuredResultReview";
import briefStyles from "./styles/result-review.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import dialogStyles from "./styles/shared/dialog.module.css";
import type { ApiError, ApiWarning, CompletedRunData } from "./types";

export type ResultTab = "review" | "markdown" | "json" | "trace" | "audit" | "sources";
const TABS: Array<{ id: ResultTab; label: string }> = [
  { id: "review", label: "Review" }, { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" }, { id: "trace", label: "Trace" },
  { id: "audit", label: "Audit" }, { id: "sources", label: "Sources" }
];
export interface CompletedResultIdentity {
  eyebrow: string; title: string; markdownFilename: string; jsonFilename: string; idPrefix: string;
}
export interface DecisionContinuityAvailability {
  available: boolean;
  shortlistedCount: number;
}
export interface CompletedResultPanelHandle {
  captureDecisionContinuity: () => DecisionContinuityCaptureResult;
}
interface CompletedResultPanelProps {
  data: CompletedRunData;
  identity: CompletedResultIdentity;
  warnings: ApiWarning[];
  errors: ApiError[];
  activeTab: ResultTab;
  onTabChange: (tab: ResultTab) => void;
  busy?: boolean;
  onDecisionContinuityAvailabilityChange?: (
    availability: DecisionContinuityAvailability
  ) => void;
}
interface AnalystDecisionBriefDialogState {
  response: CompletedRunData;
  opener: HTMLButtonElement;
}
const ANALYST_DECISION_BRIEF_DISCLOSURE = "This file contains your supplied project title and scope/business context, analyst dispositions and notes, generated analysis, rationale, and caveats, and normalized competitor or feedback evidence referenced by shortlisted items. Referenced evidence may include feedback text and supplied source labels, source types, and source URLs when present. After download, the file leaves application control and may be copied by your download folder, email, messaging tools, backups, or cloud sync. The file has no application-layer encryption, automatic TTL, or secure-erase guarantee. It excludes raw uploads, the complete normalized dataset, unshortlisted generated items, and the full generated analysis report. It is an analyst-owned decision handoff based on bounded supplied inputs, not verified market truth or final strategy. Cancel creates no file or state change.";
const ANALYST_DECISION_BRIEF_ERROR = "The analyst decision brief could not be generated from the current response and triage. Review the current shortlist and try again.";
const formatJson = (value: unknown) => JSON.stringify(value, null, 2);
function analystDecisionBriefUnavailableMessage(reason: AnalystDecisionBriefUnavailableReason): string {
  if (reason === "shortlist_empty") {
    return "Shortlist at least one current opportunity, risk, or recommendation candidate to download a brief.";
  }
  if (reason === "review_unavailable") {
    return "Analyst decision brief unavailable because Structured Review is unavailable for this response.";
  }
  return "Analyst decision brief unavailable because the current response, triage, or referenced evidence is incomplete.";
}
export function downloadText(filename: string, contents: string, mimeType: string): void {
  const url = URL.createObjectURL(new Blob([contents], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url; link.download = filename; document.body.append(link);
  try {
    link.click();
  } finally {
    link.remove();
    URL.revokeObjectURL(url);
  }
}
function JsonBlock({ value }: { value: unknown }) { return <pre className="json-block">{formatJson(value)}</pre>; }
function ResultTabs({
  data,
  activeTab,
  onTabChange,
  idPrefix,
  decisionTriageState,
  onDecisionDispositionChange,
  onDecisionNoteChange,
  onShortlistToggle,
  onShortlistRemove,
  onShortlistClear,
  onReviewAvailabilityChange
}: {
  data: CompletedRunData;
  activeTab: ResultTab;
  onTabChange: (tab: ResultTab) => void;
  idPrefix: string;
  decisionTriageState: ResultDecisionTriageState;
  onDecisionDispositionChange: (key: ResultShortlistKey, disposition: ResultDecisionDisposition) => void;
  onDecisionNoteChange: (key: ResultShortlistKey, note: string) => boolean;
  onShortlistToggle: (key: ResultShortlistKey, selected: boolean) => void;
  onShortlistRemove: (key: ResultShortlistKey) => void;
  onShortlistClear: () => void;
  onReviewAvailabilityChange: (available: boolean) => void;
}) {
  const content = useMemo(() => {
    if (activeTab === "review") return <StructuredResultReview
      decisionTriageState={decisionTriageState}
      idPrefix={`${idPrefix}-review`}
      input={data.json_export}
      onDecisionDispositionChange={onDecisionDispositionChange}
      onDecisionNoteChange={onDecisionNoteChange}
      onReviewAvailabilityChange={onReviewAvailabilityChange}
      onShortlistClear={onShortlistClear}
      onShortlistRemove={onShortlistRemove}
      onShortlistToggle={onShortlistToggle}
    />;
    if (activeTab === "json") return <JsonBlock value={data.json_export} />;
    if (activeTab === "trace") return <div className="split-content">
      <section><h3>Analysis Trace</h3><JsonBlock value={data.analysis_trace} /></section>
      <section><h3>Executive Snapshot</h3><JsonBlock value={data.executive_snapshot} /></section>
    </div>;
    if (activeTab === "audit") return <JsonBlock value={data.evidence_audit} />;
    if (activeTab === "sources") return <JsonBlock value={data.source_register} />;
    return <pre className="markdown-block">{data.rendered_markdown}</pre>;
  }, [
    activeTab,
    data,
    decisionTriageState,
    idPrefix,
    onDecisionDispositionChange,
    onDecisionNoteChange,
    onReviewAvailabilityChange,
    onShortlistClear,
    onShortlistRemove,
    onShortlistToggle
  ]);
  function keyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const current = TABS.findIndex((tab) => tab.id === activeTab);
    let next = current;
    if (event.key === "ArrowRight") next = (current + 1) % TABS.length;
    else if (event.key === "ArrowLeft") next = (current - 1 + TABS.length) % TABS.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = TABS.length - 1;
    else return;
    event.preventDefault(); onTabChange(TABS[next].id);
    document.getElementById(`${idPrefix}-tab-${TABS[next].id}`)?.focus();
  }
  return <section className="result-tabs">
    <div aria-label="Result views" className="tab-list" role="tablist">{TABS.map((tab) =>
      <button aria-controls={`${idPrefix}-panel`} aria-selected={activeTab === tab.id}
        className={activeTab === tab.id ? "tab active" : "tab"} id={`${idPrefix}-tab-${tab.id}`}
        key={tab.id} onClick={() => onTabChange(tab.id)} onKeyDown={keyDown} role="tab"
        tabIndex={activeTab === tab.id ? 0 : -1} type="button">{tab.label}</button>)}</div>
    <div aria-labelledby={`${idPrefix}-tab-${activeTab}`} className="tab-panel"
      id={`${idPrefix}-panel`} role="tabpanel" tabIndex={0}>{content}</div>
  </section>;
}
export const CompletedResultPanel = forwardRef<
  CompletedResultPanelHandle,
  CompletedResultPanelProps
>(function CompletedResultPanel({
  data,
  identity,
  warnings,
  errors,
  activeTab,
  onTabChange,
  busy = false,
  onDecisionContinuityAvailabilityChange
}, ref) {
  const previousData = useRef(data);
  const [decisionTriageState, setDecisionTriageState] = useState<ResultDecisionTriageState>(
    createEmptyResultDecisionTriageState
  );
  const [reviewAvailableFor, setReviewAvailableFor] = useState<CompletedRunData | null>(null);
  const [briefDialog, setBriefDialog] = useState<AnalystDecisionBriefDialogState | null>(null);
  const [briefError, setBriefError] = useState<string | null>(null);
  const [briefSubmitting, setBriefSubmitting] = useState(false);
  const briefSubmittingRef = useRef(false);
  const briefErrorRef = useRef<HTMLParagraphElement>(null);
  const onShortlistToggle = useCallback((key: ResultShortlistKey, selected: boolean) => {
    setDecisionTriageState((current) => setResultDecisionTriageSelection(current, key, selected));
  }, []);
  const onShortlistRemove = useCallback((key: ResultShortlistKey) => {
    setDecisionTriageState((current) => setResultDecisionTriageSelection(current, key, false));
  }, []);
  const onShortlistClear = useCallback(() => {
    setDecisionTriageState((current) => clearResultDecisionTriage(current));
  }, []);
  const onDecisionDispositionChange = useCallback((
    key: ResultShortlistKey,
    disposition: ResultDecisionDisposition
  ) => {
    setDecisionTriageState((current) => setResultDecisionDisposition(current, key, disposition));
  }, []);
  const onDecisionNoteChange = useCallback((key: ResultShortlistKey, note: string): boolean => {
    if (!isResultDecisionNoteValid(note)) return false;
    setDecisionTriageState((current) => setResultDecisionNote(current, key, note));
    return true;
  }, []);
  const onReviewAvailabilityChange = useCallback((available: boolean) => {
    setReviewAvailableFor(available ? data : null);
    if (!available) {
      setDecisionTriageState((current) => clearResultDecisionTriage(current));
      setBriefDialog(null);
      setBriefError(null);
    }
  }, [data]);

  useEffect(() => {
    if (previousData.current === data) return;
    previousData.current = data;
    briefSubmittingRef.current = false;
    setBriefSubmitting(false);
    setBriefDialog(null);
    setBriefError(null);
    setDecisionTriageState((current) => clearResultDecisionTriage(current));
  }, [data]);

  const shortlistedCount = decisionTriageState.shortlistSelection.size;
  useEffect(() => {
    onDecisionContinuityAvailabilityChange?.({
      available: previousData.current === data && reviewAvailableFor === data && shortlistedCount > 0,
      shortlistedCount
    });
  }, [data, onDecisionContinuityAvailabilityChange, reviewAvailableFor, shortlistedCount]);

  useImperativeHandle(ref, () => ({
    captureDecisionContinuity: () => {
      if (previousData.current !== data || reviewAvailableFor !== data) {
        return { status: "unavailable" };
      }
      return captureDecisionContinuity(data.json_export, decisionTriageState);
    }
  }), [data, decisionTriageState, reviewAvailableFor]);

  const presentedDecisionTriageState = previousData.current === data
    ? decisionTriageState
    : createEmptyResultDecisionTriageState();
  const briefAvailability = useMemo(() => {
    if (previousData.current !== data || reviewAvailableFor !== data) {
      return { status: "unavailable", reason: "review_unavailable" } as const;
    }
    return assessAnalystDecisionBriefAvailability(data, presentedDecisionTriageState);
  }, [data, presentedDecisionTriageState, reviewAvailableFor]);
  const returnBriefFocus = useCallback((opener: HTMLButtonElement) => {
    queueMicrotask(() => {
      if (opener.isConnected && !opener.disabled) opener.focus();
    });
  }, []);
  const openBriefDialog = useCallback((opener: HTMLButtonElement) => {
    setBriefError(null);
    setBriefDialog({ response: data, opener });
  }, [data]);
  const cancelBriefDialog = useCallback(() => {
    if (!briefDialog || briefSubmittingRef.current) return;
    const { opener } = briefDialog;
    setBriefError(null);
    setBriefDialog(null);
    returnBriefFocus(opener);
  }, [briefDialog, returnBriefFocus]);
  const confirmBriefDownload = useCallback(() => {
    if (!briefDialog || briefSubmittingRef.current) return;
    briefSubmittingRef.current = true;
    setBriefSubmitting(true);
    setBriefError(null);
    const artifact = previousData.current === data && reviewAvailableFor === data
      ? createAnalystDecisionBrief(data, decisionTriageState, briefDialog.response)
      : { status: "unavailable" as const, reason: "response_replaced" as const };
    let succeeded = false;
    if (artifact.status === "success") {
      try {
        downloadText(artifact.filename, artifact.markdown, artifact.mimeType);
        succeeded = true;
      } catch {
        succeeded = false;
      }
    }
    briefSubmittingRef.current = false;
    setBriefSubmitting(false);
    if (succeeded) {
      const { opener } = briefDialog;
      setBriefDialog(null);
      returnBriefFocus(opener);
    } else {
      setBriefError(ANALYST_DECISION_BRIEF_ERROR);
    }
  }, [briefDialog, data, decisionTriageState, returnBriefFocus, reviewAvailableFor]);
  useEffect(() => {
    if (briefError) briefErrorRef.current?.focus();
  }, [briefError]);
  const meta = data.run_metadata;
  return <section aria-label={`${identity.title} result`} className="panel result-panel">
    <div className="section-heading"><span className="pill ok">{busy ? "Running new analysis" : "Completed"}</span></div>
    <EnvelopeMessages errors={errors} label="Completed run messages" warnings={warnings} />
    <div className="result-header"><div><p className="eyebrow">{identity.eyebrow}</p><h2>{identity.title}</h2></div>
      <div className="result-actions">
        <button type="button" onClick={() => downloadText(identity.markdownFilename, data.rendered_markdown, "text/markdown;charset=utf-8")}>Download Markdown</button>
        <button type="button" onClick={() => downloadText(identity.jsonFilename, formatJson(data.json_export), "application/json;charset=utf-8")}>Download JSON</button>
        <div className={briefStyles.briefAction}>
          <button
            aria-describedby={briefAvailability.status === "unavailable" ? `${identity.idPrefix}-brief-unavailable` : undefined}
            disabled={briefAvailability.status === "unavailable"}
            onClick={(event) => openBriefDialog(event.currentTarget)}
            type="button"
          >Download analyst decision brief</button>
          {briefAvailability.status === "unavailable" ? <p
            className={briefStyles.briefAvailability}
            id={`${identity.idPrefix}-brief-unavailable`}
          >{analystDecisionBriefUnavailableMessage(briefAvailability.reason)}</p> : null}
        </div>
      </div></div>
    <dl aria-label="Run metadata" className="metric-grid">
      <div><dt>Schema</dt><dd>{meta.schema_version}</dd></div><div><dt>Provider</dt><dd>{meta.provider ?? "Not returned"}</dd></div>
      <div><dt>Mode</dt><dd>{meta.provider_mode ?? "Not returned"}</dd></div><div><dt>Generated</dt><dd>{meta.generated_at}</dd></div>
    </dl>
    <ResultTabs
      activeTab={activeTab}
      data={data}
      decisionTriageState={presentedDecisionTriageState}
      idPrefix={identity.idPrefix}
      onDecisionDispositionChange={onDecisionDispositionChange}
      onDecisionNoteChange={onDecisionNoteChange}
      onReviewAvailabilityChange={onReviewAvailabilityChange}
      onShortlistClear={onShortlistClear}
      onShortlistRemove={onShortlistRemove}
      onShortlistToggle={onShortlistToggle}
      onTabChange={onTabChange}
    />
    {briefDialog ? <Dialog
      aria-describedby={`${identity.idPrefix}-brief-disclosure`}
      aria-labelledby={`${identity.idPrefix}-brief-dialog-title`}
      disableRestoreFocus
      onClose={cancelBriefDialog}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle
        className={dialogStyles.title}
        component="h2"
        id={`${identity.idPrefix}-brief-dialog-title`}
      >Download analyst decision brief?</DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText
          className={[dialogStyles.description, briefStyles.briefDisclosure].join(" ")}
          id={`${identity.idPrefix}-brief-disclosure`}
        >{ANALYST_DECISION_BRIEF_DISCLOSURE}</DialogContentText>
        {briefError ? <p
          className={briefStyles.briefError}
          ref={briefErrorRef}
          role="alert"
          tabIndex={-1}
        >{briefError}</p> : null}
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          disabled={briefSubmitting}
          onClick={cancelBriefDialog}
          type="button"
          variant="outlined"
        >Cancel</Button>
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={briefSubmitting}
          onClick={confirmBriefDownload}
          type="button"
          variant="contained"
        >Download brief</Button>
      </DialogActions>
    </Dialog> : null}
  </section>;
});

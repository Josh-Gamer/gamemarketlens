import { useEffect, useRef, useState } from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";
import { Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "./components/ui/dialog";

import { isAbortError } from "./api";
import { SessionConfirmation } from "./SessionConfirmation";
import { useReportWorkflow, type WorkflowReply, type ReportSummaryPresentation,
  type ReportHistoryDetail, type ReportHistoryList, type ReportHistoryDeleted } from "./reportWorkflow";
import { AUTOMATIC_REPORT_FAMILY_LABELS } from "./automaticReportHistory";
import {
  HistoricalAutomaticResearchReportResult
} from "./HistoricalAutomaticResearchReportResult";
import {
  AutomaticReportRegenerationWorkspace
} from "./AutomaticReportRegenerationWorkspace";
import type { AutomaticReportResultTab } from "./AutomaticResearchReportResult";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { JointReportWorkspace } from "./JointReportWorkspace";
import { LibraryReportRow } from "./components/LibraryReportRow";
import styles from "./RecentReportsWorkspace.module.css";
// History state below is a rendering model; transport-specific detail stays tagged.
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

function utcText(value: string): string {
  return `${value.replace("T", " ").replace("Z", " UTC")}`;
}

function CleanupPendingNotice() {
  return <div className={styles.cleanupNotice} role="status">
    The active history state is available, but filesystem cleanup remains pending.
  </div>;
}

function SafeEnvelopeMessages({
  envelope,
  label
}: {
  envelope: WorkflowReply<unknown> | null;
  label: string;
}) {
  if (!envelope || envelope.errors.length === 0) return envelope
    ? <EnvelopeMessages errors={[]} label={label} warnings={envelope.warnings} />
    : null;
  const rootUnset = envelope.errors.some((error) => error.category === "report_history_root");
  if (rootUnset) return <div className={styles.errorState} role="alert">
    <strong>Automatic report history is not configured.</strong>
    <span>Restart the local backend with an explicit GMI_REPORT_HISTORY_ROOT to retain and reopen eligible reports.</span>
  </div>;
  const unreadable = envelope.errors.some((error) => error.category === "report_history_record");
  if (unreadable) return <div className={styles.errorState} role="alert">
    <strong>Automatic-report history could not be read safely.</strong>
    <span>No saved report was opened.</span>
  </div>;
  return <EnvelopeMessages
    errors={envelope.errors}
    label={label}
    warnings={envelope.warnings}
  />;
}

type RecentReportsProps = {
  active?: boolean;
  requestedReportId?: string | null;
  onOpenReport?: (reportId: string) => void;
  onReturnLibrary?: () => void;
};

export function RecentReportsWorkspace({ active = true, requestedReportId, onOpenReport, onReturnLibrary }: RecentReportsProps) {
  const { kind, onInvalidation, current: workflowCurrent, listReports: listAutomaticReportHistory, readReport: readAutomaticReportHistory,
    deleteReport: deleteAutomaticReportHistory } = useReportWorkflow();
  const [listEnvelope, setListEnvelope] = useState<WorkflowReply<ReportHistoryList> | null>(null);
  const [detailEnvelope, setDetailEnvelope] = useState<WorkflowReply<ReportHistoryDetail> | null>(null);
  const [deleteEnvelope, setDeleteEnvelope] = useState<WorkflowReply<ReportHistoryDeleted> | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<ReportSummaryPresentation | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [activeTab, setActiveTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [filter, setFilter] = useState("");
  const mounted = useRef(true);
  const activeWorkspace = useRef(active);
  const wasActive = useRef(active);
  const listSequence = useRef(0);
  const detailSequence = useRef(0);
  const deleteSequence = useRef(0);
  const listController = useRef<AbortController | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const deleteController = useRef<AbortController | null>(null);
  const activeReportIdentity = useRef<string | null>(null);
  const listHeading = useRef<HTMLHeadingElement>(null);
  const reportOpeners = useRef(new Map<string, HTMLButtonElement>());
  const evidenceOpener = useRef<HTMLButtonElement | null>(null);
  const deleteOpener = useRef<HTMLButtonElement | null>(null);
  const pendingDeleteFocus = useRef<"opener" | "list" | null>(null);
  const deleteInFlight = useRef(false);
  activeWorkspace.current = active;

  function resetPresentation(): void {
    setActiveTab("report");
    setInspectedClaimId(null);
    evidenceOpener.current = null;
  }

  function clearSelected(message?: string): void {
    detailSequence.current += 1;
    detailController.current?.abort();
    activeReportIdentity.current = null;
    setSelectedReportId(null);
    setDetailEnvelope(null);
    setLoadingDetail(false);
    setConfirmDelete(null);
    resetPresentation();
    if (message) setAnnouncement(message);
  }

  async function refreshReports(reason: "initial" | "manual" | "reentry" | "delete") {
    const sequence = ++listSequence.current;
    listController.current?.abort();
    const controller = new AbortController();
    listController.current = controller;
    setLoadingList(true);
    try {
      const envelope = await listAutomaticReportHistory(controller.signal, reason === "delete");
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== listSequence.current) return;
      setListEnvelope(envelope);
      if (!envelope.data) return;
      const reports = envelope.data.reports;
      const selected = activeReportIdentity.current;
      if (selected && !reports.some((report) => report.id === selected)) {
        clearSelected(kind === "protected"
          ? "The previously opened report is no longer in your active saved reports."
          : "The previously opened report is no longer in the active latest five.");
        listHeading.current?.focus();
      } else if (reason !== "initial" && reason !== "delete") {
        setAnnouncement(kind === "protected"
          ? "Recent reports refreshed from your active saved reports."
          : "Recent reports refreshed from the active latest-five history.");
      }
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current &&
          sequence === listSequence.current) setLoadingList(false);
    }
  }

  useEffect(() => {
    mounted.current = true;
    const invalidate = () => {
      listSequence.current += 1;
      detailSequence.current += 1;
      deleteSequence.current += 1;
      listController.current?.abort();
      detailController.current?.abort();
      deleteController.current?.abort();
      deleteInFlight.current = false;
      activeReportIdentity.current = null;
      pendingDeleteFocus.current = null;
    };
    const unregister = onInvalidation(invalidate);
    if (activeWorkspace.current && workflowCurrent()) void refreshReports("initial");
    return () => { mounted.current = false; unregister(); invalidate(); };
  }, [onInvalidation]);

  useEffect(() => {
    const previouslyActive = wasActive.current;
    wasActive.current = active;
    if (active) {
      if (!previouslyActive) {
        // The route and activation effects share this transition's one refresh.
        if (requestedReportId === null) clearSelected();
        void refreshReports("reentry");
      }
      return;
    }
    listSequence.current += 1;
    detailSequence.current += 1;
    deleteSequence.current += 1;
    listController.current?.abort();
    detailController.current?.abort();
    deleteController.current?.abort();
    deleteInFlight.current = false;
    pendingDeleteFocus.current = null;
    setLoadingList(false);
    setLoadingDetail(false);
    setDeleting(false);
    setConfirmDelete(null);
  }, [active]);

  useEffect(() => {
    if (!active || !workflowCurrent() || !detailEnvelope?.data ||
        detailEnvelope.data.summary.id !== selectedReportId) return;
    const heading = document.getElementById(detailEnvelope.data.summary.family === "joint_game_evidence"
      ? "saved-joint-heading" : "saved-automatic-report-result-heading");
    if (heading?.isConnected && !heading.closest("[hidden]")) heading.focus();
  }, [active, detailEnvelope, selectedReportId]);

  async function openReport(report: ReportSummaryPresentation, opener?: HTMLButtonElement) {
    if (!mounted.current || !activeWorkspace.current || !workflowCurrent() || deleteInFlight.current) return;
    pendingDeleteFocus.current = null;
    const reportId = report.id;
    const sequence = ++detailSequence.current;
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    activeReportIdentity.current = reportId;
    if (opener) reportOpeners.current.set(reportId, opener);
    setSelectedReportId(reportId);
    setDetailEnvelope(null);
    setDeleteEnvelope(null);
    setConfirmDelete(null);
    setLoadingDetail(true);
    resetPresentation();
    try {
      const envelope = await readAutomaticReportHistory(reportId, controller.signal);
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== detailSequence.current || activeReportIdentity.current !== reportId) return;
      setDetailEnvelope(envelope);
      if (envelope.data) setAnnouncement(`${report.title} opened from read-only history.`);
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current &&
          sequence === detailSequence.current &&
          activeReportIdentity.current === reportId) setLoadingDetail(false);
    }
  }

  useEffect(() => {
    if (!active || !workflowCurrent() || requestedReportId === undefined) return;
    if (requestedReportId === null) {
      if (activeReportIdentity.current) {
        clearSelected();
        void refreshReports("reentry");
      }
      return;
    }
    if (!listEnvelope?.data || loadingList || activeReportIdentity.current === requestedReportId) return;
    const owned = listEnvelope.data.reports.find(report => report.id === requestedReportId);
    if (owned) void openReport(owned);
    else if (activeReportIdentity.current) clearSelected();
  }, [active, requestedReportId, listEnvelope, loadingList]);

  function inspectEvidence(claimId: string, opener: HTMLButtonElement): void {
    evidenceOpener.current = opener;
    setInspectedClaimId(claimId);
  }

  function closeInspector(): void {
    setInspectedClaimId(null);
    const opener = evidenceOpener.current;
    const revision = detailSequence.current;
    evidenceOpener.current = null;
    globalThis.setTimeout(() => {
      if (mounted.current && activeWorkspace.current && revision === detailSequence.current &&
          opener?.isConnected && !opener.closest("[hidden]")) opener.focus();
    }, 0);
  }

  function backToList(): void {
    const reportId = selectedReportId;
    clearSelected();
    onReturnLibrary?.();
    void refreshReports("reentry");
    globalThis.setTimeout(() => {
      if (!mounted.current || !activeWorkspace.current || !workflowCurrent()) return;
      const opener = reportId ? reportOpeners.current.get(reportId) : null;
      if (opener?.isConnected && !opener.closest("[hidden]")) opener.focus();
      else listHeading.current?.focus();
    }, 0);
  }

  function openDeleteDialog(summary: ReportSummaryPresentation, opener: HTMLButtonElement) {
    deleteOpener.current = opener;
    setDeleteEnvelope(null);
    setConfirmDelete(summary);
  }

  function cancelDelete(): void {
    if (deleting) return;
    pendingDeleteFocus.current = "opener";
    setConfirmDelete(null);
  }

  function finishDeleteDialogExit(): void {
    const focusTarget = pendingDeleteFocus.current;
    pendingDeleteFocus.current = null;
    const opener = deleteOpener.current;
    deleteOpener.current = null;
    if (!mounted.current || !activeWorkspace.current || !workflowCurrent()) return;
    const target = focusTarget === "list" ? listHeading.current
      : focusTarget === "opener" ? opener?.isConnected ? opener : listHeading.current : null;
    if (target?.isConnected && !target.closest("[hidden]")) target.focus();
  }

  async function confirmDeleteReport() {
    const target = confirmDelete;
    if (!target || deleting || deleteInFlight.current || !mounted.current ||
        !activeWorkspace.current || !workflowCurrent() || activeReportIdentity.current !== target.id) return;
    deleteInFlight.current = true;
    const reportId = target.id;
    const sequence = ++deleteSequence.current;
    deleteController.current?.abort();
    detailSequence.current += 1;
    detailController.current?.abort();
    const controller = new AbortController();
    deleteController.current = controller;
    setDeleting(true);
    setDeleteEnvelope(null);
    try {
      const envelope = await deleteAutomaticReportHistory(reportId, controller.signal);
      if (!mounted.current || !activeWorkspace.current || !workflowCurrent() ||
          sequence !== deleteSequence.current || activeReportIdentity.current !== reportId) return;
      setDeleteEnvelope(envelope);
      if (!envelope.data) return;
      listSequence.current += 1;
      listController.current?.abort();
      setListEnvelope((current) => current?.data ? {
        ...current, data: { ...current.data, reports: current.data.reports.filter((report) => report.id !== reportId) }
      } : current);
      pendingDeleteFocus.current = "list";
      clearSelected();
      onReturnLibrary?.();
      setConfirmDelete(null);
      setAnnouncement(`${target.title} was deleted from active automatic-report history.`);
      void refreshReports("delete");
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current && workflowCurrent() &&
          sequence === deleteSequence.current) {
        deleteInFlight.current = false;
        setDeleting(false);
      }
    }
  }

  const reports = listEnvelope?.data?.reports ?? [];
  const filteredReports = reports.filter(report => `${report.title} ${report.family === "joint_game_evidence" ? "Joint game evidence" : AUTOMATIC_REPORT_FAMILY_LABELS[report.family]}`.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));
  const routeMatches = requestedReportId === undefined || requestedReportId === selectedReportId;
  const selectedSummary = routeMatches ? reports.find(report => report.id === selectedReportId) ?? null : null;
  const detail = routeMatches ? detailEnvelope?.data ?? null : null;
  const readerOpen = Boolean(selectedReportId && routeMatches);
  const unavailableRoute = Boolean(requestedReportId && listEnvelope?.data && !loadingList && !reports.some(report => report.id === requestedReportId));
  const cleanupPending = Boolean(listEnvelope?.data?.cleanupPending ||
    (detail?.kind === "local" && detail.value.cleanup_pending) || deleteEnvelope?.data?.cleanupPending);

  return <section
    aria-busy={loadingList || loadingDetail || deleting}
    aria-labelledby="recent-reports-heading"
    className={styles.workspace}
  >
    <div className={styles.workspaceHeading}>
      <div>
        <Typography className={styles.eyebrow} component="p">Saved work</Typography>
        <Typography component="h2" id="recent-reports-heading" ref={listHeading} tabIndex={-1} variant="h2">
          Recent reports
        </Typography>
        <Typography component="p">
          {kind === "protected" ? "Your saved reports. Up to five active reports; delete one explicitly to make space." : "Global latest-five automatic-report history."} Reopening a report makes no provider, source, model, or report-generation request.
        </Typography>
      </div>
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        disabled={loadingList || deleting}
        onClick={() => void refreshReports("manual")}
        type="button"
        variant="outlined"
      >{loadingList ? "Refreshing" : "Refresh"}</Button>
    </div>

    <div aria-live="polite" className={styles.announcement} role="status">
      {announcement || (loadingList ? "Loading recent reports." : loadingDetail
        ? "Opening saved report." : deleting ? "Deleting saved report." : "")}
    </div>
    {cleanupPending ? <CleanupPendingNotice /> : null}
    <SafeEnvelopeMessages envelope={listEnvelope} label="Recent report history messages" />

    {listEnvelope?.data ? <div className={styles.retentionSummary}>
      <strong>{reports.length} of 5 active reports</strong>
      <span>{kind === "protected" ? "Five-report limit; explicit deletion frees space" : "Global latest-five retention"}</span>
    </div> : null}

    {listEnvelope?.data && reports.length === 0 ? <Card
      className={[cardStyles.panel, styles.emptyState].join(" ")}
      component="section"
    >
      <Typography component="h3" variant="h3">No recent reports have been saved yet.</Typography>
      <Typography component="p">{kind === "protected"
        ? "Successfully saved reports appear here, up to five for your account."
        : "Only eligible successful selected-game reports enter this global list, up to five. Checked-in demos and Custom Analysis records remain separate and do not enter automatic-report history."}
      </Typography>
    </Card> : null}

    {unavailableRoute && <section className={styles.errorState} role="status">
      <h3>This report is not available in your library.</h3>
      <p>It may have been removed, or this address may belong to another account.</p>
      <Button onClick={backToList}>Return to report library</Button>
    </section>}

    {listEnvelope?.data && reports.length > 0 ? <div className={styles.layout}>
      <section aria-labelledby="recent-report-list-heading" className={styles.listPane} hidden={readerOpen && requestedReportId !== undefined}>
        <h3 id="recent-report-list-heading">{kind === "protected" ? "Active saved reports" : "Active latest five"}</h3>
        <div className="gml-library-filter">
          <label>Find in your library<input type="search" value={filter} maxLength={120} onChange={event => setFilter(event.target.value)} placeholder="Game title or report type" /></label>
          <p role="status">{filteredReports.length} {filteredReports.length === 1 ? "report" : "reports"}</p>
        </div>
        <div className={styles.reportList}>{filteredReports.map(report => <LibraryReportRow
          disabled={deleting}
          key={report.id}
          onOpen={(summary, opener) => { onOpenReport?.(summary.id); void openReport(summary, opener); }}
          registerOpener={element => {
            if (element) reportOpeners.current.set(report.id, element);
            else reportOpeners.current.delete(report.id);
          }}
          report={report}
          selected={report.id === selectedReportId}
        />)}</div>
        {!filteredReports.length && <p>No saved reports match this filter. Try a different game title.</p>}
      </section>

      <section aria-label="Saved report detail" className={styles.detailPane} hidden={!readerOpen}>
        <nav aria-label="Recent report detail navigation" className={styles.detailNavigation}>
          <Button onClick={backToList} type="button" variant="outlined">Back to recent reports</Button>
        </nav>
        {selectedReportId && loadingDetail ? <Card className={cardStyles.panel} component="section">
          <Typography component="p">Opening saved report…</Typography>
        </Card> : null}
        <SafeEnvelopeMessages envelope={detailEnvelope} label="Saved report detail messages" />
        {detail && selectedSummary ? <>
          <HistoricalAutomaticResearchReportResult
            activeTab={activeTab}
            data={detail}
            downloadsEnabled={active && !deleting}
            inspectedClaimId={inspectedClaimId}
            onCloseInspector={closeInspector}
            onInspect={inspectEvidence}
            onTabChange={(tab) => {
              setInspectedClaimId(null);
              evidenceOpener.current = null;
              setActiveTab(tab);
            }}
          />
          <Card className={[cardStyles.panel, styles.deletePanel].join(" ")} component="section">
            <Typography component="h3" variant="h3">Remove from active history</Typography>
            <Typography component="p">{kind === "protected"
              ? "Remove this report from your active history. Parent and child reports are not deleted."
              : "Deletion applies only to this automatic-report history record. Custom Analysis records are unaffected."}
            </Typography>
            <Button
              color="error"
              disabled={deleting}
              onClick={(event) => openDeleteDialog(selectedSummary, event.currentTarget)}
              type="button"
              variant="outlined"
            >Delete saved report</Button>
          </Card>
        </> : selectedReportId || loadingDetail ? null : <Card
          className={[cardStyles.panel, styles.detailPlaceholder].join(" ")}
          component="section"
        >
          <Typography component="h3" variant="h3">Open a saved report</Typography>
          <Typography component="p">
            Select one report to review its Report, Evidence, exact stored Markdown, and exact stored public JSON.
          </Typography>
        </Card>}
      </section>
    </div> : null}

    {detail?.kind === "protected" && detail.summary.family === "joint_game_evidence" && selectedSummary ?
      <JointReportWorkspace key={detail.summary.id} parent={detail} active={active && !deleting} /> :
      <AutomaticReportRegenerationWorkspace
        active={active && !deleting}
        parent={detail && selectedSummary ? detail : null}
        selectedParentId={selectedReportId}
      />}

    <Card className={[cardStyles.panel, styles.privacyPanel].join(" ")} component="aside">
      <Typography component="h3" variant="h3">{kind === "protected" ? "Your history retention" : "Local history retention"}</Typography>
      <Typography component="p">{kind === "protected"
        ? "Your account can save up to five reports. A full history blocks new reports until you delete one. Removing a report is not secure erase and does not delete existing downloads or independent backups."
        : "Automatic-report history uses plaintext local filesystem storage with no application-layer encryption and no automatic TTL. Filesystem deletion is best-effort, provides no secure-erase guarantee, and cannot control copies retained by backups or cloud sync."}
      </Typography>
    </Card>

    <SessionConfirmation open={confirmDelete !== null} onInvalidate={() => {
      setConfirmDelete(null); pendingDeleteFocus.current = null; deleteOpener.current = null;
    }}><Dialog
      aria-describedby="delete-saved-report-description"
      aria-labelledby="delete-saved-report-title"
      disableRestoreFocus
      fullWidth
      maxWidth="sm"
      onClose={() => {
        if (!deleting) cancelDelete();
      }}
      open={confirmDelete !== null && workflowCurrent()}
      slotProps={{ transition: { onExited: finishDeleteDialogExit } }}
    >
      <DialogTitle id="delete-saved-report-title">Delete saved report?</DialogTitle>
      <DialogContent>
        {confirmDelete ? <>
          <DialogContentText component="div" id="delete-saved-report-description">
            <dl className={styles.dialogSummary}>
              <div><dt>Title</dt><dd>{confirmDelete.title}</dd></div>
              <div><dt>Family</dt><dd>{confirmDelete.family === "joint_game_evidence" ? "Joint game evidence" : AUTOMATIC_REPORT_FAMILY_LABELS[confirmDelete.family]}</dd></div>
              <div><dt>Report ID</dt><dd>{confirmDelete.id}</dd></div>
              <div><dt>Saved</dt><dd>{utcText(confirmDelete.savedAt)}</dd></div>
            </dl>
            <p>{kind === "protected"
              ? "Deleting this saved report and its server originals releases one space. Parent and child reports are not deleted."
              : "This removes only this active automatic-report history record. No other record is deleted, parent and child records do not cascade, and Project Records are unaffected."}</p>
            <p>{kind === "protected"
              ? "This cannot be undone in the app. Cost, audit and tombstone records, existing downloads and independent backups remain. This is not secure erase or full account deletion."
              : "This cannot be undone in the app. Filesystem deletion is best-effort, is not secure erase, and backups or cloud sync may retain copies."}</p>
          </DialogContentText>
          <SafeEnvelopeMessages envelope={deleteEnvelope} label="Delete confirmation messages" />
        </> : null}
      </DialogContent>
      <DialogActions>
        <Button disabled={deleting} onClick={cancelDelete} type="button">Cancel</Button>
        <Button
          color="error"
          disabled={deleting}
          onClick={() => void confirmDeleteReport()}
          type="button"
          variant="contained"
        >{deleting ? "Deleting" : "Confirm delete"}</Button>
      </DialogActions>
    </Dialog></SessionConfirmation>
  </section>;
}

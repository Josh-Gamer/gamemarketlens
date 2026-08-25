import { useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";

import { isAbortError } from "./api";
import {
  deleteAutomaticReportHistory,
  listAutomaticReportHistory,
  readAutomaticReportHistory
} from "./automaticReportHistoryApi";
import {
  AUTOMATIC_REPORT_FAMILY_LABELS,
  type AutomaticReportHistoryDeleteData,
  type AutomaticReportHistoryListData,
  type AutomaticReportHistoryReadData,
  type AutomaticReportHistorySummary
} from "./automaticReportHistory";
import {
  HistoricalAutomaticResearchReportResult
} from "./HistoricalAutomaticResearchReportResult";
import {
  AutomaticReportRegenerationWorkspace
} from "./AutomaticReportRegenerationWorkspace";
import type { AutomaticReportResultTab } from "./AutomaticResearchReportResult";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { StatusChip } from "./components/StatusChip";
import type { ApiEnvelope } from "./types";
import styles from "./RecentReportsWorkspace.module.css";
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
  envelope: ApiEnvelope<unknown> | null;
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

function RecentReportCard({
  disabled,
  onOpen,
  registerOpener,
  report,
  selected
}: {
  disabled: boolean;
  onOpen: (report: AutomaticReportHistorySummary, opener: HTMLButtonElement) => void;
  registerOpener: (element: HTMLButtonElement | null) => void;
  report: AutomaticReportHistorySummary;
  selected: boolean;
}) {
  return <Card
    className={[cardStyles.panel, cardStyles.compact, styles.reportCard].join(" ")}
    component="article"
  >
    <div className={styles.reportCardHeading}>
      <Typography component="h3" variant="h3">{report.research_object.title}</Typography>
      {selected ? <StatusChip label="Opened" tone="success" /> : null}
    </div>
    <dl className={styles.reportSummary}>
      <div><dt>Family</dt><dd>{AUTOMATIC_REPORT_FAMILY_LABELS[report.report_family]}</dd></div>
      <div><dt>Saved</dt><dd><time dateTime={report.saved_at}>{utcText(report.saved_at)}</time></dd></div>
      <div><dt>Generated</dt><dd><time dateTime={report.generated_at}>{utcText(report.generated_at)}</time></dd></div>
      <div><dt>Report ID</dt><dd>{report.report_id}</dd></div>
      <div><dt>Generation</dt><dd>{report.lineage.generation_number}</dd></div>
    </dl>
    <Button
      aria-current={selected ? "true" : undefined}
      aria-label={`Open saved report: ${report.research_object.title}`}
      disabled={disabled}
      onClick={(event) => onOpen(report, event.currentTarget)}
      ref={registerOpener}
      type="button"
      variant="outlined"
    >Open saved report</Button>
  </Card>;
}

export function RecentReportsWorkspace({ active = true }: { active?: boolean }) {
  const [listEnvelope, setListEnvelope] =
    useState<ApiEnvelope<AutomaticReportHistoryListData> | null>(null);
  const [detailEnvelope, setDetailEnvelope] =
    useState<ApiEnvelope<AutomaticReportHistoryReadData> | null>(null);
  const [deleteEnvelope, setDeleteEnvelope] =
    useState<ApiEnvelope<AutomaticReportHistoryDeleteData> | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] =
    useState<AutomaticReportHistorySummary | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [activeTab, setActiveTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");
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
      const envelope = await listAutomaticReportHistory(controller.signal);
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== listSequence.current) return;
      setListEnvelope(envelope);
      if (!envelope.data) return;
      const reports = envelope.data.reports;
      const selected = activeReportIdentity.current;
      if (selected && !reports.some((report) => report.report_id === selected)) {
        clearSelected("The previously opened report is no longer in the active latest five.");
        listHeading.current?.focus();
      } else if (reason !== "initial" && reason !== "delete") {
        setAnnouncement("Recent reports refreshed from the active latest-five history.");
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
    void refreshReports("initial");
    return () => {
      mounted.current = false;
      listSequence.current += 1;
      detailSequence.current += 1;
      deleteSequence.current += 1;
      listController.current?.abort();
      detailController.current?.abort();
      deleteController.current?.abort();
    };
  }, []);

  useEffect(() => {
    const previouslyActive = wasActive.current;
    wasActive.current = active;
    if (active) {
      if (!previouslyActive) void refreshReports("reentry");
      return;
    }
    listSequence.current += 1;
    detailSequence.current += 1;
    deleteSequence.current += 1;
    listController.current?.abort();
    detailController.current?.abort();
    deleteController.current?.abort();
    setLoadingList(false);
    setLoadingDetail(false);
    setDeleting(false);
    setConfirmDelete(null);
  }, [active]);

  useEffect(() => {
    if (!active || !detailEnvelope?.data ||
        detailEnvelope.data.history.report_id !== selectedReportId) return;
    const heading = document.getElementById("saved-automatic-report-result-heading");
    if (heading && !heading.closest("[hidden]")) heading.focus();
  }, [active, detailEnvelope, selectedReportId]);

  async function openReport(
    report: AutomaticReportHistorySummary,
    opener: HTMLButtonElement
  ) {
    const reportId = report.report_id;
    const sequence = ++detailSequence.current;
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    activeReportIdentity.current = reportId;
    reportOpeners.current.set(reportId, opener);
    setSelectedReportId(reportId);
    setDetailEnvelope(null);
    setDeleteEnvelope(null);
    setConfirmDelete(null);
    setLoadingDetail(true);
    resetPresentation();
    try {
      const envelope = await readAutomaticReportHistory(reportId, controller.signal);
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== detailSequence.current ||
          activeReportIdentity.current !== reportId) return;
      setDetailEnvelope(envelope);
      if (envelope.data) setAnnouncement(`${report.research_object.title} opened from read-only history.`);
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current &&
          sequence === detailSequence.current &&
          activeReportIdentity.current === reportId) setLoadingDetail(false);
    }
  }

  function inspectEvidence(claimId: string, opener: HTMLButtonElement): void {
    evidenceOpener.current = opener;
    setInspectedClaimId(claimId);
  }

  function closeInspector(): void {
    setInspectedClaimId(null);
    const opener = evidenceOpener.current;
    evidenceOpener.current = null;
    globalThis.setTimeout(() => opener?.isConnected && opener.focus(), 0);
  }

  function backToList(): void {
    const opener = selectedReportId ? reportOpeners.current.get(selectedReportId) : null;
    if (opener?.isConnected) opener.focus();
    else listHeading.current?.focus();
  }

  function openDeleteDialog(summary: AutomaticReportHistorySummary, opener: HTMLButtonElement) {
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
    if (focusTarget === "list") listHeading.current?.focus();
    else if (focusTarget === "opener") {
      if (opener?.isConnected) opener.focus();
      else listHeading.current?.focus();
    }
  }

  async function confirmDeleteReport() {
    const target = confirmDelete;
    if (!target || deleting) return;
    const reportId = target.report_id;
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
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== deleteSequence.current ||
          confirmDelete?.report_id !== reportId) return;
      setDeleteEnvelope(envelope);
      if (!envelope.data) return;
      listSequence.current += 1;
      listController.current?.abort();
      setListEnvelope((current) => current?.data ? {
        ...current,
        data: {
          ...current.data,
          reports: current.data.reports.filter((report) => report.report_id !== reportId),
          retention: {
            ...current.data.retention,
            active_count: current.data.reports.filter((report) =>
              report.report_id !== reportId).length
          }
        }
      } : current);
      pendingDeleteFocus.current = "list";
      clearSelected();
      setConfirmDelete(null);
      setAnnouncement(`${target.research_object.title} was deleted from active automatic-report history.`);
      void refreshReports("delete");
    } catch (error) {
      if (!isAbortError(error)) throw error;
    } finally {
      if (mounted.current && activeWorkspace.current &&
          sequence === deleteSequence.current) setDeleting(false);
    }
  }

  const reports = listEnvelope?.data?.reports ?? [];
  const selectedSummary = reports.find((report) =>
    report.report_id === selectedReportId) ?? null;
  const detail = detailEnvelope?.data ?? null;
  const cleanupPending = Boolean(
    listEnvelope?.data?.cleanup_pending || detail?.cleanup_pending ||
    deleteEnvelope?.data?.cleanup_pending
  );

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
          Global latest-five automatic-report history. Reopening a report makes no provider, source, model, or report-generation request.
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
      <span>Global latest-five retention</span>
    </div> : null}

    {listEnvelope?.data && reports.length === 0 ? <Card
      className={[cardStyles.panel, styles.emptyState].join(" ")}
      component="section"
    >
      <Typography component="h3" variant="h3">No recent reports have been saved yet.</Typography>
      <Typography component="p">
        Only eligible successful selected-game reports enter this global list, up to five. Checked-in demos and Custom Analysis records remain separate and do not enter automatic-report history.
      </Typography>
    </Card> : null}

    {listEnvelope?.data && reports.length > 0 ? <div className={styles.layout}>
      <section aria-labelledby="recent-report-list-heading" className={styles.listPane}>
        <Typography component="h3" id="recent-report-list-heading" variant="h3">Active latest five</Typography>
        <div className={styles.reportList}>{reports.map((report) => <RecentReportCard
          disabled={deleting}
          key={report.report_id}
          onOpen={(summary, opener) => void openReport(summary, opener)}
          registerOpener={(element) => {
            if (element) reportOpeners.current.set(report.report_id, element);
            else reportOpeners.current.delete(report.report_id);
          }}
          report={report}
          selected={report.report_id === selectedReportId}
        />)}</div>
      </section>

      <section aria-label="Saved report detail" className={styles.detailPane}>
        {selectedReportId && loadingDetail ? <Card className={cardStyles.panel} component="section">
          <Typography component="p">Opening saved report…</Typography>
        </Card> : null}
        <SafeEnvelopeMessages envelope={detailEnvelope} label="Saved report detail messages" />
        {detail && selectedSummary ? <>
          <nav aria-label="Recent report detail navigation" className={styles.detailNavigation}>
            <Button onClick={backToList} type="button" variant="outlined">Back to recent reports</Button>
          </nav>
          <HistoricalAutomaticResearchReportResult
            activeTab={activeTab}
            data={detail}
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
            <Typography component="p">
              Deletion applies only to this automatic-report history record. Custom Analysis records are unaffected.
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

    <AutomaticReportRegenerationWorkspace
      parent={detail && selectedSummary ? detail : null}
      selectedParentId={selectedReportId}
    />

    <Card className={[cardStyles.panel, styles.privacyPanel].join(" ")} component="aside">
      <Typography component="h3" variant="h3">Local history retention</Typography>
      <Typography component="p">
        Automatic-report history uses plaintext local filesystem storage with no application-layer encryption and no automatic TTL. Filesystem deletion is best-effort, provides no secure-erase guarantee, and cannot control copies retained by backups or cloud sync.
      </Typography>
    </Card>

    <Dialog
      aria-describedby="delete-saved-report-description"
      aria-labelledby="delete-saved-report-title"
      disableRestoreFocus
      fullWidth
      maxWidth="sm"
      onClose={() => {
        if (!deleting) cancelDelete();
      }}
      open={confirmDelete !== null}
      slotProps={{ transition: { onExited: finishDeleteDialogExit } }}
    >
      <DialogTitle id="delete-saved-report-title">Delete saved report?</DialogTitle>
      <DialogContent>
        {confirmDelete ? <>
          <DialogContentText component="div" id="delete-saved-report-description">
            <dl className={styles.dialogSummary}>
              <div><dt>Title</dt><dd>{confirmDelete.research_object.title}</dd></div>
              <div><dt>Report ID</dt><dd>{confirmDelete.report_id}</dd></div>
              <div><dt>Saved</dt><dd>{utcText(confirmDelete.saved_at)}</dd></div>
            </dl>
            <p>This removes only this active automatic-report history record. No other record is deleted, parent and child records do not cascade, and Project Records are unaffected.</p>
            <p>This cannot be undone in the app. Filesystem deletion is best-effort, is not secure erase, and backups or cloud sync may retain copies.</p>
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
    </Dialog>
  </section>;
}

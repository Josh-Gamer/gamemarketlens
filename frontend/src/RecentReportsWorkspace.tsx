import { useEffect, useLayoutEffect, useRef, useState } from "react";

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
import { ActivityStatus } from "./components/ActivityStatus";
import { MarketComparison } from "./MarketComparison";
import styles from "./RecentReportsWorkspace.module.css";
// History state below is a rendering model; transport-specific detail stays tagged.
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import { UiElement, UiText, type UiMessage } from "./i18n/InterfaceLanguage";

import { LibraryTime } from "./presentation/ReportTime";
import { ResearchProductRecovery } from "./ResearchProductRecovery";

function CleanupPendingNotice() {
  return <div className={styles.cleanupNotice} role="status"><UiText text={"The active history state is available, but filesystem cleanup remains pending."} /></div>;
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
    <strong><UiText text={"Automatic report history is not configured."} /></strong>
    <span><UiText text={"Restart the local backend with an explicit GMI_REPORT_HISTORY_ROOT to retain and reopen eligible reports."} /></span>
  </div>;
  const unreadable = envelope.errors.some((error) => error.category === "report_history_record");
  if (unreadable) return <div className={styles.errorState} role="alert">
    <strong><UiText text={"Automatic-report history could not be read safely."} /></strong>
    <span><UiText text={"No saved report was opened."} /></span>
  </div>;
  return <EnvelopeMessages
    errors={envelope.errors}
    label={label}
    warnings={envelope.warnings}
  />;
}

type RecentReportsProps = {
  managing?: boolean;
  hideThumbnails?: boolean;
  active?: boolean;
  requestedReportId?: string | null;
  onOpenReport?: (reportId: string) => void;
  onReturnLibrary?: () => void;
  onStartResearch?: () => void;
};

export function RecentReportsWorkspace({
  active = true, managing = false, hideThumbnails = false, requestedReportId, onOpenReport, onReturnLibrary, onStartResearch
}: RecentReportsProps) {
  const { kind, onInvalidation, current: workflowCurrent, listReports: listAutomaticReportHistory, readReport: readAutomaticReportHistory,
    deleteReport: deleteAutomaticReportHistory } = useReportWorkflow();
  const [listEnvelope, setListEnvelope] = useState<WorkflowReply<ReportHistoryList> | null>(null);
  const [detailEnvelope, setDetailEnvelope] = useState<WorkflowReply<ReportHistoryDetail> | null>(null);
  const [deleteEnvelope, setDeleteEnvelope] = useState<WorkflowReply<ReportHistoryDeleted> | null>(null);
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<ReportSummaryPresentation | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [imageReadRevision, setImageReadRevision] = useState(0);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [activeTab, setActiveTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState<string | UiMessage>("");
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
  const filterControl = useRef<HTMLInputElement>(null);
  const loadMoreControl = useRef<HTMLButtonElement>(null);
  const pendingPageFocus = useRef<string[] | null>(null);
  const reportOpeners = useRef(new Map<string, HTMLButtonElement>());
  const evidenceOpener = useRef<HTMLButtonElement | null>(null);
  const deleteOpener = useRef<HTMLButtonElement | null>(null);
  const deleteTargetIdentity = useRef<string | null>(null);
  const pendingDeleteFocus = useRef<"opener" | "list" | null>(null);
  const deleteInFlight = useRef(false);
  activeWorkspace.current = active;

  useLayoutEffect(() => {
    const pending = pendingPageFocus.current;
    pendingPageFocus.current = null;
    if (!pending || !activeWorkspace.current || !workflowCurrent() ||
        document.activeElement !== document.body) return;
    const opener = pending.map(id => reportOpeners.current.get(id)).find(element => element?.isConnected);
    (opener ?? filterControl.current)?.focus();
  }, [listEnvelope, workflowCurrent]);

  function resetPresentation(): void {
    setActiveTab("report");
    setInspectedClaimId(null);
    evidenceOpener.current = null;
  }

  function clearSelected(message?: string): void {
    detailSequence.current += 1;
    detailController.current?.abort();
    activeReportIdentity.current = null;
    deleteTargetIdentity.current = null;
    setSelectedReportId(null); setDetailEnvelope(null);
    setLoadingDetail(false);
    setConfirmDelete(null);
    resetPresentation();
    if (message) setAnnouncement(message);
  }

  async function refreshReports(reason: "initial" | "manual" | "reentry" | "delete" | "more") {
    const previous = listEnvelope?.data;
    const after = reason === "more" ? previous?.nextCursor ?? undefined : undefined;
    if (reason === "more" && (!after || loadingList)) return;
    const sequence = ++listSequence.current;
    listController.current?.abort();
    const controller = new AbortController();
    listController.current = controller;
    setLoadingList(true);
    try {
      const envelope = await listAutomaticReportHistory(controller.signal, false, after);
      if (!mounted.current || !activeWorkspace.current ||
          sequence !== listSequence.current) return;
      const retainPrevious = previous && !envelope.data && workflowCurrent() && envelope.errors.length > 0 &&
        envelope.errors.every(error => ["service_unavailable", "response_timeout", "network_unavailable"].includes(error.category));
      if (reason === "more" && previous) {
        if (envelope.data && !envelope.data.nextCursor && document.activeElement === loadMoreControl.current) {
          pendingPageFocus.current = envelope.data.reports.map(report => report.id);
        }
        setListEnvelope(envelope.data ? {
          ...envelope, data: { ...envelope.data, reports: [...previous.reports, ...envelope.data.reports] }
        } : { ...envelope, data: previous });
        if (retainPrevious) setAnnouncement("The list could not be refreshed. Previously loaded reports remain visible.");
        if (envelope.data) setAnnouncement({ text: "{count} more reports loaded.", values: { count: envelope.data.reports.length } });
        return;
      }
      setListEnvelope(retainPrevious ? { ...envelope, data: previous } : envelope);
      if (retainPrevious) setAnnouncement("The list could not be refreshed. Previously loaded reports remain visible.");
      if (!envelope.data) return;
      if (reason === "manual") setImageReadRevision(value => value + 1);
      const reports = envelope.data.reports;
      const selected = activeReportIdentity.current;
      if (selected && !reports.some((report) => report.id === selected)) {
        if (kind === "protected" && envelope.data.nextCursor !== null) {
          void openReport(selected);
          return;
        }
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
      deleteTargetIdentity.current = null;
      deleteInFlight.current = false; activeReportIdentity.current = null;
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
    deleteTargetIdentity.current = null;
    deleteInFlight.current = false; pendingDeleteFocus.current = null;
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

  async function openReport(report: ReportSummaryPresentation | string, opener?: HTMLButtonElement) {
    if (!mounted.current || !activeWorkspace.current || !workflowCurrent() || deleteInFlight.current) return;
    deleteTargetIdentity.current = null;
    pendingDeleteFocus.current = null; const reportId = typeof report === "string" ? report : report.id;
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
      if (envelope.data) setAnnouncement({ text: "{title} opened from read-only history.", values: { title: envelope.data.summary.title } });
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
        const previousReport = activeReportIdentity.current;
        clearSelected();
        void refreshReports("reentry");
        restoreListFocus(previousReport);
      }
      return;
    }
    if (!listEnvelope?.data || loadingList || activeReportIdentity.current === requestedReportId) return;
    const owned = listEnvelope.data.reports.find(report => report.id === requestedReportId);
    if (owned) void openReport(owned);
    else if (kind === "protected") void openReport(requestedReportId);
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

  function restoreListFocus(reportId: string | null): void {
    globalThis.setTimeout(() => {
      if (!mounted.current || !activeWorkspace.current || !workflowCurrent()) return;
      const opener = reportId ? reportOpeners.current.get(reportId) : null;
      if (opener?.isConnected && !opener.closest("[hidden]")) opener.focus();
      else listHeading.current?.focus();
    }, 0);
  }

  function backToList(): void {
    if (requestedReportId && onReturnLibrary) {
      // The destination route owns clearing and its one refresh.
      onReturnLibrary();
      return;
    }
    const reportId = selectedReportId;
    clearSelected();
    onReturnLibrary?.();
    void refreshReports("reentry");
    restoreListFocus(reportId);
  }

  function openDeleteDialog(summary: ReportSummaryPresentation, opener: HTMLButtonElement) {
    if (!mounted.current || !activeWorkspace.current || !workflowCurrent() || deleteInFlight.current) return;
    deleteTargetIdentity.current = summary.id;
    deleteOpener.current = opener; setDeleteEnvelope(null);
    setConfirmDelete(summary);
  }

  function cancelDelete(): void {
    if (deleting) return;
    deleteTargetIdentity.current = null;
    pendingDeleteFocus.current = "opener"; setConfirmDelete(null);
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
        !activeWorkspace.current || !workflowCurrent() || deleteTargetIdentity.current !== target.id) return;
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
          sequence !== deleteSequence.current || deleteTargetIdentity.current !== reportId) return;
      setDeleteEnvelope(envelope);
      if (!envelope.data) return;
      listSequence.current += 1;
      listController.current?.abort();
      setListEnvelope((current) => current?.data ? {
        ...current, data: { ...current.data, reports: current.data.reports.filter((report) => report.id !== reportId) }
      } : current);
      pendingDeleteFocus.current = "list";
      clearSelected();
      if (requestedReportId) onReturnLibrary?.();
      setConfirmDelete(null);
      setAnnouncement({ text: "{title} was deleted from active automatic-report history.", values: { title: target.title } });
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
  const comparableReports = reports.filter(report => report.family === "joint_game_evidence");
  const filteredReports = reports.filter(report => `${report.title} ${report.family === "joint_game_evidence" ? "Joint game evidence" : AUTOMATIC_REPORT_FAMILY_LABELS[report.family]}`.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));
  const routeMatches = requestedReportId === undefined || requestedReportId === selectedReportId;
  const detail = routeMatches ? detailEnvelope?.data ?? null : null;
  const selectedSummary = routeMatches ? reports.find(report => report.id === selectedReportId) ?? detail?.summary ?? null : null;
  const readerOpen = Boolean(selectedReportId && routeMatches);
  const reportPage = Boolean(requestedReportId);
  const unavailableRoute = Boolean(requestedReportId && !loadingList && !loadingDetail &&
    (kind === "protected" ? detailEnvelope?.errors.some(error => error.category === "report_not_found")
      : listEnvelope?.data && !reports.some(report => report.id === requestedReportId)));
  const cleanupPending = Boolean(listEnvelope?.data?.cleanupPending ||
    (detail?.kind === "local" && detail.value.cleanup_pending) || deleteEnvelope?.data?.cleanupPending);

  return <section
    aria-busy={loadingList || loadingDetail || deleting}
    aria-labelledby={reportPage ? undefined : "recent-reports-heading"}
    className={styles.workspace}
  >
    {reportPage && <UiElement as={"nav"} textProps={["aria-label"]} aria-label="Recent report detail navigation" className={styles.detailNavigation}>
      <Button onClick={backToList} type="button" variant="outlined"><UiText text={"Return to report library"} /></Button>
      {kind === "protected" && <ResearchProductRecovery key={requestedReportId} active={active}
        readerReports={selectedSummary ? [selectedSummary, ...reports] : reports} />}
    </UiElement>}
    <div className={styles.workspaceHeading} hidden={reportPage}>
      <div>
        <Typography className={styles.eyebrow} component="p"><UiText text={"Saved work"} /></Typography>
        <Typography component="h2" id="recent-reports-heading" ref={listHeading} tabIndex={-1} variant="h2"><UiText text={"Recent reports"} /></Typography>
        <Typography component="p">
          {kind === "protected" ? <UiText text={"Your saved reports stay here until you delete them."} /> : <UiText text={"Global latest-five automatic-report history."} />}{hideThumbnails && <UiText text={" Library thumbnails are off for this visit."} />}
          <UiText text={" Reopening a report does not rerun research or models. Approved game imagery may load automatically."} />
        </Typography>
      </div>
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        disabled={loadingList || deleting}
        onClick={() => void refreshReports("manual")}
        type="button"
        variant="outlined"
      >{loadingList ? <UiText text={"Refreshing"} /> : <UiText text={"Refresh"} />}</Button>
    </div>

    <div className={styles.announcement} hidden={reportPage && !deleting && !listEnvelope?.errors.length}>
      {!loadingDetail && (loadingList || deleting || announcement) && <ActivityStatus compact busy={loadingList || deleting}>
        <UiText text={loadingList ? "Loading recent reports."
          : deleting ? "Deleting saved report." : announcement} />
      </ActivityStatus>}
    </div>
    {reportPage && loadingList && !loadingDetail && !detail && <ActivityStatus>
      <UiText text={"Opening saved report…"} />
    </ActivityStatus>}
    {reportPage && !loadingList && Boolean(listEnvelope?.errors.length) && <Button
      onClick={() => void refreshReports("manual")} type="button" variant="outlined"
    ><UiText text={"Retry"} /></Button>}
    {cleanupPending ? <CleanupPendingNotice /> : null}
    <UiElement as={SafeEnvelopeMessages} textProps={["label"]} envelope={listEnvelope} label="Recent report history messages" />

    {listEnvelope?.data && !reportPage ? <div className={styles.retentionSummary}>
      <strong><UiText text={listEnvelope.data.limit === null ? "{count} saved reports" : "{count} of 5 active reports"} values={{ count: listEnvelope.data.activeCount }} /></strong>
      <span>{kind === "protected" ? <UiText text={listEnvelope.data.limit === null ? "No report count limit" : "Five-report limit; explicit deletion frees space"} /> : <UiText text={"Global latest-five retention"} />}</span>
    </div> : null}

    {listEnvelope?.data && reports.length === 0 && !readerOpen && !reportPage ? <Card
      className={[cardStyles.panel, styles.emptyState].join(" ")}
      component="section"
    >
      <Typography component="h3" variant="h3"><UiText text={"No recent reports have been saved yet."} /></Typography>
      <Typography component="p">{kind === "protected" ? <UiText text={"Successfully saved reports appear here."} /> : <UiText text={"Only eligible successful selected-game reports enter this global list, up to five. Checked-in demos and Custom Analysis records remain separate and do not enter automatic-report history."} />}
      </Typography>
      {onStartResearch && <Button onClick={onStartResearch}><UiText text={"Start research"} /></Button>}
    </Card> : null}

    {unavailableRoute && <section className={styles.errorState} role="status">
      <h3><UiText text={"This report is not available in your library."} /></h3>
      <p><UiText text={"It may have been removed, or this address may belong to another account."} /></p>
      {!reportPage && <Button onClick={backToList}><UiText text={"Return to report library"} /></Button>}
    </section>}

    {kind === "protected" && active && !reportPage && !readerOpen && !loadingList && !deleting && listEnvelope?.data &&
      (listEnvelope.data.nextCursor || comparableReports.length > 0) &&
      <MarketComparison key={comparableReports.map(report => report.id).join("/")} reports={comparableReports} hasMore={Boolean(listEnvelope.data.nextCursor)} />}
    {listEnvelope?.data && (readerOpen || reports.length > 0) ? <div className={styles.layout}>
      <section aria-labelledby="recent-report-list-heading" className={styles.listPane} hidden={readerOpen && requestedReportId !== undefined}>
        <h3 id="recent-report-list-heading">{kind === "protected" ? <UiText text={"Active saved reports"} /> : <UiText text={"Active latest five"} />}</h3>
        <div className="gml-library-filter">
          <label><UiText text={listEnvelope.data.nextCursor ? "Filter loaded reports" : "Find in your library"} /><UiElement as={"input"} textProps={["placeholder"]} type="search" ref={filterControl} value={filter} maxLength={120} onChange={event => setFilter(event.target.value)} placeholder="Game title or report type" /></label>
          <p role="status">{filteredReports.length} {filteredReports.length === 1 ? <UiText text={"report"} /> : <UiText text={"reports"} />}</p>
        </div>
        <div className={styles.reportList}>{filteredReports.map(report => <LibraryReportRow
          hideThumbnail={hideThumbnails}
          visualsActive={active && (requestedReportId === undefined || requestedReportId === null && !readerOpen)}
          disabled={deleting}
          imageReadRevision={imageReadRevision}
          onDelete={managing ? openDeleteDialog : undefined}
          key={report.id}
          onOpen={(summary, opener) => { onOpenReport?.(summary.id); void openReport(summary, opener); }}
          registerOpener={element => {
            if (element) reportOpeners.current.set(report.id, element);
            else reportOpeners.current.delete(report.id);
          }}
          report={report}
          selected={report.id === selectedReportId}
        />)}</div>
        {!filteredReports.length && <p><UiText text={listEnvelope.data.nextCursor
          ? "No loaded reports match. Load more reports or change the filter."
          : "No saved reports match this filter. Try a different game title."} /></p>}
        {listEnvelope.data.nextCursor && <div className="gml-action-row">
          <Button ref={loadMoreControl} type="button" disabled={loadingList || deleting || !workflowCurrent()}
            focusableWhenDisabled={loadingList && !deleting && workflowCurrent()} onClick={() => void refreshReports("more")}>
            <UiText text={loadingList ? "Loading reports…" : "Load more reports"} />
          </Button>
          <p role="status"><UiText text={"{loaded} of {total} reports loaded"} values={{ loaded: reports.length, total: listEnvelope.data.activeCount }} /></p>
        </div>}
      </section>

      <UiElement as={"section"} textProps={["aria-label"]} aria-label="Saved report detail" className={styles.detailPane} hidden={!readerOpen}>
        <UiElement as={"nav"} textProps={["aria-label"]} aria-label="Recent report detail navigation" className={styles.detailNavigation} hidden={reportPage}>
          <Button onClick={backToList} type="button" variant="outlined"><UiText text={"Back to recent reports"} /></Button>
        </UiElement>
        {selectedReportId && loadingDetail ? <ActivityStatus>
          <UiText text={"Opening saved report…"} />
        </ActivityStatus> : null}
        <UiElement as={SafeEnvelopeMessages} textProps={["label"]} envelope={detailEnvelope} label="Saved report detail messages" />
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
            <Typography component="h3" variant="h3"><UiText text={"Remove from active history"} /></Typography>
            <Typography component="p">{kind === "protected" ? <UiText text={"Remove this report from your active history. Parent and child reports are not deleted."} /> : <UiText text={"Deletion applies only to this automatic-report history record. Custom Analysis records are unaffected."} />}
            </Typography>
            <Button
              color="error"
              disabled={deleting}
              onClick={(event) => openDeleteDialog(selectedSummary, event.currentTarget)}
              type="button"
              variant="outlined"
            ><UiText text={"Delete saved report"} /></Button>
          </Card>
        </> : selectedReportId || loadingDetail ? null : <Card
          className={[cardStyles.panel, styles.detailPlaceholder].join(" ")}
          component="section"
        >
          <Typography component="h3" variant="h3"><UiText text={"Open a saved report"} /></Typography>
          <Typography component="p"><UiText text={"Select one report to review its Report, Evidence, exact stored Markdown, and exact stored public JSON."} /></Typography>
        </Card>}
      </UiElement>
    </div> : null}

    {detail?.kind === "protected" && detail.summary.family === "joint_game_evidence" && selectedSummary ?
      <JointReportWorkspace key={detail.summary.id} parent={detail} active={active && !deleting} /> :
      <AutomaticReportRegenerationWorkspace
        active={active && !deleting}
        parent={detail && selectedSummary ? detail : null}
        selectedParentId={selectedReportId}
      />}

    <Card className={[cardStyles.panel, styles.privacyPanel].join(" ")} component="aside">
      <Typography component="h3" variant="h3">{kind === "protected" ? <UiText text={"Your history retention"} /> : <UiText text={"Local history retention"} />}</Typography>
      <Typography component="p">{kind === "protected" ? <UiText text={"Reports remain saved until you delete them. Removing a report is not secure erase and does not delete existing downloads or independent backups."} /> : <UiText text={"Automatic-report history uses plaintext local filesystem storage with no application-layer encryption and no automatic TTL. Filesystem deletion is best-effort, provides no secure-erase guarantee, and cannot control copies retained by backups or cloud sync."} />}
      </Typography>
    </Card>

    <SessionConfirmation open={confirmDelete !== null} onInvalidate={() => {
      deleteTargetIdentity.current = null; setConfirmDelete(null);
      pendingDeleteFocus.current = null; deleteOpener.current = null;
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
      <DialogTitle id="delete-saved-report-title"><UiText text={"Delete saved report?"} /></DialogTitle>
      <DialogContent>
        {confirmDelete ? <>
          <DialogContentText component="div" id="delete-saved-report-description">
            <dl className={styles.dialogSummary}>
              <div><dt><UiText text={"Title"} /></dt><dd>{confirmDelete.title}</dd></div>
              <div><dt><UiText text={"Family"} /></dt><dd>{confirmDelete.family === "joint_game_evidence" ? <UiText text={"Joint game evidence"} /> : <UiText text={AUTOMATIC_REPORT_FAMILY_LABELS[confirmDelete.family]} />}</dd></div>
              <div><dt><UiText text={"Report ID"} /></dt><dd>{confirmDelete.id}</dd></div>
              <div><dt><UiText text={"Saved"} /></dt><dd><LibraryTime value={confirmDelete.savedAt} /></dd></div>
            </dl>
            <p>{kind === "protected" ? <UiText text={listEnvelope?.data?.limit === null
              ? "This deletes this saved report and its server originals. Parent and child reports are not deleted."
              : "Deleting this saved report and its server originals releases one space. Parent and child reports are not deleted."} /> : <UiText text={"This removes only this active automatic-report history record. No other record is deleted, parent and child records do not cascade, and Project Records are unaffected."} />}</p>
            <p>{kind === "protected" ? <UiText text={"This cannot be undone in the app. Cost, audit and tombstone records, existing downloads and independent backups remain. This is not secure erase or full account deletion."} /> : <UiText text={"This cannot be undone in the app. Filesystem deletion is best-effort, is not secure erase, and backups or cloud sync may retain copies."} />}</p>
          </DialogContentText>
          <UiElement as={SafeEnvelopeMessages} textProps={["label"]} envelope={deleteEnvelope} label="Delete confirmation messages" />
        </> : null}
      </DialogContent>
      <DialogActions>
        <Button disabled={deleting} onClick={cancelDelete} type="button"><UiText text={"Cancel"} /></Button>
        <Button
          color="error"
          disabled={deleting}
          onClick={() => void confirmDeleteReport()}
          type="button"
          variant="contained"
        >{deleting ? <UiText text={"Deleting"} /> : <UiText text={"Confirm delete"} />}</Button>
      </DialogActions>
    </Dialog></SessionConfirmation>
  </section>;
}

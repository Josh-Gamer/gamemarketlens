import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Link, useLocation } from "react-router";
import { libraryVisitState } from "./libraryNavigation";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { UiText, useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { libraryTimeLabel } from "./presentation/format";
import { recoveringStatus, startProductPolling, type ProductRecovery } from "./researchProductRequests";
import { PRODUCT_REQUEST_MESSAGES, productPending } from "./researchProductStatus";
import type { ProductJobPhase, ProductJobState } from "./researchProductJobs";
import styles from "./ResearchProductRecovery.module.css";
import { ProductEvidenceRefusalNotes } from "./ProductEvidenceRefusalNotes";
import { EVIDENCE_REFUSAL_MESSAGE } from "./productEvidenceRefusal";
import { refusalNotice } from "./requestRefusal";
import { useReportWorkflow } from "./reportWorkflow";

export function recoveryMessage(row: ProductRecovery): string {
  if (row.phase === "sending") return "This browser could not retain the request reference for reload. Keep this page open; saved reports remain in the library.";
  if (row.phase === "reading") return "Checking the existing request…";
  if (row.phase === "acting") return row.action === "cancel" ? "Requesting cancellation…" : "Confirming the existing request…";
  if (row.phase === "unavailable") {
    const refusal = row.failure?.status === 403 && refusalNotice(row.failure);
    if (row.actionFailure) return "The previous action is unconfirmed. Do not repeat it. Check the existing task status only.";
    if (refusal) return refusal;
    if (row.failure?.status === 404) return "This request could not be read for the current account. Open the report library to check saved results.";
    if (row.failure?.code === "network_unavailable") return "The connection was interrupted. The task may still be running.";
    if (row.failure?.code === "response_timeout")
      return "The request status check timed out. The task may still be running.";
    return "The request status could not be read. This check did not start new research.";
  }
  if (row.status?.state === "partial") {
    const outcome = row.status.operation === "research_job_status" ? row.status.reading_outcome :
      row.status.stages.some(stage => stage.state === "uncertain") ? undefined :
      row.status.stages.every(stage => ["complete", "output_received"].includes(stage.state)) ? "outputs_received" : "interrupted";
    if (outcome === "outputs_received") return "Report saved. You can start reading. Open the report for notes on content not included or passages kept in the original language.";
    if (outcome === "interrupted") return "Processing ended before all requested work was ready. The saved report is available to read; no automatic retry is scheduled.";
    return PRODUCT_REQUEST_MESSAGES.research_product_partial;
  }
  if (row.status?.operation === "research_job_status") {
    if (row.status.evidence_refusal) return EVIDENCE_REFUSAL_MESSAGE;
    if (productPending(row.status) && row.status.cancellation_requested_at)
      return "Cancellation requested. Waiting for server confirmation; saved work and charges are retained.";
    if (row.status.state === "processing" && row.status.execution_started_at === null)
      return "Request accepted. Preparing to begin processing.";
    if (row.status.waiting_for === "source_accounting")
      return "Waiting for source usage confirmation. Saved work is retained. You can leave this page and return later; do not submit the request again.";
    const message = PRODUCT_REQUEST_MESSAGES["research_product_" + row.status.state];
    if (message) return message;
  }
  if (row.status?.state === "completed") return "Request completed. Saved results are available.";
  if (row.status?.state === "failed") return "This request ended without saving a new report. Other saved reports are unchanged. No automatic retry was made.";
  return "The request is still running on the server. This page only checks its status.";
}
const PHASE_MESSAGES: Readonly<Record<ProductJobPhase, string>> = {
  preparation: "Current stage: preparing the request", sources: "Current stage: collecting admitted sources",
  extraction: "Current stage: extracting evidence", synthesis: "Current stage: composing the report",
  strategy: "Current stage: strategic analysis and review", translation: "Current stage: report translation",
  publication: "Current stage: saving results"
};
const STATE_LABELS: Readonly<Record<ProductJobState, string>> = {
  queued: "Waiting in queue", processing: "Processing", awaiting_auth: "Confirmation needed",
  recovering: "Recovering saved work", completed: "Completed", partial: "Saved report available",
  failed: "Failed", cancelled: "Cancelled", expired: "Waiting time expired"
};
const KIND_LABELS = { report: "Report research", translation: "Report translation", strategy: "Strategic analysis" };
/** Only interrupted/background execution notices; never an export prerequisite. */
export function ResearchProductRecovery({ active = true, readerReports }: {
  active?: boolean; readerReports?: readonly { id: string; title: string }[];
}) {
  const [expandedRequest, setExpandedRequest] = useState<string | null>(null);
  const workflow = useReportWorkflow(), store = workflow.products;
  const rows = useSyncExternalStore(store.subscribe, store.snapshot), ready = workflow.current();
  const discovery = useSyncExternalStore(store.subscribe, store.discoverySnapshot);
  const { language } = useInterfaceLanguage();
  const observedStore = useRef<typeof store | null>(null);
  useEffect(() => {
    if (workflow.kind !== "protected" || !active || !ready) return;
    const resumed = observedStore.current === store;
    observedStore.current = store;
    void store.ensure();
    // A same-session foreground check must not add another polling interval.
    return startProductPolling(store, undefined, undefined, resumed);
  }, [active, ready, store, workflow.kind]);
  const visible = rows.filter(row => row.phase !== "sending" || row.recoveryNotStored);
  if (workflow.kind !== "protected" || !visible.length && !discovery.available && discovery.phase !== "unavailable") return null;
  const requestIds = new Set(discovery.jobs.map(job => job.request_id));
  if (readerReports) for (const row of visible) requestIds.add(row.requestId);
  const discoveryError = discovery.phase === "unavailable" && <ActivityStatus busy={false}>
    <p><UiText text="Recent requests could not be checked. An accepted task may still be waiting or processing; do not resubmit to find it." /></p>
    {discovery.recovering && <p><UiText text="This page will check again automatically. Do not resubmit your request." /></p>}
    {!readerReports && <Button type="button" disabled={!ready} onClick={() => void store.discover(true)}>
      <UiText text="Check recent requests" />
    </Button>}
  </ActivityStatus>;
  return <div className={styles.notices}>
    {!readerReports && <>{discoveryError}
      {visible.map(row => <ResearchProductNotice key={row.requestId} row={row} noticeId={"product-request-" + row.requestId} />)}
    </>}
    {(readerReports || discovery.available) && <details className={styles.recent}>
      <summary><UiText text="Recent requests" /></summary>
      {readerReports && discoveryError}
      {(discovery.available || discovery.phase === "unavailable") && <>
        {!readerReports && <p><UiText text="Up to 20 recent requests for this account. Status checks do not restart work or extend your session." /></p>}
        <Button type="button" disabled={!ready || discovery.phase === "loading"} onClick={() => void store.discover(true)}>
          <UiText text={discovery.phase === "loading" ? "Checking recent requests…" : "Check recent requests"} />
        </Button>
      </>}
      {!requestIds.size && discovery.phase === "ready" && <p><UiText text="No recent requests were found." /></p>}
      <ul>{Array.from(requestIds, id => {
        const row = rows.find(item => item.requestId === id);
        const saved = discovery.jobs.find(job => job.request_id === id);
        const checked = row?.status;
        const job = checked?.operation === "research_job_status" && (!saved || checked.revision >= saved.revision) ? checked : saved;
        const status = job ?? checked;
        const title = readerReports?.find(report => report.id === status?.report_id)?.title;
        const date = job?.accepted_at ?? (checked?.operation === "research_product_status" ? checked.created_at : null);
        const unconfirmed = discovery.phase === "unavailable" || row?.phase === "unavailable";
        const label = job?.evidence_refusal ? "No usable evidence" : job?.waiting_for === "source_accounting" ?
          "Waiting for source usage confirmation" : status ? STATE_LABELS[status.state === "running" ? "processing" : status.state] : "Unknown";
        const detailId = "product-request-" + id;
        return <li key={id}>
          <strong>{title && <>{title} · </>}{job && <><UiText text={KIND_LABELS[job.kind]} /> · </>}
            {unconfirmed && status && <><UiText text="Last confirmed status:" /> </>}<UiText text={label} /></strong>
          {date && <time dateTime={date}>{libraryTimeLabel(date, language, true)}</time>}
          <Button type="button" disabled={!ready} aria-expanded={readerReports ? expandedRequest === id : undefined}
            onClick={() => {
              if (readerReports) setExpandedRequest(expandedRequest === id ? null : id);
              store.inspect(id);
              if (!readerReports) window.requestAnimationFrame(() => document.getElementById(detailId)?.focus());
            }}><UiText text={readerReports && expandedRequest === id ? "Hide request details" : "View request status"} /></Button>
          {readerReports && expandedRequest === id && row && <ResearchProductNotice row={row} noticeId={detailId} dismissible={false} />}
        </li>;
      })}</ul>
    </details>}
  </div>;
}

function SavedReportLink({ reportId, requestId }: { reportId: string; requestId: string }) {
  const store = useReportWorkflow().products;
  const state = libraryVisitState(useLocation().state);
  return <Link to={"/reports/" + reportId} state={state} onClick={event => {
    if (!event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey &&
        !event.shiftKey && !event.altKey) store.prepareReportOpening(requestId);
  }}><UiText text="Open saved report" /></Link>;
}

/** Reuse the verified outcome beside the original action. Never dispatch here. */
export function ResearchProductNotice({ row, dismissible = true, noticeId }: {
  row: ProductRecovery; dismissible?: boolean; noticeId?: string;
}) {
  const workflow = useReportWorkflow(), store = workflow.products, ready = workflow.current();
  return <ActivityStatus id={noticeId} busy={row.phase === "reading" || row.phase === "acting"} tabIndex={-1}>
    <p><UiText text={recoveryMessage(row)} /></p>
    {row.actionFailure && row.failure !== row.actionFailure && row.failure?.status === 403 &&
      <p><UiText text="The status check was refused. Check your access before continuing." /></p>}
    {row.phase === "finished" && row.status?.operation === "research_job_status" && row.status.evidence_refusal &&
      <ProductEvidenceRefusalNotes value={row.status.evidence_refusal} />}
    {row.phase === "waiting" && row.status?.operation === "research_job_status" && row.status.phase &&
      row.status.state === "processing" && <p><UiText text={PHASE_MESSAGES[row.status.phase]} /></p>}
    {recoveringStatus(row) && <p><UiText text="This page will check again automatically. Do not resubmit your request." /></p>}
    <p><UiText text="Request reference: {id}" values={{ id: row.requestId }} /></p>
    <div className={styles.actions + " gml-action-row"}>
      {store.actionsAvailable() && row.phase === "waiting" && row.status?.operation === "research_job_status" &&
        productPending(row.status) && row.status.cancellation_requested_at === null &&
        <Button type="button" disabled={!ready} onClick={event => {
          event.currentTarget.closest<HTMLElement>('[role="status"]')?.focus({ preventScroll: true });
          void store.act(row.requestId, "cancel");
        }}><UiText text="Cancel this request" /></Button>}
      {store.actionsAvailable() && row.phase === "waiting" && row.status?.state === "awaiting_auth" &&
        <Button type="button" disabled={!ready} onClick={event => {
          event.currentTarget.closest<HTMLElement>('[role="status"]')?.focus({ preventScroll: true });
          void store.act(row.requestId, "reauthorize");
        }}><UiText text="Continue existing request" /></Button>}
      {(row.phase === "unavailable" || row.phase === "waiting" && row.reads >= 60) &&
        <Button type="button" disabled={!ready} onClick={event => {
          event.currentTarget.closest<HTMLElement>('[role="status"]')?.focus({ preventScroll: true });
          void store.refresh(row.requestId);
        }}><UiText text={row.phase === "waiting" ? "Refresh status" : "Retry status read"} /></Button>}
      {row.status?.report_id && <SavedReportLink reportId={row.status.report_id} requestId={row.requestId} />}
      {dismissible && row.phase === "finished" && <Button type="button" disabled={!ready} onClick={() => {
        store.dismiss(row.requestId);
        const target = ["research-heading", "recent-reports-heading", "account-session-status"]
          .map(id => document.getElementById(id))
          .find(element => element && !element.closest("[hidden], [inert], [aria-hidden='true']"));
        target?.focus({ preventScroll: true });
      }}><UiText text="Dismiss request notice" /></Button>}
    </div>
  </ActivityStatus>;
}

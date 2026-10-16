import { useEffect, useSyncExternalStore } from "react";
import { Link } from "react-router";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { UiText } from "./i18n/InterfaceLanguage";
import type { ProductRecovery } from "./researchProductRequests";
import styles from "./ResearchProductRecovery.module.css";
import { useReportWorkflow } from "./reportWorkflow";

export function recoveryMessage(row: ProductRecovery): string {
  if (row.phase === "sending") return "This browser could not retain the request reference for reload. Keep this page open; saved reports remain in the library.";
  if (row.phase === "reading") return "Checking the existing request…";
  if (row.phase === "unavailable") {
    if (row.failure?.status === 404) return "This request could not be read for the current account. Open the report library to check saved results.";
    if (row.failure?.code === "response_timeout") return "The request status check timed out. The task may still be running.";
    return "The request status could not be read. No new research was started.";
  }
  if (row.status?.state === "completed") return "Request completed. Saved results are available.";
  if (row.status?.state === "partial") return "Some results were saved, but required stages did not complete. Open the saved report to review its limitations.";
  if (row.status?.state === "failed") return "This request ended without saving a new report. Other saved reports are unchanged. No automatic retry was made.";
  if (row.reads >= 60) return "Automatic status checks have paused. You can check the same request again.";
  return "The request is still running on the server. This page only checks its status.";
}
/** Only interrupted/background execution notices; never an export prerequisite. */
export function ResearchProductRecovery({ active = true }: { active?: boolean }) {
  const workflow = useReportWorkflow(), store = workflow.products;
  const rows = useSyncExternalStore(store.subscribe, store.snapshot), ready = workflow.current();
  useEffect(() => {
    if (workflow.kind !== "protected" || !active || !ready) return;
    void store.ensure();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void store.poll();
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [active, ready, store, workflow.kind]);
  const visible = rows.filter(row => row.phase !== "sending" || row.recoveryNotStored);
  if (workflow.kind !== "protected" || !visible.length) return null;
  return <div className={styles.notices}>{visible.map(row =>
    <ResearchProductNotice key={row.requestId} row={row} />
  )}</div>;
}

/** Reuse the verified outcome beside the originating action; never dispatch here. */
export function ResearchProductNotice({ row, dismissible = true }: {
  row: ProductRecovery; dismissible?: boolean;
}) {
  const workflow = useReportWorkflow(), store = workflow.products, ready = workflow.current();
  return <ActivityStatus busy={row.phase === "reading"} tabIndex={-1}>
    <p><UiText text={recoveryMessage(row)} /></p>
    <p><UiText text="Request reference: {id}" values={{ id: row.requestId }} /></p>
    <div className={styles.actions + " gml-action-row"}>
      {(row.phase === "unavailable" || row.phase === "waiting" && row.reads >= 60) &&
        <Button type="button" disabled={!ready} onClick={event => {
          event.currentTarget.closest<HTMLElement>('[role="status"]')?.focus({ preventScroll: true });
          void store.refresh(row.requestId);
        }}><UiText text="Retry status read" /></Button>}
      {row.status?.report_id && <Link to={"/reports/" + row.status.report_id} onClick={event => {
        if (!event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey &&
            !event.shiftKey && !event.altKey) store.prepareReportOpening(row.requestId);
      }}><UiText text="Open saved report" /></Link>}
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

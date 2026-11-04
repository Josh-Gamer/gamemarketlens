/** Refresh saved projections only after an owner-verified server task closes. */
import { useEffect, useRef, useSyncExternalStore } from "react";
import { useReportWorkflow } from "./reportWorkflow";
import { productPending } from "./researchProductStatus";
import type { ProductRecovery } from "./researchProductRequests";

export function savedResultRevision(rows: readonly ProductRecovery[], reportId: string): string {
  return rows.flatMap(row => {
    const status = row.status;
    return status?.report_id === reportId && status.closed_at && !productPending(status)
      ? [status.request_id + ":" + status.closed_at] : [];
  }).sort().join("|");
}
export function useSavedResultRevision(reportId: string): string {
  const workflow = useReportWorkflow();
  const rows = useSyncExternalStore(workflow.products.subscribe, workflow.products.snapshot);
  return workflow.inFlight() ? savedResultRevision(rows, reportId) : "";
}
/** One follow-up read per terminal version, after any earlier read has settled. */
export function useSavedResultRefresh(reportId: string, ready: boolean, refresh: () => Promise<void>): void {
  const completion = useSavedResultRevision(reportId), seen = useRef("");
  useEffect(() => {
    if (ready && completion && seen.current !== completion) {
      seen.current = completion;
      void refresh();
    }
  }, [completion, ready, refresh]);
}

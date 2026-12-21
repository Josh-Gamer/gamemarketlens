/** A verified request status supersedes only that request's transient notice. */
import { useSyncExternalStore } from "react";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { ResearchProductNotice, recoveryMessage } from "./ResearchProductRecovery";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import { useReportWorkflow, type ReportHistoryDetail } from "./reportWorkflow";
import type { ApiError, ApiWarning } from "./types";

/** A tracked response is presented by its task notice, including subsequent terminal status. */
export function needsReportStatus(errors: readonly ApiError[]): boolean {
  return errors.some(error => error.category !== "research_product_failed" &&
    (!!error.recovery_request_id || error.check_library || error.category === "report_publication_response_unavailable"));
}

export function usePendingRegeneration(workflow: ReturnType<typeof useReportWorkflow>, parent?: ReportHistoryDetail | null) {
  return useSyncExternalStore(workflow.products.subscribe, () => workflow.pendingRegeneration(parent));
}

/** Returning to an open parent may have lost the component's original envelope. */
export function RegenerationReadback({ row }: { row: NonNullable<ReturnType<typeof usePendingRegeneration>> }) {
  const workflow = useReportWorkflow();
  if (row.phase === "sending") return <p role="status"><UiText text="Check recent requests" /></p>;
  return <>
    <p role="status"><UiText text={recoveryMessage(row)} /></p>
    <Button disabled={!workflow.current() || row.phase === "reading" || row.phase === "acting"}
      onClick={() => void workflow.products.refresh(row.requestId)} type="button"><UiText text="Refresh status" /></Button>
  </>;
}

export function ProductEnvelopeMessages(props: {
  errors: ApiError[]; warnings: ApiWarning[]; label?: string;
}) {
  const { products } = useReportWorkflow();
  const rows = useSyncExternalStore(products.subscribe, products.snapshot);
  const errors = props.errors.filter(error => !error.recovery_request_id ||
    rows.some(row => row.requestId === error.recovery_request_id && row.status === null));
  // Removed rows have already completed, been dismissed, or crossed the account
  // boundary. An unrelated read/admission/validation error has no recovery binding.
  const related = rows.filter(row => row.status !== null &&
    props.errors.some(error => error.recovery_request_id === row.requestId));
  return <>
    <EnvelopeMessages {...props} errors={errors} />
    {related.map(row => <ResearchProductNotice key={row.requestId} row={row} dismissible={false} />)}
  </>;
}

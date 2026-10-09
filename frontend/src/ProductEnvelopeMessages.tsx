/** A verified request status supersedes only that request's transient notice. */
import { useSyncExternalStore } from "react";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { useReportWorkflow } from "./reportWorkflow";
import type { ApiError, ApiWarning } from "./types";

export function ProductEnvelopeMessages(props: {
  errors: ApiError[]; warnings: ApiWarning[]; label?: string;
}) {
  const { products } = useReportWorkflow();
  const rows = useSyncExternalStore(products.subscribe, products.snapshot);
  const errors = props.errors.filter(error => !error.recovery_request_id ||
    rows.some(row => row.requestId === error.recovery_request_id && row.status === null));
  // Removed rows have already completed, been dismissed, or crossed the account
  // boundary. An unrelated read/admission/validation error has no recovery binding.
  return <EnvelopeMessages {...props} errors={errors} />;
}

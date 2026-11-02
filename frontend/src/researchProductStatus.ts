/** Read-only product projection. It is not a report or permission to dispatch. */
import { jobStatusGuard, terminalJobState, type ResearchJobStatus } from "./researchProductJobs";
import { envelopeGuard, HISTORY_ERRORS, instant, keys, reportId, researchEnvelopeGuard, utc, uuid,
  type BffEnvelope, type Guard } from "./bffWire";

export const productRequestId = (value: unknown): value is string =>
  uuid(value) && value !== "00000000-0000-0000-0000-000000000000";
/** Product replay is a read-only outcome, never a new generation error. */
export const PRODUCT_REQUEST_MESSAGES: Readonly<Record<string, string>> = {
  research_product_queued: "Request accepted. Waiting for its turn; processing has not started.",
  research_product_processing: "The request is being processed. This page checks the existing task only.",
  research_product_awaiting_auth: "Sign in again, then confirm that this request may continue. Its original waiting deadline is unchanged.",
  research_product_recovering: "The server is checking interrupted work. Saved results and unresolved charges are retained. No new request was started.",
  research_product_cancelled: "Request cancelled. Saved results and incurred or unresolved charges remain recorded.",
  research_product_expired: "The request ended because its permitted time elapsed. Saved results and incurred or unresolved charges remain recorded.",
  research_product_pending: "This request has already been submitted. Its existing status will be checked; no duplicate was started.",
  research_product_running: "The request is still running on the server. This page only checks its status.",
  research_product_completed: "Request completed. Saved results are available.",
  research_product_partial: "A saved report is available. Open it for reading notes; the reason this request ended is not available here.",
  research_product_failed: "This request ended without saving a new report. Other saved reports are unchanged. No automatic retry was made."
};
export type ProductStage = "extraction" | "synthesis" | "strategic_synthesis" | "strategic_review" | "language";
export type ProductStageState = "pending" | "running" | "output_received" | "complete" | "failed" | "uncertain";
export interface ResearchProductStatus {
  operation: "research_product_status";
  request_id: string;
  state: "running" | "completed" | "partial" | "failed";
  report_id: string | null;
  created_at: string;
  closed_at: string | null;
  stages: { stage: ProductStage; state: ProductStageState }[];
}
const STAGES = ["extraction", "synthesis", "strategic_synthesis", "strategic_review", "language"] as const;
const STATES = ["pending", "running", "output_received", "complete", "failed", "uncertain"];
const PATHS = new Set(["language", "strategic_synthesis,strategic_review", "extraction,synthesis",
  "extraction,synthesis,language", "extraction,synthesis,strategic_synthesis,strategic_review",
  "extraction,synthesis,strategic_synthesis,strategic_review,language"]);

function legacyStatusGuard(expected: string): Guard<ResearchProductStatus> {
  return (value): value is ResearchProductStatus => {
    if (!productRequestId(expected) || !keys(value, ["operation", "request_id", "state", "report_id",
      "created_at", "closed_at", "stages"]) || value.operation !== "research_product_status" ||
      value.request_id !== expected || !["running", "completed", "partial", "failed"].includes(value.state as string) ||
      (value.report_id !== null && !reportId(value.report_id)) || !utc(value.created_at) ||
      !Array.isArray(value.stages) || value.stages.length < 1 || value.stages.length > 5 ||
      !value.stages.every(row => keys(row, ["stage", "state"]) &&
        STAGES.includes(row.stage as ProductStage) && STATES.includes(row.state as string))) return false;
    if (!PATHS.has(value.stages.map(row => row.stage).join(","))) return false;
    if (value.state === "running") return value.closed_at === null;
    if (!utc(value.closed_at) || instant(value.closed_at)! < instant(value.created_at)!) return false;
    if (value.state === "failed") return value.report_id === null;
    if (value.report_id === null) return false;
    return value.state !== "completed" || value.stages.every(row => row.state === "complete");
  };
}
export type ProductStatus = ResearchProductStatus | ResearchJobStatus;
export const productPending = (value: ProductStatus): boolean => !terminalJobState(value.state);
export function productStatusGuard(expected: string): Guard<ProductStatus> {
  return (value): value is ProductStatus => legacyStatusGuard(expected)(value) || jobStatusGuard(expected)(value);
}
export function productStatusEnvelope(expected: string): Guard<BffEnvelope<ProductStatus>> {
  const ordinary = envelopeGuard(productStatusGuard(expected), HISTORY_ERRORS);
  const research = researchEnvelopeGuard(productStatusGuard(expected));
  // Session guards return code-only errors; the owned read returns closed research errors.
  // Keep the existing success shape and error-code allowlist unchanged.
  return (value): value is BffEnvelope<ProductStatus> => ordinary(value) ||
    (research(value) && value.data === null && value.errors.every(error => HISTORY_ERRORS.some(code => code === error.code)));
}

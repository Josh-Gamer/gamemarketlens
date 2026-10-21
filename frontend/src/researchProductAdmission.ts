/** Exact pre-dispatch refusals; generic 429/503 responses are never this proof. */
import { keys, utc } from "./bffWire";

export const PRODUCT_ADMISSION_TITLES: Readonly<Record<string, string>> = {
  research_submission_busy: "Submission service busy",
  research_job_closed: "New requests unavailable",
  research_job_owner_busy: "Report request already active",
  research_job_queue_full: "Research queue full",
  research_job_acceptance_rate: "Please space out new report requests",
  research_job_owner_rate: "Please space out new report requests",
  research_job_daily_unconfigured: "Research policy unavailable",
  research_job_daily_reports: "Daily report allowance",
  research_job_daily_attempts: "Daily attempt allowance",
  research_job_daily_risk: "Daily cost allowance",
  research_job_saved_capacity: "Saved report capacity",
  research_daily_reports: "Daily report allowance",
  research_daily_attempts: "Daily attempt allowance",
  research_daily_risk: "Daily cost allowance",
  research_daily_policy_unavailable: "Research policy unavailable",
  research_entry_account_busy: "Report request already active",
  research_entry_account_rate_limited: "Please space out new report requests"
};
export const PRODUCT_ADMISSION_MESSAGES: Readonly<Record<string, string>> = {
  research_daily_reports: "Today's report allowance is fully used or reserved. This request did not start. Saved reports and PDFs remain available.",
  research_daily_attempts: "Today's attempt allowance is fully used or reserved. This request did not start. Saved reports and PDFs remain available.",
  research_daily_risk: "The daily cost allowance cannot cover this request. This request did not start. Earlier unconfirmed charges remain recorded; saved reports and PDFs remain available.",
  research_daily_policy_unavailable: "This account's daily research policy is not configured. This request did not start. Ask the site operator to configure it; saved reports and PDFs remain available."
};
/** Durable queue refusals have a separate exact wire shape and no guessed reset time. */
export const JOB_ADMISSION_MESSAGES: Readonly<Record<string, string>> = {
  research_submission_busy: "The submission service is busy. This submission was not processed. Try again later; no automatic retry is scheduled. Existing tasks are unchanged and remain available in My research tasks.",
  research_job_closed: "New research requests are temporarily unavailable. This request was not accepted. Existing tasks and saved reports are unchanged.",
  research_job_owner_busy: "You already have an active request. This request was not accepted. Check your existing task instead.",
  research_job_queue_full: "The research queue is full. This request was not accepted. Try again later; no automatic retry is scheduled.",
  research_job_acceptance_rate: "New requests are arriving too quickly. This request was not accepted. Try again later; no automatic retry is scheduled.",
  research_job_owner_rate: "Please space out new requests. This request was not accepted. No automatic retry is scheduled.",
  research_job_daily_unconfigured: "Your daily research policy is unavailable. This request was not accepted. Saved reports remain available.",
  research_job_daily_reports: "Your daily report allowance is used or reserved. This request was not accepted. Saved reports remain available.",
  research_job_daily_attempts: "Your daily attempt allowance is used or reserved. This request was not accepted. Saved reports remain available.",
  research_job_daily_risk: "The daily cost allowance cannot cover this request. It was not accepted. Earlier unresolved charges remain recorded.",
  research_job_saved_capacity: "Your saved-report capacity is full or reserved. This request was not accepted. Review your report library before submitting again."
};
export interface ProductAdmissionRefusal { code: string; resets_at: string | null }
export function productAdmissionRefusal(value: unknown, status: number): ProductAdmissionRefusal | null {
  if (!keys(value, ["data", "warnings", "errors"]) || value.data !== null ||
    !Array.isArray(value.warnings) || value.warnings.length !== 0 ||
    !Array.isArray(value.errors) || value.errors.length !== 1) return null;
  const row: unknown = value.errors[0];
  if (!keys(row, ["code", "resets_at"]) || typeof row.code !== "string" ||
    !Object.hasOwn(PRODUCT_ADMISSION_MESSAGES, row.code)) return null;
  if (row.code === "research_daily_policy_unavailable") {
    return status === 503 && row.resets_at === null ? { code: row.code, resets_at: null } : null;
  }
  return status === 429 && utc(row.resets_at) ? { code: row.code, resets_at: row.resets_at } : null;
}

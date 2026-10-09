/** Exact pre-dispatch refusals; generic 429/503 responses are never this proof. */
import { keys, utc } from "./bffWire";

export const PRODUCT_ADMISSION_TITLES: Readonly<Record<string, string>> = {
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

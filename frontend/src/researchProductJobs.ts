/** Strict owner-only task projections. No field here authorizes execution. */
import { envelopeGuard, HISTORY_ERRORS, instant, keys, reportId, utc, uuid,
  type BffEnvelope, type Guard } from "./bffWire";
import { evidenceRefusalGuard, type ProductEvidenceRefusal } from "./productEvidenceRefusal";

export type ProductJobState = "queued" | "processing" | "awaiting_auth" | "recovering" |
  "completed" | "partial" | "failed" | "cancelled" | "expired";
export type ProductJobPhase = "preparation" | "sources" | "extraction" | "synthesis" |
  "strategy" | "translation" | "publication";
export interface PublicProductJob {
  request_id: string;
  kind: "report" | "translation" | "strategy";
  state: ProductJobState;
  phase: ProductJobPhase | null;
  revision: number;
  accepted_at: string;
  wait_deadline: string;
  execution_started_at: string | null;
  execution_deadline: string | null;
  closed_at: string | null;
  cancellation_requested_at: string | null;
  report_id: string | null;
  evidence_refusal?: ProductEvidenceRefusal;
  waiting_for?: "source_accounting";
}
export interface ResearchJobStatus extends PublicProductJob {
  operation: "research_job_status";
  status_url: string;
  reading_outcome?: "outputs_received" | "interrupted";
}
export interface ResearchJobList { operation: "research_job_list"; available: boolean; jobs: PublicProductJob[] }
const FIELDS = ["request_id", "kind", "state", "phase", "revision", "accepted_at", "wait_deadline",
  "execution_started_at", "execution_deadline", "closed_at", "cancellation_requested_at", "report_id"];
const STATES = ["queued", "processing", "awaiting_auth", "recovering", "completed", "partial", "failed", "cancelled", "expired"];
const PHASES = ["preparation", "sources", "extraction", "synthesis", "strategy", "translation", "publication"];
export const terminalJobState = (state: string): boolean =>
  ["completed", "partial", "failed", "cancelled", "expired"].includes(state);
const requestId = (value: unknown): value is string => uuid(value) && value !== "00000000-0000-0000-0000-000000000000";

function coherentJob(value: Record<string, unknown>): boolean {
  if (!requestId(value.request_id) || !["report", "translation", "strategy"].includes(value.kind as string) ||
      !STATES.includes(value.state as string) || (value.phase !== null && !PHASES.includes(value.phase as string)) ||
      !Number.isInteger(value.revision) || (value.revision as number) < 1 || (value.revision as number) > 2_147_483_647 ||
      (value.report_id !== null && !reportId(value.report_id)) || !utc(value.accepted_at) || !utc(value.wait_deadline) ||
      ![value.execution_started_at, value.execution_deadline, value.closed_at, value.cancellation_requested_at]
        .every(stamp => stamp === null || utc(stamp))) return false;
  const accepted = instant(value.accepted_at)!, wait = instant(value.wait_deadline)!;
  const started = instant(value.execution_started_at), deadline = instant(value.execution_deadline);
  const closed = instant(value.closed_at), cancelled = instant(value.cancellation_requested_at);
  if (wait <= accepted || (started === null) !== (deadline === null) ||
      (started !== null && (started < accepted || started >= wait || deadline! <= started || value.state === "queued")) ||
      terminalJobState(value.state as string) !== (closed !== null) ||
      (closed !== null && (closed < (started ?? accepted) || cancelled !== null && cancelled > closed)) ||
      (cancelled !== null && cancelled < accepted) || (value.phase !== null && started === null)) return false;
  if (Object.hasOwn(value, "waiting_for") &&
      (value.waiting_for !== "source_accounting" || value.state !== "recovering" ||
        value.kind !== "report" || cancelled !== null || started === null)) return false;
  if (Object.hasOwn(value, "evidence_refusal") &&
      (!evidenceRefusalGuard(value.evidence_refusal) || value.state !== "failed" || value.kind !== "report" ||
        value.report_id !== null || cancelled !== null || started === null || deadline === null ||
        closed === null || closed >= deadline)) return false;
  return !["completed", "partial"].includes(value.state as string) || (value.report_id !== null && started !== null);
}
function jobKeys(value: unknown, extra: string[] = []): value is Record<string, unknown> {
  return keys(value, [...FIELDS, ...extra]) || keys(value, [...FIELDS, ...extra, "evidence_refusal"]) ||
    keys(value, [...FIELDS, ...extra, "waiting_for"]);
}
export const publicJobGuard: Guard<PublicProductJob> = (value): value is PublicProductJob =>
  jobKeys(value) && coherentJob(value);
export function jobStatusGuard(expected: string): Guard<ResearchJobStatus> {
  return (value): value is ResearchJobStatus => requestId(expected) &&
    (jobKeys(value, ["operation", "status_url"]) ||
      jobKeys(value, ["operation", "status_url", "reading_outcome"])) && coherentJob(value) &&
    (value.reading_outcome === undefined || value.state === "partial" &&
      ["outputs_received", "interrupted"].includes(value.reading_outcome as string)) &&
    value.operation === "research_job_status" && value.request_id === expected &&
    value.status_url === "/api/v1/research-products/" + expected;
}
export function jobStatusEnvelope(expected: string): Guard<BffEnvelope<ResearchJobStatus>> {
  return envelopeGuard(jobStatusGuard(expected), HISTORY_ERRORS);
}
export const jobListGuard: Guard<ResearchJobList> = (value): value is ResearchJobList =>
  keys(value, ["operation", "available", "jobs"]) && value.operation === "research_job_list" &&
  typeof value.available === "boolean" && Array.isArray(value.jobs) &&
  (value.available || value.jobs.length === 0) && value.jobs.length <= 20 && value.jobs.every(publicJobGuard) &&
  new Set(value.jobs.map(job => job.request_id)).size === value.jobs.length;
export const jobListEnvelope: Guard<BffEnvelope<ResearchJobList>> = envelopeGuard(jobListGuard, HISTORY_ERRORS);

/** Proof about this HTTP submission only, never about a previous use of its ID. */
export function submissionBusy(value: unknown, status: number): boolean {
  return status === 429 && keys(value, ["data", "warnings", "errors"]) &&
    keys(value.data, ["operation", "processed"]) && value.data.operation === "research_submission_busy" &&
    value.data.processed === false && Array.isArray(value.warnings) && value.warnings.length === 0 &&
    Array.isArray(value.errors) && value.errors.length === 1 &&
    keys(value.errors[0], ["code"]) && value.errors[0].code === "research_submission_busy";
}

const REFUSAL_HTTP = { closed: 503, owner_busy: 409, queue_full: 429, acceptance_rate: 429,
  owner_rate: 429, daily_unconfigured: 503, daily_reports: 429, daily_attempts: 429,
  daily_risk: 429, saved_capacity: 409 } as const;
export type ProductJobRefusal = keyof typeof REFUSAL_HTTP;
/** Only this exact response proves this submission was not accepted. */
export function jobRefusal(value: unknown, status: number): ProductJobRefusal | null {
  if (!keys(value, ["data", "warnings", "errors"]) || !Array.isArray(value.warnings) || value.warnings.length !== 0 ||
      !Array.isArray(value.errors) || value.errors.length !== 1 ||
      !keys(value.data, ["operation", "accepted", "reason"]) || value.data.operation !== "research_job_rejected" ||
      value.data.accepted !== false || typeof value.data.reason !== "string" || !Object.hasOwn(REFUSAL_HTTP, value.data.reason) ||
      !keys(value.errors[0], ["code"]) || value.errors[0].code !== "research_job_" + value.data.reason) return null;
  const reason = value.data.reason as ProductJobRefusal;
  return REFUSAL_HTTP[reason] === status ? reason : null;
}

/** Synthetic public task state, never a live permission or saved report. */
import type { ResearchJobStatus } from "../researchProductJobs";
export const JOB_ID = "10000000-0000-4000-8000-000000000001";
export function syntheticJob(state: ResearchJobStatus["state"] = "queued"): ResearchJobStatus {
  const started = ["processing", "recovering", "completed", "partial", "failed"].includes(state);
  const closed = ["completed", "partial", "failed", "cancelled", "expired"].includes(state);
  return { operation: "research_job_status", request_id: JOB_ID, kind: "report", state,
    phase: started ? "synthesis" : null, revision: 2, accepted_at: "2026-10-18T10:00:00Z",
    wait_deadline: "2026-10-18T10:15:00Z", execution_started_at: started ? "2026-10-18T10:01:00Z" : null,
    execution_deadline: started ? "2026-10-18T10:44:00Z" : null,
    closed_at: closed ? "2026-10-18T10:16:00Z" : null, cancellation_requested_at: null,
    report_id: state === "completed" || state === "partial" ? "report-0123456789ab" : null,
    status_url: "/api/v1/research-products/" + JOB_ID };
}

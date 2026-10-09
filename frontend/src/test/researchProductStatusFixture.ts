/** Original synthetic status for offline browser acceptance; no live IO. */
import type { ResearchProductStatus } from "../researchProductStatus";

export function syntheticProductStatus(
  requestId: string, reportId: string, mode: string, sessionTime: number
): ResearchProductStatus {
  const state = mode === "completed" || mode === "partial" || mode === "failed" ? mode : "running";
  const stages: ResearchProductStatus["stages"][number]["stage"][] = [
    "extraction", "synthesis", "strategic_synthesis", "strategic_review", "language"
  ];
  return { operation: "research_product_status", request_id: requestId, state,
    report_id: state === "completed" || state === "partial" ? reportId : null,
    created_at: new Date(sessionTime - 60000).toISOString(),
    closed_at: state === "running" ? null : new Date(sessionTime).toISOString(),
    stages: stages.map(stage => ({ stage, state: state === "completed" ? "complete" : "pending" })) };
}

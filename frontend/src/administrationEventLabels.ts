import type { IncidentSummary } from "./administrationIncidentWire";

export const administrationEventLabels: Record<IncidentSummary["latest_event"], string> = {
  product_stopped: "Request stopped", product_updated: "Request updated",
  execution_isolated: "Execution isolated", remote_status_known: "Remote state confirmed",
  recovery_waiting: "Cost verification waiting", recovery_leased: "Cost verification in progress",
  recovery_provisioned: "Unverified cost retained", recovery_settled: "Cost verification settled",
  verification_finished: "Verification attempt finished", cost_settled: "Cost settled",
  recovery_snapshot: "Recovery state recorded",
  followup_manual: "Verification assigned",
  followup_overdue: "Verification escalated to administration",
  followup_assessed: "Original reserve counted against the budget",
  followup_settled: "Verified usage settled",
  followup_financial_exception: "Finance review required"
};

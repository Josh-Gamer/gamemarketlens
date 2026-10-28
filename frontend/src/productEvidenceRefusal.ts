/** A saved refusal observation, not proof about a later unknown model call. */
import { keys, type Guard } from "./bffWire";
import { JOINT_STREAMS, type JointStream } from "./jointReport";

const REASONS = ["not_requested", "binding_absent", "use_not_admitted", "not_configured",
  "source_queue_busy", "source_wait_expired", "timeout", "upstream_unavailable",
  "invalid_upstream_response", "no_data", "age_gate", "transient_rate_limit", "identity_only",
  "identity_conflict", "binding_unverified", "provider_permission", "provider_quota"] as const;
export interface ProductEvidenceRefusal {
  version: 1;
  reason: "insufficient_evidence";
  sources: { stream: JointStream; reason: typeof REASONS[number] }[];
}
export const evidenceRefusalGuard: Guard<ProductEvidenceRefusal> = (value): value is ProductEvidenceRefusal =>
  keys(value, ["version", "reason", "sources"]) && value.version === 1 &&
  value.reason === "insufficient_evidence" && Array.isArray(value.sources) &&
  value.sources.length === JOINT_STREAMS.length && value.sources.every((row, index) =>
    keys(row, ["stream", "reason"]) && row.stream === JOINT_STREAMS[index] &&
    REASONS.includes(row.reason as typeof REASONS[number]));

export const EVIDENCE_REFUSAL_MESSAGE =
  "No report was created because the available sources did not provide usable evidence. This request has ended; no automatic retry is scheduled.";

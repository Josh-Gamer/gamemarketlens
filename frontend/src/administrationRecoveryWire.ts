import { envelopeGuard, instant, utc, type Guard } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { stageName } from "./administrationOperationWire";
import { bool, bounded, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

const digest: Guard<string> = (value): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const targetGuard = checked(objectOf({
  incident_id: nonzeroId, operation_kind: oneOf("research", "translation", "strategy", "news"), operation_id: nonzeroId, stage: stageName
}), value => (value.operation_kind === "translation") === (value.stage === "translation"));
export type ManualTarget = Decoded<typeof targetGuard>;
const sameTarget = (a: ManualTarget, b: ManualTarget) => a.incident_id === b.incident_id && a.operation_id === b.operation_id &&
  a.operation_kind === b.operation_kind && a.stage === b.stage;
const previewGuard = checked(objectOf({
  target: targetGuard, owner_user_id: nonzeroId, policy_version: oneOf("manual-response-review-v1"),
  enabled: bool, observed_at: utc, held_units: count, slot_released: bool, response_available: bool,
  automatic_active: bool, manual_requests: bounded(0, 4), pending_request: bool, next_allowed_at: nullable(utc),
  snapshot_sha256: digest
}), value => (value.manual_requests === 0) === (value.next_allowed_at === null) && (!value.pending_request || value.manual_requests > 0));
export type ManualPreview = Decoded<typeof previewGuard>;
export function manualPreviewEnvelope(target: ManualTarget, owner: string) {
  return envelopeGuard(checked(previewGuard, value => sameTarget(value.target, target) && value.owner_user_id === owner), ADMINISTRATION_ERRORS);
}
export const manualReason = oneOf("provider_recovered", "support_review");
export type ManualReason = Decoded<typeof manualReason>;
export type ManualRequest = { request_id: string; target: ManualTarget; snapshot_sha256: string; reason: ManualReason };
const receiptGuard = checked(objectOf({
  request_id: nonzeroId, target: targetGuard, owner_user_id: nonzeroId, policy_version: oneOf("manual-response-review-v1"),
  reason: manualReason, attempt: bounded(1, 4), held_units: bounded(1, Number.MAX_SAFE_INTEGER), requested_at: utc, expires_at: utc
}), value => instant(value.requested_at)! < instant(value.expires_at)! &&
  instant(value.expires_at)! - instant(value.requested_at)! <= 300_000_000n);
const statusGuard = checked(objectOf({
  receipt: receiptGuard, observed_at: utc, state: oneOf("requested", "checking", "finished", "ended"),
  outcome: nullable(oneOf("terminal_usage", "terminal_usage_missing", "pending", "binding_mismatch",
    "not_found", "transport_unavailable", "invalid_response", "local_deadline"))
}), value => (value.state === "finished") === (value.outcome !== null) &&
  instant(value.observed_at)! >= instant(value.receipt.requested_at)! &&
  (!["requested", "checking"].includes(value.state) || instant(value.observed_at)! < instant(value.receipt.expires_at)!));
export type ManualStatus = Decoded<typeof statusGuard>;
export function manualStatusEnvelope(request: ManualRequest, preview: ManualPreview) {
  return envelopeGuard(checked(statusGuard, value => value.receipt.request_id === request.request_id &&
    sameTarget(value.receipt.target, request.target) && value.receipt.owner_user_id === preview.owner_user_id &&
    value.receipt.reason === request.reason && value.receipt.attempt === preview.manual_requests + 1 &&
    value.receipt.held_units === preview.held_units), ADMINISTRATION_ERRORS);
}
export function manualRefusal(value: ManualPreview): string | null {
  if (!value.enabled) return "Manual cost checks are not enabled.";
  if (!value.slot_released) return "The execution still holds its slot.";
  if (!value.held_units) return "There is no held cost to verify.";
  if (!value.response_available) return "No saved response reference is available.";
  if (value.automatic_active) return "Automatic verification is still active.";
  if (value.pending_request) return "A manual check is already pending.";
  if (value.manual_requests >= 4) return "The four-check lifetime limit has been reached.";
  if (value.next_allowed_at && instant(value.observed_at)! < instant(value.next_allowed_at)!)
    return "The one-hour manual-check interval has not elapsed.";
  return null;
}
export const manualOutcomeLabels: Record<NonNullable<ManualStatus["outcome"]>, string> = {
  terminal_usage: "A terminal response with verified usage was observed. Read the fee records to confirm settlement.",
  terminal_usage_missing: "The terminal response did not establish usage. Cost uncertainty remains.",
  pending: "The provider response is still pending. Cost uncertainty remains.",
  binding_mismatch: "The response did not match the saved task. Cost uncertainty remains.",
  not_found: "The response was not found. This does not prove zero cost.",
  transport_unavailable: "The provider could not be reached. Cost uncertainty remains.",
  invalid_response: "The response could not be validated. Cost uncertainty remains.",
  local_deadline: "The check ended at its local deadline. Cost uncertainty remains."
};

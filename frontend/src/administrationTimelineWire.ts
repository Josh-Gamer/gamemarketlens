/** Exact timeline pages keep a frozen revision boundary across pagination. */
import { envelopeGuard, instant, utc, type Guard } from "./bffWire";
import { isIncidentSummary, nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { arrayOf, bool, bounded, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

const stage: Guard<string> = (value): value is string =>
  typeof value === "string" && value.length > 0 && value.length <= 64 && !/[\u0000-\u001f\u007f]/.test(value);
const base = { revision: bounded(1, Number.MAX_SAFE_INTEGER), occurred_at: utc, recorded_at: utc };
const operation = { operation_kind: oneOf("research", "translation", "strategy", "news"), operation_id: nonzeroId };
const productFields = {
  product_kind: oneOf("report", "translation", "strategy"),
  action: oneOf("reserve", "claim", "dispatch", "settle", "fence", "complete", "reconcile",
    "abandon", "expire", "late", "publish", "native_language"),
  closed: bool, complete_saved: bool, original_saved: bool, held_units: count, actual_units: count,
  unknown_stages: count, dispatched_stages: count
};
const legacyProductFacts = objectOf(productFields);
const productOutcomeFacts = checked(objectOf({
  ...productFields, reading_outcome: oneOf("outputs_received", "interrupted", "unknown")
}), value => value.closed && value.original_saved && !value.complete_saved &&
  (value.reading_outcome === "unknown" || value.unknown_stages === 0) &&
  (value.reading_outcome !== "outputs_received" || value.held_units === 0));
const productFacts: Guard<Decoded<typeof legacyProductFacts> | Decoded<typeof productOutcomeFacts>> =
  (value): value is Decoded<typeof legacyProductFacts> | Decoded<typeof productOutcomeFacts> =>
    legacyProductFacts(value) || productOutcomeFacts(value);
const productEvent = objectOf({
  ...base, event: oneOf("product_stopped", "product_updated"), facts: productFacts
});
const isolationEvent = objectOf({
  ...base, event: oneOf("execution_isolated", "remote_status_known"),
  facts: objectOf({ ...operation, held_at_isolation: count, isolated_at: utc, remote_status_known_at: nullable(utc) })
});
const recoveryEvent = checked(objectOf({
  ...base, event: oneOf("recovery_waiting", "recovery_leased", "recovery_provisioned", "recovery_settled", "recovery_snapshot"),
  facts: objectOf({
    ...operation, stage, state: oneOf("waiting", "leased", "provisioned", "settled"),
    attempts: bounded(0, 4), held_units: count, next_at: utc, deadline: utc,
    provisioned_units: count, settled_at: nullable(utc)
  })
}), value => value.event === "recovery_snapshot" || value.event === "recovery_" + value.facts.state);
const verificationEvent = objectOf({
  ...base, event: oneOf("verification_finished"),
  facts: objectOf({
    ...operation, stage, attempt: bounded(1, 4), issued_at: utc,
    outcome: oneOf("terminal_usage", "terminal_usage_missing", "pending", "binding_mismatch", "not_found",
      "transport_unavailable", "invalid_response", "local_deadline", "unverified")
  })
});
const settlementEvent = objectOf({
  ...base, event: oneOf("cost_settled"),
  facts: objectOf({ ...operation, stage, actual_units: count, released_units: count })
});
const followupEvent = objectOf({
  ...base, event: oneOf("followup_manual", "followup_overdue", "followup_assessed", "followup_settled", "followup_financial_exception"),
  facts: objectOf({
    case_id: nonzeroId, stage, assignee: nullable(nonzeroId),
    reason: nullable(oneOf("missing_response_id", "identity_conflict", "unknown_risk_bound", "check_interrupted",
      "usage_missing", "response_pending", "lookup_unavailable", "awaiting_receipt")),
    due_at: nullable(utc), escalated_at: nullable(utc), review_due_at: nullable(utc), final_due_at: nullable(utc),
    original_units: bounded(1, Number.MAX_SAFE_INTEGER)
  })
});
export type IncidentEvent = Decoded<typeof productEvent> | Decoded<typeof isolationEvent> |
  Decoded<typeof recoveryEvent> | Decoded<typeof verificationEvent> | Decoded<typeof settlementEvent> | Decoded<typeof followupEvent>;
const event: Guard<IncidentEvent> = (value): value is IncidentEvent =>
  productEvent(value) || isolationEvent(value) || recoveryEvent(value) || verificationEvent(value) || settlementEvent(value) || followupEvent(value);
export const isTimeline = checked(objectOf({
  observed_at: utc, incident: isIncidentSummary, after_revision: count,
  through_revision: bounded(1, Number.MAX_SAFE_INTEGER), events: arrayOf(event, 10, 1),
  next_after_revision: nullable(count)
}), value => {
  const end = Math.min(value.after_revision + 10, value.through_revision);
  return value.after_revision < value.through_revision && value.through_revision <= value.incident.revision &&
    value.events.length === end - value.after_revision &&
    value.events.every((item, index) => item.revision === value.after_revision + index + 1 &&
      instant(item.recorded_at)! <= instant(value.observed_at)!) &&
    value.next_after_revision === (end < value.through_revision ? end : null) &&
    instant(value.incident.last_recorded_at)! <= instant(value.observed_at)!;
});
export type IncidentTimeline = Decoded<typeof isTimeline>;
export function timelineEnvelope(incidentId: string, ownerId: string, after: number, through: number | null) {
  return envelopeGuard(checked(isTimeline, value => value.incident.incident_id === incidentId &&
    value.incident.owner_user_id === ownerId && value.after_revision === after &&
    (through === null || value.through_revision === through)), ADMINISTRATION_ERRORS);
}

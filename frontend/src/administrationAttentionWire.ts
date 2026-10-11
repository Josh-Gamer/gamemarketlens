import { envelopeGuard, instant, utc } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { bool, bounded, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

export const isIncidentAttention = checked(objectOf({
  incident_id: nonzeroId, owner_user_id: nonzeroId, revision: bounded(1, Number.MAX_SAFE_INTEGER),
  observed_at: utc, cost_state: oneOf("pending_cost", "records_missing", "no_pending_cost"),
  pending_since: nullable(utc), recent_incidents: count, attention_mask: bounded(0, 3),
  acknowledged_revision: count, acknowledged_mask: bounded(0, 3), unread: bool
}), value => {
  const pending = value.pending_since === null ? null : instant(value.pending_since)!;
  const observed = instant(value.observed_at)!;
  const mask = Number(pending !== null && observed - pending >= 86_400_000_000n) + 2 * Number(value.recent_incidents >= 3);
  return (value.cost_state === "no_pending_cost") === (pending === null) &&
    (pending === null || pending <= observed) && value.attention_mask === mask &&
    value.acknowledged_revision <= value.revision &&
    value.unread === (value.revision > value.acknowledged_revision || Boolean(mask & ~value.acknowledged_mask));
});
export type IncidentAttention = Decoded<typeof isIncidentAttention>;
export function attentionEnvelope(incidentId: string, ownerId: string) {
  return envelopeGuard(checked(isIncidentAttention, value =>
    value.incident_id === incidentId && value.owner_user_id === ownerId), ADMINISTRATION_ERRORS);
}
export function acknowledgementEnvelope(incidentId: string, revision: number, mask: number) {
  return envelopeGuard(checked(objectOf({
    incident_id: nonzeroId, acknowledged_revision: bounded(1, Number.MAX_SAFE_INTEGER),
    acknowledged_mask: bounded(0, 3)
  }), value => value.incident_id === incidentId &&
    value.acknowledged_revision >= revision && (value.acknowledged_mask & mask) === mask), ADMINISTRATION_ERRORS);
}

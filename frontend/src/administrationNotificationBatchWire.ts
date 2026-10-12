/** Receipt validation binds a read operation to the exact captured snapshot. */
import { envelopeGuard, instant, utc } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { bounded, checked, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";
import type { ObservedNotification } from "./administrationNotificationWire";

export interface NotificationBatchRequest {
  request_id: string; scope: "page" | "all"; items: ObservedNotification[];
}
const snapshot = checked(objectOf({
  snapshot_id: nonzeroId, scope: oneOf("page", "all"), observed_at: utc, expires_at: utc,
  item_count: bounded(0, 5000)
}), value => instant(value.expires_at)! - instant(value.observed_at)! === 300_000_000n &&
  (value.scope !== "page" || value.item_count >= 1 && value.item_count <= 10));
const receipt = objectOf({
  snapshot_id: nonzeroId, request_id: nonzeroId, acknowledged_at: utc, acknowledged_count: bounded(0, 5000)
});
export const isNotificationBatchStatus = checked(objectOf({
  snapshot, observed_at: utc, state: oneOf("ready", "expired", "applied"), receipt: nullable(receipt)
}), value => {
  const captured = instant(value.snapshot.observed_at)!, expires = instant(value.snapshot.expires_at)!;
  const observed = instant(value.observed_at)!;
  if (observed < captured) return false;
  if (!value.receipt) return value.state === (observed >= expires ? "expired" : "ready");
  const applied = instant(value.receipt.acknowledged_at)!;
  return value.state === "applied" && value.receipt.snapshot_id === value.snapshot.snapshot_id &&
    value.receipt.acknowledged_count === value.snapshot.item_count &&
    applied >= captured && applied < expires && applied <= observed;
});
export type NotificationBatchStatus = Decoded<typeof isNotificationBatchStatus>;
export function batchStatusEnvelope(request: NotificationBatchRequest, applyId?: string) {
  return envelopeGuard(checked(isNotificationBatchStatus, value =>
    value.snapshot.snapshot_id === request.request_id && value.snapshot.scope === request.scope &&
    (request.scope !== "page" || value.snapshot.item_count === request.items.length) &&
    (!value.receipt || applyId !== undefined && value.receipt.request_id === applyId)), ADMINISTRATION_ERRORS);
}
export function batchApplyEnvelope(request: NotificationBatchRequest, applyId: string) {
  return envelopeGuard(checked(isNotificationBatchStatus, value => value.state === "applied" &&
    value.snapshot.snapshot_id === request.request_id && value.snapshot.scope === request.scope &&
    (request.scope !== "page" || value.snapshot.item_count === request.items.length) &&
    value.receipt?.request_id === applyId), ADMINISTRATION_ERRORS);
}

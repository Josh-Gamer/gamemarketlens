/** Meaningful notifications are separate from the full journal and outstanding work. */
import { envelopeGuard, instant, utc } from "./bffWire";
import { incidentPageGuard, nonzeroId, type IncidentCursor } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS, isAdministrationAttentionSummary } from "./administrationWire";
import { arrayOf, bool, bounded, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

const observationFields = {
  incident_id: nonzeroId, revision: bounded(1, Number.MAX_SAFE_INTEGER), notification_revision: count,
  notification_kind: nullable(oneOf("fault", "risk", "outcome")), attention_mask: bounded(0, 3)
};
export const isObservedNotification = checked(objectOf(observationFields), value =>
  value.notification_revision <= value.revision &&
  (value.notification_revision === 0) === (value.notification_kind === null));
export type ObservedNotification = Decoded<typeof isObservedNotification>;
export const isNotificationState = checked(objectOf({
  ...observationFields, acknowledged_revision: count, acknowledged_mask: bounded(0, 3), unread: bool,
  owner_user_id: nonzeroId, cost_state: oneOf("pending_cost", "records_missing", "no_pending_cost"),
  pending_since: nullable(utc), recent_incidents: count, work_state: oneOf("monitoring", "review", "none")
}), value => {
  const expected = value.cost_state === "records_missing" ? "review" : value.cost_state === "no_pending_cost"
    ? "none" : value.attention_mask & 1 ? "review" : "monitoring";
  return value.notification_revision <= value.revision &&
    (value.notification_revision === 0) === (value.notification_kind === null) &&
    value.acknowledged_revision <= value.revision &&
    value.unread === (value.notification_revision > value.acknowledged_revision ||
      Boolean(value.attention_mask & ~value.acknowledged_mask)) &&
    (value.cost_state === "no_pending_cost") === (value.pending_since === null) && value.work_state === expected;
});
export type NotificationState = Decoded<typeof isNotificationState>;
function clockMatches(value: NotificationState, observed: string): boolean {
  const pending = value.pending_since === null ? null : instant(value.pending_since)!;
  const now = instant(observed)!;
  return (pending === null || pending <= now) && value.attention_mask ===
    Number(pending !== null && now - pending >= 86_400_000_000n) + 2 * Number(value.recent_incidents >= 3);
}
export function notificationPageGuard(after: IncidentCursor | null = null) {
  return checked(objectOf({ page: incidentPageGuard(after), states: arrayOf(isNotificationState, 10),
    summary: isAdministrationAttentionSummary }), value =>
    instant(value.page.observed_at) === instant(value.summary.observed_at) &&
    value.states.length === value.page.items.length &&
    (!value.states.some(state => state.unread) || value.summary.has_unread) &&
    value.states.every((state, index) => {
      const item = value.page.items[index];
      return state.incident_id === item.incident_id && state.owner_user_id === item.owner_user_id &&
        state.revision === item.revision && state.acknowledged_revision === item.acknowledged_revision &&
        clockMatches(state, value.page.observed_at);
    }));
}
export type NotificationPage = Decoded<ReturnType<typeof notificationPageGuard>>;
export const notificationPageEnvelope = (after: IncidentCursor | null = null) =>
  envelopeGuard(notificationPageGuard(after), ADMINISTRATION_ERRORS);
export function notificationObservationGuard(incidentId: string, ownerId: string) {
  return checked(objectOf({ observed_at: utc, state: isNotificationState }), value =>
    value.state.incident_id === incidentId && value.state.owner_user_id === ownerId &&
    clockMatches(value.state, value.observed_at));
}
export function observedNotification(value: NotificationState): ObservedNotification {
  return { incident_id: value.incident_id, revision: value.revision, notification_revision: value.notification_revision,
    notification_kind: value.notification_kind, attention_mask: value.attention_mask };
}
export const notificationLabel = (value: NotificationState) => value.attention_mask & ~value.acknowledged_mask
  ? "Risk escalation" : value.notification_kind === "fault" ? "New fault"
    : value.notification_kind === "risk" ? "Risk escalation" : "Important result";
export const workLabel = (value: NotificationState) => value.work_state === "review" ? "Review needed"
  : value.work_state === "monitoring" ? "Still being monitored" : "No pending cost work";

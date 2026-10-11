/** Closed owner-only notification projections. A notice is not a capacity grant. */
import { envelopeGuard, instant, utc, type Guard } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { allowanceValues, policyVersion } from "./administrationAdmissionWire";
import { allowanceReason } from "./administrationAllowanceWire";
import { arrayOf, bounded, checked, count, nullable, objectOf, type Decoded } from "./administrationSnapshotWire";
const ERRORS = ["authentication_required", "access_denied", "service_unavailable", "invalid_request", "not_found"] as const;
const day: Guard<string> = (value): value is string => typeof value === "string" &&
  /^\d{4}-\d{2}-\d{2}$/.test(value) && utc(value + "T00:00:00Z");
const cursorGuard = objectOf({ created_at: utc, notification_id: nonzeroId });
export type AllowanceNoticeCursor = Decoded<typeof cursorGuard>;
const noticeGuard = checked(objectOf({
  notification_id: nonzeroId, created_at: utc, acknowledged_at: nullable(utc), day, policy_version: policyVersion,
  previous: allowanceValues, proposed: allowanceValues, expires_at: utc, revision: bounded(1, 2_147_483_647), reason: allowanceReason
}), value => value.day === value.created_at.slice(0, 10) &&
  instant(value.expires_at)! - instant(value.day + "T00:00:00Z")! === 86_400_000_000n &&
  (value.acknowledged_at === null || instant(value.acknowledged_at)! >= instant(value.created_at)!) &&
  (value.previous.successful_reports !== value.proposed.successful_reports || value.previous.paid_attempts !== value.proposed.paid_attempts ||
    value.previous.risk_units !== value.proposed.risk_units));
export type AllowanceNotice = Decoded<typeof noticeGuard>;
const pageGuard = objectOf({ observed_at: utc, unread_count: count, items: arrayOf(noticeGuard, 50), next_cursor: nullable(cursorGuard) });
export type AllowanceNotices = Decoded<typeof pageGuard>;
function before(a: AllowanceNoticeCursor, b: AllowanceNoticeCursor) {
  const left = instant(a.created_at)!, right = instant(b.created_at)!;
  return left < right || left === right && a.notification_id < b.notification_id;
}
export const allowanceNoticesEnvelope = (cursor: AllowanceNoticeCursor | null) => envelopeGuard(checked(pageGuard, page => {
  if (page.unread_count < page.items.filter(item => item.acknowledged_at === null).length ||
      new Set(page.items.map(item => item.notification_id)).size !== page.items.length) return false;
  if (page.items.some((item, index) => instant(item.created_at)! > instant(page.observed_at)! ||
      item.acknowledged_at !== null && instant(item.acknowledged_at)! > instant(page.observed_at)! ||
      index > 0 && !before(item, page.items[index - 1]) || cursor !== null && !before(item, cursor))) return false;
  const last = page.items.at(-1);
  return page.next_cursor === null || page.items.length === 50 && last !== undefined &&
    page.next_cursor.notification_id === last.notification_id && instant(page.next_cursor.created_at) === instant(last.created_at);
}), ERRORS);
export const allowanceNoticeAcknowledgement = (notice: AllowanceNotice) => envelopeGuard(checked(objectOf({
  notification_id: nonzeroId, acknowledged_at: utc
}), value => value.notification_id === notice.notification_id && instant(value.acknowledged_at)! >= instant(notice.created_at)!), ERRORS);

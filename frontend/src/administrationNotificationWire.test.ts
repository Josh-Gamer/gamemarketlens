import { describe, expect, it } from "vitest";
import { adminIncident, ADMIN_NOW, ADMIN_OPERATION, ADMIN_OWNER } from "./test/administrationFixtures";
import { notificationPageGuard, notificationObservationGuard, type NotificationPage } from "./administrationNotificationWire";
import { batchStatusEnvelope, isNotificationBatchStatus, type NotificationBatchStatus } from "./administrationNotificationBatchWire";

function page(): NotificationPage {
  return { page: { observed_at: ADMIN_NOW, items: [adminIncident], next_cursor: null },
    states: [{ incident_id: adminIncident.incident_id, owner_user_id: ADMIN_OWNER,
      revision: 1, notification_revision: 1, notification_kind: "fault", attention_mask: 1,
      acknowledged_revision: 0, acknowledged_mask: 0, unread: true, cost_state: "pending_cost",
      pending_since: "2026-10-09T01:00:00Z", recent_incidents: 1, work_state: "review" }],
    summary: { observed_at: ADMIN_NOW, has_unread: true } };
}
function status(): NotificationBatchStatus {
  return { snapshot: { snapshot_id: ADMIN_OPERATION, scope: "page", observed_at: ADMIN_NOW,
    expires_at: "2026-10-11T01:05:00Z", item_count: 1 }, observed_at: ADMIN_NOW, state: "ready", receipt: null };
}
describe("notification read boundaries", () => {
  it("accepts a matching page and refuses mismatched ownership, clocks, revisions and risk", () => {
    expect(notificationPageGuard()(page())).toBe(true);
    const cases: Array<(value: NotificationPage) => void> = [
      value => { value.states[0].owner_user_id = ADMIN_OPERATION; },
      value => { value.states[0].incident_id = ADMIN_OPERATION; },
      value => { value.states[0].revision = 2; },
      value => { value.states[0].notification_revision = 2; },
      value => { value.states[0].unread = false; },
      value => { value.states[0].pending_since = "2026-10-12T01:00:00Z"; },
      value => { value.states[0].attention_mask = 0; value.states[0].work_state = "monitoring"; },
      value => { value.states[0].recent_incidents = 3; },
      value => { value.states[0].work_state = "none"; },
      value => { value.summary.observed_at = "2026-10-11T01:00:01Z"; },
      value => { value.summary.has_unread = false; },
      value => { value.states = []; }
    ];
    for (const change of cases) { const value = page(); change(value); expect(notificationPageGuard()(value)).toBe(false); }
    const observation = { state: page().states[0], observed_at: ADMIN_NOW };
    expect(notificationObservationGuard(adminIncident.incident_id, ADMIN_OWNER)(observation)).toBe(true);
    expect(notificationObservationGuard(adminIncident.incident_id, ADMIN_OPERATION)(observation)).toBe(false);
  });
  it("keeps stable cursor and exact projection shape requirements", () => {
    const value = page();
    expect(notificationPageGuard()({ ...value, actor_id: ADMIN_OWNER })).toBe(false);
    expect(notificationPageGuard()({ ...value, states: [...value.states, ...value.states] })).toBe(false);
    expect(notificationPageGuard({ first_recorded_at: adminIncident.first_recorded_at,
      incident_id: adminIncident.incident_id })(value)).toBe(false);
  });
  it("requires a five-minute capture and a receipt bound to both requests", () => {
    const request = { request_id: ADMIN_OPERATION, scope: "page" as const, items: [page().states[0]] };
    const envelope = (data: NotificationBatchStatus) => ({ data, warnings: [], errors: [] });
    expect(batchStatusEnvelope(request)(envelope(status()))).toBe(true);
    expect(batchStatusEnvelope({ ...request, request_id: ADMIN_OWNER })(envelope(status()))).toBe(false);
    expect(batchStatusEnvelope({ ...request, scope: "all" })(envelope(status()))).toBe(false);
    const applied = status();
    applied.state = "applied";
    applied.receipt = { snapshot_id: ADMIN_OPERATION, request_id: ADMIN_OWNER,
      acknowledged_at: ADMIN_NOW, acknowledged_count: 1 };
    expect(batchStatusEnvelope(request, ADMIN_OWNER)(envelope(applied))).toBe(true);
    expect(batchStatusEnvelope(request, ADMIN_OPERATION)(envelope(applied))).toBe(false);
    expect(batchStatusEnvelope(request)(envelope(applied))).toBe(false);
    applied.receipt.acknowledged_count = 0;
    expect(isNotificationBatchStatus(applied)).toBe(false);
    const wrongLifetime = status();
    wrongLifetime.snapshot.expires_at = "2026-10-11T01:05:01Z";
    expect(isNotificationBatchStatus(wrongLifetime)).toBe(false);
  });
  it("refuses expiry boundary writes but accepts a late read of an earlier committed receipt", () => {
    const value = status();
    value.observed_at = value.snapshot.expires_at;
    expect(isNotificationBatchStatus(value)).toBe(false);
    value.state = "expired";
    expect(isNotificationBatchStatus(value)).toBe(true);
    value.state = "applied";
    value.receipt = { snapshot_id: ADMIN_OPERATION, request_id: ADMIN_OWNER,
      acknowledged_at: value.snapshot.expires_at, acknowledged_count: 1 };
    expect(isNotificationBatchStatus(value)).toBe(false);
    value.receipt.acknowledged_at = "2026-10-11T01:04:59Z";
    expect(isNotificationBatchStatus(value)).toBe(true);
  });
});

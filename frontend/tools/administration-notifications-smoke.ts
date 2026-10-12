// Synthetic notification state only; this fixture cannot reach production.
import type { BffOperation } from "../src/bffTransport";
import type { NotificationState, ObservedNotification } from "../src/administrationNotificationWire";
import type { NotificationBatchRequest, NotificationBatchStatus } from "../src/administrationNotificationBatchWire";
import { ADMIN_NOW, adminIncident, adminAttention } from "../src/test/administrationFixtures";

const { observed_at: _observed, ...attention } = adminAttention;
const initial: NotificationState = { ...attention, notification_revision: 1, notification_kind: "fault", work_state: "review" };
export const notificationFixture = {
  enabled: new URLSearchParams(location.search).get("notifications") === "1",
  seconds: 0, state: initial, latest: adminIncident.latest_event,
  snapshots: new Map<string, { request: NotificationBatchRequest; captured: ObservedNotification; status: NotificationBatchStatus }>()
};
export const notificationClock = () => new Date(Date.parse(ADMIN_NOW) + notificationFixture.seconds * 1000).toISOString();
export function notificationUpdate(kind: "progress" | "outcome" | "expire") {
  notificationFixture.seconds += kind === "expire" ? 301 : 1;
  if (kind === "expire") return;
  const state = notificationFixture.state;
  state.revision++;
  if (kind === "outcome") {
    state.notification_revision = state.revision; state.notification_kind = "outcome"; state.unread = true;
    notificationFixture.latest = "cost_settled";
  } else notificationFixture.latest = "recovery_leased";
}
export function notificationData(operation: BffOperation, body: unknown): unknown {
  const fixture = notificationFixture, state = fixture.state, now = notificationClock();
  if (operation === "administrationSummary") return { observed_at: now, has_unread: state.unread };
  if (operation === "administrationNotifications") return {
    page: { observed_at: now, items: [{ ...adminIncident, revision: state.revision,
      acknowledged_revision: state.acknowledged_revision, latest_event: fixture.latest }], next_cursor: null },
    states: [structuredClone(state)], summary: { observed_at: now, has_unread: state.unread }
  };
  if (operation === "administrationNotificationPrepare") {
    const request = body as NotificationBatchRequest;
    if (!fixture.snapshots.has(request.request_id)) {
      const captured = request.scope === "page" ? request.items[0] : structuredClone(state);
      fixture.snapshots.set(request.request_id, { request, captured,
        status: { observed_at: now, state: "ready", receipt: null, snapshot: {
          snapshot_id: request.request_id, scope: request.scope, observed_at: now,
          expires_at: new Date(Date.parse(now) + 300000).toISOString(),
          item_count: request.scope === "page" ? request.items.length : Number(state.unread)
        } } });
    }
    return structuredClone(fixture.snapshots.get(request.request_id)!.status);
  }
  if (operation === "administrationNotificationStatus" || operation === "administrationNotificationApply") {
    const packet = body as { snapshot_id: string; request_id?: string };
    const entry = fixture.snapshots.get(packet.snapshot_id);
    if (!entry) throw new Error("Synthetic snapshot missing");
    if (operation === "administrationNotificationApply" && !entry.status.receipt) {
      if (Date.parse(now) >= Date.parse(entry.status.snapshot.expires_at)) throw new Error("Synthetic expired selection");
      state.acknowledged_revision = Math.max(state.acknowledged_revision, entry.captured.revision);
      state.acknowledged_mask |= entry.captured.attention_mask;
      state.unread = state.notification_revision > state.acknowledged_revision ||
        Boolean(state.attention_mask & ~state.acknowledged_mask);
      entry.status.receipt = { snapshot_id: packet.snapshot_id, request_id: packet.request_id!,
        acknowledged_at: now, acknowledged_count: entry.status.snapshot.item_count };
      fixture.seconds++;
    }
    entry.status.observed_at = notificationClock();
    entry.status.state = entry.status.receipt ? "applied" :
      Date.parse(entry.status.observed_at) >= Date.parse(entry.status.snapshot.expires_at) ? "expired" : "ready";
    return structuredClone(entry.status);
  }
  return undefined;
}

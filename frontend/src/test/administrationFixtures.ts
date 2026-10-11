/** Synthetic metadata only: no report prose, provider output or credentials. */
import type { OperationState } from "../administrationOperationWire";
import type { AdmissionState } from "../administrationAdmissionWire";
import type { IncidentAttention } from "../administrationAttentionWire";
import type { IncidentSummary } from "../administrationIncidentWire";
import type { IncidentTimeline } from "../administrationTimelineWire";

export const ADMIN_INCIDENT = "00000000-0000-0000-0000-000000000011";
export const ADMIN_OWNER = "00000000-0000-0000-0000-000000000021";
export const ADMIN_OPERATION = "00000000-0000-0000-0000-000000000031";
export const ADMIN_NOW = "2026-10-11T01:00:00Z";
export const adminSession = {
  authenticated: true, session: {
    session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-10-11T00:00:00Z", last_seen_at: ADMIN_NOW,
    idle_expires_at: "2026-10-11T02:00:00Z", absolute_expires_at: "2026-10-11T04:00:00Z"
  }, csrf_token: "c1.test." + "a".repeat(43)
};
export const adminIncident: IncidentSummary = {
  incident_id: ADMIN_INCIDENT, owner_user_id: ADMIN_OWNER, scope: "translation", subject_id: ADMIN_OPERATION,
  revision: 1, acknowledged_revision: 0, first_recorded_at: "2026-10-09T01:00:00Z",
  last_recorded_at: "2026-10-09T01:00:00Z", latest_event: "execution_isolated"
};
export const adminAttention: IncidentAttention = {
  incident_id: ADMIN_INCIDENT, owner_user_id: ADMIN_OWNER, revision: 1, observed_at: ADMIN_NOW,
  cost_state: "pending_cost", pending_since: "2026-10-09T01:00:00Z", recent_incidents: 3,
  attention_mask: 3, acknowledged_revision: 0, acknowledged_mask: 0, unread: true
};
export const adminOperation: OperationState = {
  incident_id: ADMIN_INCIDENT, owner_user_id: ADMIN_OWNER, observed_at: ADMIN_NOW, basis: "current_operation_records",
  operations: [{ operation_kind: "translation", operation_id: ADMIN_OPERATION,
    ledger: { slot_released: true, stages: [{ stage: "translation", state: "uncertain",
      reserved_units: 287_076_000, actual_units: null, held_units: 287_076_000 }] },
    queue: { state: "finished", created_at: "2026-10-09T00:50:00Z", deadline: "2026-10-09T01:00:00Z",
      finished_at: "2026-10-09T01:00:00Z" },
    remote: [{ stage: "translation", status: "unknown", created_at: "2026-10-09T00:50:00Z", updated_at: "2026-10-09T01:00:00Z" }],
    isolation: { held_at_isolation: 287_076_000, isolated_at: "2026-10-09T01:00:00Z", remote_status_known_at: null }
  }]
};
export const adminAdmission: AdmissionState = {
  incident_id: ADMIN_INCIDENT, owner_user_id: ADMIN_OWNER, observed_at: ADMIN_NOW,
  basis: "current_admission_records", dispatch_authorized: false, account_active: true, long_term_exempt: true,
  owner_budget: { eligible: true, limit_units: null, spent_units: 1_000_000, held_units: 287_076_000, active: 0, max_active: 1 },
  platform_budget: { enabled: true, limit_units: 10_000_000_000, spent_units: 1_000_000, held_units: 287_076_000, active: 0, max_active: 2 },
  risk: { enabled: true, max_active: 2, max_unresolved: 3, max_held_units: 2_000_000_000, recent_unresolved: 1 },
  queue: { waiting: 0, ready: 0, running: 0, recovering: 0 },
  daily: { window: { day: "2026-10-11", starts_at: "2026-10-11T00:00:00Z", resets_at: "2026-10-12T00:00:00Z" },
    policy: null, usage: null, allowance: null },
  cooldown: { short_isolation_until: null, personal_until: null, personal_basis: "legacy_operation_isolations" }
};
export const adminTimeline: IncidentTimeline = {
  observed_at: ADMIN_NOW, incident: adminIncident, after_revision: 0, through_revision: 1,
  events: [{ revision: 1, event: "execution_isolated", occurred_at: "2026-10-09T01:00:00Z",
    recorded_at: "2026-10-09T01:00:00Z", facts: { operation_kind: "translation", operation_id: ADMIN_OPERATION,
      held_at_isolation: 287_076_000, isolated_at: "2026-10-09T01:00:00Z", remote_status_known_at: null } }],
  next_after_revision: null
};
export function adminJson(data: unknown, status = 200, code?: string) {
  return new Response(JSON.stringify({ data, warnings: [], errors: code ? [{ code }] : [] }),
    { status, headers: { "Content-Type": "application/json" } });
}

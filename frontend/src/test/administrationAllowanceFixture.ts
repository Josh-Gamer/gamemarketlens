/** Synthetic allowance and receipt data for offline checks only. */
import { ADMIN_NOW, ADMIN_OWNER, adminAdmission } from "./administrationFixtures";
import type { AllowancePreview, AllowanceState, AllowanceSubmission } from "../administrationAllowanceWire";
export const adminAllowance: AllowanceState = {
  target_user_id: ADMIN_OWNER, day: "2026-10-11",
  policy: { version: "public-five-stage-2026-10-10-v1", timezone: "UTC",
    successful_reports: 5, paid_attempts: 8, risk_units: 10_000_000_000 },
  usage: { owner_user_id: ADMIN_OWNER, window: adminAdmission.daily.window,
    successful_reports: 1, reserved_reports: 1, paid_attempts: 2, reserved_attempts: 1,
    spent_units: 1_000_000, held_units: 287_076_000 },
  current: { successful_reports: 5, paid_attempts: 8, risk_units: 10_000_000_000 },
  revision: 0, exempt: false, observed_at: ADMIN_NOW, snapshot_sha256: "a".repeat(64)
};
export function adminAllowanceReceipt(submission: AllowanceSubmission): AllowancePreview {
  const { change, state } = submission;
  return {
    request_id: change.request_id, target_user_id: state.target_user_id, day: state.day,
    policy_version: state.policy.version, previous: state.current, proposed: change.values,
    committed: { successful_reports: 2, paid_attempts: 3, risk_units: 288_076_000 },
    remaining: { successful_reports: change.values.successful_reports - 2,
      paid_attempts: change.values.paid_attempts - 3, risk_units: change.values.risk_units - 288_076_000 },
    expires_at: state.usage.window.resets_at, next_revision: state.revision + 1, reason: change.reason
  };
}

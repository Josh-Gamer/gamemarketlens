/** Bound day snapshots and exact server receipts for allowance changes. */
import { envelopeGuard, instant, utc, type Guard } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { allowanceValues, dailyPolicy, dailyUsage, policyVersion } from "./administrationAdmissionWire";
import { bool, bounded, checked, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

const day: Guard<string> = (value): value is string => typeof value === "string" &&
  /^\d{4}-\d{2}-\d{2}$/.test(value) && utc(value + "T00:00:00Z");
const digest: Guard<string> = (value): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
export const allowanceReason = oneOf("service_incident", "support_correction", "approved_supplement", "revoke_supplement");
export type AllowanceReason = Decoded<typeof allowanceReason>;
export const allowanceReasonLabels: Record<AllowanceReason, string> = {
  service_incident: "Service incident", support_correction: "Support correction",
  approved_supplement: "Approved supplement", revoke_supplement: "Revoke supplement"
};
export type AllowanceValues = Decoded<typeof allowanceValues>;
export const isAllowanceState = checked(objectOf({
  target_user_id: nonzeroId, day, policy: dailyPolicy, usage: dailyUsage, current: allowanceValues,
  revision: bounded(0, 2_147_483_647), exempt: bool, observed_at: utc, snapshot_sha256: digest
}), value => value.target_user_id === value.usage.owner_user_id && value.day === value.usage.window.day &&
  value.day === value.observed_at.slice(0, 10));
export type AllowanceState = Decoded<typeof isAllowanceState>;
export function allowanceEnvelope(ownerId: string) {
  return envelopeGuard(checked(isAllowanceState, value => value.target_user_id === ownerId), ADMINISTRATION_ERRORS);
}
const fields = ["successful_reports", "paid_attempts", "risk_units"] as const;
const equal = (a: AllowanceValues, b: AllowanceValues) => fields.every(key => a[key] === b[key]);
export const isAllowancePreview = checked(objectOf({
  request_id: nonzeroId, target_user_id: nonzeroId, day, policy_version: policyVersion,
  previous: allowanceValues, proposed: allowanceValues, committed: allowanceValues, remaining: allowanceValues,
  expires_at: utc, next_revision: bounded(1, 2_147_483_647), reason: allowanceReason
}), value => !equal(value.previous, value.proposed) &&
  instant(value.expires_at)! - instant(value.day + "T00:00:00Z")! === 86_400_000_000n &&
  fields.every(key => BigInt(value.proposed[key]) === BigInt(value.committed[key]) + BigInt(value.remaining[key])));
export type AllowancePreview = Decoded<typeof isAllowancePreview>;
export type AllowanceSubmission = {
  state: AllowanceState;
  change: { request_id: string; target_user_id: string; day: string; policy_version: string;
    expected_revision: number; expected_usage: AllowanceState["usage"]; values: AllowanceValues; reason: AllowanceReason };
};
export function allowanceSubmission(state: AllowanceState, values: AllowanceValues, reason: AllowanceReason): AllowanceSubmission {
  return { state, change: { request_id: crypto.randomUUID(), target_user_id: state.target_user_id, day: state.day,
    policy_version: state.policy.version, expected_revision: state.revision, expected_usage: state.usage, values, reason } };
}
export function allowanceReceiptEnvelope(proposal: AllowanceSubmission) {
  const { state, change } = proposal, usage = state.usage;
  return envelopeGuard(checked(isAllowancePreview, value =>
    value.request_id === change.request_id && value.target_user_id === change.target_user_id &&
    value.day === change.day && value.policy_version === change.policy_version && value.reason === change.reason &&
    value.next_revision === state.revision + 1 && equal(value.previous, state.current) &&
    equal(value.proposed, change.values) && value.expires_at === usage.window.resets_at &&
    BigInt(value.committed.successful_reports) === BigInt(usage.successful_reports) + BigInt(usage.reserved_reports) &&
    BigInt(value.committed.paid_attempts) === BigInt(usage.paid_attempts) + BigInt(usage.reserved_attempts) &&
    BigInt(value.committed.risk_units) === committedAllowanceRisk(usage)), ADMINISTRATION_ERRORS);
}
export function committedAllowanceRisk(usage: AllowanceState["usage"]): bigint {
  return BigInt(usage.spent_units) + BigInt(usage.held_units) + BigInt(usage.assessed_units ?? 0);
}
/** Avoid floating-point rounding when accepting up to nine USD decimal places. */
export function parseAllowanceUsd(text: string): number | null {
  if (!/^(0|[1-9]\d{0,6})(?:\.\d{1,9})?$/.test(text)) return null;
  const [whole, fraction = ""] = text.split(".");
  const value = BigInt(whole) * 1_000_000_000n + BigInt(fraction.padEnd(9, "0"));
  return value <= 9_000_000_000_000_000n ? Number(value) : null;
}
export function allowanceUsd(value: number): string {
  const units = BigInt(value), fraction = (units % 1_000_000_000n).toString().padStart(9, "0").replace(/0+$/, "");
  return (units / 1_000_000_000n).toString() + (fraction ? "." + fraction : "");
}

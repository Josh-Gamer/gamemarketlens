/** Admission is an observation, never permission to start work. */
import { envelopeGuard, instant, utc, type Guard } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { bool, bounded, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

export const policyVersion: Guard<string> = (value): value is string =>
  typeof value === "string" && /^[a-z0-9][a-z0-9_.-]{0,63}$/.test(value);
export const allowanceValues = objectOf({
  successful_reports: bounded(0, 1_000_000), paid_attempts: bounded(0, 1_000_000), risk_units: bounded(0, 9_000_000_000_000_000)
});
export const dailyPolicy = objectOf({
  version: policyVersion, timezone: oneOf("UTC"),
  successful_reports: bounded(0, 1_000_000), paid_attempts: bounded(0, 1_000_000), risk_units: bounded(0, 9_000_000_000_000_000)
});
const day: Guard<string> = (value): value is string => typeof value === "string" &&
  /^\d{4}-\d{2}-\d{2}$/.test(value) && utc(value + "T00:00:00Z");
export const dailyWindow = checked(objectOf({ day, starts_at: utc, resets_at: utc }), value =>
  instant(value.starts_at) === instant(value.day + "T00:00:00Z") &&
  instant(value.resets_at)! - instant(value.starts_at)! === 86_400_000_000n);
export const dailyUsage = objectOf({
  owner_user_id: nonzeroId, window: dailyWindow, successful_reports: count, reserved_reports: count,
  paid_attempts: count, reserved_attempts: count, spent_units: count, held_units: count
});
const budgetFields = {
  limit_units: nullable(count), spent_units: count, held_units: count,
  active: bounded(0, 16), max_active: bounded(1, 16)
};
function budgetConsistent(value: Decoded<ReturnType<typeof objectOf<typeof budgetFields>>>): boolean {
  return value.active <= value.max_active &&
    (value.limit_units === null || BigInt(value.spent_units) + BigInt(value.held_units) <= BigInt(value.limit_units));
}
const ownerBudget = checked(objectOf({
  ...budgetFields, max_active: bounded(1, 4), eligible: bool
}), budgetConsistent);
const platformBudget = checked(objectOf({ ...budgetFields, enabled: bool }), budgetConsistent);
const risk = checked(objectOf({
  enabled: bool, max_active: bounded(1, 3), max_unresolved: bounded(1, 12),
  max_held_units: bounded(1, Number.MAX_SAFE_INTEGER), recent_unresolved: count
}), value => value.max_unresolved >= value.max_active);
const daily = checked(objectOf({
  window: dailyWindow, policy: nullable(dailyPolicy), usage: nullable(dailyUsage),
  allowance: nullable(objectOf({ revision: bounded(1, 2_147_483_647), values: allowanceValues }))
}), value => (value.policy !== null || value.allowance === null) &&
  (value.usage === null || value.usage.window.day === value.window.day));
export const isAdmissionState = checked(objectOf({
  incident_id: nonzeroId, owner_user_id: nonzeroId, observed_at: utc,
  basis: oneOf("current_admission_records"), dispatch_authorized: oneOf(false),
  account_active: bool, long_term_exempt: bool,
  owner_budget: nullable(ownerBudget), platform_budget: nullable(platformBudget), risk: nullable(risk),
  queue: objectOf({ waiting: count, ready: count, running: count, recovering: count }),
  daily,
  cooldown: objectOf({
    short_isolation_until: nullable(utc), personal_until: nullable(utc),
    personal_basis: oneOf("legacy_operation_isolations", "public_product_failures")
  })
}), value => {
  const observed = instant(value.observed_at)!;
  return value.daily.window.day === value.observed_at.slice(0, 10) &&
    (value.daily.usage === null || value.daily.usage.owner_user_id === value.owner_user_id) &&
    (!value.long_term_exempt || value.cooldown.personal_until === null) &&
    (value.daily.policy?.version === "public-five-stage-2026-10-10-v1") ===
      (value.cooldown.personal_basis === "public_product_failures") &&
    ([ [value.cooldown.short_isolation_until, 60_000_000n],
      [value.cooldown.personal_until, 10_800_000_000n] ] as const).every(([until, bound]) =>
      until === null || observed < instant(until)! && instant(until)! <= observed + bound);
});
export type AdmissionState = Decoded<typeof isAdmissionState>;
export function admissionEnvelope(incidentId: string, ownerId: string) {
  return envelopeGuard(checked(isAdmissionState, value =>
    value.incident_id === incidentId && value.owner_user_id === ownerId), ADMINISTRATION_ERRORS);
}

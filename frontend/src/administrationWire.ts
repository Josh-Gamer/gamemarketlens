/** Closed administration entry projections. No identity or email grants authority. */
import { envelopeGuard, instant, keys, record, utc, type Guard } from "./bffWire";

export const ADMINISTRATION_ERRORS = [
  "authentication_required", "access_denied", "service_unavailable", "invalid_request",
  "rate_limited", "reauthentication_conflict", "allowance_conflict", "incident_conflict",
  "recovery_conflict", "not_found"
] as const;
export type AdministrationCapability = "adjust_allowance" | "manual_recovery" | "observe";
export interface AdministrationAccess {
  capabilities: AdministrationCapability[];
  reauthenticated: boolean;
  notifications_enabled?: boolean;
  risk_inventory_enabled?: boolean;
  web_accounting_enabled?: boolean;
  observed_at?: string | null;
  sensitive_expires_at?: string | null;
}
export interface AdministrationAttentionSummary {
  observed_at: string;
  has_unread: boolean;
}
export const isAdministrationAccess: Guard<AdministrationAccess> = (value): value is AdministrationAccess => {
  if (record(value) && Object.hasOwn(value, "risk_inventory_enabled")) {
    const { risk_inventory_enabled, ...previous } = value;
    return typeof risk_inventory_enabled === "boolean" && isAdministrationAccess(previous);
  }
  if (record(value) && Object.hasOwn(value, "web_accounting_enabled")) {
    const { web_accounting_enabled, ...base } = value;
    return typeof web_accounting_enabled === "boolean" && isAdministrationAccess(base);
  }
  const legacy = keys(value, ["capabilities", "reauthenticated"]) ||
    keys(value, ["capabilities", "reauthenticated", "notifications_enabled"]) && typeof value.notifications_enabled === "boolean";
  const timed = keys(value, ["capabilities", "reauthenticated", "notifications_enabled", "observed_at", "sensitive_expires_at"]) &&
    typeof value.notifications_enabled === "boolean" &&
    (value.observed_at === null || utc(value.observed_at)) &&
    (value.sensitive_expires_at === null || utc(value.sensitive_expires_at) && utc(value.observed_at) &&
      value.reauthenticated === true && instant(value.sensitive_expires_at)! > instant(value.observed_at)! &&
      instant(value.sensitive_expires_at)! - instant(value.observed_at)! <= 300_000_000n);
  return (legacy || timed) && typeof value.reauthenticated === "boolean" &&
    Array.isArray(value.capabilities) && value.capabilities.length >= 1 && value.capabilities.length <= 3 &&
    value.capabilities.includes("observe") && value.capabilities.every((item, index, all) =>
      (item === "adjust_allowance" || item === "manual_recovery" || item === "observe") &&
      (index === 0 || all[index - 1] < item));
};
export const isAdministrationAttentionSummary: Guard<AdministrationAttentionSummary> =
  (value): value is AdministrationAttentionSummary =>
    keys(value, ["observed_at", "has_unread"]) && utc(value.observed_at) &&
    typeof value.has_unread === "boolean";
export const administrationAccessEnvelope = envelopeGuard(isAdministrationAccess, ADMINISTRATION_ERRORS);
export const administrationSummaryEnvelope = envelopeGuard(isAdministrationAttentionSummary, ADMINISTRATION_ERRORS);

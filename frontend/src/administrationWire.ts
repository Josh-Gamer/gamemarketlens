/** Closed administration entry projections. No identity or email grants authority. */
import { envelopeGuard, instant, keys, record, utc, type Guard } from "./bffWire";

export const ADMINISTRATION_ERRORS = [
  "authentication_required", "access_denied", "service_unavailable", "invalid_request",
  "rate_limited", "reauthentication_conflict", "allowance_conflict", "incident_conflict",
  "recovery_conflict", "not_found"
] as const;
export function confirmationDurationMicroseconds(observedAt: unknown, expiresAt: unknown, coversReads: boolean): bigint | null {
  if (!utc(observedAt) || !utc(expiresAt)) return null;
  const duration = instant(expiresAt)! - instant(observedAt)!;
  const limit = coversReads ? 86_400_000_000n : 300_000_000n;
  return duration > 0n && duration <= limit ? duration : null;
}
export type AdministrationCapability = "adjust_allowance" | "manual_recovery" | "observe";
export interface AdministrationAccess {
  capabilities: AdministrationCapability[];
  reauthenticated: boolean;
  notifications_enabled?: boolean;
  risk_inventory_enabled?: boolean;
  web_accounting_enabled?: boolean;
  observed_at?: string | null;
  confirmation_covers_reads?: true;
  sensitive_expires_at?: string | null;
}
export interface AdministrationAttentionSummary {
  observed_at: string;
  has_unread: boolean;
}
export const isAdministrationAccess: Guard<AdministrationAccess> = (payload): payload is AdministrationAccess => {
  if (!record(payload)) return false;
  const { confirmation_covers_reads, risk_inventory_enabled, web_accounting_enabled, ...value } = payload;
  if (Object.hasOwn(payload, "risk_inventory_enabled") && typeof risk_inventory_enabled !== "boolean") return false;
  if (Object.hasOwn(payload, "web_accounting_enabled") && typeof web_accounting_enabled !== "boolean") return false;
  if (Object.hasOwn(payload, "confirmation_covers_reads") && (
    confirmation_covers_reads !== true || !utc(value.observed_at) ||
    value.reauthenticated !== (value.sensitive_expires_at != null)
  )) return false;
  const hasNotifications = typeof value.notifications_enabled === "boolean";
  const legacy = keys(value, ["capabilities", "reauthenticated"]) ||
    hasNotifications && keys(value, ["capabilities", "reauthenticated", "notifications_enabled"]);
  const timed = hasNotifications &&
    keys(value, ["capabilities", "reauthenticated", "notifications_enabled", "observed_at", "sensitive_expires_at"]) &&
    (value.observed_at === null || utc(value.observed_at)) &&
    (value.sensitive_expires_at === null || value.reauthenticated === true &&
      confirmationDurationMicroseconds(value.observed_at, value.sensitive_expires_at, confirmation_covers_reads === true) !== null);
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

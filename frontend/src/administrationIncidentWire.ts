import { instant, keys, utc, uuid, type Guard } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { envelopeGuard } from "./bffWire";

export const INCIDENT_EVENTS = [
  "product_stopped", "product_updated", "execution_isolated", "remote_status_known",
  "recovery_waiting", "recovery_leased", "recovery_provisioned", "recovery_settled",
  "verification_finished", "cost_settled", "recovery_snapshot",
  "followup_manual", "followup_overdue", "followup_assessed", "followup_settled", "followup_financial_exception"
] as const;
export interface IncidentCursor { first_recorded_at: string; incident_id: string }
export interface IncidentSummary extends IncidentCursor {
  owner_user_id: string;
  scope: "product" | "research" | "translation" | "strategy";
  subject_id: string;
  revision: number;
  acknowledged_revision: number;
  last_recorded_at: string;
  latest_event: typeof INCIDENT_EVENTS[number];
}
export interface IncidentPage { observed_at: string; items: IncidentSummary[]; next_cursor: IncidentCursor | null }
export const nonzeroId = (value: unknown): value is string =>
  uuid(value) && value !== "00000000-0000-0000-0000-000000000000";
export const integer = (value: unknown, minimum = 0, maximum = Number.MAX_SAFE_INTEGER): value is number =>
  typeof value === "number" && Number.isSafeInteger(value) && value >= minimum && value <= maximum;
export const isIncidentCursor: Guard<IncidentCursor> = (value): value is IncidentCursor =>
  keys(value, ["first_recorded_at", "incident_id"]) && utc(value.first_recorded_at) && nonzeroId(value.incident_id);
export const isIncidentSummary: Guard<IncidentSummary> = (value): value is IncidentSummary =>
  keys(value, ["first_recorded_at", "incident_id", "owner_user_id", "scope", "subject_id",
    "revision", "acknowledged_revision", "last_recorded_at", "latest_event"]) &&
  utc(value.first_recorded_at) && nonzeroId(value.incident_id) && nonzeroId(value.owner_user_id) &&
  nonzeroId(value.subject_id) && typeof value.scope === "string" &&
  ["product", "research", "translation", "strategy"].includes(value.scope) &&
  integer(value.revision, 1) && integer(value.acknowledged_revision, 0, value.revision) &&
  utc(value.last_recorded_at) && instant(value.last_recorded_at)! >= instant(value.first_recorded_at)! &&
  INCIDENT_EVENTS.some(event => event === value.latest_event);
function before(left: IncidentCursor, right: IncidentCursor): boolean {
  const difference = instant(left.first_recorded_at)! - instant(right.first_recorded_at)!;
  return difference < 0n || difference === 0n && left.incident_id < right.incident_id;
}
export function incidentPageGuard(after: IncidentCursor | null = null): Guard<IncidentPage> {
  return (value): value is IncidentPage => {
    if (!keys(value, ["observed_at", "items", "next_cursor"]) || !utc(value.observed_at) ||
      !Array.isArray(value.items) || value.items.length > 10 || !value.items.every(isIncidentSummary)) return false;
    const items = value.items;
    if (items.some((item, index) => instant(item.last_recorded_at)! > instant(value.observed_at)! ||
      index > 0 && !before(item, items[index - 1]) || after !== null && !before(item, after))) return false;
    if (new Set(items.map(item => item.incident_id)).size !== items.length) return false;
    const next = value.next_cursor, last = items.at(-1);
    return next === null || isIncidentCursor(next) && items.length === 10 && last !== undefined &&
      next.incident_id === last.incident_id && instant(next.first_recorded_at) === instant(last.first_recorded_at);
  };
}
export const incidentPageEnvelope = (after: IncidentCursor | null = null) =>
  envelopeGuard(incidentPageGuard(after), ADMINISTRATION_ERRORS);

/** Separate observed permit counts from confirmed cleanup and open liabilities. */
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { envelopeGuard, instant, keys, utc } from "./bffWire";

const studyKeys = ["permits", "missing_or_failed_cleanup"] as const;
const discoveryKeys = ["permits", "issue", "validate", "business", "cleanup", "unobserved"] as const;
const reviewedKeys = ["orders", "withdrawn", "open", "cleanup_confirmed", "destroyed", "unreconciled", "unknown"] as const;
type Counts<K extends readonly string[]> = Record<K[number], number>;
type Activity<K extends readonly string[]> = Counts<K> & { last_permit: string | null };
export interface ProviderHealth {
  provider: "igdb";
  observed_at: string;
  complete_inventory: false;
  capacity_available: null;
  scheduled: number;
  study: Activity<typeof studyKeys>;
  discovery: Activity<typeof discoveryKeys>;
  reviewed: Counts<typeof reviewedKeys> & { latest: string | null };
}
function count(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}
export function isProviderHealth(value: unknown): value is ProviderHealth {
  if (!keys(value, ["provider", "observed_at", "complete_inventory", "capacity_available",
    "scheduled", "study", "discovery", "reviewed"]) ||
    value.provider !== "igdb" || !utc(value.observed_at) || value.complete_inventory !== false ||
    value.capacity_available !== null || !count(value.scheduled)) return false;
  const cut = instant(value.observed_at)!;
  const stamp = (at: unknown) => at === null || utc(at) && instant(at)! <= cut;
  const { study, discovery: d, reviewed: r } = value;
  if (!keys(study, [...studyKeys, "last_permit"]) || !keys(d, [...discoveryKeys, "last_permit"]) ||
    !keys(r, [...reviewedKeys, "latest"]) || !stamp(study.last_permit) || !stamp(d.last_permit) ||
    !stamp(r.latest) || !studyKeys.every(key => count(study[key])) ||
    !discoveryKeys.every(key => count(d[key])) || !reviewedKeys.every(key => count(r[key]))) return false;
  const s = study as Counts<typeof studyKeys>;
  const search = d as Counts<typeof discoveryKeys>;
  const orders = r as Counts<typeof reviewedKeys>;
  return (s.permits === 0) === (study.last_permit === null) &&
    (search.permits === 0) === (d.last_permit === null) && s.missing_or_failed_cleanup <= s.permits &&
    search.unobserved <= search.permits && search.issue + search.validate + search.business + search.cleanup <= search.permits &&
    Math.max(orders.withdrawn, orders.open, orders.cleanup_confirmed + orders.unreconciled,
      orders.destroyed, orders.unknown) <= orders.orders;
}
export const providerEnvelope = envelopeGuard(isProviderHealth, ADMINISTRATION_ERRORS);

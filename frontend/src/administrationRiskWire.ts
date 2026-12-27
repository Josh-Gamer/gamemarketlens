import { envelopeGuard, keys, utc, uuid, type Guard } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

const reasons = {
  evaluation_held: "This experiment fee is reserved. Verification cannot release it.",
  evaluation_assessed: "The reservation has moved to assessed risk. It still counts against the shared limit.",
  operation_active: "The operation is still active. Check its task status.",
  dispatch_evidence_needed: "Check the dispatch record before releasing this reservation.",
  model_usage_needed: "Check the stored OpenAI response for terminal usage.",
  verified_money_unposted: "A verified invoice is ready to post in Web source fees.",
  source_log_needed: "Match the provider usage log to the original web request.",
  source_assessment_needed: "The saved evidence is ready for budget review under the original source quote.",
  source_evidence_conflict: "The provider log and the saved charge disagree. This reservation needs financial review.",
  source_invoice_needed: "An attributable source invoice is needed to settle this amount.",
  missing_response_id: "The provider response reference is missing. Check the dispatch audit.",
  release_evidence_missing: "The original execution release could not be verified. Check the release or isolation record.",
  identity_conflict: "The response identity conflicts with the original request. Review both records.",
  unknown_risk_bound: "The maximum cost could not be verified. Review the original pricing and reservation.",
  check_interrupted: "The verification ended without a confirmed receipt. Review its audit record.",
  usage_missing: "The terminal response does not contain complete billable usage.",
  response_pending: "The provider response is pending. See the next review time.",
  lookup_unavailable: "The provider receipt could not be read. See the next review time.",
  awaiting_receipt: "The original reservation is held pending a matching receipt.",
} as const;
export const riskReasons = reasons;

const stages: Record<string, readonly string[]> = {
  research: ["extraction", "synthesis"], news: ["extraction", "synthesis"], strategy: ["synthesis", "review"],
  translation: ["translation"], web: ["search", "extract"], evaluation: ["reservation"],
};
export interface RiskKey { kind: string; operation_id: string; stage: string }
interface RiskItem extends RiskKey {
  provider: "openai" | "tavily"; owner_user_id: string; attempt_id: string | null; units: number;
  observed_from: string | null; date_basis: "reservation" | "product_binding" | "unknown" | "account_day";
  case_id: string | null; ended: boolean | null; reason: keyof typeof reasons; review_at: string | null;
}
export interface RiskInventory {
  observed_at: string; cap: number; held: number; available: number; count: number; item_total: number;
  evaluation_assessed?: number;
  balanced: boolean; oldest_observed: string | null; undated: number; proxy_dates: number;
  items: RiskItem[]; has_more: boolean;
}
const natural = (x: unknown): x is number => typeof x === "number" && Number.isSafeInteger(x) && x >= 0;
const nonzeroId = (x: unknown): x is string => uuid(x) && x !== "00000000-0000-0000-0000-000000000000";
const optionalDate = (x: unknown) => x === null || utc(x);
const item: Guard<RiskItem> = (x): x is RiskItem =>
  keys(x, ["provider", "kind", "operation_id", "stage", "owner_user_id", "attempt_id", "units", "observed_from",
    "date_basis", "case_id", "ended", "reason", "review_at"]) &&
  typeof x.kind === "string" && Object.hasOwn(stages, x.kind) && typeof x.stage === "string" && stages[x.kind].includes(x.stage) &&
  x.provider === (x.kind === "web" ? "tavily" : "openai") && nonzeroId(x.operation_id) && nonzeroId(x.owner_user_id) &&
  natural(x.units) && x.units > 0 && typeof x.reason === "string" && Object.hasOwn(reasons, x.reason) &&
  (x.kind === "evaluation"
    ? x.operation_id.startsWith("ea17") && x.ended === null && x.attempt_id === null && x.case_id === null &&
      x.review_at === null && x.date_basis === "account_day" && utc(x.observed_from) &&
      /T00:00:00(?:\.0+)?(?:Z|\+00:00)$/.test(x.observed_from) &&
      (x.reason === "evaluation_held" || x.reason === "evaluation_assessed")
    : !x.reason.startsWith("evaluation_") && (x.attempt_id === null || nonzeroId(x.attempt_id)) &&
      typeof x.date_basis === "string" && ["reservation", "product_binding", "unknown"].includes(x.date_basis) &&
      optionalDate(x.observed_from) && (x.observed_from === null) === (x.date_basis === "unknown") &&
      (x.case_id === null || nonzeroId(x.case_id)) && typeof x.ended === "boolean" && optionalDate(x.review_at));

function order(key: RiskKey) { return [key.kind, key.operation_id, key.stage].join("/"); }

export function riskInventoryEnvelope(after: RiskKey | null) {
  const fields = ["observed_at", "cap", "held", "available", "count", "item_total", "balanced", "oldest_observed",
    "undated", "proxy_dates", "items", "has_more"];
  const valid: Guard<RiskInventory> = (x): x is RiskInventory => {
    if (!keys(x, fields) && !keys(x, [...fields, "evaluation_assessed"])) return false;
    const current = Object.hasOwn(x, "evaluation_assessed");
    const protectedUnits = current ? x.evaluation_assessed : 0;
    if (!natural(protectedUnits) || !utc(x.observed_at) || !optionalDate(x.oldest_observed) ||
      !natural(x.cap) || !natural(x.held) || !natural(x.available) || x.available !== Math.max(0, x.cap - x.held - protectedUnits) ||
      !natural(x.count) || !natural(x.undated) || !natural(x.proxy_dates) || x.undated + x.proxy_dates > x.count ||
      (x.oldest_observed === null) !== (x.count === x.undated) || !natural(x.item_total) || typeof x.balanced !== "boolean" ||
      (x.balanced && x.item_total !== x.held) || (x.count === 0 && x.item_total !== 0) ||
      typeof x.has_more !== "boolean" || !Array.isArray(x.items) ||
      x.items.length > Math.min(20, x.count) || (x.has_more && (x.items.length !== 20 || x.count <= 20)) ||
      !x.items.every(item)) return false;
    const rows: RiskItem[] = x.items;
    if (!current && rows.some(row => row.kind === "evaluation")) return false;
    const assessed = rows.reduce((sum, row) => sum + (row.reason === "evaluation_assessed" ? row.units : 0), 0);
    const subtotal = rows.reduce((sum, row) => sum + (row.reason === "evaluation_assessed" ? 0 : row.units), 0);
    if (assessed > protectedUnits || (after === null && !x.has_more && x.balanced && assessed !== protectedUnits)) return false;
    const undated = rows.filter(row => row.date_basis === "unknown").length;
    const proxyDates = rows.filter(row => row.date_basis === "product_binding").length;
    if (undated > x.undated || proxyDates > x.proxy_dates) return false;
    if (after === null && !x.has_more && (
      rows.length !== x.count || subtotal !== x.item_total || undated !== x.undated || proxyDates !== x.proxy_dates ||
      (x.oldest_observed !== null && !rows.some(row => row.observed_from === x.oldest_observed))
    )) return false;
    return subtotal <= x.item_total &&
      rows.every((row, index) => order(row) > (index ? order(rows[index - 1]) : after ? order(after) : ""));
  };
  return envelopeGuard(valid, ADMINISTRATION_ERRORS);
}

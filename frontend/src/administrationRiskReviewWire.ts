import { envelopeGuard, instant, keys, record, utc, uuid } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

export interface RiskReviewReceipt {
  request_id: string; page: number; state: "complete" | "continue" | "ledger_conflict";
  started_at: string; observed_at: string; reviewed: number; posted: number; exceptions: number;
  released: number; held: number; available: number; cap: number; remaining: number;
  evaluation_assessed?: number;
}
export interface RiskReviewStatus { receipt: RiskReviewReceipt | null }

const natural = (value: unknown): value is number => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const fields = ["request_id", "page", "state", "started_at", "observed_at", "reviewed", "posted", "exceptions",
  "released", "held", "available", "cap", "remaining"];

function validReceipt(x: unknown, requestId?: string, page?: number): x is RiskReviewReceipt {
  if (!record(x)) return false;
  const current = Object.hasOwn(x, "evaluation_assessed");
  const protectedUnits = current ? x.evaluation_assessed : 0;
  return keys(x, current ? [...fields, "evaluation_assessed"] : fields) && natural(protectedUnits) &&
    uuid(x.request_id) && x.request_id !== "00000000-0000-0000-0000-000000000000" &&
    (!requestId || x.request_id === requestId) && natural(x.page) && x.page >= 1 && x.page <= 2147483647 &&
    (!page || x.page === page) && (x.state === "continue" || x.state === "complete" || x.state === "ledger_conflict") &&
    utc(x.started_at) && utc(x.observed_at) && instant(x.observed_at)! >= instant(x.started_at)! &&
    natural(x.reviewed) && x.reviewed <= 20 * x.page && (x.state !== "continue" || x.reviewed > 0) &&
    natural(x.posted) && x.posted <= x.page && natural(x.exceptions) && x.posted + x.exceptions <= x.reviewed &&
    natural(x.released) && ((x.posted === 0) === (x.released === 0)) && natural(x.held) && natural(x.cap) &&
    natural(x.remaining) && natural(x.available) && x.available === Math.max(0, x.cap - x.held - protectedUnits);
}
export function riskReviewEnvelope(requestId?: string, page?: number) {
  return envelopeGuard((value): value is RiskReviewStatus => keys(value, ["receipt"]) &&
    (value.receipt === null ? page === undefined : validReceipt(value.receipt, requestId, page)), ADMINISTRATION_ERRORS);
}

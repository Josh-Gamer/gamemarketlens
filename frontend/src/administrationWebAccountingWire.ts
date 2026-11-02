/** Strict server-owned fee views. Missing cost is never silently zero. */
import { envelopeGuard, keys, utc, uuid, type Guard } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

export type WebMoneyState = "not_dispatched" | "released" | "unknown" | "budget_assessed" | "posting_pending" | "posted";
export interface WebAccountingItem {
  operation_id: string; attempt_id: string;
  source: "official_web_search" | "official_web_extract"; created_at: string;
  state: "reserved" | "dispatched" | "returned" | "finished" | "released";
  reserved_usd_nano: number; held_usd_nano: number; actual_usd_nano: number | null;
  verified_usd_nano: number | null; receipt_sha256: string | null; money_status: WebMoneyState;
  assessed_usd_nano: number; original_assessed_usd_nano: number | null; budget_assessed_at: string | null;
  actual_credits: string | null; held_credits: string; quote_review_required: boolean;
}
export interface WebAccountingQuery { owner_user_id: string; after_operation_id: string | null }
export interface WebAccountingPage extends WebAccountingQuery {
  items: WebAccountingItem[]; next_operation_id: string | null;
}
export interface WebMoneyRequest {
  request_id: string; owner_user_id: string; operation_id: string; receipt_sha256: string;
}
export interface WebMoneyResult { receipt: WebMoneyReceipt | null }
export interface WebMoneyReceipt extends WebMoneyRequest {
  actor_user_id: string; binding_sha256: string; before_journal_sha256: string;
  after_journal_sha256: string; actual_usd_nano: number; posted_at: string;
}
const id = (value: unknown): value is string => uuid(value) && value !== "00000000-0000-0000-0000-000000000000";
const hash = (value: unknown): value is string => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const money = (value: unknown): value is number => typeof value === "number" && Number.isSafeInteger(value) &&
  value >= 0 && value <= 9_000_000_000_000_000;
const credits = (value: unknown): value is string => typeof value === "string" && value.length <= 1024 &&
  /^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$/.test(value) &&
  Number.isFinite(Number(value)) && Number(value) >= 0 && Number(value) <= 1000;
export const isWebAccountingItem: Guard<WebAccountingItem> = (value): value is WebAccountingItem => {
  if (!keys(value, ["operation_id", "attempt_id", "source", "created_at", "state", "reserved_usd_nano",
    "held_usd_nano", "actual_usd_nano", "verified_usd_nano", "receipt_sha256", "money_status",
    "assessed_usd_nano", "original_assessed_usd_nano", "budget_assessed_at", "actual_credits", "held_credits", "quote_review_required"]) || !id(value.operation_id) || !id(value.attempt_id) ||
    typeof value.source !== "string" || typeof value.state !== "string" || typeof value.money_status !== "string" ||
    !["official_web_search", "official_web_extract"].includes(value.source) || !utc(value.created_at) ||
    !["reserved", "dispatched", "returned", "finished", "released"].includes(String(value.state)) ||
    !["not_dispatched", "released", "unknown", "budget_assessed", "posting_pending", "posted"].includes(String(value.money_status)) ||
    !money(value.reserved_usd_nano) || !money(value.held_usd_nano) || !money(value.assessed_usd_nano) ||
    !(value.original_assessed_usd_nano === null || money(value.original_assessed_usd_nano)) ||
    !(value.budget_assessed_at === null || utc(value.budget_assessed_at)) ||
    !(value.actual_usd_nano === null || money(value.actual_usd_nano)) ||
    !(value.verified_usd_nano === null || money(value.verified_usd_nano)) ||
    !(value.receipt_sha256 === null || hash(value.receipt_sha256)) ||
    !(value.actual_credits === null || credits(value.actual_credits)) || !credits(value.held_credits) ||
    typeof value.quote_review_required !== "boolean") return false;
  const saved = value.receipt_sha256 !== null;
  if (saved !== (value.verified_usd_nano !== null)) return false;
  if (value.money_status === "posted") {
    if (!saved || value.actual_usd_nano !== value.verified_usd_nano || value.held_usd_nano !== 0) return false;
  } else if (value.actual_usd_nano !== null) return false;
  if (value.money_status === "posting_pending" && !saved) return false;
  if (["not_dispatched", "released", "unknown", "budget_assessed"].includes(String(value.money_status)) && saved) return false;
  if (value.money_status === "not_dispatched" && value.state !== "reserved") return false;
  if (value.money_status === "released" && value.state !== "released") return false;
  if (["unknown", "budget_assessed", "posting_pending", "posted"].includes(String(value.money_status)) &&
    ["reserved", "released"].includes(String(value.state))) return false;
  const assessed = value.budget_assessed_at !== null;
  if (assessed !== (value.original_assessed_usd_nano !== null)) return false;
  if (assessed && (value.state !== "finished" || value.original_assessed_usd_nano !== value.reserved_usd_nano ||
    typeof value.budget_assessed_at !== "string" || Date.parse(value.budget_assessed_at) < Date.parse(value.created_at) ||
    value.actual_credits === null || Number(value.actual_credits) > 1 ||
    !["budget_assessed", "posting_pending", "posted"].includes(String(value.money_status)))) return false;
  if (value.money_status === "budget_assessed" && !assessed) return false;
  if (value.assessed_usd_nano !== (assessed && value.actual_usd_nano === null ? value.reserved_usd_nano : 0)) return false;
  if (value.held_usd_nano !== (assessed || ["posted", "released"].includes(String(value.money_status)) ? 0 : value.reserved_usd_nano)) return false;
  if (Number(value.held_credits) !== (value.state === "released" || value.actual_credits !== null ? 0 : 1)) return false;
  return !value.quote_review_required || money(value.actual_usd_nano) && value.actual_usd_nano > value.reserved_usd_nano;
};
export function webAccountingEnvelope(query: WebAccountingQuery) {
  const guard: Guard<WebAccountingPage> = (value): value is WebAccountingPage =>
    keys(value, ["owner_user_id", "after_operation_id", "items", "next_operation_id"]) &&
    id(value.owner_user_id) && value.owner_user_id === query.owner_user_id &&
    value.after_operation_id === query.after_operation_id &&
    (value.after_operation_id === null || id(value.after_operation_id)) &&
    Array.isArray(value.items) && value.items.length <= 20 && value.items.every((row, index, all) =>
      isWebAccountingItem(row) && (!query.after_operation_id || row.operation_id > query.after_operation_id) &&
      (index === 0 || row.operation_id > all[index - 1].operation_id)) &&
    (value.next_operation_id === null || id(value.next_operation_id) &&
      value.items.length === 20 && value.next_operation_id === value.items[19].operation_id);
  return envelopeGuard(guard, ADMINISTRATION_ERRORS);
}
export function webMoneyEnvelope(request: WebMoneyRequest, item: WebAccountingItem) {
  const guard: Guard<WebMoneyReceipt | null> = (value): value is WebMoneyReceipt | null => value === null ||
    keys(value, ["request_id", "owner_user_id", "operation_id", "receipt_sha256", "actor_user_id",
      "binding_sha256", "before_journal_sha256", "after_journal_sha256", "actual_usd_nano", "posted_at"]) &&
    value.request_id === request.request_id && value.owner_user_id === request.owner_user_id &&
    value.operation_id === request.operation_id && value.receipt_sha256 === request.receipt_sha256 &&
    item.operation_id === request.operation_id && item.receipt_sha256 === request.receipt_sha256 &&
    id(value.actor_user_id) && hash(value.binding_sha256) && hash(value.before_journal_sha256) &&
    hash(value.after_journal_sha256) && value.before_journal_sha256 !== value.after_journal_sha256 &&
    money(value.actual_usd_nano) && value.actual_usd_nano === item.verified_usd_nano && utc(value.posted_at);
  const result: Guard<WebMoneyResult> = (value): value is WebMoneyResult =>
    keys(value, ["receipt"]) && guard(value.receipt);
  return envelopeGuard(result, ADMINISTRATION_ERRORS);
}
export const webMoneyLabels: Record<WebMoneyState, string> = {
  not_dispatched: "Source request not dispatched",
  released: "Not dispatched; reservation released",
  unknown: "Actual source cost remains unknown",
  budget_assessed: "Budget consumption recorded; actual cost unknown",
  posting_pending: "Verified receipt saved; ledger posting pending",
  posted: "Verified source cost posted"
};

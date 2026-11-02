/** Bound server proposals; the browser supplies no price, actor or evidence. */
import { envelopeGuard, keys, uuid, type Guard } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import type { WebAccountingItem } from "./administrationWebAccountingWire";

export interface WebQuoteTarget { owner_user_id: string; operation_id: string; receipt_sha256: string }
export interface WebQuoteDecision extends WebQuoteTarget { proposal_sha256: string }
export interface WebQuote {
  supplier: "tavily"; account_sha256: string; allowance_sha256: string; pricing_evidence_sha256: string;
  maximum_requests: 1; maximum_credits: 1; currency: "USD"; unit: "usd_nano";
  reserve_usd_nano: number; charge_basis: "bounded-incremental-charge"; synthetic: boolean;
}
export interface WebQuoteProposal {
  request: WebQuoteTarget & { authority_sha256: string; replacement_quote: WebQuote };
  proposal_sha256: string; original_reserved_usd_nano: number; actual_usd_nano: number; reviewed_by: string | null;
}
export interface WebQuoteResult { proposal: WebQuoteProposal | null }
const hash = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const id = (v: unknown): v is string => uuid(v) && v !== "00000000-0000-0000-0000-000000000000";
const money = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0 && v <= 9_000_000_000_000_000;
const quote: Guard<WebQuote> = (v): v is WebQuote =>
  keys(v, ["supplier", "account_sha256", "allowance_sha256", "pricing_evidence_sha256", "maximum_requests", "maximum_credits",
    "currency", "unit", "reserve_usd_nano", "charge_basis", "synthetic"]) &&
  v.supplier === "tavily" && hash(v.account_sha256) && hash(v.allowance_sha256) && hash(v.pricing_evidence_sha256) &&
  v.maximum_requests === 1 && v.maximum_credits === 1 && v.currency === "USD" && v.unit === "usd_nano" &&
  money(v.reserve_usd_nano) && v.reserve_usd_nano > 0 && v.charge_basis === "bounded-incremental-charge" && typeof v.synthetic === "boolean";
export function webQuoteEnvelope(target: WebQuoteTarget, item: WebAccountingItem, proposalHash?: string) {
  const guard: Guard<WebQuoteResult> = (v): v is WebQuoteResult => {
    if (!keys(v, ["proposal"])) return false;
    const p = v.proposal;
    if (p === null) return true;
    if (!keys(p, ["request", "proposal_sha256", "original_reserved_usd_nano", "actual_usd_nano", "reviewed_by"]) ||
      !keys(p.request, ["owner_user_id", "operation_id", "receipt_sha256", "authority_sha256", "replacement_quote"])) return false;
    const r = p.request;
    return id(r.owner_user_id) && r.owner_user_id === target.owner_user_id && r.operation_id === target.operation_id &&
      r.receipt_sha256 === target.receipt_sha256 && item.operation_id === r.operation_id && item.receipt_sha256 === r.receipt_sha256 &&
      hash(r.authority_sha256) && quote(r.replacement_quote) && hash(p.proposal_sha256) &&
      (proposalHash === undefined || p.proposal_sha256 === proposalHash) &&
      p.original_reserved_usd_nano === item.reserved_usd_nano && money(p.actual_usd_nano) &&
      p.actual_usd_nano === item.actual_usd_nano && p.actual_usd_nano > item.reserved_usd_nano &&
      r.replacement_quote.reserve_usd_nano >= p.actual_usd_nano &&
      (p.reviewed_by === null || id(p.reviewed_by));
  };
  return envelopeGuard(guard, ADMINISTRATION_ERRORS);
}

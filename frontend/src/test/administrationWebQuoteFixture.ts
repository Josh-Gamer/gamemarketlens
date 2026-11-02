/** Synthetic overage with a server-generated proposal, no supplier data. */
import type { WebAccountingItem } from "../administrationWebAccountingWire";
import type { WebQuoteProposal } from "../administrationWebQuoteWire";
import { ADMIN_OWNER } from "./administrationFixtures";
import { webItem } from "./administrationWebAccountingFixture";

export const overageItem: WebAccountingItem = { ...webItem, money_status: "posted", held_usd_nano: 0,
  actual_usd_nano: 9_000_000, verified_usd_nano: 9_000_000, quote_review_required: true };
export function overageProposal(reviewed = false): WebQuoteProposal {
  return {
    request: { owner_user_id: ADMIN_OWNER, operation_id: overageItem.operation_id, receipt_sha256: overageItem.receipt_sha256!,
      authority_sha256: "b".repeat(64), replacement_quote: {
        supplier: "tavily", account_sha256: "c".repeat(64), allowance_sha256: "d".repeat(64), pricing_evidence_sha256: "e".repeat(64),
        maximum_requests: 1, maximum_credits: 1, currency: "USD", unit: "usd_nano", reserve_usd_nano: 10_000_000,
        charge_basis: "bounded-incremental-charge", synthetic: true
      } },
    proposal_sha256: "f".repeat(64), original_reserved_usd_nano: 8_000_000, actual_usd_nano: 9_000_000,
    reviewed_by: reviewed ? "00000000-0000-0000-0000-000000000099" : null
  };
}

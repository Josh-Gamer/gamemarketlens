/** Synthetic accounting only; no supplier response or private identity. */
import type { WebAccountingItem, WebMoneyReceipt, WebMoneyRequest } from "../administrationWebAccountingWire";
import { ADMIN_NOW, ADMIN_OPERATION, ADMIN_OWNER } from "./administrationFixtures";
export const webItem: WebAccountingItem = {
  operation_id: ADMIN_OPERATION, attempt_id: "00000000-0000-0000-0000-000000000041",
  source: "official_web_search", created_at: ADMIN_NOW, state: "finished",
  reserved_usd_nano: 8_000_000, held_usd_nano: 8_000_000, actual_usd_nano: null,
  verified_usd_nano: 6_000_000, receipt_sha256: "a".repeat(64), money_status: "posting_pending",
  assessed_usd_nano: 0, original_assessed_usd_nano: null, budget_assessed_at: null,
  actual_credits: "0.75", held_credits: "0", quote_review_required: false
};
export const webQuery = { owner_user_id: ADMIN_OWNER, after_operation_id: null };
export function webReceipt(request: WebMoneyRequest): WebMoneyReceipt {
  return { ...request, actor_user_id: "00000000-0000-0000-0000-000000000099",
    binding_sha256: "b".repeat(64), before_journal_sha256: "c".repeat(64), after_journal_sha256: "d".repeat(64),
    actual_usd_nano: 6_000_000, posted_at: ADMIN_NOW };
}

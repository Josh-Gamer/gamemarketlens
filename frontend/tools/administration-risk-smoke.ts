// Loopback-only management fixture. All amounts and identities are synthetic.
import type { BffOperation } from "../src/bffTransport";
import type { RiskReviewReceipt } from "../src/administrationRiskReviewWire";
import { ADMIN_NOW, ADMIN_OPERATION, ADMIN_OWNER } from "../src/test/administrationFixtures";

export const riskEnabled = new URLSearchParams(location.search).has("risk");
const cap = 4_000_000_000;
const amount = 8_000_000;
const receipts = new Map<string, RiskReviewReceipt>();
let assessed = false;
let latest: RiskReviewReceipt | null = null;

export function riskData(operation: BffOperation, body: unknown): unknown {
  const observed_at = new Date().toISOString();
  if (operation === "administrationRiskInventory") {
    const items = assessed ? [] : [{
      provider: "tavily", kind: "web", stage: "search", units: amount,
      operation_id: ADMIN_OPERATION, owner_user_id: ADMIN_OWNER, attempt_id: null, ended: true,
      date_basis: "reservation", observed_from: ADMIN_NOW, case_id: null,
      reason: "source_assessment_needed", review_at: null,
    }];
    const held = assessed ? 0 : amount;
    return { observed_at, cap, held, available: cap - held, count: items.length, item_total: held,
      balanced: true, oldest_observed: assessed ? null : ADMIN_NOW, undated: 0, proxy_dates: 0, items, has_more: false };
  }
  if (operation === "administrationRiskReviewStatus") {
    const { request_id } = body as { request_id?: string | null };
    return { receipt: request_id ? receipts.get(request_id) ?? null : latest };
  }
  if (operation === "administrationRiskReview") {
    const { request_id, page } = body as Pick<RiskReviewReceipt, "request_id" | "page">;
    const prior = receipts.get(request_id);
    if (prior) return { receipt: prior };
    if (page !== 1) throw new Error("Unexpected fixture page");
    latest = { request_id, page, state: "complete", started_at: observed_at, observed_at,
      reviewed: assessed ? 0 : 1, posted: assessed ? 0 : 1, released: assessed ? 0 : amount,
      exceptions: 0, held: 0, available: cap, cap, remaining: 0 };
    assessed = true;
    receipts.set(request_id, latest);
    return { receipt: latest };
  }
  return undefined;
}

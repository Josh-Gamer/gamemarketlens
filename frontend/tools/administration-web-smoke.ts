// Synthetic bookkeeping only. Uses the actual management components.
import type { BffOperation } from "../src/bffTransport";
import type { WebMoneyRequest, WebMoneyReceipt } from "../src/administrationWebAccountingWire";
import { ADMIN_OWNER } from "../src/test/administrationFixtures";
import { webItem, webReceipt } from "../src/test/administrationWebAccountingFixture";
import { overageItem, overageProposal } from "../src/test/administrationWebQuoteFixture";

export const webAccountingFixture = {
  enabled: new URL(location.href).searchParams.get("webAccounting") === "1",
  mode: (new URL(location.href).searchParams.get("webBudget") === "1" ? "assessed" : "pending") as
    "pending" | "overage" | "unknown" | "zero" | "assessed" | "assessed_pending" | "assessed_posted",
  receipts: new Map<string, WebMoneyReceipt>(), reviewed: false,
  proposalAvailable: true
};
export function webAccountingData(operation: BffOperation, body: unknown): unknown {
  const state = webAccountingFixture;
  switch (operation) {
    case "administrationWebAccounting": {
      const query = body as { owner_user_id: string; after_operation_id: string | null };
      const posted = [...state.receipts.values()].some(receipt => receipt.operation_id === webItem.operation_id);
      const item = state.mode === "overage"
        ? { ...overageItem, quote_review_required: !state.reviewed }
        : state.mode === "unknown"
          ? { ...webItem, money_status: "unknown", verified_usd_nano: null, receipt_sha256: null, actual_credits: null, held_credits: "1" }
          : state.mode === "zero"
            ? { ...webItem, money_status: "posted", actual_usd_nano: 0, verified_usd_nano: 0, held_usd_nano: 0 }
            : posted
              ? { ...webItem, money_status: "posted", actual_usd_nano: webItem.verified_usd_nano, held_usd_nano: 0 }
              : webItem;
      const assessed = state.mode.startsWith("assessed");
      const actualPosted = state.mode === "assessed_posted" || posted;
      const shown = assessed ? { ...webItem, held_usd_nano: 0,
        money_status: actualPosted ? "posted" : state.mode === "assessed_pending" ? "posting_pending" : "budget_assessed",
        actual_usd_nano: actualPosted ? webItem.verified_usd_nano : null,
        verified_usd_nano: !actualPosted && state.mode === "assessed" ? null : webItem.verified_usd_nano,
        receipt_sha256: !actualPosted && state.mode === "assessed" ? null : webItem.receipt_sha256,
        assessed_usd_nano: actualPosted ? 0 : webItem.reserved_usd_nano,
        original_assessed_usd_nano: webItem.reserved_usd_nano, budget_assessed_at: webItem.created_at
      } : item;
      return { ...query, items: query.owner_user_id === ADMIN_OWNER ? [shown] : [], next_operation_id: null };
    }
    case "administrationWebMoneyRecover": {
      const request = body as WebMoneyRequest;
      const receipt = webReceipt(request); state.receipts.set(request.request_id, receipt);
      return { receipt };
    }
    case "administrationWebMoneyStatus":
      return { receipt: state.receipts.get((body as { request_id: string }).request_id) ?? null };
    case "administrationWebQuotePrepare":
      return { proposal: state.proposalAvailable ? overageProposal(state.reviewed) : null };
    case "administrationWebQuoteApply":
      state.reviewed = true; return { proposal: overageProposal(true) };
    case "administrationWebQuoteStatus":
      return { proposal: overageProposal(state.reviewed) };
    default: return undefined;
  }
}

/** Management refusals clear management state, without mislabelling normal login. */
import type { AccountSession } from "./accountSession";
import { requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "./bffTransport";
import type { BffEnvelope, Guard } from "./bffWire";

export type AdministrationOperation = Extract<BffOperation,
  "administrationAccess" | "administrationSummary" | "administrationProviderHealth" | "administrationIncidents" |
  "administrationTimeline" | "administrationOperation" | "administrationAdmission" |
  "administrationAttention" | "administrationAcknowledge" | "administrationReauthenticate" |
  "administrationNotifications" | "administrationNotificationState" | "administrationNotificationPrepare" |
  "administrationNotificationStatus" | "administrationNotificationApply" |
  "administrationAccounts" | "administrationAllowanceRead" | "administrationAllowancePreview" | "administrationAllowanceChange" |
  "administrationRecoveryPreview" | "administrationRecoveryStatus" | "administrationRecoveryCheck" |
  "administrationRiskInventory" | "administrationRiskReview" | "administrationRiskReviewStatus" |
  "administrationWebAccounting" |
  "administrationWebMoneyRecover" | "administrationWebMoneyStatus" |
  "administrationWebQuotePrepare" | "administrationWebQuoteApply" | "administrationWebQuoteStatus">;
export type AdministrationReadOperation = Exclude<AdministrationOperation,
  "administrationAcknowledge" | "administrationReauthenticate" | "administrationAllowanceChange" | "administrationRecoveryCheck" |
  "administrationNotificationPrepare" | "administrationNotificationApply" | "administrationWebMoneyRecover" | "administrationWebQuoteApply" |
  "administrationRiskReview">;
const READ_OPERATIONS = new Set<AdministrationOperation>([
  "administrationAccess", "administrationSummary", "administrationProviderHealth", "administrationIncidents",
  "administrationNotifications", "administrationNotificationState", "administrationNotificationStatus",
  "administrationTimeline", "administrationOperation", "administrationAdmission", "administrationAttention",
  "administrationAccounts", "administrationAllowanceRead", "administrationAllowancePreview",
  "administrationRecoveryPreview", "administrationRecoveryStatus",
  "administrationRiskInventory", "administrationRiskReviewStatus", "administrationWebAccounting", "administrationWebMoneyStatus",
  "administrationWebQuotePrepare", "administrationWebQuoteStatus"
]);

export function administrationPermit(account: AccountSession, forbidden: () => void): RequestPermit {
  const lease = account.lease();
  const observation = account.snapshot().observation;
  const sameObservation = () => account.snapshot().observation === observation;
  return {
    csrf: lease.csrf,
    current: () => lease.current() && sameObservation() && !account.snapshot().busy,
    inFlight: () => (lease.inFlight?.() ?? lease.current()) && sameObservation(),
    confirmed: lease.confirmed,
    deny: status => {
      if (!sameObservation() || !(lease.inFlight?.() ?? lease.current())) return;
      if (status === 403) forbidden();
      else lease.deny?.(status);
    }
  };
}

export async function administrationRequest<T>(
  account: AccountSession, operation: AdministrationOperation, guard: Guard<BffEnvelope<T>>,
  options: { signal: AbortSignal; body?: unknown; forbidden: () => void }
): Promise<BffReply<T>> {
  const permit = administrationPermit(account, options.forbidden);
  requireCurrent(permit, options.signal);
  const result = await account.transport.request(operation, guard, permit, options);
  requireCurrent(permit, options.signal);
  // A POST query is read-only; its transport failure is not an uncertain write.
  return !result.ok && READ_OPERATIONS.has(operation)
    ? { ok: false, failure: { ...result.failure, outcomeUncertain: false } } : result;
}

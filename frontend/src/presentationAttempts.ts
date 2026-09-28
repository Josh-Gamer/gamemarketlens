import type { AccountSession } from "./accountSession";

type Outcome = "pending" | "failed" | "ready";
const attempts = new WeakMap<AccountSession, Map<string, Outcome>>();
function state(account: AccountSession): Map<string, Outcome> {
  let value = attempts.get(account);
  if (!value) {
    const owned = new Map<string, Outcome>();
    value = owned; attempts.set(account, owned);
    account.cleanupOnInvalidation(() => { owned.clear(); attempts.delete(account); });
  }
  return value;
}
/** Remounts may request release of ready server bytes, but never replay an unknown attempt. */
export function canRequestPresentation(account: AccountSession, report: string): boolean {
  const value = state(account), outcome = value.get(report);
  return outcome === "ready" || (outcome === undefined && value.size < 128);
}
export function notePresentationAttempt(account: AccountSession, report: string, outcome: Outcome): void {
  const value = state(account);
  if (value.has(report) || value.size < 128) value.set(report, outcome);
}

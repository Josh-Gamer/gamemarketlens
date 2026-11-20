import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { administrationRequest, type AdministrationOperation } from "./administrationRequests";
import type { BffEnvelope, Guard } from "./bffWire";
import type { BffReply } from "./bffTransport";

/** A click starts at most one request. No retry, storage or replay on mounting. */
export function useAdministrationAction<T>(account: AccountSession, denied: () => void) {
  const pending = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const administration = useAdministrationEntry();
  useEffect(() => () => pending.current?.abort(), []);
  async function run(operation: AdministrationOperation, guard: Guard<BffEnvelope<T>>, body: unknown): Promise<BffReply<T> | null> {
    if (pending.current || account.snapshot().status !== "authenticated" || account.snapshot().busy) return null;
    if ((operation === "administrationAllowancePreview" || operation === "administrationAllowanceChange" ||
        operation === "administrationRecoveryCheck" || operation === "administrationWebMoneyRecover" ||
        operation === "administrationWebQuoteApply" || operation === "administrationRiskReview") && !administration?.canUseSensitiveAccess()) {
      administration?.refreshSensitiveAccess();
      return null;
    }
    const abort = new AbortController();
    pending.current = abort; setBusy(true);
    try {
      const result = await administrationRequest(account, operation, guard, { signal: abort.signal, forbidden: denied, body });
      return abort.signal.aborted ? null : result;
    } catch (error) {
      if (abort.signal.aborted || error instanceof DOMException && error.name === "AbortError") return null;
      return { ok: false, failure: { code: "response_unavailable", status: null, outcomeUncertain: true } };
    } finally {
      if (!abort.signal.aborted) setBusy(false);
      if (pending.current === abort) pending.current = null;
    }
  }
  return { busy, run };
}

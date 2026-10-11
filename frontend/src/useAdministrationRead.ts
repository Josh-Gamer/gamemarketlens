import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { administrationRequest, type AdministrationReadOperation } from "./administrationRequests";
import type { BffEnvelope, Guard } from "./bffWire";
import type { BffFailure } from "./bffTransport";

export type AdministrationRead<T> = { status: "loading" } | { status: "ready"; data: T } |
  { status: "failed"; failure: BffFailure };

/** No polling, renewal, mutation or stale snapshot across an account observation. */
export function useAdministrationRead<T>(
  account: AccountSession, denied: () => void, operation: AdministrationReadOperation,
  guard: Guard<BffEnvelope<T>>, body: unknown
) {
  const session = useSyncExternalStore(account.subscribe, account.snapshot);
  const bodyText = JSON.stringify(body);
  const binding = operation + ":" + bodyText + ":" + session.epoch + ":" + session.observation;
  const [result, setResult] = useState<{ binding: string; revision: number; view: AdministrationRead<T> } | null>(null);
  const [revision, setRevision] = useState(0);
  const pending = useRef(false);
  const eligible = session.status === "authenticated" && !session.busy;
  const retry = useCallback(() => { if (!pending.current) setRevision(value => value + 1); }, []);
  useEffect(() => {
    if (!eligible) return;
    const abort = new AbortController();
    pending.current = true;
    const publish = (view: AdministrationRead<T>) => {
      if (!abort.signal.aborted) setResult({ binding, revision, view });
    };
    void administrationRequest(account, operation, guard, {
      signal: abort.signal, forbidden: denied, body: bodyText === undefined ? undefined : JSON.parse(bodyText)
    }).then(reply => publish(reply.ok ? { status: "ready", data: reply.data } : { status: "failed", failure: reply.failure }))
      .catch(error => {
        if (!(error instanceof DOMException && error.name === "AbortError")) publish({
          status: "failed", failure: { code: "response_unavailable", status: null, outcomeUncertain: false }
        });
      }).finally(() => { if (!abort.signal.aborted) pending.current = false; });
    return () => { abort.abort(); pending.current = false; };
  }, [account, denied, operation, guard, bodyText, binding, revision, eligible]);
  const view: AdministrationRead<T> = eligible && result?.binding === binding && result.revision === revision
    ? result.view : { status: "loading" };
  return { view, retry };
}

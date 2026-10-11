import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import type { BffEnvelope, Guard } from "./bffWire";
import { requireCurrent, type BffFailure, type RequestPermit } from "./bffTransport";
import { allowanceNoticeAcknowledgement, allowanceNoticesEnvelope,
  type AllowanceNotice, type AllowanceNoticeCursor, type AllowanceNotices } from "./allowanceNoticeWire";

type View = { status: "loading" | "disabled" } | { status: "ready"; data: AllowanceNotices } | { status: "failed"; failure: BffFailure };
async function request<T>(account: AccountSession, operation: "allowanceNotices" | "allowanceNoticeAcknowledge",
  guard: Guard<BffEnvelope<T>>, body: unknown, signal: AbortSignal) {
  const lease = account.lease(), observation = account.snapshot().observation;
  const matching = () => account.snapshot().observation === observation;
  const permit: RequestPermit = { ...lease, current: () => lease.current() && matching() && !account.snapshot().busy,
    inFlight: () => (lease.inFlight?.() ?? lease.current()) && matching(),
    // Optional notice refusals stay local; an actual expired session still clears private state.
    deny: status => { if (matching() && status === 401) lease.deny?.(status); }
  };
  requireCurrent(permit, signal);
  const reply = await account.transport.request(operation, guard, permit, { body, signal });
  requireCurrent(permit, signal);
  return reply;
}
/** Mounted only within the current authenticated account observation. No polling or renewal. */
export function useAllowanceNotices(account: AccountSession) {
  const [cursor, setCursor] = useState<AllowanceNoticeCursor | null>(null);
  const [revision, setRevision] = useState(0);
  const [view, setView] = useState<View>({ status: "loading" });
  const [ackFailure, setAckFailure] = useState<BffFailure | null>(null);
  const [ackBusy, setAckBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const reading = useRef(false);
  const guard = useMemo(() => allowanceNoticesEnvelope(cursor), [cursor]);
  const refresh = useCallback(() => { if (!reading.current && !pending.current) setRevision(value => value + 1); }, []);
  useEffect(() => {
    const abort = new AbortController(); reading.current = true;
    setView({ status: "loading" }); setAckFailure(null);
    void request(account, "allowanceNotices", guard, cursor ? {
      before_created_at: cursor.created_at, before_notification_id: cursor.notification_id
    } : {}, abort.signal).then(reply => {
      if (!abort.signal.aborted) setView(reply.ok ? { status: "ready", data: reply.data } :
        reply.failure.status === 404 && reply.failure.code === "not_found" ? { status: "disabled" } :
          { status: "failed", failure: { ...reply.failure, outcomeUncertain: false } });
    }).catch(error => {
      if (!abort.signal.aborted && !(error instanceof DOMException && error.name === "AbortError"))
        setView({ status: "failed", failure: { code: "response_unavailable", status: null, outcomeUncertain: false } });
    }).finally(() => { if (!abort.signal.aborted) reading.current = false; });
    return () => { abort.abort(); reading.current = false; };
  }, [account, cursor, guard, revision]);
  useEffect(() => () => pending.current?.abort(), []);
  async function acknowledge(notice: AllowanceNotice) {
    if (pending.current || reading.current || notice.acknowledged_at !== null) return;
    const abort = new AbortController(); pending.current = abort; setAckBusy(true); setAckFailure(null);
    try {
      const reply = await request(account, "allowanceNoticeAcknowledge", allowanceNoticeAcknowledgement(notice),
        { notification_id: notice.notification_id }, abort.signal);
      if (!abort.signal.aborted) {
        if (reply.ok) setRevision(value => value + 1);
        else setAckFailure(reply.failure);
      }
    } catch (error) {
      if (!abort.signal.aborted && !(error instanceof DOMException && error.name === "AbortError"))
        setAckFailure({ code: "response_unavailable", status: null, outcomeUncertain: true });
    } finally {
      if (!abort.signal.aborted) setAckBusy(false);
      if (pending.current === abort) pending.current = null;
    }
  }
  const page = (next: AllowanceNoticeCursor | null) => { if (!reading.current && !pending.current) setCursor(next); };
  return { view, cursor, page, refresh, acknowledge, ackBusy, ackFailure };
}

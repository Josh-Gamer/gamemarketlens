import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { instant } from "./bffWire";
import type { BffFailure } from "./bffTransport";
import { administrationRequest } from "./administrationRequests";
import { administrationClock, administrationDeadline, administrationRemaining, type AdministrationDeadline } from "./administrationFreshness";
import {
  administrationAccessEnvelope, administrationSummaryEnvelope,
  type AdministrationAccess, type AdministrationAttentionSummary
} from "./administrationWire";

export type AdministrationEntry =
  | { status: "checking" | "hidden" | "denied" | "disabled" }
  | { status: "unavailable"; failure: BffFailure }
  | { status: "ready"; access: AdministrationAccess; unread: boolean | null; summaryFailure: BffFailure | null };
type Observation = { epoch: number; observation: number; entry: AdministrationEntry; summaryObservedAt?: string;
  sensitiveDeadline?: AdministrationDeadline | null };

/** Passive, bounded entry read. No storage, polling, renewal, acknowledgement or recovery. */
export function useAdministrationAccess(account: AccountSession, active = true) {
  const session = useSyncExternalStore(account.subscribe, account.snapshot);
  const [observed, setObserved] = useState<Observation | null>(null);
  const [revision, setRevision] = useState(0);
  const pending = useRef(false);
  const currentRequest = useRef<AbortController | null>(null);
  const currentSummary = useRef<AbortController | null>(null);
  const [summaryRevision, setSummaryRevision] = useState(0);
  const refreshSummary = useCallback(() => {
    currentSummary.current?.abort(); setSummaryRevision(value => value + 1);
  }, []);
  const acceptSummary = useCallback((summary: AdministrationAttentionSummary) => {
    const now = account.snapshot();
    if (now.epoch !== session.epoch || now.observation !== session.observation ||
      now.status !== "authenticated" || now.busy) return;
    currentSummary.current?.abort();
    setObserved(previous => mergeSummary(previous, session.epoch, session.observation, summary));
  }, [account, session.epoch, session.observation]);
  const eligible = active && session.status === "authenticated" && !session.busy;
  const deny = useCallback(() => {
    currentRequest.current?.abort();
    currentSummary.current?.abort();
    pending.current = false;
    const now = account.snapshot();
    setObserved({ epoch: now.epoch, observation: now.observation, entry: { status: "denied" } });
  }, [account]);
  const retry = useCallback(() => { if (!pending.current) setRevision(value => value + 1); }, []);
  useEffect(() => {
    if (!eligible) { setObserved(null); pending.current = false; return; }
    const abort = new AbortController();
    currentRequest.current = abort;
    const epoch = session.epoch, observation = session.observation;
    pending.current = true;
    setObserved(null);
    const current = () => !abort.signal.aborted && account.snapshot().epoch === epoch &&
      account.snapshot().observation === observation && account.snapshot().status === "authenticated" &&
      !account.snapshot().busy;
    const started = administrationClock();
    const publish = (entry: AdministrationEntry) => {
      if (current()) setObserved({ epoch, observation, entry, sensitiveDeadline:
        entry.status === "ready" ? administrationDeadline(entry.access, started) : null });
    };
    let denied = false;
    const forbidden = () => { denied = true; if (current()) deny(); };
    void (async () => {
      try {
        const options = { signal: abort.signal, forbidden };
        const access = await administrationRequest(account, "administrationAccess", administrationAccessEnvelope, options);
        if (!current() || denied) return;
        if (!access.ok) {
          publish(access.failure.status === 404 && access.failure.code === "not_found"
            ? { status: "disabled" } : { status: "unavailable", failure: access.failure });
          return;
        }
        publish({ status: "ready", access: access.data, unread: null, summaryFailure: null });
      } catch (error) {
        if (current() && !denied) publish({ status: "unavailable", failure: {
          code: error instanceof DOMException && error.name === "AbortError" ? "session_changed" : "response_unavailable",
          status: null, outcomeUncertain: false
        } });
      } finally { if (!abort.signal.aborted) pending.current = false; }
    })();
    return () => {
      abort.abort(); pending.current = false;
      if (currentRequest.current === abort) currentRequest.current = null;
    };
  }, [account, deny, eligible, session.epoch, session.observation, revision]);
  const entry: AdministrationEntry = !eligible ? { status: "hidden" }
    : observed?.epoch === session.epoch && observed.observation === session.observation
      ? observed.entry : { status: "checking" };
  const access = entry.status === "ready" ? entry.access : null;
  const deadline = entry.status === "ready" ? observed?.sensitiveDeadline ?? null : null;
  const readExpired = access?.confirmation_covers_reads === true && administrationRemaining(deadline) <= 0;
  useEffect(() => {
    if (!access?.reauthenticated || readExpired) return;
    const abort = new AbortController();
    currentSummary.current = abort;
    const epoch = session.epoch, observation = session.observation;
    const publish = (unread: boolean | null, summaryFailure: BffFailure | null) => {
      if (abort.signal.aborted) return;
      setObserved(previous => previous?.epoch === epoch && previous.observation === observation &&
        previous.entry.status === "ready" && previous.entry.access === access
        ? { ...previous, entry: { ...previous.entry, unread, summaryFailure } } : previous);
    };
    void administrationRequest(account, "administrationSummary", administrationSummaryEnvelope,
      { signal: abort.signal, forbidden: deny }).then(reply => {
        if (abort.signal.aborted) return;
        if (reply.ok) setObserved(previous => mergeSummary(previous, epoch, observation, reply.data));
        else publish(null, reply.failure);
      })
      .catch(error => {
        if (!(error instanceof DOMException && error.name === "AbortError"))
          publish(null, { code: "response_unavailable", status: null, outcomeUncertain: false });
      });
    return () => {
      abort.abort();
      if (currentSummary.current === abort) currentSummary.current = null;
    };
  }, [account, access, deny, readExpired, session.epoch, session.observation, summaryRevision]);
  const [, tick] = useState(0);
  useEffect(() => {
    if (!deadline) return;
    let timer: number | undefined;
    const update = () => {
      window.clearTimeout(timer);
      tick(value => value + 1);
      const remaining = administrationRemaining(deadline);
      if (remaining > 0) timer = window.setTimeout(update, Math.ceil(remaining));
    };
    timer = window.setTimeout(update, Math.ceil(administrationRemaining(deadline)));
    document.addEventListener("visibilitychange", update);
    return () => { window.clearTimeout(timer); document.removeEventListener("visibilitychange", update); };
  }, [deadline]);
  const canUseSensitiveAccess = () => {
    const now = account.snapshot();
    return !pending.current && entry.status === "ready" && entry.access.reauthenticated &&
      now.status === "authenticated" && !now.busy && now.epoch === observed?.epoch &&
      now.observation === observed.observation && administrationRemaining(deadline) > 0;
  };
  const visibleEntry = readExpired && entry.status === "ready" ? {
    ...entry, access: { ...entry.access, reauthenticated: false, sensitive_expires_at: null }, unread: null, summaryFailure: null
  } : entry;
  return { entry: visibleEntry, retry, deny, refreshSummary, acceptSummary,
    sensitiveFresh: canUseSensitiveAccess(), canUseSensitiveAccess, refreshSensitiveAccess: () => tick(value => value + 1) };
}

function mergeSummary(previous: Observation | null, epoch: number, observation: number,
  summary: AdministrationAttentionSummary): Observation | null {
  if (!previous || previous.epoch !== epoch || previous.observation !== observation || previous.entry.status !== "ready")
    return previous;
  const old = previous.summaryObservedAt;
  if (old && instant(old)! > instant(summary.observed_at)!) return previous;
  const unread = old && instant(old) === instant(summary.observed_at)
    ? previous.entry.unread === true || summary.has_unread : summary.has_unread;
  return { ...previous, summaryObservedAt: summary.observed_at, entry: { ...previous.entry, unread, summaryFailure: null } };
}

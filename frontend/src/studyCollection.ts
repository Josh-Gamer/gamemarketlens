import { keys, type Guard } from "./bffWire";
import type { AccountSession } from "./accountSession";
import type { Position } from "./studyProgress";

type Monitoring = "running" | "observing" | "resumable" | "proposed";
export type Collection = "ready" | Monitoring | "approved" | "unknown";
export type Checking = Monitoring | "submitting" | "reconnecting" | "checking" | "serverUnconfirmed" | "checkTimeout";
export type CheckResult = "checkStopped" | "checkExpired" | "unconfirmed" | "unknown" | "observed";
interface Attempt { initial: Position; latest: "ready" | Monitoring | "approved" | "sealed" }
interface Tracker {
  pending: Map<string, Attempt>;
  show: (state: Checking) => void;
}

// Preserve the original cursor and confirmed milestones across route changes.
// Only the service can take over a task. The browser can check its progress.
const bySession = new WeakMap<AccountSession, Map<string, Attempt>>();
export function collectionTracker(account: AccountSession, show: Tracker["show"]): Tracker {
  let pending = bySession.get(account);
  if (!pending) {
    pending = new Map();
    bySession.set(account, pending);
    account.cleanupOnInvalidation(() => bySession.delete(account));
  }
  return { pending, show };
}

export const monitoring = (value: unknown): value is Monitoring =>
  value === "running" || value === "observing" || value === "resumable" || value === "proposed";

export function collectionPhase(value: unknown, lane: unknown, phase: unknown): boolean {
  if (lane !== 2) return false;
  if (value === "unknown") return phase === "blocked";
  return phase === "advance" && (value === "ready" || monitoring(value) || value === "approved");
}

export type CollectionRequest = { action: "read" } |
  { action: "advance" | "progress"; ticket: string; expected: string };
type Send = <T>(fields: CollectionRequest, guard: Guard<T>) => Promise<T | undefined>;
type Progress = { status: Collection | "sealed"; ticket: string; cursor: string };

function nextCheck(signal: AbortSignal) {
  return new Promise<void>(resolve => {
    const timer = setTimeout(finish, 4000);
    function finish() {
      clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    }
    signal.addEventListener("abort", finish, { once: true });
    if (signal.aborted) finish();
  });
}

// The durable request is keyed by registration, ticket and the pre-collection cursor.
// A missing reply or a server handoff only permits reads under the original session.
export async function followCollection(
  initial: Position, submit: boolean, key: string, tracker: Tracker, send: Send,
  position: Guard<Position>, report: (next: Position) => void, signal: AbortSignal, stopping: () => boolean,
  checkSession: () => Promise<boolean>
): Promise<CheckResult> {
  const { ticket, cursor, collection } = initial;
  if (!ticket || !position(initial) || (collection !== "ready" && !monitoring(collection))) {
    throw new Error("Missing collection position.");
  }
  const bound = (v: unknown): v is Record<string, unknown> =>
    keys(v, ["status", "ticket", "cursor"]) && v.ticket === ticket && v.cursor === cursor;
  const accepted = (v: unknown): v is { status: "accepted" } => bound(v) && v.status === "accepted";
  const progress = (v: unknown): v is Progress => bound(v) &&
    (v.status === "ready" || monitoring(v.status) ||
      v.status === "approved" || v.status === "sealed" || v.status === "unknown");
  const request = { ticket, expected: cursor };
  const previous = tracker.pending.get(key);
  if (submit && (collection !== "ready" || previous)) throw new Error("Collection already started.");
  const attempt: Attempt = previous ?? { initial, latest: collection };
  tracker.pending.set(key, attempt);
  const stopped = () => signal.aborted || stopping() || tracker.pending.get(key) !== attempt;
  if (submit) {
    tracker.show("submitting");
    const reply = await send({ action: "advance", ...request }, accepted);
    if (stopped()) return "checkStopped";
    if (reply) attempt.latest = "running";
    else tracker.show("reconnecting");
  }

  // Bound only this page's monitoring. No server clock or authorization changes.
  if (monitoring(attempt.latest)) tracker.show(attempt.latest);
  else if (!submit) tracker.show("checking");
  let confirmed = false;
  let absent = 0;
  for (let read = 0; read < 60; read++) {
    if (read) await nextCheck(signal);
    if (stopped()) return "checkStopped";
    let result = await send({ action: "progress", ...request }, progress);
    if (stopped()) return "checkStopped";
    if (!result) { tracker.show("reconnecting"); continue; }
    if (!confirmed && (result.status === "observing" || result.status === "resumable")) {
      if (attempt.latest === "proposed" || attempt.latest === "approved" || attempt.latest === "sealed") {
        return "unconfirmed";
      }
      // Recheck the original session once per visit, then reread the same cursor.
      // Neither the status nor the session check can authorize a browser takeover.
      attempt.latest = result.status;
      tracker.show(result.status);
      if (!await checkSession()) return "unconfirmed";
      if (stopped()) return "checkStopped";
      confirmed = true;
      result = await send({ action: "progress", ...request }, progress);
      if (stopped()) return "checkStopped";
      if (!result) { tracker.show("reconnecting"); continue; }
    }
    if (result.status === "unknown") return "unknown";
    if (result.status === "ready") {
      // A read may race a commit. Missing acceptance does not prove non-dispatch.
      if (attempt.latest !== "ready" || ++absent === 3) return "unconfirmed";
      tracker.show("checking");
      continue;
    }
    if (monitoring(result.status)) {
      if (attempt.latest === "approved" || attempt.latest === "sealed" ||
        (attempt.latest === "proposed" && result.status !== "proposed")) return "unconfirmed";
      attempt.latest = result.status;
      tracker.show(result.status);
      continue;
    }
    if (attempt.latest === "sealed" && result.status !== "sealed") return "unconfirmed";
    attempt.latest = result.status;
    const next = await send({ action: "read" }, position);
    if (stopped()) return "checkStopped";
    if (!next) { tracker.show("reconnecting"); continue; }
    if (next.lane !== 2 || next.ticket !== ticket || next.cursor === cursor ||
      next.contacts !== initial.contacts ||
      (result.status === "approved"
        ? next.collection !== "approved" || next.head !== initial.head
        : next.collection !== undefined || next.head === initial.head)) return "unconfirmed";
    tracker.pending.delete(key);
    report(next);
    return "observed";
  }
  return "checkExpired";
}

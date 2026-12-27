import type { AccountSession } from "./accountSession";
import { PANEL_READ_MS, sha256Hex, type BffFailure } from "./bffTransport";
import { refusalNotice } from "./requestRefusal";
import { TRANSPORT_MESSAGES } from "./transportDiagnostics";
import { envelopeGuard, HISTORY_ERRORS, keys, uuid, type Guard } from "./bffWire";
import { collectionPhase, collectionTracker, followCollection, monitoring,
  type Checking, type CheckResult, type Collection, type CollectionRequest } from "./studyCollection";

type Phase = "enter" | "advance" | "inventory" | "release" | "blocked" | "complete";
export interface Position {
  collection?: Collection;
  panel?: "absent" | "recovering" | "accepted" | "inactive" | "reconcile";
  status: Phase;
  lane: number;
  ticket: string | null;
  cursor: string;
  head: string | null;
  contacts: number;
  subjects?: number;
  planned?: string;
  review?: "prepare" | "waiting";
  inherited?: 2 | 3;
}
type Halt = "unknown" | "invalid" | "failed" | "admission" | "complete";
type Receipt = { status: "recorded" | "wait" | "answered" | "pending" | "closed" | Halt };

export class StudyHalt extends Error {
  readonly reason: Halt;
  constructor(reason: Halt) {
    super("Study stopped for reconciliation.");
    this.reason = reason;
  }
}
export type Instruction =
  | { action: "stage" | "register" }
  | { action: "read"; restoring?: true }
  | { action: "enter"; position: Position; permission: string }
  | { action: "inventory" | "advance" | "release"; position: Position };

export const seal = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
export const identifier = (v: unknown): v is string => uuid(v) && /[1-9a-f]/.test(v);

function position(v: unknown): v is Position {
  const complete = typeof v === "object" && v !== null && "status" in v && v.status === "complete";
  const planned = typeof v === "object" && v !== null && "planned" in v;
  const review = typeof v === "object" && v !== null && "review" in v;
  const inherited = typeof v === "object" && v !== null && "inherited" in v;
  const collection = typeof v === "object" && v !== null && "collection" in v;
  const panel = typeof v === "object" && v !== null && "panel" in v;
  if (!keys(v, ["status", "lane", "ticket", "cursor", "head", "contacts",
    ...(panel ? ["panel"] : []), ...(collection ? ["collection"] : []), ...(complete ? ["subjects"] : []),
    ...(planned ? ["planned"] : []), ...(review ? ["review"] : []),
    ...(inherited ? ["inherited"] : [])]) ||
    (panel && (v.lane !== 0 || (v.panel === "absent"
      ? v.status !== "advance" || v.contacts !== 0
      : v.status !== "blocked" || (v.panel === "recovering"
        ? v.contacts !== 0
        : v.panel !== "accepted" && v.panel !== "inactive" && v.panel !== "reconcile")))) ||
    (inherited && (!review || (v.inherited !== 2 && v.inherited !== 3) || v.lane !== 2)) ||
    (collection && !collectionPhase(v.collection, v.lane, v.status)) ||
    (review && (v.status !== "inventory" ||
      !((v.lane === 1 && v.contacts === 0) ||
        (v.lane === 2 && typeof v.contacts === "number" &&
          (v.inherited === 3 ? v.contacts === 0 : v.contacts >= (inherited ? 1 : 3)))) ||
      (v.review !== "prepare" && v.review !== "waiting"))) ||
    (planned && (v.status !== "enter" || (v.lane !== 0 && v.lane !== 1 && v.lane !== 2) ||
      !identifier(v.planned) || v.planned === v.ticket)) ||
    (complete && (typeof v.subjects !== "number" || !Number.isInteger(v.subjects) || v.subjects < 1 || v.subjects > 64)) ||
    typeof v.lane !== "number" || !Number.isInteger(v.lane) || v.lane < 0 || v.lane > 64 ||
    typeof v.contacts !== "number" || !Number.isInteger(v.contacts) || v.contacts < 0 || v.contacts > 64 * 731 ||
    typeof v.status !== "string" || !["enter", "advance", "inventory", "release", "blocked", "complete"].includes(v.status) ||
    !seal(v.cursor) || (v.status === "complete" && v.lane !== 0) || (v.status === "inventory" && v.lane === 0)) return false;
  if (v.status === "enter" && v.lane === 1) return v.ticket === null && v.head === null && v.contacts === 0;
  if (v.status === "release" && (v.lane !== 1 || v.contacts !== 0 || v.cursor === v.head)) return false;
  return seal(v.head) && identifier(v.ticket);
}

function manualRead(v: unknown): v is Position | { status: "previewed" } {
  return (keys(v, ["status"]) && v.status === "previewed") || position(v);
}

const receipt = (v: unknown): v is Receipt => keys(v, ["status"]) && typeof v.status === "string" &&
  ["recorded", "wait", "answered", "pending", "closed", "unknown", "invalid", "failed", "admission", "complete"].includes(v.status);

export class StudyRefusal extends Error {
  readonly display: { notice?: string; detail?: string; requestId?: string; lookupFailed?: boolean };
  constructor(failure: BffFailure, lookupFailed = false) {
    super("Study command failed.");
    this.display = {
      notice: refusalNotice(failure), detail: lookupFailed ? undefined : TRANSPORT_MESSAGES[failure.code],
      lookupFailed,
      requestId: failure.diagnostic?.requestId
    };
  }
}

// Only the two reads needed to rediscover a durable task can use this retry.
// Keep a single session permit and a finite retry budget, even across online events.
async function recoveryRead<T>(
  account: AccountSession, signal: AbortSignal, registration: string | null, guard: Guard<T>,
  stopping: () => boolean, show?: (state: Checking) => void, panel = false
): Promise<T | undefined> {
  const permit = account.lease();
  const panelReadUntil = panel ? performance.now() + PANEL_READ_MS : undefined;
  const experiment = "controlled-pair-v1";
  const body = registration === null ? { experiment, action: "locate" } : { experiment, action: "read", registration };
  for (const delay of [1000, 2000, 4000, 0]) {
    if (!permit.current()) await permit.confirmed?.(signal);
    if (signal.aborted || !permit.current() || stopping()) return;
    const response = await account.transport.request(panel ? "panelRead" : "qualityStudy",
      envelopeGuard(guard, HISTORY_ERRORS), permit, { body, signal, panelReadUntil });
    if (signal.aborted || !permit.current() || stopping()) return;
    if (response.ok) return response.data;
    const { code, status } = response.failure;
    const transient = status === null && (code === "network_unavailable" || code === "response_timeout");
    if (!delay || !transient || (panelReadUntil !== undefined &&
        (code === "response_timeout" || performance.now() + delay >= panelReadUntil))) {
      throw new StudyRefusal(response.failure, transient);
    }
    show?.(code === "response_timeout" ? "checkTimeout" : "reconnecting");
    // An offline browser can exhaust short backoffs before the network returns.
    // Wait for the online signal within this read budget and keep the attempt cap.
    const wait = panelReadUntil !== undefined && !navigator.onLine
      ? Math.min(30_000, panelReadUntil - performance.now()) : delay;
    await new Promise<void>(resolve => {
      const timer = setTimeout(finish, wait);
      function finish() {
        clearTimeout(timer);
        signal.removeEventListener("abort", finish);
        window.removeEventListener("online", finish);
        resolve();
      }
      signal.addEventListener("abort", finish, { once: true });
      window.addEventListener("online", finish, { once: true });
      if (signal.aborted) finish();
    });
  }
}

// Keep an attempted registration read-only through route changes, even if
// its first read races a commit. The durable record remains authoritative.
type PanelRecord = { ticket: string | null; contacts: number };
const bySession = new WeakMap<AccountSession, Map<string, PanelRecord>>();
export const panelReadOnly = (account: AccountSession, registration: string) =>
  bySession.get(account)?.has(registration) === true;

function panelRecords(account: AccountSession) {
  let records = bySession.get(account);
  if (!records) {
    records = new Map();
    bySession.set(account, records);
    account.cleanupOnInvalidation(() => bySession.delete(account));
  }
  return records;
}

function panelReadback(value: Position): boolean {
  return value.status === "complete" || (value.status === "blocked" && !!value.panel);
}

// No registration, session identifier or task reference in browser storage.
export async function locateStudy(account: AccountSession, signal: AbortSignal) {
  type Located = { found: false } | { found: true; registration: string; panel?: true };
  const found = (v: unknown): v is Located =>
    (keys(v, ["found"]) && v.found === false) ||
    ((keys(v, ["found", "registration"]) || (keys(v, ["found", "registration", "panel"]) && v.panel === true)) &&
      v.found === true && seal(v.registration));
  const records = panelRecords(account);
  const response = await recoveryRead(account, signal, null, found, () => false);
  if (response?.found) {
    if (response.panel && !records.has(response.registration)) {
      records.set(response.registration, { ticket: null, contacts: 0 });
    }
    return response.registration;
  }
}

export type StudyCheck = Checking | "panelTimeout" | "panelRefused";

export async function command(
  account: AccountSession, registration: string, instruction: Instruction, signal: AbortSignal,
  report: (value: Position) => void, stopping: () => boolean, show: (state: StudyCheck) => void
): Promise<"staged" | "previewed" | "awaitingLink" | "stopped" | "released" | "accepted" |
  "recovering" | "panelUnconfirmed" | CheckResult> {
  if (!seal(registration)) throw new Error("Invalid registration.");
  const permit = account.lease();
  let missing: Checking = "reconnecting";
  const tracker = collectionTracker(account, state => show(state === "reconnecting" ? missing : state));
  const key = account.snapshot().epoch + "/" + registration;
  const current = () => {
    if (signal.aborted || !permit.current()) throw new Error("Study session ended.");
  };
  async function exchange<T>(fields: Record<string, string>, guard: Guard<T>, short: boolean) {
    current();
    const body = { experiment: "controlled-pair-v1", registration, ...fields };
    // Same authenticated route. Small collection receipts use the 30 s response bound.
    const response = await account.transport.request(short ? "qualityStudy" : "pairedStudy",
      envelopeGuard(guard, HISTORY_ERRORS), permit, { body, signal });
    current();
    return response;
  }
  async function send<T>(fields: Record<string, string>, guard: Guard<T>) {
    const response = await exchange(fields, guard, false);
    if (!response.ok) throw new StudyRefusal(response.failure);
    return response.data;
  }
  async function durableRequest<T>(fields: CollectionRequest, guard: Guard<T>) {
    // A soft foreground check may overlap a poll. Await only the same session.
    if (fields.action !== "advance" && !permit.current()) {
      await permit.confirmed?.(signal);
      if (stopping()) return undefined;
    }
    const response = await exchange(fields, guard, true);
    if (response.ok) return response.data;
    const { code, status, diagnostic } = response.failure;
    if (diagnostic?.errorClass === "outcome_unknown") {
      missing = "serverUnconfirmed";
      return undefined;
    }
    if (status === null && (code === "network_unavailable" || code === "response_timeout")) {
      missing = code === "response_timeout" ? "checkTimeout" : "reconnecting";
      return undefined;
    }
    throw new StudyRefusal(response.failure);
  }
  const checkSession = async () => {
    current();
    const before = account.snapshot();
    if (before.busy) return false;
    await account.check();
    const after = account.snapshot();
    return permit.current() && !after.busy && after.observation > before.observation;
  };
  const follow = (initial: Position, submit: boolean) =>
    followCollection(initial, submit, key, tracker, durableRequest, position, report, signal, stopping, checkSession);
  const observe = async () => {
    const value = await send({ action: "read" }, position);
    report(value);
    return value;
  };
  const panels = panelRecords(account);
  const readPanel = async (refusal?: BffFailure) => {
    const next = await recoveryRead(account, signal, registration, position, stopping, show, true);
    if (!next) return "checkStopped" as const;
    current();
    const previous = panels.get(registration);
    if (!previous || (previous.ticket !== null && next.ticket !== previous.ticket) ||
        next.contacts < previous.contacts) return "panelUnconfirmed" as const;
    if (!panelReadback(next)) {
      // A missing record alone cannot prove that a write was rejected.
      if (refusal && next.panel === "absent") throw new StudyRefusal(refusal);
      return "panelUnconfirmed" as const;
    }
    panels.set(registration, { ticket: next.ticket, contacts: next.contacts });
    report(next);
    return "observed" as const;
  };
  const action = instruction.action;
  if (panels.has(registration)) {
    if (action !== "read") throw new Error("Only check the original panel.");
    return readPanel();
  }
  const pending = tracker.pending.get(key);
  if (pending) {
    if (action !== "read") throw new Error("Check the previous collection.");
    return follow(pending.initial, false);
  }
  if (!("position" in instruction)) {
    let observed: Position;
    if (instruction.action === "read") {
      const next = instruction.restoring
        ? await recoveryRead(account, signal, registration, position, stopping, show)
        : await send({ action: "read" }, manualRead);
      if (!next) return "checkStopped";
      current();
      if (panels.has(registration)) return "panelUnconfirmed";
      if (next.status === "previewed") return "previewed";
      if (next.panel && (instruction.restoring || panelReadback(next))) {
        panels.set(registration, { ticket: next.ticket, contacts: next.contacts });
      }
      // A located task may already be registered. Never present it as a new start.
      if (instruction.restoring && !panelReadback(next) && (!next.collection || next.collection === "ready")) {
        return next.lane === 0 ? "panelUnconfirmed" : "unconfirmed";
      }
      observed = next;
    } else {
      // Reject obsolete recovery commands even from an untyped caller.
      if (action !== "stage" && action !== "register") throw new Error("Unsupported study command.");
      if ((await send({ action }, receipt)).status !== "recorded") throw new Error("No confirmation.");
      if (action === "stage") return "staged";
      observed = await send({ action: "read" }, position);
    }
    // Only a verified read can carry the registration cursor. Its pointer
    // identifies sealed research, not an active ticket or a model contact.
    if (observed.status === "blocked" && observed.lane === 1 && observed.contacts === 0 && !observed.collection) {
      const bytes = new TextEncoder().encode(JSON.stringify(["panel-registration-v2", registration]));
      const cursor = await sha256Hex(bytes);
      current();
      if (panels.has(registration)) return "panelUnconfirmed";
      if (observed.cursor === cursor) return "awaitingLink";
    }
    report(observed);
    if (action === "read" && monitoring(observed.collection)) return follow(observed, false);
    return "observed";
  }
  let active = instruction.position;
  if (active.status !== action || !position(active) || active.review === "waiting") throw new Error("Wrong phase.");
  if (active.collection && active.collection !== "approved") {
    if (active.collection !== "ready" || stopping()) throw new Error("Collection cannot start.");
    return follow(active, true);
  }
  if (active.panel === "absent") {
    // Record the attempt before yielding. Only a Worker can resume an intent.
    const { ticket, cursor } = active;
    if (action !== "advance" || !identifier(ticket) || stopping()) throw new Error("Invalid panel start.");
    const receipt = (v: unknown): v is { status: "recovering" | "accepted" } =>
      keys(v, ["status", "ticket", "cursor"]) && (v.status === "recovering" || v.status === "accepted") &&
      v.ticket === ticket && v.cursor === cursor;
    current();
    panels.set(registration, { ticket, contacts: active.contacts });
    const body = { experiment: "controlled-pair-v1", registration, action, ticket, expected: cursor };
    const reply = await account.transport.request("panelStart", envelopeGuard(receipt, HISTORY_ERRORS),
      permit, { body, signal });
    current();
    if (reply.ok) return reply.data.status;
    const { status, code, diagnostic } = reply.failure;
    // Even a 403 can follow a commit. The read requires its own permission.
    if (status === 403) show("panelRefused");
    else if (code === "response_timeout") show("panelTimeout");
    else if (code === "network_unavailable") show("reconnecting");
    else if (diagnostic?.errorClass === "outcome_unknown" || (status ?? diagnostic?.httpStatus ?? 0) >= 500 ||
        diagnostic?.check === "panel_missing_body" || diagnostic?.check === "panel_decode") show("serverUnconfirmed");
    else throw new StudyRefusal(reply.failure);
    return readPanel(status === 403 ? reply.failure : undefined);
  }
  if (action === "release") {
    if (!identifier(active.ticket)) throw new Error("Missing release ticket.");
    const released = (v: unknown): v is { status: "released" } => keys(v, ["status"]) && v.status === "released";
    await send({ action, ticket: active.ticket, expected: active.cursor }, released);
    return "released";
  }
  if (instruction.action === "enter") {
    const { permission } = instruction;
    if (!identifier(permission)) throw new Error("Missing permission.");
    const ticket = active.planned ?? crypto.randomUUID();
    if (ticket === permission) throw new Error("Wrong permission.");
    const admitted = await send({ action, permission, ticket, lane: String(active.lane), expected: active.cursor }, receipt);
    if (admitted.status !== "recorded") throw new Error("Admission unconfirmed.");
    const next = await observe();
    // A committed first ticket waits for a separate, independently checked claim.
    const pending = active.planned && active.lane === 1 && next.status === "blocked" && next.contacts === 0;
    if (next.ticket !== ticket || next.lane !== active.lane || (!pending && next.status !== "advance") ||
      (active.planned && active.lane === 0 && next.panel !== "absent")) {
      throw new Error("Ticket changed.");
    }
    return "observed";
  }

  // Continue only after an acknowledged transition and a fresh, different position.
  // A receipt for a scheduled retrieval never permits a second model submission.
  const seen = new Set<string>();
  for (let step = 0; step < 1024; step++) {
    current();
    if (stopping()) return "stopped";
    const { ticket, cursor } = active;
    if (!identifier(ticket) || seen.has(cursor)) throw new Error("Stale position.");
    seen.add(cursor);
    const result = await send({ action, ticket, expected: cursor }, receipt);
    switch (result.status) {
      case "unknown": case "failed": case "invalid": case "admission": case "complete":
        throw new StudyHalt(result.status);
    }
    if (action === "inventory" && active.review === "prepare") {
      if (result.status !== "wait") throw new Error("Review lease unconfirmed.");
      const held = await observe();
      if (held.status !== "inventory" || held.review !== "waiting" || held.ticket !== ticket ||
        held.lane !== active.lane || held.contacts !== active.contacts || held.inherited !== active.inherited ||
        held.head !== active.head || held.cursor !== cursor) throw new Error("Review position changed.");
      return "observed";
    }
    if (action === "inventory" && result.status !== "recorded") throw new Error("No inventory receipt.");
    if (result.status === "pending" && !stopping()) await new Promise(resolve => setTimeout(resolve, 2100));
    const next = await observe();
    if (next.collection) {
      if (next.ticket !== active.ticket || next.lane !== active.lane || next.contacts < active.contacts ||
          next.cursor === cursor) throw new Error("Collection binding changed.");
      // An observer must be ready before the operator explicitly starts collection.
      if (stopping()) return "stopped";
      if (monitoring(next.collection)) return follow(next, false);
      return "observed";
    }
    if (stopping() || result.status === "wait") return "stopped";
    if (action === "inventory" || result.status === "closed" || next.status !== "advance") return "observed";
    if (active.ticket !== next.ticket || active.lane !== next.lane || next.contacts < active.contacts) {
      throw new Error("Study binding changed.");
    }
    if (next.panel) return "observed";
    active = next;
  }
  return "stopped";
}

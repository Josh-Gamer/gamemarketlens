import type { AccountSession } from "./accountSession";
import type { BffFailure } from "./bffTransport";
import { refusalNotice } from "./requestRefusal";
import { TRANSPORT_MESSAGES } from "./transportDiagnostics";
import { envelopeGuard, HISTORY_ERRORS, keys, uuid, type Guard } from "./bffWire";

type Phase = "enter" | "advance" | "inventory" | "release" | "blocked" | "complete";
export interface Position {
  status: Phase;
  lane: number;
  ticket: string | null;
  cursor: string;
  head: string | null;
  contacts: number;
  subjects?: number;
  planned?: string;
  review?: "prepare" | "waiting";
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
  | { action: "stage" | "register" | "read" }
  | { action: "enter"; position: Position; permission: string }
  | { action: "inventory" | "advance" | "release"; position: Position };

export const seal = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
export const identifier = (v: unknown): v is string => uuid(v) && /[1-9a-f]/.test(v);

function position(v: unknown): v is Position {
  const complete = typeof v === "object" && v !== null && "status" in v && v.status === "complete";
  const planned = typeof v === "object" && v !== null && "planned" in v;
  const review = typeof v === "object" && v !== null && "review" in v;
  if (!keys(v, ["status", "lane", "ticket", "cursor", "head", "contacts",
    ...(complete ? ["subjects"] : []), ...(planned ? ["planned"] : []), ...(review ? ["review"] : [])]) ||
    (review && (v.status !== "inventory" ||
      !((v.lane === 1 && v.contacts === 0) ||
        (v.lane === 2 && typeof v.contacts === "number" && v.contacts >= 3)) ||
      (v.review !== "prepare" && v.review !== "waiting"))) ||
    (planned && (v.status !== "enter" || (v.lane !== 1 && v.lane !== 2) ||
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

const receipt = (v: unknown): v is Receipt => keys(v, ["status"]) && typeof v.status === "string" &&
  ["recorded", "wait", "answered", "pending", "closed", "unknown", "invalid", "failed", "admission", "complete"].includes(v.status);

export class StudyRefusal extends Error {
  readonly display: { notice?: string; detail?: string; requestId?: string };
  constructor(failure: BffFailure) {
    super("Study command failed.");
    this.display = {
      notice: refusalNotice(failure), detail: TRANSPORT_MESSAGES[failure.code],
      requestId: failure.diagnostic?.requestId
    };
  }
}

export async function command(
  account: AccountSession, registration: string, instruction: Instruction, signal: AbortSignal,
  report: (value: Position) => void, stopping: () => boolean
): Promise<"staged" | "stopped" | "observed" | "released"> {
  if (!seal(registration)) throw new Error("Invalid registration.");
  const permit = account.lease();
  const current = () => {
    if (signal.aborted || !permit.current()) throw new Error("Study session ended.");
  };
  async function send<T>(fields: Record<string, string>, guard: Guard<T>) {
    current();
    const body = { experiment: "controlled-pair-v1", registration, ...fields };
    const response = await account.transport.request("pairedStudy", envelopeGuard(guard, HISTORY_ERRORS),
      permit, { body, signal });
    current();
    if (!response.ok) throw new StudyRefusal(response.failure);
    return response.data;
  }
  const observe = async () => {
    const value = await send({ action: "read" }, position);
    report(value);
    return value;
  };
  const action = instruction.action;
  if (!("position" in instruction)) {
    if (action === "read") { await observe(); return "observed"; }
    if ((await send({ action }, receipt)).status !== "recorded") throw new Error("No confirmation.");
    if (action === "stage") return "staged";
    await observe();
    return "observed";
  }
  let active = instruction.position;
  if (active.status !== action || !position(active) || active.review === "waiting") throw new Error("Wrong phase.");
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
    if (next.ticket !== ticket || next.lane !== active.lane || (!pending && next.status !== "advance")) {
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
        held.lane !== active.lane || held.contacts !== active.contacts ||
        held.head !== active.head || held.cursor !== cursor) throw new Error("Review position changed.");
      return "observed";
    }
    if (action === "inventory" && result.status !== "recorded") throw new Error("No inventory receipt.");
    if (result.status === "pending" && !stopping()) await new Promise(resolve => setTimeout(resolve, 2100));
    const next = await observe();
    if (stopping() || result.status === "wait") return "stopped";
    if (action === "inventory" || result.status === "closed" || next.status !== "advance") return "observed";
    if (active.ticket !== next.ticket || active.lane !== next.lane || next.contacts < active.contacts) {
      throw new Error("Study binding changed.");
    }
    active = next;
  }
  return "stopped";
}

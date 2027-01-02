import type { ChoiceDeadline } from "./bffTransport";
import { isRequestId, TransportValidationError } from "./transportDiagnostics";

export const READY_HEADER = "X-GML-Standing-Ready";
export const READY_MODE = "pair-ms-v1";
// The signed notification can permit submission only. It never extends a lease.
const NOTIFICATION_MS = 8_000;
// The deployment requires an independent UTC difference under two seconds.
// Apply that uncertainty once to the server's absolute UTC deadline.
const READY_CLOCK_UNCERTAINTY_MS = 2_000;
type Step = 1 | 2 | 3 | 4;
type Phase = "waiting" | "submitting";
type ReadyStep = 1 | 4;
type Pick = { id: number; name: string };
type Slot = { step: Step; choice?: ChoiceDeadline };

export function timeLeft(end: ChoiceDeadline) {
  return Math.min(end.utcMs - Date.now(), end.monotonicMs - performance.now());
}

function reject(): never {
  throw new Error("Ready binding unavailable.");
}

export class ReadyNotice {
  #state?: Phase;
  #listeners = new Set<() => void>();
  subscribe = (listener: () => void) => {
    this.#listeners.add(listener);
    return () => { this.#listeners.delete(listener); };
  };
  snapshot = () => this.#state;
  update(phase: Phase) {
    this.#state = phase;
    for (const listener of this.#listeners) listener();
  }
}

export type ReadyOffer = {
  notice?: ReadyNotice;
  confirmed(): void;
};
export type BindChoice = (selection: object, row: Pick, end: ChoiceDeadline) => ReadyOffer;

// One instance per original pair of name pins and continuous login. Each
// claim is consumed before its first await. No UI or retry can reset it.
export class ReadyPair {
  #next: Step | undefined = 1;
  #selections = new WeakMap<object, Pick & { end: ChoiceDeadline; consume(): void }>();
  readonly first = new ReadyNotice();
  readonly fourth = new ReadyNotice();

  available(step: 1 | 3) {
    return this.#next === step;
  }

  claim(name: 1 | 3 | undefined, original: unknown, wire: string): Slot {
    const step = this.#next;
    if (!step) return reject();
    if (step === 1 || step === 3) {
      if (name !== step) return reject();
      this.#next = undefined;
      return { step };
    }
    if (name || !original || typeof original !== "object" || !("selection" in original)) return reject();
    const selection = original.selection;
    if (!selection || typeof selection !== "object") return reject();
    const chosen = this.#selections.get(selection);
    if (!chosen || !(timeLeft(chosen.end) > 0) || wire !== JSON.stringify({
      action: "review_profile", igdb_id: chosen.id, selected_title: chosen.name, selection
    })) return reject();
    this.#selections.delete(selection);
    chosen.consume();
    this.#next = undefined;
    return { step, choice: chosen.end };
  }

  // Bind only the actual qualified row after its name receipt was confirmed.
  // Once the offer expires its selection is no longer held by the transport.
  binder(step: 1 | 3, challenge: string): BindChoice {
    let bound = false;
    return (selection, row, end) => {
      if (bound || this.#next || !("challenge" in selection) || selection.challenge !== challenge ||
          !(timeLeft(end) > 0)) return reject();
      bound = true;
      let consumed = false;
      this.#selections.set(Object.freeze(selection), { id: row.id, name: row.name, end, consume: () => { consumed = true; } });
      this.#next = step === 1 ? 2 : 4;
      let confirmed = false;
      return {
        notice: step === 3 ? this.fourth : undefined,
        confirmed: () => {
          if (confirmed || this.#next || !consumed) return reject();
          confirmed = true;
          if (step === 1) this.#next = 3;
        }
      };
    };
  }
}

export function readyRequest(initial: RequestInit, step: ReadyStep, request: string, intent: string): RequestInit {
  if (!isRequestId(request) || !/^[0-9a-f]{64}$/.test(intent)) return reject();
  return { ...initial, body: JSON.stringify({ action: "standing_ready", step, intent }),
    headers: { ...initial.headers as Record<string, string>,
      "Idempotency-Key": request, "X-GML-Standing-Action": "ready-v1" } };
}

export function readyDeadline(response: Response, bytes: Uint8Array, step: ReadyStep,
  request: string, started: ChoiceDeadline): ChoiceDeadline {
  const { headers } = response;
  const date = headers.get("Date");
  if (!date || !Number.isFinite(Date.parse(date)) || new Date(date).toUTCString() !== date)
    throw new TransportValidationError("ready_date");
  if (headers.get(READY_HEADER) !== READY_MODE) throw new TransportValidationError("ready_protocol");
  if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(headers.get("Content-Type") ?? ""))
    throw new TransportValidationError("ready_type");
  // Streaming keepalives are ASCII spaces only. Re-encode the entire control
  // object to reject duplicate fields, extra values, alternate forms and BOMs.
  let text: string;
  try { text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes).replace(/^ +/, ""); }
  catch { throw new TransportValidationError("ready_utf8"); }
  if (!text) throw new TransportValidationError("ready_body");
  let frame: unknown;
  try { frame = JSON.parse(text); }
  catch { throw new TransportValidationError("ready_json"); }
  if (!frame || typeof frame !== "object" || !("until" in frame) ||
      !("step" in frame) || !("request" in frame)) throw new TransportValidationError("ready_frame");
  if (frame.step !== step) throw new TransportValidationError("ready_step");
  if (frame.request !== request) throw new TransportValidationError("ready_request");
  const { until } = frame;
  if (!Array.isArray(until) || until.length !== 2) throw new TransportValidationError("ready_until");
  const [wireUtcMs, remainingMs]: unknown[] = until;
  if (typeof wireUtcMs !== "number" || !/^[1-9]\d{12}$/.test(String(wireUtcMs)))
    throw new TransportValidationError("ready_until");
  if (typeof remainingMs !== "number" || !Number.isSafeInteger(remainingMs) ||
      !(remainingMs > 0 && remainingMs <= NOTIFICATION_MS)) throw new TransportValidationError("ready_remaining");
  if (text !== JSON.stringify({ step, request, until })) throw new TransportValidationError("ready_frame");
  if (wireUtcMs <= Date.parse(date)) throw new TransportValidationError("ready_order");
  // Project the absolute cutoff onto both pre-fetch and receipt clocks.
  // Neither an expensive initial connection nor a later wall-clock rollback
  // can create a fresh grant. The server rechecks the original wait on use.
  const utcMs = wireUtcMs - READY_CLOCK_UNCERTAINTY_MS;
  const received = performance.now();
  if (!(received >= started.monotonicMs)) throw new TransportValidationError("ready_clock");
  const monotonicMs = Math.min(
    started.monotonicMs + (utcMs - started.utcMs),
    received + (utcMs - Date.now()),
    received + remainingMs
  );
  const left = timeLeft({ utcMs, monotonicMs });
  if (!Number.isFinite(left) || left > NOTIFICATION_MS) throw new TransportValidationError("ready_clock");
  if (left <= 0) throw new TransportValidationError("ready_expired");
  return { utcMs, monotonicMs };
}

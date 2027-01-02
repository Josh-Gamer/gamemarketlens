import type { BffReply, RequestPermit } from "./bffTransport";
import { keys } from "./bffWire";
import { isRequestId } from "./transportDiagnostics";
import { isTrialSearch } from "./trialResearch";

// The service may hold a status read for eight seconds. Bound each browser
// leg independently and pace early replies without extending the original end.
const LEG_MS = 15_000;
const READ_INTERVAL_MS = 1_000;
const STATUS = JSON.stringify({ action: "standing_status" });

export function qualifiedProfile(wire: string): boolean {
  const input: unknown = JSON.parse(wire);
  if (!keys(input, ["action", "igdb_id", "selected_title", "selection"]) ||
      input.action !== "review_profile" || typeof input.igdb_id !== "number" ||
      !Number.isInteger(input.igdb_id) || input.igdb_id <= 0 || input.igdb_id > 2_147_483_647 ||
      typeof input.selected_title !== "string" || !/^[^\x00-\x1f\x7f]{1,180}$/u.test(input.selected_title)) return false;
  const s = input.selection;
  return keys(s, ["challenge", "candidate", "qualification"]) &&
    typeof s.challenge === "string" && /^0[0-9a-f]{63}$/.test(s.challenge) && s.challenge !== "0".repeat(64) &&
    typeof s.candidate === "string" && /^idc-[0-9a-f]{12}$/.test(s.candidate) &&
    typeof s.qualification === "string" && /^[0-9a-f]{64}$/.test(s.qualification) && s.qualification !== "0".repeat(64);
}

function pending(bytes: Uint8Array, request: string, submitted: boolean): boolean {
  // This fixed control response has exactly two string fields. Reject duplicate
  // keys before JSON.parse can discard them, regardless of field order.
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  if (!/^\s*\{\s*"[a-z]+"\s*:\s*"[a-z0-9-]+"\s*,\s*"[a-z]+"\s*:\s*"[a-z0-9-]+"\s*\}\s*$/.test(text)) return false;
  const data: unknown = JSON.parse(text);
  return keys(data, ["request", "state"]) && data.request === request &&
    (data.state === "registered" || (!submitted && (data.state === "preparing" || data.state === "admitted")));
}

function pause(ms: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise(resolve => {
    const done = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    if (signal?.aborted) done();
    else signal?.addEventListener("abort", done, { once: true });
  });
}

// Reject a wrong binding before a broken body could be mistaken for a lost receipt.
function verifyHeaders({ status, headers }: Response, request: string, submit: boolean, name: boolean): void {
  if (status !== 200 && status !== 202) return;
  if (headers.get("Cache-Control") !== "no-store" || headers.has("Age") ||
      !/^application\/json(?:;\s*charset=utf-8)?$/i.test(headers.get("Content-Type") ?? "")) {
    throw new Error("Unverified standing response.");
  }
  const partial = headers.get("X-GML-Standing-Partial");
  const result = headers.get("X-GML-Standing-Result");
  const challenge = headers.get("X-GML-Result-Challenge");
  const selection = headers.get("X-GML-Profile-Selection");
  const presentation = challenge !== null || selection !== null ||
    headers.has("X-GML-Relation-States") || headers.has("X-GML-Selection-Until");
  if (status === 202) {
    if (result !== null || partial !== null || presentation) throw new Error("Invalid standing status.");
    return;
  }
  if (submit || result !== request) throw new Error("Invalid standing result binding.");
  if (partial !== null) {
    if (!name || partial !== "wikidata-v1" || presentation) throw new Error("Invalid partial result.");
    return;
  }
  if (!challenge || !/^[01][0-9a-f]{63}$/.test(challenge) || challenge === "0".repeat(64) ||
      (name && (!challenge.startsWith("0") || (selection !== "ordered-z1" && selection !== "ordered-z1-blocked")))) {
    throw new Error("Missing standing receipt.");
  }
}

function independentSearch(data: unknown, body: RequestInit["body"]): boolean {
  const input: unknown = typeof body === "string" ? JSON.parse(body) : null;
  if (!keys(input, ["game_name", "language"]) || typeof input.game_name !== "string" || input.language !== "en" ||
      !isTrialSearch(data, { game_name: input.game_name, language: input.language }) || data.ends_at !== null) return false;
  const [wikidata, igdb] = data.matches.provider_statuses;
  return wikidata.status === "completed" && igdb.status === "failed" && igdb.record_count === 0;
}

type Step<T> = { complete: T } | null;
type Accept<T> = (response: Response, bytes: Uint8Array) => BffReply<T>;

/** One explicit submission and at most one recovery from a lost status read.
 * Both kinds of interruption can only lead to a same-session read. */
export async function standingRead<T>(
  initial: RequestInit, name: boolean, permit: RequestPermit, remaining: () => number,
  send: (init: RequestInit, wait: number, accept: Accept<Step<T>>,
    inspect: (response: Response) => void) => Promise<BffReply<Step<T>>>,
  interrupted: (error: unknown) => boolean, accept: Accept<T>, request: string = crypto.randomUUID()
): Promise<BffReply<T>> {
  if (!isRequestId(request)) throw new Error("Missing request binding.");
  const headers = { ...initial.headers as Record<string, string>, "Idempotency-Key": request };
  const expired = { ok: false, failure: { code: "response_timeout", status: null, outcomeUncertain: true } } as const;
  let next = 0;
  let recovery: "available" | "next" | "spent" = "available";
  for (let submit = true; ; submit = false) {
    const budget = remaining();
    const tick = performance.now();
    const delay = Math.min(next - tick, budget);
    if (delay > 0) await pause(delay, initial.signal);
    // A foreground session refresh may have started during this gap. Wait for
    // that same check only. Hard invalidation and the original end still win.
    if (!submit && !initial.signal?.aborted && !permit.current() && permit.inFlight?.() && permit.confirmed) {
      const left = budget - (performance.now() - tick);
      if (!(left > 0)) return expired;
      const check = new AbortController();
      const stop = () => check.abort();
      const timer = setTimeout(stop, left);
      initial.signal?.addEventListener("abort", stop, { once: true });
      try { await permit.confirmed(check.signal); }
      finally {
        clearTimeout(timer);
        initial.signal?.removeEventListener("abort", stop);
      }
    }
    const wait = Math.min(LEG_MS, remaining());
    if (!(wait > 0)) return expired;
    const action = submit ? "submit-v1" : recovery === "next" ? "recover-v1" : "read-v1";
    const init = { ...initial, body: submit ? initial.body : STATUS,
      headers: { ...headers, "X-GML-Standing-Action": action } };
    // A pending response returns to ordinary reads without renewing recovery.
    if (recovery === "next") recovery = "spent";
    next = performance.now() + READ_INTERVAL_MS;
    try {
      const result = await send(init, wait, (response, bytes) => {
        const { status, headers } = response;
        if (status === 202) {
          if (!pending(bytes, request, submit)) throw new Error("Invalid standing status.");
          return { ok: true, data: null, warnings: [] };
        }
        const reply = accept(response, bytes);
        if (!reply.ok) return reply;
        if (status !== 200) throw new Error("Unexpected standing status.");
        if (headers.has("X-GML-Standing-Partial")) {
          if (!independentSearch(reply.data, initial.body)) throw new Error("Unverified independent result.");
          return { ok: true, data: { complete: reply.data }, warnings: reply.warnings };
        }
        if (reply.resultChallenge !== headers.get("X-GML-Result-Challenge") ||
            (name && reply.orderedProfile !== headers.get("X-GML-Profile-Selection"))) {
          throw new Error("Missing standing receipt.");
        }
        return { ...reply, data: { complete: reply.data } };
      }, response => verifyHeaders(response, request, submit, name));
      if (!result.ok) return result;
      if (!(remaining() > 0)) return expired;
      if (result.data !== null) return { ...result, data: result.data.complete };
    } catch (error) {
      if (!interrupted(error) || recovery !== "available" || initial.signal?.aborted || !(remaining() > 0)) throw error;
      if (!submit) recovery = "next";
    }
  }
}

import type { AccountSession } from "./accountSession";
import { requireCurrent, sha256Hex, type RequestPermit } from "./bffTransport";
import { keys, researchEnvelopeGuard } from "./bffWire";
import {
  isGameIdentityMatchResolveData, type GameIdentityMatchResolveData, type GameIdentityMatchResolveRequest
} from "./gameIdentityMatches";
import { isProfileEvidence } from "./profileEvidence";

function reject(): never {
  throw new Error("Unverified product receipt.");
}

function validChallenge(value: string): boolean {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value) && value !== "0".repeat(64);
}

type Delivery =
  | { lane: "name"; data: GameIdentityMatchResolveData; request: GameIdentityMatchResolveRequest }
  | { lane: "profile"; data: unknown; id: number; title: string };
type Confirmation = { action: "confirm_delivery"; challenge: string };

// Only the server can settle a lost response. Never retain the original query or result here.
const attempted = new WeakMap<AccountSession, Set<string>>();

export async function confirmDelivery(
  account: AccountSession, permit: RequestPermit, signal: AbortSignal, challenge: string, delivery: Delivery
): Promise<boolean> {
  requireCurrent(permit, signal);
  if (!validChallenge(challenge)) return false;
  try {
    const receipt = delivery.lane === "name"
      ? await nameReceipt(challenge, delivery.data, delivery.request)
      : await profileReceipt(challenge, delivery.data, delivery.id, delivery.title);
    // Hashing can overlap a foreground check. Keep the original permit and challenge.
    if (!permit.current()) await permit.confirmed?.(signal);
    requireCurrent(permit, signal);
    if (!validChallenge(receipt)) return false;
    let sent = attempted.get(account);
    if (!sent) {
      sent = new Set();
      attempted.set(account, sent);
      account.cleanupOnInvalidation(() => attempted.delete(account));
    }
    if (sent.has(challenge)) return false;
    sent.add(challenge);
    const guard = researchEnvelopeGuard((v: unknown): v is Confirmation =>
      keys(v, ["action", "challenge"]) && v.action === "confirm_delivery" && v.challenge === challenge);
    const reply = await account.transport.request("prepareTrial", guard, permit, {
      signal, body: { action: "confirm_delivery", challenge, receipt }
    });
    if (reply.ok && !permit.current()) await permit.confirmed?.(signal);
    requireCurrent(permit, signal);
    account.observeFailure(reply, permit);
    requireCurrent(permit, signal);
    return reply.ok && reply.warnings.length === 0;
  } catch {
    // Keep the validated result, never replay the receipt or release it to another login.
    if (!signal.aborted && !permit.current() && permit.inFlight?.()) await permit.confirmed?.(signal);
    requireCurrent(permit, signal);
    return false;
  }
}

/** Commit IGDB rows in their received order, independently of the combined match ranking. */
export async function nameReceipt(
  challenge: string, data: GameIdentityMatchResolveData, request: GameIdentityMatchResolveRequest
): Promise<string> {
  if (!request || !isGameIdentityMatchResolveData(data, request) || !validChallenge(challenge)) reject();
  const [wiki, igdb] = data.provider_statuses;
  if (igdb.status !== "completed" && igdb.status !== "empty") reject();
  const seen = new Set<string>();
  const pairs: [number, string][] = [];
  for (const [index, row] of data.provider_records.entries()) {
    const candidate = row.source_candidate_id;
    if (typeof candidate !== "string" || seen.has(candidate)) reject();
    seen.add(candidate);
    if (index < wiki.record_count) {
      if (row.provider !== "wikidata" || row.provider_order !== index) reject();
    } else {
      if (row.provider !== "igdb" || row.provider_order !== pairs.length) reject();
      pairs.push([row.provider_record_id, candidate]);
    }
  }
  if (pairs.length !== igdb.record_count) reject();
  return sha256Hex(new TextEncoder().encode(JSON.stringify(["gml-client-name-v1", challenge, pairs])));
}

// The profile guard fixes the ASCII key set. Preserve array order and escape
// each UTF-16 unit of non-ASCII text to match the server's ensure_ascii JSON.
function canonical(value: unknown): string {
  if (typeof value === "string") {
    if (/[\u0000-\u001f\u0080-\u009f\u202a-\u202e\u2066-\u2069\ud800-\udfff]/u.test(value)) reject();
    return JSON.stringify(value).replace(/[\u007f-\uffff]/g, unit =>
      "\\u" + unit.charCodeAt(0).toString(16).padStart(4, "0"));
  }
  if (value === null || typeof value === "boolean" || Number.isSafeInteger(value)) return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + Array.from(value, canonical).join(",") + "]";
  if (typeof value !== "object") reject();
  const fields = value as Record<string, unknown>;
  return "{" + Object.keys(fields).sort().map(key => JSON.stringify(key) + ":" + canonical(fields[key])).join(",") + "}";
}

/** Commit the exact display projection, including its final release evidence. */
export async function profileReceipt(
  challenge: string, data: unknown, id: number, title: string
): Promise<string> {
  if (!validChallenge(challenge) || !Number.isSafeInteger(id) || id <= 0 || id > 2_147_483_647 ||
      typeof title !== "string" || !title.trim() || Array.from(title).length > 180 ||
      !isProfileEvidence(data, id, title) || !data.release_assessment) reject();
  return sha256Hex(new TextEncoder().encode(canonical(["gml-client-profile-v1", challenge, data])));
}

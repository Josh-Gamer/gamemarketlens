import type { AccountSession } from "./accountSession";
import type { ReadyOffer } from "./standingReady";
import {
  LEGACY_NAME_MS, requireCurrent, sha256Hex, type ChoiceDeadline, type NameDeadline, type RelationStates, type RequestPermit
} from "./bffTransport";
import { instant, keys, researchEnvelopeGuard } from "./bffWire";
import {
  isGameIdentityMatchResolveData, type GameIdentityMatchResolveData, type GameIdentityMatchResolveRequest
} from "./gameIdentityMatches";
import { isProfileEvidence } from "./profileEvidence";
import { isJointIdentity, JOINT_STREAMS, type JointIdentity } from "./jointReport";
import { object, same } from "./jointSchema";
import { trialSelectionMatches, type TrialSelection } from "./trialResearch";

function reject(): never {
  throw new Error("Unverified product receipt.");
}

function validChallenge(value: string): boolean {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value) && value !== "0".repeat(64);
}

type Delivery =
  | { lane: "name"; data: GameIdentityMatchResolveData; request: GameIdentityMatchResolveRequest;
      onSelection?: (until: ChoiceDeadline | null) => void }
  | { lane: "profile"; data: unknown; id: number; title: string; ordered?: OrderedProfile }
  | { lane: "identity"; data: JointIdentity; request: unknown }
  | { lane: "preview"; data: JointIdentity; blob: Blob; kind: "artwork" | "cover" | "screenshot";
      synthetic: boolean; expiresAt: string; expiresMonotonic: number };
type Confirmation = { action: "confirm_delivery"; challenge: string };

function currentDelivery(value: Delivery): boolean {
  if (value.lane === "preview") {
    return Number.isFinite(value.expiresMonotonic) && performance.now() < value.expiresMonotonic &&
      currentPreview(value.data, value.expiresAt);
  }
  return value.lane !== "identity" || currentIdentity(value.data);
}

async function receiptFor(challenge: string, value: Delivery): Promise<string> {
  switch (value.lane) {
    case "identity": return identityReceipt(challenge, value.data, value.request);
    case "preview": return previewReceipt(challenge, value);
    case "name": return nameReceipt(challenge, value.data, value.request);
    case "profile": return profileReceipt(challenge, value.data, value.id, value.title);
  }
}

export type ProfileRow = Readonly<{ name: string; id: number }>;
type Selection = { challenge: string; candidate: string; qualification?: string };
export interface OrderedProfile {
  readonly ready?: ReadyOffer;
  readonly rows: readonly ProfileRow[];
  readonly closed: AbortSignal;
  readonly relations?: { expires: AbortSignal; read(owner: AccountSession): RelationStates | undefined };
  discard(): void;
  take(account: AccountSession, row: ProfileRow): Selection | null;
}

// Only the two approved public IGDB/title/Steam templates for the second round.
// A displayed null cannot establish whether the provider supplied the field.
// The service must check the original evidence and task independently.
const templates = new Set([
  "c2342b0eee959c25408cb0d7717565e3d5c3d13daef4ca85acbd7b931c83726e",
  "23e68636c7905ae383f77782a532398cea6105a03501a024703305c09a1f0289"
]);

async function qualify(row: GameIdentityMatchResolveData["provider_records"][number], name: string, challenge: string) {
  if (row.provider !== "igdb" || row.display_title !== name || !/^[ -~]+$/.test(name) ||
      row.release_assessment?.kind !== "Main Game" || row.release_assessment.verdict === "different-edition" ||
      (row.entity_class !== "unknown" && row.entity_class !== "main/base game") ||
      !row.platforms.includes("PC (Microsoft Windows)")) return;
  const relations = row.provider_relation_context;
  if (relations.version_title !== null || relations.version_parent !== null || relations.parent_game !== null) return;
  const steam = row.external_identifiers.filter(item => item.source.toLowerCase() === "steam");
  if (steam.length !== 1 || !/^[1-9][0-9]*$/.test(steam[0].uid)) return;
  const { provider_record_id: game, source_candidate_id: candidate } = row;
  const uid = steam[0].uid;
  const pin = (values: unknown[]) => sha256Hex(new TextEncoder().encode(JSON.stringify(values)));
  if (!templates.has(await pin([game, name, uid]))) return;
  return pin(["z-choice-client-v1", challenge, game, candidate, name, uid, true, true, false, false, false]);
}

const unavailable: OrderedProfile = Object.freeze({
  closed: AbortSignal.abort(), rows: Object.freeze([]), take: () => null, discard() {}
});

// A submitted selection stays blocked across remounts and lost replies. Keep
// only its emptied signal until this same review is confirmed or login ends.
const pending = new WeakMap<AccountSession, { signal: AbortSignal; clear: () => void }>();
const listeners = new Set<() => void>();
export function subscribeProfile(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
export function profilePending(account: AccountSession | null) {
  return !!account && pending.has(account);
}
function hold(account: AccountSession, signal: AbortSignal) {
  const clear = () => {
    unregister();
    pending.delete(account);
    for (const listener of listeners) listener();
  };
  const unregister = account.cleanupOnInvalidation(clear);
  pending.set(account, { signal, clear });
  for (const listener of listeners) listener();
}

// Never put the challenge into a match, report, route or storage. An equivalent
// row from a second list cannot claim the original selection.
const offers = new WeakMap<GameIdentityMatchResolveData, { owner: AccountSession; epoch: number; offer: OrderedProfile }>();
const searches = new WeakMap<AccountSession, AbortController>();

export function orderedProfileFor(account: AccountSession, data: GameIdentityMatchResolveData) {
  const found = offers.get(data);
  return found?.owner === account && found.epoch === account.snapshot().epoch ? found.offer : undefined;
}

export function beginProfileSearch(account: AccountSession, signal?: AbortSignal) {
  searches.get(account)?.abort();
  const lifetime = new AbortController();
  searches.set(account, lifetime);
  const { session, epoch } = account.snapshot();
  const checkChoice = session ? account.transport.choiceCheck?.(session) : undefined;
  const opened = Date.now(), openedTick = performance.now();
  const sessionEnd = session ? Math.min(Date.parse(session.idle_expires_at), Date.parse(session.absolute_expires_at)) : 0;

  return async (data: GameIdentityMatchResolveData, challenge?: string, qualifiedName?: string,
    states?: RelationStates, received?: NameDeadline, retained?: ChoiceDeadline | null) => {
    // A ready wait precedes the actual search. It does not spend the result
    // or selection lifetime. The original login cutoff remains in force.
    const started = received?.submitted?.utcMs ?? opened;
    const startTick = received?.submitted?.monotonicMs ?? openedTick;
    const limit = (budget: number, ...bounds: ChoiceDeadline[]): ChoiceDeadline => {
      const utcMs = Math.min(started + budget, sessionEnd, ...bounds.map(b => b.utcMs));
      return { utcMs, monotonicMs: Math.min(startTick + utcMs - started, ...bounds.map(b => b.monotonicMs)) };
    };
    const original = received ? limit(received.nameWaitMs ?? LEGACY_NAME_MS, received) : limit(120_000);
    // The longer offer wait does not extend display of the three field states.
    const fieldEnd = limit(LEGACY_NAME_MS, original);
    const remaining = (end: ChoiceDeadline) => Math.min(end.utcMs - Date.now(), end.monotonicMs - performance.now());
    const current = (end = original) => !lifetime.signal.aborted && !signal?.aborted &&
      searches.get(account) === lifetime && account.snapshot().epoch === epoch &&
      account.snapshot().status === "authenticated" && remaining(end) > 0 &&
      (!checkChoice || checkChoice.current(account.snapshot().session));
    // Declared results stay read-only even if name confirmation failed or timed out.
    offers.set(data, { owner: account, epoch, offer: unavailable });
    if (!current() || (!challenge && !states)) return;
    const selections = new Map<ProfileRow, Selection>();
    const fields = new AbortController();
    const clearFields = () => {
      states = undefined;
      fields.abort();
    };
    const close = () => lifetime.abort();
    const unregister = account.cleanupOnInvalidation(close);
    signal?.addEventListener("abort", close, { once: true });
    checkChoice?.signal.addEventListener("abort", close, { once: true });
    let selectionTimer: ReturnType<typeof setTimeout> | undefined;
    const fieldTimer = states && remaining(fieldEnd) > 0 ? setTimeout(clearFields, remaining(fieldEnd)) : undefined;
    if (fieldTimer === undefined) clearFields();
    const timer = setTimeout(() => {
      if (selectionTimer === undefined) close();
    }, remaining(original));
    lifetime.signal.addEventListener("abort", () => {
      clearFields();
      selections.clear();
      clearTimeout(fieldTimer);
      clearTimeout(timer);
      clearTimeout(selectionTimer);
      signal?.removeEventListener("abort", close);
      checkChoice?.signal.removeEventListener("abort", close);
      unregister();
    }, { once: true });
    // A confirmed list can carry field states even when selection stays closed.
    const relations = states && { expires: fields.signal,
      read: (owner: AccountSession) => owner === account && current(fieldEnd) ? states : undefined };
    if (relations) offers.set(data, { owner: account, epoch, offer: { ...unavailable, relations, discard: close } });
    if (!challenge || !validChallenge(challenge) || !challenge.startsWith("0")) return;
    const seen = new Set<number>();
    for (const row of data.provider_records) {
      if (row.provider !== "igdb") continue;
      const choice = Object.freeze({ id: row.provider_record_id, name: row.display_title });
      const selection: Selection = { challenge, candidate: row.source_candidate_id };
      if (qualifiedName !== undefined) {
        if (qualifiedName !== data.requested_name || seen.has(choice.id)) return;
        seen.add(choice.id);
        const permit = checkChoice ? account.lease() : undefined;
        const pin = await qualify(row, qualifiedName, challenge).catch(() => undefined);
        if (permit && !permit.current() && permit.inFlight?.()) {
          // Await only the foreground check already in progress, within the original lifetime.
          await permit.confirmed?.(lifetime.signal).catch(() => undefined);
        }
        if (!current()) return;
        if (!pin) continue;
        selection.qualification = pin;
      }
      selections.set(choice, selection);
    }
    if (!selections.size || (qualifiedName !== undefined && selections.size !== 1)) return;
    let choice = original;
    if (qualifiedName !== undefined && retained !== undefined) {
      // Only the original matching wait hint and a timely, qualified acknowledgement
      // can retain the single choice. Measure from search start, never from the ACK.
      if (!received || !retained || !current()) return;
      choice = limit(600_000, received.scope, retained);
      if (!current(choice) || !navigator.onLine) {
        close();
        return;
      }
      window.addEventListener("offline", close, { once: true });
      lifetime.signal.addEventListener("abort", () => window.removeEventListener("offline", close), { once: true });
      selectionTimer = setTimeout(close, remaining(choice));
    }
    let ready: ReadyOffer | undefined;
    if (received?.bindChoice) {
      if (!received.submitted || qualifiedName === undefined || selections.size !== 1) return;
      const [row, selected] = [...selections][0];
      ready = received.bindChoice(selected, row, choice);
    }
    const offer: OrderedProfile = {
      ready, relations,
      get rows() { return Object.freeze(remaining(choice) > 0 ? [...selections.keys()] : []); },
      closed: lifetime.signal,
      discard: close,
      take(owner, row) {
        const selected = owner === account && current(choice) && !profilePending(account) ? selections.get(row) : undefined;
        close();
        if (selected) hold(account, lifetime.signal);
        return selected ?? null;
      }
    };
    offers.set(data, { owner: account, epoch, offer });
  };
}

// Only the server can settle a lost response. Do not retain its contents.
const attempted = new WeakMap<AccountSession, Set<string>>();

export async function confirmDelivery(
  account: AccountSession, permit: RequestPermit, signal: AbortSignal, challenge: string, delivery: Delivery
): Promise<boolean> {
  requireCurrent(permit, signal);
  if (!validChallenge(challenge) || (challenge.startsWith("2") !== (delivery.lane === "identity")) ||
      (challenge.startsWith("3") !== (delivery.lane === "preview"))) return false;
  try {
    const receipt = await receiptFor(challenge, delivery);
    // Hashing can overlap a foreground check. Keep the original permit and challenge.
    if (!permit.current()) await permit.confirmed?.(signal);
    requireCurrent(permit, signal);
    if (!validChallenge(receipt) || !currentDelivery(delivery)) return false;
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
    if (!reply.ok || reply.warnings.length || !currentDelivery(delivery)) return false;
    if (delivery.lane === "name" && reply.selectionUntil !== undefined) delivery.onSelection?.(reply.selectionUntil);
    if (delivery.lane === "profile" && delivery.ordered) {
      const held = pending.get(account);
      if (!held || held.signal !== delivery.ordered.closed) return false;
      delivery.ordered.ready?.confirmed();
      held.clear();
    }
    return true;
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

// Both guards fix the ASCII keys. Escape each non-ASCII UTF-16 unit to match
// ensure_ascii. Hash validated identity titles and aliases exactly as received.
// The stricter display-text policy belongs to the profile projection alone.
function canonical(value: unknown, lane: "identity" | "profile"): string {
  if (typeof value === "string") {
    if (/[\u0000-\u001f\ud800-\udfff]/u.test(value) ||
        (lane === "profile" && /[\u0080-\u009f\u202a-\u202e\u2066-\u2069]/u.test(value))) reject();
    return JSON.stringify(value).replace(/[\u007f-\uffff]/g, unit =>
      "\\u" + unit.charCodeAt(0).toString(16).padStart(4, "0"));
  }
  if (value === null || typeof value === "boolean" || Number.isSafeInteger(value)) return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + Array.from(value, item => canonical(item, lane)).join(",") + "]";
  if (typeof value !== "object") reject();
  const fields = value as Record<string, unknown>;
  return "{" + Object.keys(fields).sort().map(key =>
    JSON.stringify(key) + ":" + canonical(fields[key], lane)).join(",") + "}";
}

type IdentityRequest = Extract<TrialSelection, { igdb_id: number }>;

function identityRequest(input: unknown): input is IdentityRequest {
  if (!object(input)) return false;
  const allowed = ["igdb_id", "selected_title", "language"];
  if (Object.hasOwn(input, "wikidata_qid")) allowed.push("wikidata_qid");
  if (input.exclude_ambiguous_wikidata === true) allowed.push("exclude_ambiguous_wikidata");
  return keys(input, allowed) && (input.language === "en" || input.language === "zh-CN" || input.language === "zh-TW") &&
    (input.wikidata_qid == null || (input.exclude_ambiguous_wikidata !== true &&
      typeof input.wikidata_qid === "string" && /^Q[1-9][0-9]*$/.test(input.wikidata_qid))) &&
    typeof input.selected_title === "string" && Number.isSafeInteger(input.igdb_id);
}

function currentIdentity(data: JointIdentity) {
  const start = instant(data.verified_at), end = instant(data.expires_at);
  const now = BigInt(Date.now()) * 1000n;
  return start !== null && end !== null && start <= now && now < end;
}

// Only a fresh private preparation can acknowledge this challenge. Keep every
// wire field and the original timestamp strings, including microseconds.
export async function identityReceipt(challenge: string, data: unknown, input: unknown): Promise<string> {
  if (!validChallenge(challenge) || !challenge.startsWith("2") || !identityRequest(input) ||
      !isJointIdentity(data) || !trialSelectionMatches(data.selection, input) ||
      data.private_access !== true || data.trial_ends_at !== null || !currentIdentity(data) ||
      !same(data.requested_streams, JOINT_STREAMS) || !data.bound_streams?.includes("igdb") ||
      data.fresh_source_requests < 4 || data.fresh_source_requests > 10 ||
      !Array.isArray(data.binding_exclusions) || data.steam_candidate === undefined ||
      Object.hasOwn(data, "purchase_selection") ||
      data.bound_streams.includes("steam_store") !== (data.steam_candidate !== null) ||
      (input.wikidata_qid != null && !data.bound_streams.includes("wikidata") &&
        !data.binding_exclusions.some(e => e.stream === "wikidata")) ||
      (input.exclude_ambiguous_wikidata && !data.binding_exclusions.some(e =>
        e.stream === "wikidata" && e.reason === "binding_unverified"))) reject();
  const request = { ...input, wikidata_qid: input.wikidata_qid ?? null };
  const body = canonical(["gml-client-identity-v1", challenge, request, data], "identity");
  return sha256Hex(new TextEncoder().encode(body));
}

export function currentPreview(data: JointIdentity, expiresAt: string): boolean {
  if (!isJointIdentity(data) || !("igdb_id" in data.selection) || data.private_access !== true ||
      data.trial_ends_at !== null || Object.hasOwn(data, "purchase_selection") ||
      !same(data.requested_streams, JOINT_STREAMS) || !data.bound_streams?.includes("igdb") ||
      !currentIdentity(data)) return false;
  // prepared_grant ends at the earlier deadline. WebPresentation emits whole UTC seconds.
  const start = instant(data.verified_at), end = instant(data.expires_at), display = instant(expiresAt);
  if (start === null || end === null || display === null) return false;
  const limit = start + 900_000_000n;
  return display === ((end < limit ? end : limit) / 1_000_000n) * 1_000_000n;
}

// The caller supplies the very Blob loaded by the prepared image element.
async function previewReceipt(challenge: string, value: Extract<Delivery, { lane: "preview" }>): Promise<string> {
  const { data, blob, kind } = value;
  if (!currentDelivery(value) ||
      value.synthetic !== false || !["artwork", "cover", "screenshot"].includes(kind) ||
      blob.type !== "image/jpeg" || blob.size < 4 || blob.size > 3 * 1024 * 1024) reject();
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const pin = await sha256Hex(bytes);
  const body = canonical(["gml-client-preview-v1", challenge, data.selection, kind, blob.size, pin], "identity");
  return sha256Hex(new TextEncoder().encode(body));
}

/** Commit the exact display projection, including its final release evidence. */
export async function profileReceipt(
  challenge: string, data: unknown, id: number, title: string
): Promise<string> {
  if (!validChallenge(challenge) || !Number.isSafeInteger(id) || id <= 0 || id > 2_147_483_647 ||
      typeof title !== "string" || !title.trim() || Array.from(title).length > 180 ||
      !isProfileEvidence(data, id, title) || !data.release_assessment) reject();
  return sha256Hex(new TextEncoder().encode(canonical(["gml-client-profile-v1", challenge, data], "profile")));
}

import type { ApplicationProfile } from "./applicationProfile";
import { trustedErrorClass, type ErrorClass } from "./requestRefusal";
import { isJointSelection, type JointSelection } from "./jointSelection";
import { validPdfDisposition } from "./presentation/downloadName";
import { validCommercialSelection } from "./commercialSelection";
import type { SavedImageView } from "./savedImageState";
import { privateImageExpiry } from "./privateImageExpiry";
import { productPending, productRequestId, productStatusEnvelope, type ProductStatus } from "./researchProductStatus";
import { jobRefusal, jobStatusEnvelope, submissionBusy, type ProductJobRefusal } from "./researchProductJobs";
import { productAdmissionRefusal, type ProductAdmissionRefusal } from "./researchProductAdmission";
import { isReportLanguage, languageQuery, STUDY_PDF_ONLY, STUDY_REDELIVERY_DIGEST, type ControlledDelivery, type ReportLanguageSelection, type ReportPdfSelection } from "./reportLanguageSelection";
import { recordReadyFailure, TransportTrace, TransportValidationError, type TransportDiagnostic } from "./transportDiagnostics";
import { qualifiedProfile, standingRead } from "./standingRead";
import { READY_HEADER, READY_MODE, ReadyPair, readyDeadline, readyRequest, timeLeft,
  type BindChoice, type ReadyNotice } from "./standingReady";
import { csrfToken, reportId, isReportCursor, keys, record, utc, uuid, envelopeGuard, HISTORY_ERRORS,
  isAuthenticatedSession, type SessionSummary, type BffEnvelope, type BffWarning, type Guard } from "./bffWire";

export interface RequestPermit {
  /** Current tab's verified session projection, never a server permission. */
  session?(): SessionSummary | null;
  /** Permission to dispatch or release a result. */
  current(): boolean;
  /** An already dispatched request still belongs to this hard boundary and scope. */
  inFlight?(): boolean;
  confirmed?(signal: AbortSignal): Promise<void>;
  deny?(status?: 401 | 403, errorClass?: ErrorClass): void;
  csrf?: string;
}
function requireInFlight(permit: RequestPermit, signal?: AbortSignal): void {
  if (!(permit.inFlight?.() ?? permit.current()) || signal?.aborted) throw staleRequest();
}
export interface BffFailure {
  code: string;
  status: number | null;
  outcomeUncertain: boolean;
  diagnostic?: TransportDiagnostic;
  product?: ProductStatus;
  jobRefusal?: ProductJobRefusal;
  submissionBusy?: true;
  /** Tab-local binding for presentation recovery; never accepted from the wire. */
  recoveryRequestId?: string;
  admission?: ProductAdmissionRefusal;
}
type RelationState = "m" | "n" | "v" | "u";
export type RelationStates = readonly [RelationState, RelationState, RelationState];

function relationStates(value: string | null, challenge: string): RelationStates | undefined {
  if (!challenge || !value || value.length !== 68 || !value.startsWith(challenge + ".")) return;
  const [title, version, parent] = value.slice(65);
  if (title === "u" && version === "u" && parent === "u") return ["u", "u", "u"];
  const known = (s: string) => s === "m" || s === "n" || s === "v";
  if (known(title) && known(version) && known(parent)) return [title, version, parent];
}

export interface StudyReadingExpiry { utcMs: number; monotonicMs: number }
export type ChoiceDeadline = Readonly<{ utcMs: number; monotonicMs: number }>;
// The server selects the reviewed name budget for the installed login.
export const LEGACY_NAME_MS = 180_000;
const CONTINUATION_NAME_MS = 240_000;
const NAME_REPLY_GRACE_MS = 15_000;
type NameWaitMs = typeof LEGACY_NAME_MS | typeof CONTINUATION_NAME_MS;
export type NameDeadline = ChoiceDeadline & {
  scope: ChoiceDeadline; submitted?: ChoiceDeadline; bindChoice?: BindChoice; nameWaitMs?: NameWaitMs;
};
export type BffReply<T> = { ok: true; data: T; readingExpiry?: StudyReadingExpiry; warnings: BffWarning[];
  resultChallenge?: string;
  orderedUntil?: NameDeadline;
  selectionUntil?: ChoiceDeadline | null;
  relationStates?: RelationStates;
  orderedProfile?: true | "ordered-z1" | "ordered-z1-blocked";
  productState?: { requestId: string; state: ProductStatus["state"] } } |
  { ok: false; failure: BffFailure };
export const staleRequest = () => new DOMException("Request is no longer current.", "AbortError");
export function requireCurrent(permit: RequestPermit, signal?: AbortSignal): void {
  if (!permit.current() || signal?.aborted) throw staleRequest();
}
function studyBinding(v: unknown): v is ControlledDelivery {
  return keys(v, ["registration", "expected", "lane", "experiment"]) && v.experiment === "controlled-pair-v1" &&
    typeof v.registration === "string" && /^[a-f0-9]{64}$/.test(v.registration) &&
    typeof v.expected === "string" && /^[a-f0-9]{64}$/.test(v.expected) &&
    typeof v.lane === "string" && /^([1-9]|[1-5][0-9]|6[0-4])$/.test(v.lane);
}

function matchesStudy(headers: Headers, binding: ControlledDelivery): boolean {
  return headers.get("X-GML-Study-Position") === binding.expected &&
    headers.get("X-GML-Study-Lane") === binding.lane;
}

function privateResponseCache(headers: Headers): boolean {
  if (headers.get("Cache-Control") !== "no-store" ||
      headers.get("CDN-Cache-Control") !== "no-store" || headers.has("Age")) return false;
  const cloudflare = headers.get("Cloudflare-CDN-Cache-Control");
  // Cloudflare consumes its own header rather than forwarding it downstream.
  // Origin responses still emit all three no-store directives.
  return cloudflare === "no-store" ||
    (cloudflare === null && headers.get("CF-Cache-Status") === "DYNAMIC");
}
const SMALL = 16_384;
const CONTROL = 65_536;
const REPORT = 16_777_216;
const ARTIFACT = 1_048_576;
const RESEARCH = "/api/v1/research-reports/";
const specs = {
  capabilities: ["GET", "/api/v1/auth/capabilities", 1024, 0, false],
  session: ["GET", "/api/v1/session", SMALL, 0, false],
  sessions: ["GET", "/api/v1/sessions", SMALL, 0, false],
  signUp: ["POST", "/api/v1/auth/sign-up", SMALL, 1024, true],
  signIn: ["POST", "/api/v1/auth/sign-in", SMALL, 1024, true],
  rotate: ["POST", "/api/v1/session/rotate", SMALL, 1024, false],
  logout: ["POST", "/api/v1/auth/logout", SMALL, 1024, false],
  revokeOther: ["DELETE", "/api/v1/sessions/", SMALL, 1024, false],
  revokeAll: ["POST", "/api/v1/sessions/revoke-all", SMALL, 1024, false],
  sessionRevocationIntent: ["POST", "/api/v1/sessions/revocation-intent", SMALL, 1024, false],
  allowanceNotices: ["POST", "/api/v1/account/allowance-notices/read", CONTROL, 1024, false],
  allowanceNoticeAcknowledge: ["POST", "/api/v1/account/allowance-notices/acknowledge", SMALL, 1024, false],
  administrationAccess: ["GET", "/api/v1/administration/access", SMALL, 0, false],
  administrationProviderHealth: ["POST", "/api/v1/administration/incidents/provider-health", SMALL, 1024, false],
  administrationSummary: ["POST", "/api/v1/administration/incidents/summary", SMALL, 1024, false],
  administrationIncidents: ["POST", "/api/v1/administration/incidents/read", SMALL, 1024, false],
  administrationNotifications: ["POST", "/api/v1/administration/incidents/notifications", SMALL, 4096, false],
  administrationNotificationState: ["POST", "/api/v1/administration/incidents/notification-state", SMALL, 4096, false],
  administrationNotificationPrepare: ["POST", "/api/v1/administration/incidents/notification-prepare", SMALL, 4096, false],
  administrationNotificationStatus: ["POST", "/api/v1/administration/incidents/notification-status", SMALL, 4096, false],
  administrationNotificationApply: ["POST", "/api/v1/administration/incidents/notification-apply", SMALL, 4096, false],
  administrationTimeline: ["POST", "/api/v1/administration/incidents/timeline", SMALL, 1024, false],
  administrationOperation: ["POST", "/api/v1/administration/incidents/state", SMALL, 1024, false],
  administrationAdmission: ["POST", "/api/v1/administration/incidents/admission", SMALL, 1024, false],
  administrationAttention: ["POST", "/api/v1/administration/incidents/attention", SMALL, 1024, false],
  administrationAcknowledge: ["POST", "/api/v1/administration/incidents/acknowledge-attention", SMALL, 1024, false],
  administrationAccounts: ["POST", "/api/v1/administration/allowance/accounts", SMALL, 4096, false],
  administrationAllowanceRead: ["POST", "/api/v1/administration/allowance/read", SMALL, 4096, false],
  administrationAllowancePreview: ["POST", "/api/v1/administration/allowance/preview", SMALL, 4096, false],
  administrationAllowanceChange: ["POST", "/api/v1/administration/allowance/change", SMALL, 4096, false],
  administrationRecoveryPreview: ["POST", "/api/v1/administration/incidents/recovery-preview", SMALL, 1024, false],
  administrationRecoveryStatus: ["POST", "/api/v1/administration/incidents/recovery-status", SMALL, 1024, false],
  administrationRecoveryCheck: ["POST", "/api/v1/administration/incidents/recovery-check", SMALL, 1024, false],
  administrationRiskInventory: ["POST", "/api/v1/administration/incidents/risk-inventory", CONTROL, 1024, false],
  administrationRiskReview: ["POST", "/api/v1/administration/incidents/risk-review", SMALL, 1024, false],
  administrationRiskReviewStatus: ["POST", "/api/v1/administration/incidents/risk-review-status", SMALL, 1024, false],
  administrationWebAccounting: ["POST", "/api/v1/administration/incidents/web-accounting", CONTROL, 1024, false],
  administrationWebMoneyRecover: ["POST", "/api/v1/administration/incidents/web-money-recover", SMALL, 1024, false],
  administrationWebMoneyStatus: ["POST", "/api/v1/administration/incidents/web-money-status", SMALL, 1024, false],
  administrationWebQuotePrepare: ["POST", "/api/v1/administration/incidents/web-quote-prepare", SMALL, 1024, false],
  administrationWebQuoteApply: ["POST", "/api/v1/administration/incidents/web-quote-apply", SMALL, 1024, false],
  administrationWebQuoteStatus: ["POST", "/api/v1/administration/incidents/web-quote-status", SMALL, 1024, false],
  administrationReauthenticate: ["POST", "/api/v1/administration/reauthenticate", SMALL, 1024, false],
  reports: ["GET", "/api/v1/reports", CONTROL, 0, false],
  reportPage: ["GET", "/api/v1/reports?after=", CONTROL, 0, false],
  qualityStudy: ["POST", "/api/v1/quality-study", SMALL, 1024, false],
  panelStart: ["POST", "/api/v1/quality-study", SMALL, 1024, false],
  panelRead: ["POST", "/api/v1/quality-study", SMALL, 1024, false],
  pairedStudy: ["POST", "/api/v1/quality-study", REPORT, 1024, false],
  exactLookup: ["POST", "/api/v1/quality-study/exact-lookup", SMALL, 65_536, false],
  valleyQuoteStudy: ["POST", "/api/v1/quality-study/valley-quotes", CONTROL, 32_768, false],
  studyReading: ["POST", "/api/v1/quality-study", ARTIFACT, 1024, false],
  reportCapacity: ["GET", "/api/v1/reports?view=capacity", CONTROL, 0, false],
  productStatus: ["GET", "/api/v1/research-products/", SMALL, 0, false],
  productJobs: ["GET", "/api/v1/research-products", CONTROL, 0, false],
  cancelProduct: ["POST", "/api/v1/research-products/", SMALL, 1024, false],
  reauthorizeProduct: ["POST", "/api/v1/research-products/", SMALL, 1024, false],
  detail: ["GET", "/api/v1/reports/", REPORT, 0, false],
  reportTranslation: ["GET", "/api/v1/reports/", REPORT, 0, false],
  reportStrategy: ["GET", "/api/v1/reports/", REPORT, 0, false],
  reportNews: ["GET", "/api/v1/reports/", REPORT, 0, false],
  marketComparison: ["POST", "/api/v1/reports/", REPORT, 1024, false],
  continueEventReview: ["POST", "/api/v1/reports/", SMALL, 1024, false],
  reviewedReading: ["GET", "/api/v1/reports/", CONTROL, 0, false],
  reportCommercial: ["GET", "/api/v1/reports/", REPORT, 0, false],
  artworkStatus: ["GET", "/api/v1/reports/", 1024, 0, false],
  prepareArtwork: ["POST", "/api/v1/reports/", 1024, 1024, false],
  executeStrategy: ["POST", "/api/v1/reports/", REPORT, SMALL, false],
  translateReport: ["POST", "/api/v1/reports/", REPORT, 1024, false],
  deleteReport: ["DELETE", "/api/v1/reports/", SMALL, 1024, false],
  createIntent: ["POST", "/api/v1/reports/", CONTROL, CONTROL, false],
  search: ["POST", "/api/v1/game-identities/matches/resolve", 524_288, CONTROL, false],
  prepareTrial: ["POST", "/api/v1/game-identities/trial/prepare", 524_288, CONTROL, false],
  igdb: ["POST", RESEARCH + "igdb-game-profile", REPORT, CONTROL, false],
  itad: ["POST", RESEARCH + "igdb-itad-price-snapshot", REPORT, CONTROL, false],
  available: ["POST", RESEARCH + "available-sources", REPORT, 262_144, false],
  wikidata: ["POST", RESEARCH + "wikidata-game-profile", REPORT, CONTROL, false],
  combined: ["POST", RESEARCH + "igdb-wikidata-game-profile", REPORT, CONTROL, false],
  steam: ["POST", RESEARCH + "igdb-steam-store-profile", REPORT, CONTROL, false],
  feedback: ["POST", RESEARCH + "igdb-steam-store-player-feedback", REPORT, CONTROL, false],
  steamBrowser: ["POST", RESEARCH + "igdb-steam-store-profile/user-page", REPORT, 262_144, false],
  feedbackBrowser: ["POST", RESEARCH + "igdb-steam-store-player-feedback/user-page", REPORT, 262_144, false],
  runIntent: ["POST", RESEARCH + "regeneration-intents/run", REPORT, CONTROL, false],
  regenerateSteamBrowser: ["POST", RESEARCH + "regeneration-intents/igdb-steam-store-profile/user-page", REPORT, 262_144, false],
  regenerateFeedbackBrowser: ["POST", RESEARCH + "regeneration-intents/igdb-steam-store-player-feedback/user-page", REPORT, 262_144, false]
} as const;
export type BffOperation = keyof typeof specs;
const PAID_OPERATIONS = new Set<BffOperation>(["igdb", "itad", "available", "wikidata", "combined",
  "steam", "feedback", "steamBrowser", "feedbackBrowser", "runIntent", "regenerateSteamBrowser",
  "regenerateFeedbackBrowser", "translateReport", "executeStrategy", "continueEventReview"]);
export interface ArtifactBinding { reportId: string; kind: "markdown" | "json"; downloadPath: string; byteCount: number; sha256: string }

function operationPath(operation: BffOperation, id?: string, selection?: ReportLanguageSelection): string {
  if (operation === "reviewedReading") {
    if (!reportId(id) || !selection || Object.keys(selection).length !== 1 || !isReportLanguage(selection.language))
      throw new Error("Invalid reviewed reading selection.");
    return specs[operation][1] + id + "?reviewed=" + selection.language;
  }
  if (selection !== undefined && (operation !== "reportTranslation" && operation !== "translateReport" ||
      operation === "translateReport" && (selection.revision !== undefined || selection.before !== undefined))) {
    throw new Error("Unexpected report language selection.");
  }
  const query = languageQuery(selection, operation === "reportTranslation");
  const base = specs[operation][1];
  if (operation === "reportPage") {
    if (!isReportCursor(id)) throw new Error("Invalid report cursor.");
    return base + id;
  }
  if (operation === "revokeOther" || operation === "productStatus" ||
      operation === "cancelProduct" || operation === "reauthorizeProduct") {
    if (!(operation === "revokeOther" ? uuid(id) : productRequestId(id))) {
      throw new Error("Invalid request identifier.");
    }
    const action = operation === "cancelProduct" ? "/cancel" : operation === "reauthorizeProduct" ? "/reauthorize" : "";
    return base + id + action;
  }
  if (["detail", "deleteReport", "createIntent", "reportTranslation", "translateReport",
    "reportStrategy", "reportNews", "reportCommercial", "marketComparison", "executeStrategy", "continueEventReview", "artworkStatus", "prepareArtwork"].includes(operation)) {
    if (!reportId(id)) throw new Error("Invalid report identifier.");
    const suffix = operation === "artworkStatus" || operation === "prepareArtwork" ? "/artwork"
      : operation === "continueEventReview" ? "/news/review"
      : operation === "reportNews" ? "/news"
      : operation === "marketComparison" ? "/market-comparison"
      : operation === "reportCommercial" ? "/commercial"
      : operation === "createIntent" ? "/regeneration-intents"
      : operation === "reportStrategy" || operation === "executeStrategy" ? "/strategy"
      : operation === "reportTranslation" || operation === "translateReport" ? "/translation" : "";
    return base + id + suffix + query;
  }
  if (id !== undefined) throw new Error("Unexpected request identifier.");
  return base;
}

class ResponseBoundaryFailure extends Error {
  constructor(readonly status: 401 | 403 | null, readonly diagnostic: TransportDiagnostic) { super("Response could not be accepted."); }
}
function transportFailure(error: unknown, fallback: string, outcomeUncertain: boolean): BffFailure {
  if (!(error instanceof ResponseBoundaryFailure)) return { code: fallback, status: null, outcomeUncertain };
  const code = error.diagnostic.reason === "timeout" ? "response_timeout"
    : error.diagnostic.reason === "network" ? "network_unavailable" : "invalid_response";
  return { code, status: error.status, outcomeUncertain, diagnostic: error.diagnostic };
}
export async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", Uint8Array.from(bytes).buffer);
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
}

function decodeProjection(bytes: Uint8Array): unknown {
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  let depth = 0, nodes = 0, quoted = false, escaped = false;
  // Bound work before JSON.parse and the family-specific semantic guards.
  for (const char of text) {
    if (quoted) {
      if (escaped) escaped = false;
      else if (char === "\\") escaped = true;
      else if (char === '"') quoted = false;
    } else if (char === '"') { quoted = true; ++nodes; }
    else if (char === "[" || char === "{") { if (++depth > 32) throw new Error("Projection depth exceeded."); ++nodes; }
    else if (char === "]" || char === "}") --depth;
    else if (char === ",") ++nodes;
    if (nodes > 131_072) throw new Error("Projection node budget exceeded.");
  }
  return JSON.parse(text) as unknown;
}

/** Bounds header wait, streamed storage, chunk count and decoding work. */
async function exchange<T>(
  operation: BffOperation | "presentation" | "preparation_presentation" | "pdf" | "artifact",
  url: string, init: RequestInit, permit: RequestPermit, maxBytes: number,
  deadlineMs: number, consume: (response: Response, bytes: Uint8Array) => Promise<BffReply<T>> | BffReply<T>,
  inspect?: (response: Response) => void, readyStep?: 1 | 4
): Promise<BffReply<T>> {
  requireCurrent(permit, init.signal ?? undefined);
  const controller = new AbortController();
  const trace = new TransportTrace(operation, deadlineMs, readyStep);
  const headers = { ...(init.headers as Record<string, string>), "X-GML-Request-ID": trace.requestId };
  const signal = init.signal;
  let accessStatus: 401 | 403 | null = null;
  let rejectBoundary: (reason: unknown) => void = () => undefined;
  const boundary = new Promise<never>((_resolve, reject) => { rejectBoundary = reject; });
  const abort = () => { controller.abort(); rejectBoundary(staleRequest()); };
  signal?.addEventListener("abort", abort, { once: true });
  const timer = setTimeout(() => {
    // A held result cannot outlive its original response deadline.
    if (permit.inFlight?.() && !permit.current()) permit.deny?.();
    trace.timedOut = true;
    controller.abort();
    rejectBoundary(new Error("Bounded response deadline exceeded."));
  }, deadlineMs);
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
  try {
    const response = await Promise.race([fetch(url, { ...init, headers, signal: controller.signal }), boundary]);
    requireInFlight(permit, signal ?? undefined);
    trace.httpStatus = response.status;
    trace.phase = "checking_headers";
    if (response.redirected || response.status < 200 || response.status >= 600 ||
        (response.status >= 300 && response.status < 400)) {
      if (readyStep) throw new TransportValidationError("ready_status");
      throw new Error("Unexpected redirect or status.");
    }
    trace.errorClass = trustedErrorClass(response, trace.requestId);
    let accessRecord: TransportDiagnostic | undefined;
    if (response.status === 401 || response.status === 403) {
      accessStatus = response.status;
      // Preserve the refusal even if the session check must discard this response.
      accessRecord = trace.record("server_response", readyStep ? "ready_status" : null);
      permit.deny?.(response.status, trace.errorClass);
      requireInFlight(permit, signal ?? undefined);
    }
    inspect?.(response);
    const responseLimit = response.status === 200 ? maxBytes : Math.min(SMALL, maxBytes);

    const declared = response.headers.get("Content-Length");
    if (declared !== null && (!/^\d+$/.test(declared) || Number(declared) > responseLimit)) {
      if (readyStep) throw new TransportValidationError("ready_size");
      throw new Error("Response exceeds its byte budget.");
    }
    if (!response.body && operation === "panelStart") throw new TransportValidationError("panel_missing_body");
    if (!response.body && readyStep) throw new TransportValidationError("ready_body");
    if (!response.body) throw new Error("Response body is unavailable.");
    reader = response.body.getReader();
    const buffer = new Uint8Array(responseLimit);
    let count = 0, chunks = 0;
    for (;;) {
      trace.phase = "reading_body";
      const part = await Promise.race([reader.read(), boundary]);
      requireInFlight(permit, signal ?? undefined);
      trace.phase = "checking_body";
      if (part.done) break;
      if (++chunks > 262_144 || count + part.value.byteLength > responseLimit) {
        if (readyStep) throw new TransportValidationError("ready_size");
        throw new Error("Response exceeds its stream budget.");
      }
      buffer.set(part.value, count);
      count += part.value.byteLength;
    }
    if (!count && operation === "panelStart") throw new TransportValidationError("panel_missing_body");
    if (!count && readyStep) throw new TransportValidationError("ready_body");
    if (count === 0) throw new Error("Empty response.");
    trace.phase = "validating_response";
    const result = await Promise.race([Promise.resolve(consume(response, buffer.subarray(0, count))), boundary]);
    requireInFlight(permit, signal ?? undefined);
    trace.phase = "session_recheck";
    if (!permit.current() && permit.confirmed) await Promise.race([permit.confirmed(controller.signal), boundary]);
    requireCurrent(permit, signal ?? undefined);
    // An overdue panel receipt can beat its timer when a suspended tab resumes.
    if ((operation === "panelStart" || operation === "panelRead") && performance.now() - trace.started >= deadlineMs) {
      trace.timedOut = true;
      throw new Error("Late panel receipt.");
    }
    // A validated idempotent replay is a product outcome, not a transport failure.
    if (!result.ok && !result.failure.product) {
      return { ...result, failure: { ...result.failure, diagnostic: accessRecord ?? trace.record("server_response") } };
    }
    return result;
  } catch (error) {
    requireInFlight(permit, signal ?? undefined);
    if (!permit.current() && permit.confirmed) await Promise.race([permit.confirmed(controller.signal), boundary]);
    requireCurrent(permit, signal ?? undefined);
    // Body validation cannot turn a refusal into a successful result.
    throw new ResponseBoundaryFailure(accessStatus, trace.record(trace.failureReason(), error instanceof TransportValidationError ? error.check : null));
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
    controller.abort();
    void reader?.cancel().catch(() => undefined);
  }
}

// Client receipt waits only. No change to authorization, leases or model deadlines.
export const PANEL_READ_MS = 120_000;
export type PanelStartMs = 30_000 | 120_000 | 180_000;

/** Fixed G18A-E HTTP surface; it never probes or falls back to anonymous routes. */
export class BffTransport {
  // Only the exact session object adopted from the original GET carries this hint.
  // The wait alone never enables status reads. The service independently checks slot and authority.
  readonly #nameWaits = new WeakMap<SessionSummary, {
    pins: string[]; bound: boolean; continuity: AbortController; withdrawn?: true; pair?: ReadyPair;
    nameWaitMs: NameWaitMs;
    utcMs: number; monotonicMs: number;
  }>();

  // A same-login refresh may remove both headers. Remember the refusal only,
  // never copy a grant or extend its clocks to the new session projection.
  checkReplacement(previous: SessionSummary, next: SessionSummary): void {
    const prior = this.#nameWaits.get(previous);
    if (!prior || !(prior.bound || prior.withdrawn)) return;
    const current = this.#nameWaits.get(next);
    const same = previous.session_id === next.session_id && previous.created_at === next.created_at &&
      previous.absolute_expires_at === next.absolute_expires_at &&
      prior.utcMs > Date.now() && prior.monotonicMs > performance.now();
    if (same && prior.bound && current?.bound && prior.nameWaitMs === current.nameWaitMs &&
        !!prior.pair === !!current.pair &&
        current.pins.every((pin, i) => pin === prior.pins[i])) {
      current.continuity = prior.continuity;
      if (prior.pair) {
        current.pair = prior.pair;
        current.utcMs = Math.min(prior.utcMs, current.utcMs);
        current.monotonicMs = Math.min(prior.monotonicMs, current.monotonicMs);
      }
      return;
    }
    // A matching login cannot renew a spent or interrupted ready wait.
    prior.continuity.abort();
    if ((same && !current?.bound) || (prior.pair && previous.session_id === next.session_id)) {
      this.#nameWaits.set(next, { ...prior, bound: false, withdrawn: true });
    }
  }

  #observeWait(session: SessionSummary, headers: Headers, started: number) {
    const hint = /^z10\.([1-9]\d{2})\.([1-9]\d{9})\.([0-9a-f]{64})\.([0-9a-f]{64})$/.exec(
      headers.get("X-GML-Name-Wait") ?? "");
    const ready = headers.get(READY_HEADER);
    const nameWaitMs = Number(hint?.[1]) * 1000;
    const pins = hint?.slice(3) ?? [];
    const invalid = !hint || pins[0] === pins[1] || pins.includes("0".repeat(64));
    if (ready === null && !hint) return;
    const utcMs = Math.min(Number(hint?.[2]) * 1000,
      Date.parse(session.idle_expires_at), Date.parse(session.absolute_expires_at));
    const monotonicMs = this.#cutoffTick(headers, started, utcMs);
    const bound = headers.get("X-GML-Standing-Read") === "bound-v1";
    // The new window requires both split reading and the READY protocol.
    // An incompatible login must not silently fall back to a legacy POST.
    if ((nameWaitMs !== LEGACY_NAME_MS && nameWaitMs !== CONTINUATION_NAME_MS) ||
        ((ready !== null || nameWaitMs === CONTINUATION_NAME_MS) &&
          (invalid || !bound || ready !== READY_MODE || !(monotonicMs > performance.now())))) {
      this.#nameWaits.set(session, { pins: [], nameWaitMs: LEGACY_NAME_MS, utcMs: 0, monotonicMs: 0, bound: false,
        withdrawn: true, pair: new ReadyPair(), continuity: new AbortController() });
      return;
    }
    if (!invalid && monotonicMs > performance.now()) this.#nameWaits.set(session, {
      pins, nameWaitMs, utcMs, monotonicMs, continuity: new AbortController(), bound,
      pair: ready === READY_MODE ? new ReadyPair() : undefined
    });
  }

  #cutoffTick(headers: Headers, started: number, utcMs: number) {
    const date = headers.get("Date");
    return started + utcMs - (date ? Math.max(Date.now(), Date.parse(date) + 1000) : Date.now());
  }

  // A local match for presentation only. Never expose the pins or infer receiver readiness.
  async standingSearch(session: SessionSummary, input: unknown, pending = false):
    Promise<(ChoiceDeadline & { notice?: ReadyNotice }) | undefined> {
    if (!this.#nameWaits.get(session)?.bound) return;
    const hint = await this.#nameWait(session, JSON.stringify(input));
    if (hint?.bound && timeLeft(hint) > 0 && !hint.continuity.signal.aborted) {
      const notice = hint.step === 1 ? hint.pair?.first : undefined;
      if (pending ? !notice : hint.pair && !hint.pair.available(hint.step)) return;
      return { utcMs: hint.utcMs, monotonicMs: hint.monotonicMs, notice };
    }
  }

  // Keep only the original public intent commitments and the two cutoffs.
  // The owning account epoch enforces login continuity separately.
  choiceCheck(session: SessionSummary) {
    const original = this.#nameWaits.get(session);
    if (!original?.bound) return;
    const signal = original.continuity.signal;
    return { signal, current: (active: SessionSummary | null) => {
      const latest = active && this.#nameWaits.get(active);
      return !signal.aborted && !!latest?.bound && latest.continuity === original.continuity &&
        Math.min(original.utcMs, latest.utcMs) > Date.now() &&
        Math.min(original.monotonicMs, latest.monotonicMs) > performance.now();
    } };
  }

  async #nameWait(session: SessionSummary, wire: string) {
    // Use the exact JSON body sent by the form.
    const hint = this.#nameWaits.get(session);
    if (!hint) return;
    const body: unknown = JSON.parse(wire);
    if (!keys(body, ["game_name", "language"]) || body.language !== "en" ||
        typeof body.game_name !== "string" || !/^[ -~]+$/.test(body.game_name)) return;
    const intent = ["ordinary-name-search-v1", { game_name: body.game_name, language: "en",
      mode: "name", platform: null, region: null, release_or_edition: null }];
    const pin = await sha256Hex(new TextEncoder().encode(JSON.stringify(intent))).catch(() => "");
    if (!pin && (hint.bound || hint.withdrawn)) throw staleRequest();
    if (!hint.pins.includes(pin)) return;
    return { ...hint, step: pin === hint.pins[0] ? 1 as const : 3 as const };
  }

  constructor(readonly profile: Extract<ApplicationProfile, { kind: "protected" }>,
    private readonly panelStartMs: PanelStartMs = 120_000) {
    if (![30_000, 120_000, 180_000].includes(panelStartMs)) throw new Error("Invalid panel wait.");
    const origin = new URL(profile.origin);
    if (profile.kind !== "protected" || origin.origin !== profile.origin ||
        origin.protocol !== "https:") throw new Error("Invalid protected origin.");
  }
  #verifyOrigin(): void {
    if (window.location.protocol !== "https:" || window.location.origin !== this.profile.origin) {
      throw new Error("Protected origin no longer matches this page.");
    }
  }

  async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal; selection?: ReportLanguageSelection;
      productRequestId?: string; panelReadUntil?: number } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    this.#verifyOrigin();
    if (operation === "panelRead" || operation === "panelStart") {
      const fields = ["experiment", "registration", "action"];
      const start = operation === "panelStart";
      const body = options.body;
      const digest = (value: unknown) => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
      if (!keys(body, start ? [...fields, "ticket", "expected"] : fields) ||
          body.experiment !== "controlled-pair-v1" || body.action !== (start ? "advance" : "read") ||
          !digest(body.registration) || (start && (!uuid(body.ticket) || !digest(body.expected)))) {
        throw new Error("Invalid panel operation.");
      }
    }
    if (options.panelReadUntil !== undefined && (operation !== "panelRead" || !Number.isFinite(options.panelReadUntil))) {
      throw new Error("Invalid panel read deadline.");
    }
    const [method, , maxResponse, maxRequest, preSession] = specs[operation];
    const path = operationPath(operation, options.id, options.selection);
    const mutation = method !== "GET";
    const productId = options.productRequestId;
    if (productId !== undefined && (!productRequestId(productId) || !PAID_OPERATIONS.has(operation))) {
      throw new Error("Invalid product request binding.");
    }
    if (mutation && !preSession && !csrfToken(permit.csrf)) throw new Error("A current session is required.");
    if (!mutation && options.body !== undefined) throw new Error("GET body is forbidden.");
    const headers: Record<string, string> = { Accept: "application/json" };
    if (operation === "administrationProviderHealth") headers["X-GML-Provider-View"] = "disposition-v1";
    if (productId !== undefined) headers["Idempotency-Key"] = productId;
    const init: RequestInit = { method, headers, credentials: "same-origin", redirect: "error", cache: "no-store", signal: options.signal };
    if (mutation) {
      const body = JSON.stringify(options.body ?? {});
      if (!body || new TextEncoder().encode(body).length > maxRequest) throw new Error("Request byte budget exceeded.");
      headers["Content-Type"] = "application/json";
      if (!preSession || (operation === "signIn" && permit.csrf !== undefined)) {
        if (!csrfToken(permit.csrf)) throw new Error("A current session is required.");
        headers["X-GMI-CSRF"] = permit.csrf;
      }
      init.body = body;
    }
    try {
      // Tracked products include root, strategy and language under their server
      // 30-minute boundary. The extra 30 seconds only receives the final status;
      // it never extends execution, session authorization or a provider lease.
      // Both names use the installed login's wait including handoff and
      // confirmation. Sources share at most 120 seconds. The extra 15 seconds
      // allow response transport only and cannot extend either deadline.
      const session = operation === "search" || operation === "prepareTrial" ? permit.session?.() : null;
      const bootstrap = session && this.#nameWaits.get(session);
      const hint = operation === "search" && session && bootstrap && typeof init.body === "string"
        ? await this.#nameWait(session, init.body) : undefined;
      // A change during hashing must never turn a split submission into a long POST.
      if (bootstrap && permit.session?.() !== session) throw staleRequest();
      const eligible = !!hint || (operation === "prepareTrial" && typeof init.body === "string" &&
        qualifiedProfile(init.body));
      // During paired intake a wrong language, extra hint or mismatched selection
      // cannot fall through to the unbound legacy POST.
      const pairedAction = bootstrap?.pair && (operation === "search" ||
        (record(options.body) && options.body.action === "review_profile"));
      if ((eligible && bootstrap?.withdrawn) ||
          (pairedAction && (!eligible || !bootstrap?.bound || !navigator.onLine))) return { ok: false, failure: {
        code: "response_unavailable", status: null, outcomeUncertain: false
      } };
      const bound = bootstrap?.bound && eligible;
      const left = hint ? Math.min(hint.utcMs - Date.now(), hint.monotonicMs - performance.now()) : 0;
      const reading = operation === "studyReading" && record(options.body) && options.body;
      let controlled: ControlledDelivery | undefined;
      if (reading && "experiment" in reading && reading.experiment === "controlled-pair-v1") {
        if (!keys(reading, ["view", "arm", "language", "registration", "expected", "lane", "experiment"]) ||
            reading.view !== "reading" || !isReportLanguage(reading.language) ||
            (reading.arm !== "baseline" && reading.arm !== "candidate")) throw new Error("Invalid study request.");
        const { experiment, registration, expected, lane } = reading;
        const scope = { experiment, registration, expected, lane };
        if (!studyBinding(scope)) throw new Error("Missing study binding.");
        controlled = scope;
      }
      const pairedReading = controlled || (reading && "ordinal" in reading);
      // Recovery reads share one budget across transport attempts and backoff.
      const panelWait = options.panelReadUntil === undefined ? PANEL_READ_MS :
        Math.min(PANEL_READ_MS, options.panelReadUntil - performance.now());
      if (panelWait <= 0) return { ok: false, failure: {
        code: "response_timeout", status: null, outcomeUncertain: false
      } };
      const deadline = operation === "panelStart" ? this.panelStartMs : operation === "panelRead" ? panelWait :
        productId !== undefined ? 1_830_000 : pairedReading ? 180_000 :
        operation === "search" ? (hint && left > 0 ? Math.min(hint.nameWaitMs + NAME_REPLY_GRACE_MS, left) : 135_000) :
        operation === "exactLookup" ? 135_000 : operation === "prepareTrial" ? 315_000 :
        operation === "continueEventReview" || operation === "valleyQuoteStudy" ? 600_000 :
        ["reportStrategy", "reportNews", "reportCommercial", "marketComparison"].includes(operation) ? 30_000 : maxResponse === REPORT ? 600_000 : 30_000;
      const requestStarted = performance.now();
      let submitted: ChoiceDeadline | undefined;
      const dispatch = async (accept: (response: Response, bytes: Uint8Array) => BffReply<T>): Promise<BffReply<T>> => {
        if (!bound || !bootstrap || !session) return exchange(operation, path, init, permit, maxResponse, deadline, accept);
        // Waiting and submission share the original login and intent. Only
        // actual submission starts the task clock.
        let end = Infinity;
        const remaining = () => {
          requireCurrent(permit, options.signal);
          this.#verifyOrigin();
          // A foreground check may replace the projection in the same login.
          // Never inherit its later deadline or transfer work to a new session.
          const active = permit.session?.();
          const latest = active && this.#nameWaits.get(active);
          if (!active || !latest?.bound || active.session_id !== session.session_id ||
              active.created_at !== session.created_at || active.absolute_expires_at !== session.absolute_expires_at ||
              permit.csrf !== headers["X-GMI-CSRF"] || bootstrap.continuity.signal.aborted ||
              latest.continuity !== bootstrap.continuity) {
            throw staleRequest();
          }
          return Math.min(Math.min(bootstrap.utcMs, latest.utcMs) - Date.now(),
            Math.min(end, bootstrap.monotonicMs, latest.monotonicMs) - performance.now());
        };
        const wire = init.body;
        if (typeof wire !== "string") throw staleRequest();
        const pair = bootstrap.pair;
        const slot = pair?.claim(hint?.step, options.body, wire);
        const request = crypto.randomUUID();
        const preflight = () => Math.min(remaining(), slot?.choice ? timeLeft(slot.choice) : Infinity);
        let ready: ChoiceDeadline | undefined;
        if (pair && slot && (slot.step === 1 || slot.step === 4)) {
          const step = slot.step;
          const notice = step === 1 ? pair.first : pair.fourth;
          notice.update("waiting");
          const intent = await sha256Hex(new TextEncoder().encode(wire));
          const control = readyRequest(init, step, request, intent);
          const room = preflight();
          if (!(room > 0) || !navigator.onLine) throw staleRequest();
          // The original tab may lose eligibility during a long wait. Abort
          // that stream immediately, even if no further bytes ever arrive.
          const pending = new AbortController();
          const cancel = () => pending.abort();
          const continuity = bootstrap.continuity.signal;
          options.signal?.addEventListener("abort", cancel, { once: true });
          continuity.addEventListener("abort", cancel, { once: true });
          window.addEventListener("offline", cancel, { once: true });
          control.signal = pending.signal;
          const start = { monotonicMs: performance.now(), utcMs: Date.now() };
          const confirmed = await exchange<ChoiceDeadline>(operation, path, control, permit, SMALL, room,
            (response, bytes) => ({ ok: true, data: readyDeadline(response, bytes, step, request, start), warnings: [] }),
            response => {
              if (response.status !== 200) throw new TransportValidationError("ready_status");
              if (!privateResponseCache(response.headers)) throw new TransportValidationError("ready_cache");
            }, step).finally(() => {
              window.removeEventListener("offline", cancel);
              continuity.removeEventListener("abort", cancel);
              options.signal?.removeEventListener("abort", cancel);
            });
          if (!confirmed.ok) return confirmed;
          ready = confirmed.data;
          if (!(timeLeft(ready) > 0)) {
            recordReadyFailure(step, "session_recheck", "invalid_response", "ready_before_submit");
            throw staleRequest();
          }
          if (!(preflight() > 0)) {
            recordReadyFailure(step, "session_recheck", "invalid_response", "ready_scope_expired");
            throw staleRequest();
          }
          if (!navigator.onLine) throw staleRequest();
          notice.update("submitting");
        }
        submitted = { utcMs: Date.now(), monotonicMs: performance.now() };
        end = submitted.monotonicMs + deadline;
        return standingRead<T>(init, operation === "search", permit, remaining,
          (leg, wait, receive, inspect) => {
            if (slot && leg.body === wire) {
              const scope = preflight();
              if (!(scope > 0) || (ready && !(timeLeft(ready) > 0))) {
                if (ready && (slot.step === 1 || slot.step === 4)) recordReadyFailure(slot.step,
                  "session_recheck", "invalid_response", scope > 0 ? "ready_before_submit" : "ready_scope_expired");
                throw staleRequest();
              }
            }
            return exchange(operation, path, leg, permit, maxResponse, wait, receive, inspect);
          },
          error => error instanceof ResponseBoundaryFailure && error.status === null &&
            (error.diagnostic.reason === "network" || error.diagnostic.reason === "timeout") &&
            ((error.diagnostic.phase === "waiting_headers" && error.diagnostic.httpStatus === null) ||
             (error.diagnostic.phase === "reading_body" &&
              (error.diagnostic.httpStatus === 200 || error.diagnostic.httpStatus === 202))), accept, request);
      };
      return await dispatch((response, bytes): BffReply<T> => {
          // Capture complete receipt before parsing. Neither validation nor confirmation renews it.
          const until = hint && left > 0 ? {
            nameWaitMs: hint.nameWaitMs,
            scope: { utcMs: hint.utcMs, monotonicMs: hint.monotonicMs },
            utcMs: Math.min(hint.utcMs, Date.now() + 120_000),
            monotonicMs: Math.min(hint.monotonicMs, performance.now() + 120_000)
          } : undefined;
          if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Unexpected response type.");
          if (response.status !== 200 && bytes.byteLength > SMALL) throw new Error("Error response byte budget exceeded.");
          let value: unknown;
          try { value = decodeProjection(bytes); } catch (error) {
            if (operation === "panelStart" && error instanceof SyntaxError) throw new TransportValidationError("panel_decode");
            throw error;
          }
          if (operation === "studyReading" && response.status === 200) {
            if (!privateResponseCache(response.headers) || !keys(value, ["data", "errors", "warnings", "expires_at"]) ||
                !utc(value.expires_at)) throw new Error("Invalid private reading response.");
            const envelope = { data: value.data, errors: value.errors, warnings: value.warnings };
            if (!guard(envelope) || !envelope.data || (controlled && !matchesStudy(response.headers, controlled)) || (pairedReading && (
              typeof envelope.data !== "object" || !("edition_sha256" in envelope.data) ||
              envelope.data.edition_sha256 !== response.headers.get("X-GML-Reviewed-Edition")))) {
              throw new Error("Invalid reading projection.");
            }
            const redelivery = typeof options.body === "object" && options.body !== null &&
              "redelivery" in options.body && options.body.redelivery === true;
            if (redelivery && response.headers.get("X-GML-Reviewed-Edition") !== STUDY_REDELIVERY_DIGEST)
              throw new Error("Unexpected redelivery edition.");
            const utcMs = Date.parse(value.expires_at), now = Date.now(), monotonic = performance.now();
            const dateHeader = response.headers.get("Date");
            const monotonicMs = dateHeader === null ? monotonic + (utcMs - now) :
              requestStarted + (utcMs - Date.parse(dateHeader)) - 1000;
            if (utcMs <= now || !Number.isFinite(monotonicMs) || monotonicMs <= monotonic)
              throw new Error("Expired private reading.");
            return { ok: true, data: envelope.data, warnings: envelope.warnings, readingExpiry: { utcMs, monotonicMs } };
          }
          if (productId !== undefined && submissionBusy(value, response.status)) return { ok: false, failure: {
            code: "research_submission_busy", status: response.status, outcomeUncertain: false, submissionBusy: true } };
          const refused = productId === undefined ? null : jobRefusal(value, response.status);
          if (refused) return { ok: false, failure: { code: "research_job_" + refused,
            status: response.status, outcomeUncertain: false, jobRefusal: refused } };
          const admission = productId === undefined ? null : productAdmissionRefusal(value, response.status);
          if (admission) return { ok: false, failure: { code: admission.code,
            status: response.status, outcomeUncertain: false, admission } };
          if (productId !== undefined && productStatusEnvelope(productId)(value) && value.data !== null) {
            const status = value.data;
            if (response.status !== (productPending(status) ? 202 : 200) || value.errors.length !== 0) {
              throw new Error("Invalid product replay status.");
            }
            return { ok: false, failure: { code: "research_product_" + status.state,
              status: response.status, outcomeUncertain: productPending(status), product: status } };
          }
          if (!guard(value)) throw new Error("Invalid response projection.");
          const statusOperation = ["productStatus", "cancelProduct", "reauthorizeProduct"].includes(operation);
          const statusGuard = operation === "productStatus" ? productStatusEnvelope(options.id!) : jobStatusEnvelope(options.id!);
          const statusRead = statusOperation && statusGuard(value) &&
            value.data !== null && response.status === (productPending(value.data) ? 202 : 200);
          if (statusOperation && value.data !== null && !statusRead) throw new Error("Invalid product status.");
          if ((response.status === 200 || statusRead) && value.data !== null && value.errors.length === 0) {
            if (operation === "session" && isAuthenticatedSession(value.data)) {
              this.#observeWait(value.data.session, response.headers, requestStarted);
            }
            const requestId = response.headers.get("X-GML-Product-Request");
            const state = response.headers.get("X-GML-Product-State");
            if (productId !== undefined && (requestId !== null || state !== null)) {
              if (requestId !== productId || (state !== "running" && state !== "completed" &&
                state !== "partial" && state !== "failed")) throw new Error("Invalid product receipt.");
              return { ok: true, data: value.data, warnings: value.warnings, productState: { requestId, state } };
            }
            if ((operation === "search" && record(value.data) && value.data.operation === "trial_game_search") ||
                (operation === "prepareTrial" && record(options.body) && (options.body.action === "review_profile" ||
                  (!Object.hasOwn(options.body, "action") && Object.hasOwn(options.body, "igdb_id") &&
                    record(value.data) && value.data.operation === "joint_game_identity_manifest")))) {
              const pin = response.headers.get("X-GML-Result-Challenge");
              // A missing or malformed challenge cannot silently select the legacy path.
              const mode = operation === "search" ? response.headers.get("X-GML-Profile-Selection") : null;
              const ordered = mode === "ordered-v1" || mode === "ordered-z1" || mode === "ordered-z1-blocked";
              if (pin !== null || ordered) {
                const resultChallenge = pin && /^[0-9a-f]{64}$/.test(pin) && pin !== "0".repeat(64) &&
                  (!ordered || pin.startsWith("0")) ? pin : "";
                const states = mode === "ordered-z1" || mode === "ordered-z1-blocked"
                  ? relationStates(response.headers.get("X-GML-Relation-States"), resultChallenge) : undefined;
                return { ok: true, data: value.data, warnings: value.warnings, resultChallenge,
                  ...(until && hint && (mode === "ordered-z1" || mode === "ordered-z1-blocked") && {
                    orderedUntil: hint.pair ? { ...until, submitted,
                      bindChoice: hint.pair.binder(hint.step, resultChallenge) } : until
                  }),
                  ...(states && { relationStates: states }),
                  ...(ordered && { orderedProfile: mode === "ordered-v1" ? true as const : mode }) };
              }
            }
            const header = response.headers.get("X-GML-Selection-Until");
            if (operation === "prepareTrial" && header !== null && record(options.body) &&
                options.body.action === "confirm_delivery" && record(value.data) &&
                value.data.action === "confirm_delivery" && value.data.challenge === options.body.challenge) {
              // A malformed or mismatched decision cannot fall back to the legacy offer.
              const decision = /^z24\.(0[0-9a-f]{63})\.([1-9]\d{9})$/.exec(header);
              const utcMs = decision && decision[1] === value.data.challenge ? Number(decision[2]) * 1000 : 0;
              // An absolute lease cannot be extended on the strength of a slow local clock.
              const date = response.headers.get("Date");
              const stamped = date !== null && Number.isFinite(Date.parse(date)) &&
                new Date(date).toUTCString() === date;
              const monotonicMs = stamped ? this.#cutoffTick(response.headers, requestStarted, utcMs) : 0;
              return { ok: true, data: value.data, warnings: value.warnings,
                selectionUntil: monotonicMs > performance.now() && utcMs > Date.now() ? { utcMs, monotonicMs } : null };
            }
            return { ok: true, data: value.data, warnings: value.warnings };
          }
          if (response.status < 400 || value.data !== null || value.errors.length !== 1) throw new Error("Invalid response status.");
          return { ok: false, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: mutation } };
        });
    } catch (error) {
      requireCurrent(permit, options.signal);
      // Never expose raw URLs, bodies, headers, exception text or server internals.
      return { ok: false, failure: transportFailure(error, "response_unavailable", mutation) };
    }
  }

  async presentation(id: string, permit: RequestPermit, signal?: AbortSignal, view: SavedImageView = "hero",
    mode: "saved" | "initial" = "saved") {
    const section = view === "positioning" || view === "experience";
    if (!reportId(id) || (view !== "hero" && view !== "thumbnail" && !section) ||
        (mode !== "saved" && mode !== "initial") || (section && mode !== "saved"))
      throw new Error("A saved report image is required.");
    const suffix = mode === "saved" ? (view === "hero" ? "?read=saved" : `?read=saved&view=${view}`)
      : view === "thumbnail" ? "?view=thumbnail" : "";
    return this.#image("presentation", `/api/v1/reports/${id}/presentation${suffix}`, "{}",
      [...HISTORY_ERRORS, "image_not_saved", "image_expired", "image_denied", "image_changed",
        "image_cancelled", "image_invalid", "image_read_unavailable"], permit, signal);
  }

  async preparationPresentation(selection: JointSelection, permit: RequestPermit, signal?: AbortSignal) {
    if (!isJointSelection(selection)) throw new Error("A verified selection is required.");
    return this.#image("preparation_presentation", "/api/v1/game-identities/trial/presentation",
      JSON.stringify(selection), ["invalid_request", "forbidden", "authentication_required",
        "service_unavailable", "research_rate_limited", "source_unavailable"], permit, signal);
  }

  async #image(operation: "presentation" | "preparation_presentation", path: string, body: string, errorCodes: readonly string[],
    permit: RequestPermit, signal?: AbortSignal): Promise<BffReply<{
    bytes: Uint8Array; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean; expiresAt: string; expiresMonotonic: number;
  }>> {
    requireCurrent(permit, signal);
    this.#verifyOrigin();
    if (!csrfToken(permit.csrf)) throw new Error("A current session is required.");
    if (new TextEncoder().encode(body).length > CONTROL) throw new Error("Request byte budget exceeded.");
    try {
      const started = performance.now();
      return await exchange(operation, path, {
        method: "POST", body, signal, credentials: "same-origin", redirect: "error", cache: "no-store",
        headers: { Accept: "image/jpeg", "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf }
      }, permit, 3 * 1024 * 1024, 60_000, (response, bytes) => {
        if (response.status >= 400) {
          if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Invalid image error.");
          const value = decodeProjection(bytes);
          const errorOnly = envelopeGuard((item: unknown): item is never => { void item; return false; }, errorCodes);
          if (bytes.byteLength > SMALL || !errorOnly(value) || value.errors.length !== 1) throw new Error("Invalid image error projection.");
          return { ok: false as const, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: response.status >= 500 } };
        }
        const kind = response.headers.get("X-GML-Image-Kind");
        const synthetic = response.headers.get("X-GML-Image-Synthetic");
        const lifetime = privateImageExpiry(response.headers, started);
        if (response.status !== 200) throw new TransportValidationError("image_status");
        if (response.headers.get("Content-Type") !== "image/jpeg") throw new TransportValidationError("image_type");
        if (response.headers.get("Content-Length") !== String(bytes.byteLength)) throw new TransportValidationError("image_length");
        if (response.headers.get("X-Content-Type-Options") !== "nosniff") throw new TransportValidationError("image_nosniff");
        if (kind !== "artwork" && kind !== "cover" && kind !== "screenshot") throw new TransportValidationError("image_kind");
        if (synthetic !== "true" && synthetic !== "false") throw new TransportValidationError("image_synthetic");
        if (bytes.length < 4 || bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes.at(-2) !== 0xff || bytes.at(-1) !== 0xd9)
          throw new TransportValidationError("image_signature");
        if (!privateResponseCache(response.headers)) throw new TransportValidationError("image_cache");
        const pin = response.headers.get("X-GML-Result-Challenge");
        if (pin !== null && (operation !== "preparation_presentation" || synthetic !== "false" ||
            !/^3[0-9a-f]{63}$/.test(pin))) throw new TransportValidationError("image_challenge");
        return { ok: true as const, data: { bytes, kind, synthetic: synthetic === "true", ...lifetime }, warnings: [],
          ...(pin !== null && { resultChallenge: pin }) };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      return { ok: false, failure: transportFailure(error, "image_unavailable", true) };
    }
  }

  async pdf(
    id: string | undefined, permit: RequestPermit, signal?: AbortSignal, selection?: ReportPdfSelection,
    strategyHash?: string | null, newsHash?: string | null, commercialRevision?: string
  ): Promise<BffReply<{ bytes: Uint8Array; filename: string | null }>> {
    requireCurrent(permit, signal);
    this.#verifyOrigin();
    const study = typeof selection === "object" && "study" in selection ? selection : null;
    const pdfOnly = study?.redelivery === "pdf-only";
    const controlled = study && "controlled" in study ? study.controlled : undefined;
    if (controlled !== undefined && (!studyBinding(controlled) || !study || "pair" in study || "redelivery" in study)) {
      throw new Error("Invalid controlled export.");
    }
    if ((pdfOnly ? id !== undefined : !reportId(id)) || !csrfToken(permit.csrf)) {
      throw new Error("A valid PDF selection and current session are required.");
    }
    if (strategyHash !== undefined && strategyHash !== null && !/^[0-9a-f]{64}$/.test(strategyHash)) throw new Error("Invalid strategic revision.");
    if (newsHash !== undefined && newsHash !== null && !/^[0-9a-f]{64}$/.test(newsHash)) throw new Error("Invalid saved news revision.");
    const reviewed = typeof selection === "object" && "reviewed" in selection ? selection : null;
    if (reviewed && (!isReportLanguage(reviewed.reviewed) || !/^[a-f0-9]{64}$/.test(reviewed.digest)))
      throw new Error("Invalid reviewed PDF selection.");
    if (study && ((!pdfOnly && study.reportId !== id) || !["baseline", "candidate"].includes(study.study) ||
        !isReportLanguage(study.language) || !/^[a-f0-9]{64}$/.test(study.digest) ||
        (study.redelivery !== undefined && ((!pdfOnly && study.redelivery !== true) || study.study !== "baseline" ||
          study.language !== "zh-CN" || study.digest !== STUDY_REDELIVERY_DIGEST)) ||
        strategyHash !== undefined || newsHash !== undefined || commercialRevision !== undefined)) {
      throw new Error("Invalid study PDF selection.");
    }
    const query = selection === "original" ? "?view=original"
      : selection && "reviewed" in selection ? "?reviewed=" + selection.reviewed
      : selection && "study" in selection ? "" : languageQuery(selection);
    if (commercialRevision !== undefined && !validCommercialSelection(commercialRevision)) throw new Error("Invalid saved commercial selection.");
    try {
      const path = study ? specs.studyReading[1] : `/api/v1/reports/${id}/pdf` + query;
      const body = study ? JSON.stringify({ view: pdfOnly ? "redelivery_pdf_only" : "pdf", arm: study.study, language: study.language,
        edition_sha256: study.digest, ...controlled, ...(study.redelivery === true ? { redelivery: true } : {}),
        ...("pair" in study && study.pair && { ordinal: study.pair.ordinal, confirmation: study.pair.confirmation, ...(study.pair.wording && { wording: study.pair.wording }) }) }) : "{}";
      return await exchange("pdf", path, {
        method: "POST", body, signal, credentials: "same-origin", redirect: "error", cache: "no-store",
        headers: { Accept: "application/pdf", "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf,
          ...(strategyHash !== undefined ? { "X-GML-Strategy-SHA256": strategyHash ?? "none" } : {}),
          ...(newsHash !== undefined ? { "X-GML-News-SHA256": newsHash ?? "none" } : {}),
          ...(commercialRevision !== undefined ? { "X-GML-Commercial-Selection": commercialRevision } : {}) }
      }, permit, REPORT, 60_000, async (response, bytes): Promise<BffReply<{ bytes: Uint8Array; filename: string | null }>> => {
        if (response.status >= 400) {
          if (bytes.byteLength > SMALL || !/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Invalid PDF error.");
          const value = decodeProjection(bytes);
          const errorOnly = envelopeGuard((item: unknown): item is never => { void item; return false; }, HISTORY_ERRORS);
          if (!errorOnly(value)) throw new Error("Invalid PDF error projection.");
          return { ok: false, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: false } };
        }
        const disposition = response.headers.get("Content-Disposition");
        const sourceId = pdfOnly
          ? /^attachment; filename="GameMarketLens-(report-[0-9a-f]{12})\.pdf"/.exec(disposition ?? "")?.[1]
          : id;
        // Fetch exposes decoded bytes. Content-Length on a coded response describes the transfer.
        const encoding = response.headers.get("Content-Encoding");
        const declaredBytes = response.headers.get("Content-Length");
        const pairedPdf = !!controlled || !!(study && "pair" in study && study.pair);
        if (controlled && !matchesStudy(response.headers, controlled)) throw new Error("Different study export.");
        const compareLength = !(pdfOnly || pairedPdf) ||
          (declaredBytes !== null && (!encoding || encoding.toLowerCase() === "identity"));
        const expectedEdition = reviewed?.digest ?? study?.digest;
        if (expectedEdition !== undefined && response.headers.get("X-GML-Reviewed-Edition") !== expectedEdition ||
            strategyHash !== undefined && response.headers.get("X-GML-Strategy-SHA256") !== (strategyHash ?? "none") ||
            newsHash !== undefined && response.headers.get("X-GML-News-SHA256") !== (newsHash ?? "none") ||
            commercialRevision !== undefined && response.headers.get("X-GML-Commercial-Selection") !== commercialRevision ||
            response.status !== 200 || response.headers.get("Content-Type") !== "application/pdf" ||
            (compareLength && declaredBytes !== String(bytes.byteLength)) ||
            !sourceId || !validPdfDisposition(disposition, sourceId) ||
            new TextDecoder().decode(bytes.slice(0, 5)) !== "%PDF-" ||
            !privateResponseCache(response.headers)) {
          throw new Error("Invalid private PDF response.");
        }
        if (pairedPdf && await sha256Hex(bytes) !== response.headers.get("X-GML-PDF-SHA256")) {
          throw new Error("The PDF file differs from the comparison delivery.");
        }
        if (pdfOnly) {
          if (await sha256Hex(new TextEncoder().encode(sourceId!)) !== STUDY_PDF_ONLY.reportSha256 ||
              await sha256Hex(bytes) !== response.headers.get("X-GML-PDF-SHA256")) {
            throw new Error("The delivered PDF does not match the fixed report and bytes.");
          }
        }
        const extended = disposition!.split("; filename*=UTF-8''")[1];
        const filename = extended === undefined ? null : decodeURIComponent(extended);
        return { ok: true, data: { bytes, filename }, warnings: [] };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      return { ok: false, failure: transportFailure(error, "pdf_unavailable", false) };
    }
  }

  async artifact(
    binding: ArtifactBinding, permit: RequestPermit, signal?: AbortSignal
  ): Promise<BffReply<Uint8Array>> {
    requireCurrent(permit, signal);
    this.#verifyOrigin();
    const path = `/api/v1/reports/${binding.reportId}/artifacts/${binding.kind}`;
    if (!reportId(binding.reportId) || !["markdown", "json"].includes(binding.kind) ||
        binding.downloadPath !== path || !Number.isInteger(binding.byteCount) ||
        binding.byteCount < 1 || binding.byteCount > ARTIFACT || !/^[0-9a-f]{64}$/.test(binding.sha256)) throw new Error("Invalid artifact binding.");
    try {
      return await exchange("artifact", path, { method: "GET", headers: { Accept: binding.kind === "json" ? "application/json" : "text/markdown" },
        credentials: "same-origin", redirect: "error", cache: "no-store", signal }, permit, Math.max(SMALL, binding.byteCount), 30_000,
      async (response, bytes): Promise<BffReply<Uint8Array>> => {
        const media = response.headers.get("Content-Type") ?? "";
        if (response.status >= 400) {
          if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(media)) throw new Error("Invalid artifact error type.");
          const value = decodeProjection(bytes);
          const errorOnly = envelopeGuard((item: unknown): item is never => { void item; return false; }, HISTORY_ERRORS);
          if (!errorOnly(value)) throw new Error("Invalid artifact error projection.");
          return { ok: false, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: false } };
        }
        const expected = binding.kind === "json" ? /^application\/json(?:;\s*charset=utf-8)?$/i : /^text\/markdown(?:;\s*charset=utf-8)?$/i;
        if (response.status !== 200 || !expected.test(media) || bytes.byteLength !== binding.byteCount) throw new Error("Invalid saved artifact.");
        if (await sha256Hex(bytes) !== binding.sha256) throw new Error("Saved artifact integrity check failed.");
        return { ok: true, data: bytes, warnings: [] };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      return { ok: false, failure: transportFailure(error, "artifact_unavailable", false) };
    }
  }
}

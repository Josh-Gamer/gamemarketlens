import type { ApplicationProfile } from "./applicationProfile";
import { csrfToken, reportId, uuid, envelopeGuard, HISTORY_ERRORS,
  type BffEnvelope, type BffWarning, type Guard } from "./bffWire";

export interface RequestPermit {
  /** Permission to dispatch or release a result. */
  current(): boolean;
  /** An already dispatched request still belongs to this hard boundary and scope. */
  inFlight?(): boolean;
  confirmed?(signal: AbortSignal): Promise<void>;
  deny?(status?: 401 | 403): void;
  csrf?: string;
}
function requireInFlight(permit: RequestPermit, signal?: AbortSignal): void {
  if (!(permit.inFlight?.() ?? permit.current()) || signal?.aborted) throw staleRequest();
}
export interface BffFailure {
  code: string;
  status: number | null;
  outcomeUncertain: boolean;
}
export type BffReply<T> = { ok: true; data: T; warnings: BffWarning[] } |
  { ok: false; failure: BffFailure };
export const staleRequest = () => new DOMException("Request is no longer current.", "AbortError");
export function requireCurrent(permit: RequestPermit, signal?: AbortSignal): void {
  if (!permit.current() || signal?.aborted) throw staleRequest();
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
  reports: ["GET", "/api/v1/reports", CONTROL, 0, false],
  reportCapacity: ["GET", "/api/v1/reports?view=capacity", CONTROL, 0, false],
  detail: ["GET", "/api/v1/reports/", REPORT, 0, false],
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
export interface ArtifactBinding { reportId: string; kind: "markdown" | "json"; downloadPath: string; byteCount: number; sha256: string }

function operationPath(operation: BffOperation, id?: string): string {
  const base = specs[operation][1];
  if (operation === "revokeOther") {
    if (!uuid(id)) throw new Error("Invalid session identifier.");
    return base + id;
  }
  if (["detail", "deleteReport", "createIntent"].includes(operation)) {
    if (!reportId(id)) throw new Error("Invalid report identifier.");
    return base + id + (operation === "createIntent" ? "/regeneration-intents" : "");
  }
  if (id !== undefined) throw new Error("Unexpected request identifier.");
  return base;
}

class ResponseBoundaryFailure extends Error {
  constructor(readonly status: 401 | 403 | null) { super("Response could not be accepted."); }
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
  url: string, init: RequestInit, permit: RequestPermit, maxBytes: number,
  deadlineMs: number, consume: (response: Response, bytes: Uint8Array) => Promise<T> | T
): Promise<T> {
  requireCurrent(permit, init.signal ?? undefined);
  const controller = new AbortController();
  const signal = init.signal;
  let accessStatus: 401 | 403 | null = null;
  let rejectBoundary: (reason: unknown) => void = () => undefined;
  const boundary = new Promise<never>((_resolve, reject) => { rejectBoundary = reject; });
  const abort = () => { controller.abort(); rejectBoundary(staleRequest()); };
  signal?.addEventListener("abort", abort, { once: true });
  const timer = setTimeout(() => {
    // A held result cannot outlive its original response deadline.
    if (permit.inFlight?.() && !permit.current()) permit.deny?.();
    controller.abort();
    rejectBoundary(new Error("Bounded response deadline exceeded."));
  }, deadlineMs);
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
  try {
    const response = await Promise.race([fetch(url, { ...init, signal: controller.signal }), boundary]);
    requireInFlight(permit, signal ?? undefined);
    if (response.redirected || response.status < 200 || response.status >= 600 ||
        (response.status >= 300 && response.status < 400)) throw new Error("Unexpected redirect or status.");
    if (response.status === 401 || response.status === 403) {
      accessStatus = response.status;
      permit.deny?.(response.status);
      requireInFlight(permit, signal ?? undefined);
    }
    const responseLimit = response.status === 200 ? maxBytes : Math.min(SMALL, maxBytes);
    const declared = response.headers.get("Content-Length");
    if (declared !== null && (!/^\d+$/.test(declared) || Number(declared) > responseLimit)) {
      throw new Error("Response exceeds its byte budget.");
    }
    if (!response.body) throw new Error("Response body is unavailable.");
    reader = response.body.getReader();
    const buffer = new Uint8Array(responseLimit);
    let count = 0, chunks = 0;
    for (;;) {
      const part = await Promise.race([reader.read(), boundary]);
      requireInFlight(permit, signal ?? undefined);
      if (part.done) break;
      if (++chunks > 262_144 || count + part.value.byteLength > responseLimit) {
        throw new Error("Response exceeds its stream budget.");
      }
      buffer.set(part.value, count);
      count += part.value.byteLength;
    }
    if (count === 0) throw new Error("Empty response.");
    const result = await Promise.race([Promise.resolve(consume(response, buffer.subarray(0, count))), boundary]);
    requireInFlight(permit, signal ?? undefined);
    if (!permit.current() && permit.confirmed) await Promise.race([permit.confirmed(controller.signal), boundary]);
    requireCurrent(permit, signal ?? undefined);
    return result;
  } catch {
    requireInFlight(permit, signal ?? undefined);
    if (!permit.current() && permit.confirmed) await Promise.race([permit.confirmed(controller.signal), boundary]);
    requireCurrent(permit, signal ?? undefined);
    // An observed access rejection still invalidates the epoch if its body is malformed.
    throw new ResponseBoundaryFailure(accessStatus);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
    controller.abort();
    void reader?.cancel().catch(() => undefined);
  }
}

/** Fixed G18A-E HTTP surface; it never probes or falls back to anonymous routes. */
export class BffTransport {
  constructor(readonly profile: Extract<ApplicationProfile, { kind: "protected" }>) {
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
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    this.#verifyOrigin();
    const [method, , maxResponse, maxRequest, preSession] = specs[operation];
    const path = operationPath(operation, options.id);
    const mutation = method !== "GET";
    if (mutation && !preSession && !csrfToken(permit.csrf)) throw new Error("A current session is required.");
    if (!mutation && options.body !== undefined) throw new Error("GET body is forbidden.");
    const headers: Record<string, string> = { Accept: "application/json" };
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
      return await exchange(path, init, permit, maxResponse, maxResponse === REPORT ? 600_000 : 30_000,
        (response, bytes): BffReply<T> => {
          if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Unexpected response type.");
          if (response.status !== 200 && bytes.byteLength > SMALL) throw new Error("Error response byte budget exceeded.");
          const value = decodeProjection(bytes);
          if (!guard(value)) throw new Error("Invalid response projection.");
          if (response.status === 200 && value.data !== null && value.errors.length === 0) {
            return { ok: true, data: value.data, warnings: value.warnings };
          }
          if (response.status < 400 || value.data !== null || value.errors.length !== 1) throw new Error("Invalid response status.");
          return { ok: false, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: mutation } };
        });
    } catch (error) {
      requireCurrent(permit, options.signal);
      // Never expose raw URLs, bodies, headers, exception text or server internals.
      const status = error instanceof ResponseBoundaryFailure ? error.status : null;
      return { ok: false, failure: { code: "response_unavailable", status, outcomeUncertain: mutation } };
    }
  }

  async presentation(id: string, permit: RequestPermit, signal?: AbortSignal): Promise<BffReply<{
    bytes: Uint8Array; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean; expiresAt: string;
  }>> {
    requireCurrent(permit, signal);
    this.#verifyOrigin();
    if (!reportId(id) || !csrfToken(permit.csrf)) throw new Error("A saved report and current session are required.");
    try {
      return await exchange(`/api/v1/reports/${id}/presentation`, {
        method: "POST", body: "{}", signal, credentials: "same-origin", redirect: "error", cache: "no-store",
        headers: { Accept: "image/jpeg", "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf }
      }, permit, 3 * 1024 * 1024, 30_000, (response, bytes) => {
        if (response.status >= 400) {
          if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Invalid image error.");
          const value = decodeProjection(bytes);
          const errorOnly = envelopeGuard((item: unknown): item is never => { void item; return false; }, HISTORY_ERRORS);
          if (!errorOnly(value) || value.errors.length !== 1) throw new Error("Invalid image error projection.");
          return { ok: false as const, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: response.status >= 500 } };
        }
        const kind = response.headers.get("X-GML-Image-Kind");
        const synthetic = response.headers.get("X-GML-Image-Synthetic");
        const expiresAt = response.headers.get("X-GML-Image-Expires");
        const expires = expiresAt === null ? NaN : Date.parse(expiresAt);
        if (!expiresAt || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(expiresAt) ||
            !Number.isFinite(expires) || expires <= Date.now() || expires > Date.now() + 3_600_000) {
          throw new Error("Private image permission expired.");
        }
        if (response.status !== 200 || response.headers.get("Content-Type") !== "image/jpeg" ||
            response.headers.get("Content-Length") !== String(bytes.byteLength) ||
            response.headers.get("X-Content-Type-Options") !== "nosniff" ||
            (kind !== "artwork" && kind !== "cover" && kind !== "screenshot") ||
            (synthetic !== "true" && synthetic !== "false") || bytes.length < 4 ||
            bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes.at(-2) !== 0xff || bytes.at(-1) !== 0xd9 ||
            !privateResponseCache(response.headers)) {
          throw new Error("Invalid private image response.");
        }
        return { ok: true as const, data: { bytes, kind, synthetic: synthetic === "true", expiresAt }, warnings: [] };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      const status = error instanceof ResponseBoundaryFailure ? error.status : null;
      return { ok: false, failure: { code: "image_unavailable", status, outcomeUncertain: true } };
    }
  }

  async pdf(
    id: string, permit: RequestPermit, signal?: AbortSignal
  ): Promise<BffReply<Uint8Array>> {
    requireCurrent(permit, signal);
    this.#verifyOrigin();
    if (!reportId(id) || !csrfToken(permit.csrf)) throw new Error("A saved report and current session are required.");
    try {
      return await exchange(`/api/v1/reports/${id}/pdf`, {
        method: "POST", body: "{}", signal, credentials: "same-origin", redirect: "error", cache: "no-store",
        headers: { Accept: "application/pdf", "Content-Type": "application/json", "X-GMI-CSRF": permit.csrf }
      }, permit, REPORT, 60_000, (response, bytes): BffReply<Uint8Array> => {
        if (response.status >= 400) {
          if (bytes.byteLength > SMALL || !/^application\/json(?:;\s*charset=utf-8)?$/i.test(response.headers.get("Content-Type") ?? "")) throw new Error("Invalid PDF error.");
          const value = decodeProjection(bytes);
          const errorOnly = envelopeGuard((item: unknown): item is never => { void item; return false; }, HISTORY_ERRORS);
          if (!errorOnly(value)) throw new Error("Invalid PDF error projection.");
          return { ok: false, failure: { code: value.errors[0].code, status: response.status, outcomeUncertain: false } };
        }
        if (response.status !== 200 || response.headers.get("Content-Type") !== "application/pdf" ||
            response.headers.get("Content-Length") !== String(bytes.byteLength) ||
            response.headers.get("Content-Disposition") !== `attachment; filename="GameMarketLens-${id}.pdf"` ||
            new TextDecoder().decode(bytes.slice(0, 5)) !== "%PDF-" ||
            !privateResponseCache(response.headers)) {
          throw new Error("Invalid private PDF response.");
        }
        return { ok: true, data: bytes, warnings: [] };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      const status = error instanceof ResponseBoundaryFailure ? error.status : null;
      return { ok: false, failure: { code: "pdf_unavailable", status, outcomeUncertain: false } };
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
      return await exchange(path, { method: "GET", headers: { Accept: binding.kind === "json" ? "application/json" : "text/markdown" },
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
        const digest = await crypto.subtle.digest("SHA-256", Uint8Array.from(bytes).buffer);
        const hash = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
        if (hash !== binding.sha256) throw new Error("Saved artifact integrity check failed.");
        return { ok: true, data: bytes, warnings: [] };
      });
    } catch (error) {
      requireCurrent(permit, signal);
      const status = error instanceof ResponseBoundaryFailure ? error.status : null;
      return { ok: false, failure: { code: "artifact_unavailable", status, outcomeUncertain: false } };
    }
  }
}

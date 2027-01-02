import type { ErrorClass } from "./requestRefusal";

/** Diagnostics never retain request or response content or exceptions. */
export type TransportPhase = "waiting_headers" | "checking_headers" | "reading_body" | "checking_body" | "validating_response" | "session_recheck";
export type TransportReason = "timeout" | "network" | "invalid_response" | "server_response";
export interface TransportDiagnostic {
  requestId: string; operation: string; phase: TransportPhase; reason: TransportReason;
  errorClass?: ErrorClass;
  httpStatus: number | null; check: string | null; elapsedMs: number; deadlineMs: number;
}
export const isRequestId = (value: string | null): value is string =>
  value !== null && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value);
export const TRANSPORT_MESSAGES: Readonly<Record<string, string>> = {
  response_timeout: "The request timed out. The server may still be processing it. No automatic retry was made.",
  network_unavailable: "The connection was interrupted before the response could be confirmed. No automatic retry was made.",
  invalid_response: "The response failed validation and was not displayed. No automatic retry was made."
};
export const UNCERTAIN_REPORT = "If you were generating or saving a report, check your report library before trying again.";

// Keep the READY wait local. Never log the request or transport ID, wire fields,
// cutoff, session, response bytes, exception or elapsed time on this path.
const READY_CHECKS = [
  "ready_status", "ready_cache", "ready_date", "ready_protocol", "ready_type",
  "ready_body", "ready_size", "ready_utf8", "ready_json", "ready_frame",
  "ready_step", "ready_request", "ready_until", "ready_remaining", "ready_order",
  "ready_clock", "ready_expired", "ready_before_submit", "ready_scope_expired"
] as const;
type ReadyCheck = typeof READY_CHECKS[number];

export function recordReadyFailure(step: 1 | 4, phase: TransportPhase, reason: TransportReason, check: string | null) {
  const code = READY_CHECKS.find(candidate => candidate === check) ?? null;
  try {
    console.warn("gml_transport_failure", JSON.stringify({ operation: step === 1 ? "ready_1" : "ready_4",
      phase, reason, check: code }));
  } catch { /* Observation cannot change the result. */ }
}

export class TransportValidationError extends Error {
  constructor(readonly check: ReadyCheck | "panel_missing_body" | "panel_decode" | "image_expiry" | "image_status" | "image_type" | "image_length" | "image_nosniff" | "image_kind" | "image_synthetic" | "image_signature" | "image_cache" | "image_challenge") {
    super("Response validation failed.");
  }
}

export class TransportTrace {
  readonly requestId = crypto.randomUUID();
  readonly started = performance.now();
  phase: TransportPhase = "waiting_headers";
  httpStatus: number | null = null;
  errorClass?: ErrorClass;
  timedOut = false;
  #readyReported = false;
  constructor(readonly operation: string, readonly deadlineMs: number, private readonly readyStep?: 1 | 4) {}
  record(reason: TransportReason, check: string | null = null): TransportDiagnostic {
    const diagnostic: TransportDiagnostic = {
      requestId: this.requestId, operation: this.operation, phase: this.phase, reason,
      ...(this.errorClass && { errorClass: this.errorClass }),
      httpStatus: this.httpStatus, elapsedMs: Math.max(0, Math.round(performance.now() - this.started)),
      deadlineMs: this.deadlineMs, check
    };
    if (this.readyStep) {
      if (!this.#readyReported) {
        this.#readyReported = true;
        recordReadyFailure(this.readyStep, this.phase, reason, check);
      }
      return diagnostic;
    }
    // Browser-local only: no analytics endpoint, storage, URL, payload or stack.
    try { console.warn("gml_transport_failure", JSON.stringify(diagnostic)); } catch { /* Observation cannot change the result. */ }
    return diagnostic;
  }
  failureReason(): Exclude<TransportReason, "server_response"> {
    return this.timedOut ? "timeout" : this.phase === "waiting_headers" || this.phase === "reading_body"
      ? "network" : "invalid_response";
  }
}

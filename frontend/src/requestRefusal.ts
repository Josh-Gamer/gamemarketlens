import type { BffFailure } from "./bffTransport";

const classes = {
  account_denied: [403],
  authorization_denied: [403],
  precondition: [403, 409, 422],
  binding_mismatch: [403],
  conflict: [409],
  provider_denied: [403, 502],
  provider_authentication: [503],
  unavailable: [503],
  outcome_unknown: [],
  session_invalid: [401],
  authentication_required: [401]
} satisfies Record<string, number[]>;
export type ErrorClass = keyof typeof classes;

/** Same-origin BFF metadata only. Never accept reasons from URLs, messages or nested provider responses. */
export function trustedErrorClass(response: Response, requestId: string): ErrorClass | undefined {
  const value = response.headers.get("X-GML-Error-Class");
  if (!value || !Object.hasOwn(classes, value) ||
      response.headers.get("X-GML-Request-ID") !== requestId) return;
  const key = value as ErrorClass;
  if (key === "outcome_unknown") return response.status >= 500 && response.status < 600 ? key : undefined;
  if (classes[key].includes(response.status)) return key;
}

const notices = {
  account_denied: "This account cannot perform that action. Check which account you are using.",
  authorization_denied: "This action requires current approval. Check its scope and expiry.",
  precondition: "This step is not ready. Check the current status and required steps.",
  binding_mismatch: "The request does not match the approved details. Check the selection and version.",
  conflict: "The status has changed or a request already exists. Check its progress before continuing.",
  provider_denied: "The source refused access. Check source availability before continuing.",
  provider_authentication: "The service could not verify access to the source. Check source availability before continuing.",
  unavailable: "The service is temporarily unavailable. Check the status before submitting again.",
  outcome_unknown: "The outcome is unknown. Check the record before taking any further action.",
  session_invalid: "Your session is no longer available. Sign in again to continue.",
  authentication_required: "Sign in to continue."
} satisfies Record<ErrorClass, string>;

/** Preserve specific, validated job, fee, report and provider messages. */
export function refusalNotice(failure: BffFailure): string | undefined {
  const kind = failure.diagnostic?.errorClass;
  if (failure.diagnostic?.reason !== "server_response") return;
  if (kind && (failure.status === 403 || kind === "outcome_unknown" || kind === "provider_authentication" ||
      ["service_unavailable", "invalid_request", "forbidden"].includes(failure.code))) return notices[kind];
  if (failure.status === 403) return "This action was refused. Check your access before continuing.";
}

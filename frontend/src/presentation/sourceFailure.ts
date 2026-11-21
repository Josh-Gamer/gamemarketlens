import type { JointOutcome, JointStream } from "../jointReport";

/** Reader-facing descriptions for identity, permission and source availability. */
const sourceFailureLabels: Record<string, string> = {
  identity_conflict: "Excluded: conflicting game ID",
  binding_unverified: "Excluded: game association could not be verified",
  provider_permission: "Source unavailable: provider access denied",
  provider_quota: "Source unavailable: provider allowance exhausted",
  source_queue_busy: "Source not started: queue admission refused",
  source_wait_expired: "Source not started: waiting deadline reached",
  timeout: "Source unavailable: request timed out",
  upstream_unavailable: "Source unavailable: provider or network error",
  invalid_upstream_response: "Source unavailable: invalid provider response",
  transient_rate_limit: "Source unavailable: provider rate limit",
};
export function sourceFailureLabel(reason: string, savedStream?: JointStream): string {
  // Some saved Wikidata results used this code for replica lag or a request to wait.
  if (savedStream === "wikidata" && reason === "transient_rate_limit") return "The source deferred this request (exact response not retained)";
  return sourceFailureLabels[reason] ?? reason.replaceAll("_", " ");
}

export function steamDescriptionGap(outcome?: JointOutcome): string | null {
  return outcome?.stream === "steam_store" && outcome.disposition === "missing" && outcome.reason === "age_gate"
    ? "Steam required age verification, so the full store description could not be collected." : null;
}

export function savedOutcomeLabel(outcome: JointOutcome): string {
  return steamDescriptionGap(outcome) ?? sourceFailureLabel(outcome.reason, outcome.stream);
}

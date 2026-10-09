/** Reader-facing labels retain distinct identity, permission and service failures. */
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
export function sourceFailureLabel(reason: string): string {
  return sourceFailureLabels[reason] ?? reason.replaceAll("_", " ");
}

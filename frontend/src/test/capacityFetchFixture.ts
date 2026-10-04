/** Keep session/settlement regressions' business-call queues separate from capacity reads.
 * Dedicated capacity tests observe both routes and validate the actual count lifecycle.
 */
export function withEmptyCapacity(fetcher: typeof fetch): typeof fetch {
  return (input, init) => String(input) === "/api/v1/reports" && (!init?.method || init.method === "GET")
    ? Promise.resolve(new Response(JSON.stringify({ data: {
      reports: [], active_count: 0, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    }, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }))
    : fetcher(input, init);
}


/** Keep session/settlement regressions' business-call queues separate from capacity reads.
 * This compatibility fixture represents an unadopted task queue (SC38). Dedicated
 * capacity and queue tests observe their routes and validate actual lifecycles.
 */
export function withEmptyCapacity(fetcher: typeof fetch): typeof fetch {
  return (input, init) => String(input) === "/api/v1/research-products" && (!init?.method || init.method === "GET")
    ? Promise.resolve(new Response(JSON.stringify({ data: { operation: "research_job_list", available: false, jobs: [] },
      warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }))
    : String(input) === "/api/v1/reports" && (!init?.method || init.method === "GET")
    ? Promise.resolve(new Response(JSON.stringify({ data: {
      reports: [], active_count: 0, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    }, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }))
    : fetcher(input, init);
}


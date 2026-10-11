/** Keep legacy session response queues separate from the two optional reads.
 * These exact disabled capabilities are covered by administration/notice integration tests.
 * No mutation or other URL is intercepted.
 */
export function withDisabledAccountExtensions(fetcher: typeof fetch): typeof fetch {
  return (input, init) => {
    const path = String(input), method = init?.method ?? "GET";
    if (path === "/api/v1/administration/access" && method === "GET" ||
        path === "/api/v1/account/allowance-notices/read" && method === "POST")
      return Promise.resolve(new Response(JSON.stringify({
        data: null, warnings: [], errors: [{ code: "not_found" }]
      }), { status: 404, headers: { "Content-Type": "application/json" } }));
    return fetcher(input, init);
  };
}

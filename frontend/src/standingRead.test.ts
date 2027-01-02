/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash, randomUUID } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, keys } from "./bffWire";
import { isRequestId } from "./transportDiagnostics";
import { readyDeadline, timeLeft } from "./standingReady";
import { createReportWorkflow } from "./reportWorkflow";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

const first = { game_name: "Synthetic Lantern", language: "en" };
const third = { ...first, game_name: "Signalrush!" };
const challenge = "0" + "a".repeat(63);
const selected = { action: "review_profile", selected_title: first.game_name, igdb_id: 23,
  selection: { challenge, candidate: "idc-" + "b".repeat(12), qualification: "c".repeat(64) } };
const csrf = "c1.test." + "z".repeat(43);
const search = "/api/v1/game-identities/matches/resolve";
const prepare = "/api/v1/game-identities/trial/prepare";
const guard = envelopeGuard((v: unknown): v is { action: "review_profile" } =>
  keys(v, ["action"]) && v.action === "review_profile", ["forbidden"]);
const accounts: AccountSession[] = [];

beforeEach(() => {
  vi.useFakeTimers({ now: Date.UTC(2027, 0, 1) });
  // Keep hashing on this fake clock, with the same SHA-256 input and output.
  vi.stubGlobal("crypto", { randomUUID, subtle: { digest: async (algorithm: string, bytes: ArrayBuffer) =>
    Uint8Array.from(createHash(algorithm).update(new Uint8Array(bytes)).digest()).buffer } });
});
afterEach(() => {
  accounts.splice(0).forEach(account => account.dispose());
  vi.useRealTimers();
});

type Call = { path: string; headers: Headers; id: string; init: RequestInit };
function response(value: unknown, status = 200, extra: Record<string, string> = {}) {
  return new Response(JSON.stringify(value), { status, headers: {
    "Content-Type": "application/json", "Cache-Control": "no-store", ...extra
  } });
}
function ok(data: unknown, extra: Record<string, string> = {}) {
  return response({ data, warnings: [], errors: [] }, 200, extra);
}
function profile(id: string) {
  return ok({ action: "review_profile" }, {
    "X-GML-Standing-Result": id, "X-GML-Result-Challenge": "1" + "b".repeat(63)
  });
}
async function setup(step: (call: Call, n: number) => Response | Promise<Response>,
  seconds = 600, capability = "bound-v1", ready?: { mode: string; wait?: number }) {
  const calls: Call[] = [];
  const date = (ms: number) => new Date(Date.now() + ms).toISOString();
  const session = { session_id: randomUUID(), created_at: date(-1000), last_seen_at: date(0),
    idle_expires_at: date(1800000), absolute_expires_at: date(14400000) };
  const pins = [first, third].map(input => createHash("sha256").update(JSON.stringify([
    "ordinary-name-search-v1", { ...input, mode: "name", platform: null, region: null, release_or_edition: null }
  ])).digest("hex"));
  const end = Date.now() / 1000 + seconds;
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    if (path === "/api/v1/session") return ok({ authenticated: true, csrf_token: csrf, session }, {
      "X-GML-Name-Wait": ["z10", ready?.wait ?? 180, end, ...pins].join("."), "X-GML-Standing-Read": capability,
      ...(ready?.mode ? { "X-GML-Standing-Ready": ready.mode } : {})
    });
    const headers = new Headers(init.headers);
    const call = { path, headers, id: headers.get("Idempotency-Key") ?? "", init };
    calls.push(call);
    return step(call, calls.length);
  });
  const transport = new BffTransport({ kind: "protected", origin: location.origin });
  const account = new AccountSession(transport);
  accounts.push(account);
  await account.check();
  const permit = account.lease();
  return { calls, account, permit, transport, start: () => transport.request("prepareTrial", guard, permit, { body: selected }) };
}

function bound(calls: Call[], path: string, input: unknown, recoveryIndex?: number) {
  const id = calls[0].id;
  expect(isRequestId(id)).toBe(true);
  expect(new Set(calls.map(c => c.headers.get("X-GML-Request-ID"))).size).toBe(calls.length);
  calls.forEach((c, i) => {
    expect(c.path).toBe(path);
    expect(c.id).toBe(id);
    expect(c.init).toMatchObject({ method: "POST", redirect: "error", credentials: "same-origin", cache: "no-store" });
    expect(c.headers.get("X-GMI-CSRF")).toBe(csrf);
    const action = i === 0 ? "submit-v1" : i === recoveryIndex ? "recover-v1" : "read-v1";
    expect(c.headers.get("X-GML-Standing-Action")).toBe(action);
    expect(JSON.parse(String(c.init.body))).toStrictEqual(i ? { action: "standing_status" } : input);
  });
}

it.each([first, third])("keeps one $game_name request through a lost acknowledgement and one delivery confirmation", async input => {
  const matches = createGameIdentityMatchResolveData();
  matches.requested_name = input.game_name;
  matches.requested_language = input.language;
  const { account, calls } = await setup(({ id }, n) => {
    if (n === 1) throw new TypeError("synthetic interruption");
    if (n <= 4) return response({ request: id, state: ["preparing", "registered", "admitted"][n - 2] }, 202);
    if (n === 5) return ok({ operation: "trial_game_search", matches, ends_at: null,
      canonical_sources: ["IGDB", "Wikidata"] }, { "X-GML-Standing-Result": id,
      "X-GML-Result-Challenge": challenge, "X-GML-Profile-Selection": "ordered-z1-blocked" });
    return ok({ action: "confirm_delivery", challenge });
  });
  const result = createReportWorkflow(account).resolveGameIdentityMatches(input);
  await vi.advanceTimersByTimeAsync(999);
  expect(calls).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(3001);
  expect(await result).toMatchObject({ data: { matches }, warnings: [] });
  expect(calls).toHaveLength(6);
  bound(calls.slice(0, 5), search, input);
  expect(calls[5].path).toBe(prepare);
  expect(calls[5].id).toBe("");
  expect(calls[5].headers.has("X-GML-Standing-Action")).toBe(false);
  expect(JSON.parse(String(calls[5].init.body))).toMatchObject({ action: "confirm_delivery", challenge });
});

it("switches a stalled profile submission to its read after 15 seconds", async () => {
  const { start, calls } = await setup(({ id }, n) => n === 1 ? new Promise<Response>(() => undefined) : profile(id));
  const result = start();
  await vi.advanceTimersByTimeAsync(14999);
  expect(calls).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(1);
  expect(await result).toMatchObject({ ok: true, data: { action: "review_profile" } });
  expect(calls[0].init.signal?.aborted).toBe(true);
  expect(calls).toHaveLength(2);
  bound(calls, prepare, selected);
});

function interruptedBody(id: string): Response {
  const stream = new ReadableStream<Uint8Array>({
    start(controller) { controller.enqueue(new Uint8Array([123])); },
    pull(controller) { controller.error(new TypeError("Synthetic stream interruption")); }
  });
  return new Response(stream, { status: 200, headers: profile(id).headers });
}

it.each(["headers", "body", "timeout"])("recovers one interrupted profile read (%s) with the original key", async fault => {
  const { start, calls } = await setup(({ id }, n) => {
    if (n === 1) return response({ request: id, state: "registered" }, 202);
    if (n === 2) {
      if (fault === "body") return interruptedBody(id);
      if (fault === "timeout") return new Promise<Response>(() => undefined);
      throw new TypeError("Lost reply");
    }
    return profile(id);
  });
  const result = start();
  await vi.advanceTimersByTimeAsync(fault === "timeout" ? 16000 : 2000);
  expect(await result).toMatchObject({ ok: true, data: { action: "review_profile" } });
  expect(calls).toHaveLength(3);
  bound(calls, prepare, selected, 2);
});

it("cannot reset a spent read recovery with another pending receipt", async () => {
  const { start, calls } = await setup(({ id }, n) => {
    if (n === 1 || n === 3) return response({ request: id, state: "registered" }, 202);
    throw new TypeError("Repeated loss");
  });
  const result = start();
  await vi.advanceTimersByTimeAsync(4000);
  expect(await result).toMatchObject({ ok: false, failure: { code: "network_unavailable", outcomeUncertain: true } });
  expect(calls).toHaveLength(4);
  bound(calls, prepare, selected, 2);
});

it("recovers only the lost status read after a lost submit acknowledgement", async () => {
  const { start, calls } = await setup(({ id }, n) => {
    if (n === 1 || n === 3) throw new TypeError("Lost response");
    if (n === 2 || n === 4) return response({ request: id, state: "registered" }, 202);
    return profile(id);
  });
  const result = start();
  await vi.advanceTimersByTimeAsync(2999);
  expect(calls).toHaveLength(3);
  await vi.advanceTimersByTimeAsync(1);
  expect(calls).toHaveLength(4);
  expect(calls[3].headers.get("X-GML-Standing-Action")).toBe("recover-v1");
  await vi.advanceTimersByTimeAsync(1000);
  expect(await result).toMatchObject({ ok: true });
  expect(calls).toHaveLength(5);
  bound(calls, prepare, selected, 3);
});

it("never retries an interrupted recovery", async () => {
  const { start, calls } = await setup(({ id }, n) => {
    if (n === 1) return response({ request: id, state: "registered" }, 202);
    throw new TypeError("Lost status response");
  });
  const result = start();
  await vi.advanceTimersByTimeAsync(4000);
  expect(await result).toMatchObject({ ok: false, failure: { code: "network_unavailable", outcomeUncertain: true } });
  expect(calls).toHaveLength(3);
  bound(calls, prepare, selected, 2);
});

it.each(["wrong key", "incorrect state", "extra field", "wrong result", "missing challenge", "wrong key broken body",
  "submit result", "invalid envelope", "forbidden", "unknown"])("stops on %s without submitting twice", async problem => {
  const { calls, start } = await setup(({ id }, n) => {
    if (problem === "wrong key") return response({ request: randomUUID(), state: "registered" }, 202);
    if (problem === "incorrect state") return response({ request: id, state: "preparing" }, 202);
    if (problem === "extra field") return response({ request: id, state: "registered", other: true }, 202);
    if (problem === "forbidden") return response({ data: null, errors: [{ code: "forbidden" }], warnings: [] }, 403);
    if (problem === "submit result") return profile(id);
    if (n === 1) return response({ request: id, state: "registered" }, 202);
    if (problem === "wrong key broken body") return interruptedBody(randomUUID());
    if (problem === "wrong result") return profile(randomUUID());
    if (problem === "invalid envelope") return ok({ action: "different" }, {
      "X-GML-Standing-Result": id, "X-GML-Result-Challenge": "1" + "b".repeat(63)
    });
    if (problem === "missing challenge") return ok({ action: "review_profile" }, { "X-GML-Standing-Result": id });
    return response({ request: id, state: "unknown" }, 202);
  });
  const result = start();
  await vi.advanceTimersByTimeAsync(2000);
  expect((await result).ok).toBe(false);
  const firstLeg = ["wrong key", "incorrect state", "extra field", "forbidden", "submit result"].includes(problem);
  expect(calls).toHaveLength(firstLeg ? 1 : 2);
  bound(calls, prepare, selected);
});

function independentList() {
  const matches = createGameIdentityMatchResolveData();
  matches.requested_language = first.language;
  matches.provider_statuses[1] = { provider: "igdb", status: "failed", record_count: 0,
    error_category: "identity_timeout", warning_categories: [], message: "Request timed out." };
  matches.provider_records = [matches.provider_records[0]];
  const single = matches.matches[0];
  single.member_record_ids = [matches.provider_records[0].record_id];
  single.match_classification = "single_source";
  single.match_reason_codes = ["single_provider_record"];
  single.match_explanations = [];
  single.capabilities.source_coverage_available = ["wikidata"];
  single.capabilities.runtime_report_reason_code = "current_wikidata_profile_report_on_primary_route";
  single.capabilities.runtime_report_explanation =
    "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route.";
  return matches;
}

it.each(["independent", "no mark", "unknown mark", "wrong key", "challenge", "selection", "relation", "qualification",
  "IGDB present", "unavailable", "wrong intent"])("limits independent results without opening a profile (%s)", async scenario => {
  const matches = scenario === "IGDB present" ? createGameIdentityMatchResolveData() : independentList();
  matches.requested_language = first.language;
  if (scenario === "wrong intent") matches.requested_name = third.game_name;
  if (scenario === "unavailable") matches.provider_statuses[1].status = "unavailable";
  const { account, calls } = await setup(({ id }, n) => {
    if (n === 1) return response({ request: id, state: "registered" }, 202);
    const extra: Record<string, string> = { "X-GML-Standing-Result": scenario === "wrong key" ? randomUUID() : id };
    if (scenario !== "no mark") extra["X-GML-Standing-Partial"] = scenario === "unknown mark" ? "other" : "wikidata-v1";
    if (scenario === "challenge") extra["X-GML-Result-Challenge"] = challenge;
    if (scenario === "selection") extra["X-GML-Profile-Selection"] = "ordered-z1";
    if (scenario === "relation") extra["X-GML-Relation-States"] = challenge + ".uuu";
    if (scenario === "qualification") extra["X-GML-Selection-Until"] = "z24." + challenge + ".1800000000";
    return ok({ operation: "trial_game_search", matches, ends_at: null,
      canonical_sources: ["IGDB", "Wikidata"] }, extra);
  });
  const result = createReportWorkflow(account).resolveGameIdentityMatches(first);
  await vi.advanceTimersByTimeAsync(2000);
  if (scenario === "independent") expect(await result).toMatchObject({ data: { matches }, warnings: [], errors: [] });
  else expect((await result).data).toBeNull();
  expect(calls).toHaveLength(2);
  bound(calls, search, first);
});

it("does not renew the bootstrap cutoff while reading, even if a leg stalls", async () => {
  const { calls, start } = await setup(({ id }, n) => n === 1
    ? response({ request: id, state: "registered" }, 202) : new Promise<Response>(() => undefined), 5);
  const result = start();
  await vi.advanceTimersByTimeAsync(5000);
  expect(await result).toMatchObject({ ok: false, failure: { code: "response_timeout", outcomeUncertain: true } });
  expect(calls).toHaveLength(2);
  expect(calls[1].init.signal?.aborted).toBe(true);
});

it("waits for a foreground check before looking up the same request in the same login", async () => {
  const { account, calls, start } = await setup(({ id }, n) =>
    n === 1 ? response({ request: id, state: "registered" }, 202) : profile(id));
  const result = start();
  await vi.advanceTimersByTimeAsync(500);
  const original = globalThis.fetch;
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    if (input === "/api/v1/session") await new Promise(resolve => setTimeout(resolve, 2000));
    return original(input, init);
  });
  const checking = account.check();
  await vi.advanceTimersByTimeAsync(1200);
  expect(account.snapshot().status).toBe("checking");
  expect(calls).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(800);
  await checking;
  expect(await result).toMatchObject({ ok: true });
  expect(calls).toHaveLength(2);
  bound(calls, prepare, selected);
});

it("caps continued eight-second status reads at the original name transport deadline", async () => {
  const { calls, transport, permit } = await setup(async ({ id }, n) => {
    if (n > 1) await new Promise(resolve => setTimeout(resolve, 8000));
    return response({ request: id, state: "registered" }, 202);
  });
  const result = transport.request("search", guard, permit, { body: first });
  await vi.advanceTimersByTimeAsync(195000);
  expect(await result).toMatchObject({ ok: false, failure: { code: "response_timeout", outcomeUncertain: true } });
  expect(calls).toHaveLength(26);
  bound(calls, search, first);
});

it.each([1, 4] as const)("does not debit time before the READY %i notice twice", async step => {
  const request = randomUUID();
  const start = { monotonicMs: performance.now(), utcMs: Date.now() };
  const read = (until: unknown, date = start.utcMs + 8351) => readyDeadline(
    new Response(null, { headers: { "Content-Type": "application/json", Date: new Date(date).toUTCString(),
      "X-GML-Standing-Ready": "pair-ms-v1" } }),
    new TextEncoder().encode(JSON.stringify({ step, request, until })), step, request, start);
  // Hypothetical earlier parent cutoff. The receiver already used part of it.
  await vi.advanceTimersByTimeAsync(78_354);
  const end = start.utcMs + 82_633;
  const granted = read([end, 4378]);
  expect(timeLeft(granted)).toBe(2279);
  expect(timeLeft(read([end, 4378], start.utcMs + 78_254))).toBe(2279);
  expect(timeLeft(read([end, 57]))).toBe(57);
  expect(timeLeft(read([Date.now() + 2001, 400]))).toBe(1);
  expect(() => read([Date.now() + 2000, 400])).toThrow();
  for (const bad of [Math.trunc(end / 1000), [end], [end, 0], [end, 8001], [end, 450.5],
    [end, 400, 0], [end, "100"], [end, null], [Date.now(), 400]]) {
    expect(() => read(bad)).toThrow();
  }
  vi.setSystemTime(start.utcMs - 1000);
  expect(timeLeft(granted)).toBe(2279);
  expect(timeLeft(read([end, 4378]))).toBe(2279);
  await vi.advanceTimersByTimeAsync(2279);
  expect(timeLeft(granted)).toBe(0);
  expect(() => read([end, 4378])).toThrow();
});
it.each([1, 4] as const)("bounds READY %i when local UTC starts slow and the terminal frame is late", async step => {
  const request = randomUUID();
  const start = { monotonicMs: performance.now(), utcMs: Date.now() };
  const service = start.utcMs + 1000;
  const headers = { "Content-Type": "application/json", Date: new Date(service + 8434).toUTCString(),
    "X-GML-Standing-Ready": "pair-ms-v1" };
  const read = (until: number[]) => readyDeadline(new Response(null, { headers }),
    new TextEncoder().encode(JSON.stringify({ step, request, until })), step, request, start);
  // A 500 ms delivery starts at +78.254 s. A remaining duration on its own
  // would admit the short lease after it had already expired in transit.
  await vi.advanceTimersByTimeAsync(78_754);
  expect(() => read([service + 78_600, 345])).toThrow();
  const granted = read([service + 82_633, 4378]);
  expect(timeLeft(granted)).toBe(2879);
  vi.setSystemTime(start.utcMs - 1000);
  expect(timeLeft(granted)).toBe(2879);
  await vi.advanceTimersByTimeAsync(2879);
  expect(timeLeft(granted)).toBe(0);
  expect(() => read([service + 82_633, 4378])).toThrow();
});

it.each([
  ["cached", "checking_headers", "ready_cache"], ["status", "checking_headers", "ready_status"],
  ["version", "validating_response", "ready_protocol"], ["type", "validating_response", "ready_type"],
  ["date", "validating_response", "ready_date"], ["absent", "checking_headers", "ready_body"],
  ["blank", "validating_response", "ready_body"], ["oversize", "checking_headers", "ready_size"],
  ["encoding", "validating_response", "ready_utf8"], ["json", "validating_response", "ready_json"],
  ["duplicate", "validating_response", "ready_frame"], ["wrong slot", "validating_response", "ready_step"],
  ["wrong id", "validating_response", "ready_request"], ["short", "validating_response", "ready_until"],
  ["expired", "validating_response", "ready_remaining"], ["extended", "validating_response", "ready_remaining"],
  ["date order", "validating_response", "ready_order"], ["end", "validating_response", "ready_expired"]
] as const)("records a fixed READY rejection for %s without revealing the request or submitting", async (fault, phase, check) => {
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  try {
    const { transport, calls, permit } = await setup(({ id }) => {
      const reply = readyReply(id, Date.now(), fault);
      const { headers } = reply;
      if (fault === "type") headers.set("Content-Type", "text/plain");
      if (fault === "date") headers.delete("Date");
      if (fault === "date order") headers.set("Date", new Date(Date.now() + 8000).toUTCString());
      if (fault === "oversize") headers.set("Content-Length", "999999999");
      if (fault === "status") return new Response("do not display", { status: 503, headers });
      if (fault === "absent") return new Response(null, { headers });
      if (fault === "blank") return new Response("   ", { headers });
      if (fault === "encoding") return new Response(new Uint8Array([255]), { headers });
      if (fault === "json") return new Response("private truncated frame", { headers });
      if (fault === "short" || fault === "end") return new Response(JSON.stringify({
        step: 1, request: id, until: fault === "short" ? [42] : [Date.now() + 2000, 2000]
      }), { headers });
      return reply;
    }, 600, "bound-v1", { mode: "pair-ms-v1" });
    const reply = await transport.request("search", guard, permit, { body: first });
    expect(reply).toMatchObject({ ok: false, failure: { code: "invalid_response", diagnostic: { phase, check } } });
    expect(log).toHaveBeenCalledExactlyOnceWith("gml_transport_failure",
      JSON.stringify({ operation: "ready_1", phase, reason: "invalid_response", check }));
    expect(calls.map(call => call.headers.get("X-GML-Standing-Action"))).toEqual(["ready-v1"]);
  } finally { log.mockRestore(); }
});

it("distinguishes a reversed READY 4 clock from an expired deadline", () => {
  const id = randomUUID();
  const reply = readyReply(id, Date.now());
  const bytes = new TextEncoder().encode(JSON.stringify({ step: 4, request: id, until: [Date.now() + 8000, 8000] }));
  expect(() => readyDeadline(reply, bytes, 4, id, { utcMs: Date.now(), monotonicMs: performance.now() + 1 }))
    .toThrow(expect.objectContaining({ check: "ready_clock" }));
});

function readyReply(id: string, date: number, fault = "") {
  const remaining = fault === "expired" ? 0 : fault === "extended" ? 12_000 : 8000;
  const until = [Date.now() + remaining, remaining];
  const json = JSON.stringify({ step: fault === "wrong slot" ? 4 : 1,
    request: fault === "wrong id" ? randomUUID() : id, until });
  return new Response(fault === "duplicate" ? json.replace("{", '{"step":1,') : "   " + json, {
    headers: { "Content-Type": "application/json", Date: new Date(date).toUTCString(),
      "X-GML-Standing-Ready": fault === "version" ? "pair-v1" : "pair-ms-v1",
      "Cloudflare-CDN-Cache-Control": "no-store", "CDN-Cache-Control": "no-store",
      "Cache-Control": fault === "cached" ? "public" : "no-store" }
  });
}

it.each(["expired", "extended", "wrong slot", "wrong id", "duplicate", "version", "cached", "lost", "late", "offline", "revoked"])(
  "stops the ready wait on %s without submitting, recovering, or resetting on a session refresh", async fault => {
    const ready = { mode: "pair-ms-v1" };
    const { account, transport, calls, permit } = await setup(async ({ id }) => {
      const start = Date.now();
      if (fault === "lost") throw new TypeError("Lost ready response");
      await new Promise(resolve => setTimeout(resolve, fault === "late" ? 90_000 : 31_000));
      return readyReply(id, start, fault);
    }, 90, "bound-v1", ready);
    const run = () => transport.request("search", guard, permit, { body: first });
    const result = run();
    await vi.advanceTimersByTimeAsync(1000);
    expect(calls).toHaveLength(1);
    expect(calls[0].headers.get("X-GML-Standing-Action")).toBe("ready-v1");
    expect((await run()).ok).toBe(false);
    if (fault === "revoked") ready.mode = "";
    if (fault === "offline") {
      window.dispatchEvent(new Event("offline"));
      expect((await result).ok).toBe(false);
    }
    await account.check();
    if (fault === "offline" || fault === "revoked") expect(calls[0].init.signal?.aborted).toBe(true);
    await vi.advanceTimersByTimeAsync(89_000);
    expect((await result).ok).toBe(false);
    ready.mode = "pair-ms-v1";
    await account.check();
    expect((await run()).ok).toBe(false);
    expect(calls).toHaveLength(1);
  });

it("rejects a disconnected ready stream while its original session is still being checked", async () => {
  const { calls, account, transport, permit } = await setup(() => new Promise<Response>(() => undefined),
    600, "bound-v1", { mode: "pair-ms-v1" });
  const result = transport.request("search", guard, permit, { body: first });
  await vi.advanceTimersByTimeAsync(1000);
  const original = globalThis.fetch;
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    if (input === "/api/v1/session") await new Promise(resolve => setTimeout(resolve, 2000));
    return original(input, init);
  });
  const checking = account.check();
  expect(account.snapshot().status).toBe("checking");
  window.dispatchEvent(new Event("offline"));
  await expect(result).rejects.toHaveProperty("name", "AbortError");
  expect(calls[0].init.signal?.aborted).toBe(true);
  await vi.advanceTimersByTimeAsync(2000);
  await checking;
  expect((await transport.request("search", guard, permit, { body: first })).ok).toBe(false);
  expect(calls).toHaveLength(1);
});

it("refuses wrong order, mismatched inputs and a foreign selection before a ready request", async () => {
  const { transport, permit, calls, start } = await setup(() => { throw Error("unexpected"); },
    600, "bound-v1", { mode: "pair-ms-v1" });
  for (const body of [third, { ...first, region: "US" }, { ...first, language: "zh-Hans" }]) {
    expect((await transport.request("search", guard, permit, { body })).ok).toBe(false);
  }
  expect((await start()).ok).toBe(false);
  expect(calls).toHaveLength(0);
});

it.each([[180, 195_000, 27], [240, 255_000, 34]])(
  "starts the %i s name budget after readiness and keeps one key through transport grace", async (wait, limit, count) => {
  const origin = Date.now();
  const { calls, transport, permit } = await setup(async ({ id }, n) => {
    if (n === 1) {
      await new Promise(resolve => setTimeout(resolve, 80_000));
      return readyReply(id, origin);
    }
    if (n > 2) await new Promise(resolve => setTimeout(resolve, 8000));
    return response({ request: id, state: "registered" }, 202);
  }, 600, "bound-v1", { mode: "pair-ms-v1", wait });
  const result = transport.request("search", guard, permit, { body: first });
  await vi.advanceTimersByTimeAsync(79_999);
  expect(calls).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(limit + 1);
  expect(await result).toMatchObject({ ok: false, failure: { code: "response_timeout" } });
  expect(calls).toHaveLength(count);
  expect(calls[0].id).toBe(calls[1].id);
  bound(calls.slice(1), search, first);
});

it.each([["", 240], ["pair-ms-v1", 210], ["pair-ms-v1", 241]] as const)(
  "does not fall back to submission on incompatible READY %s and wait %i", async (mode, wait) => {
    const { calls, transport, permit } = await setup(() => { throw Error("Unexpected request."); },
      600, "bound-v1", { mode, wait });
    expect((await transport.request("search", guard, permit, { body: first })).ok).toBe(false);
    expect(calls).toHaveLength(0);
  });

it("withdraws a pending READY when the same login and names acquire a different wait", async () => {
  const ready = { mode: "pair-ms-v1", wait: 180 };
  const { account, calls, transport, permit } = await setup(() => new Promise<Response>(() => undefined),
    600, "bound-v1", ready);
  const result = transport.request("search", guard, permit, { body: first });
  await vi.advanceTimersByTimeAsync(1000);
  ready.wait = 240;
  await account.check();
  expect(calls[0].init.signal?.aborted).toBe(true);
  expect((await result).ok).toBe(false);
  expect((await transport.request("search", guard, account.lease(), { body: first })).ok).toBe(false);
  expect(calls).toHaveLength(1);
});

it("rejects a changed login before dispatching a profile read", async () => {
  const { account, calls, start } = await setup(({ id }) => response({ request: id, state: "registered" }, 202));
  const result = expect(start()).rejects.toHaveProperty("name", "AbortError");
  await vi.advanceTimersByTimeAsync(500);
  account.invalidate();
  await vi.advanceTimersByTimeAsync(500);
  await result;
  expect(calls).toHaveLength(1);
});

it.each(["legacy", "incomplete", "unqualified", "unbound name", "extra hints", "language"])(
  "leaves %s traffic on the existing wire", async scenario => {
    const { transport, permit, calls } = await setup(() => ok({ action: "review_profile" }), 600,
      scenario === "legacy" ? "" : "bound-v1");
    const body = scenario === "incomplete" ? { ...selected, selection: undefined } :
      scenario === "unqualified" ? { ...selected, selection: { ...selected.selection, qualification: undefined } } :
      scenario === "unbound name" ? { ...first, game_name: "Another" } :
      scenario === "extra hints" ? { ...first, region: "US" } : scenario === "language" ? { ...first, language: "zh-Hans" } : selected;
    await transport.request("action" in body ? "prepareTrial" : "search", guard, permit, { body });
    expect(calls).toHaveLength(1);
    expect(calls[0].id).toBe("");
    expect(calls[0].headers.has("X-GML-Standing-Action")).toBe(false);
  });

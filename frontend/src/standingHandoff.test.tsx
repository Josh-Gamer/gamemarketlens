/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash, webcrypto } from "node:crypto";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { MemoryRouter } from "react-router";
import App from "./App";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";
import { withEmptyCapacity } from "./test/capacityFetchFixture";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import ProfileReview from "./ProfileReview";
import { createReportWorkflow } from "./reportWorkflow";
import { beginProfileSearch, confirmDelivery, identityReceipt, nameReceipt, orderedProfileFor, profileReceipt } from "./standingDelivery";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { createGameIdentityMatchResolveData, createRankedGameIdentityMatches } from "./test/gameIdentityMatchFixture";
import { isTrialSearch } from "./trialResearch";

const challenge = "a".repeat(64);
const ack = { action: "confirm_delivery", challenge };
const search = "/api/v1/game-identities/matches/resolve";
const prepare = "/api/v1/game-identities/trial/prepare";
const request = { game_name: "Synthetic Lantern", language: "en-US" };
const trial = () => ({
  operation: "trial_game_search", matches: createGameIdentityMatchResolveData(),
  ends_at: null, canonical_sources: ["IGDB", "Wikidata"]
});
const profile = {
  action: "review_profile", igdb_id: 101, title: request.game_name, game_status: null, game_type: "Main Game",
  has_past_windows_full_release_row: false, windows_dates: [1609459200], has_parent_or_version: false,
  requests: 4, truncated: false, release_assessment: {
    version: "windows-release-v1", verdict: "supported", source: "official", kind: "Main Game", overall: null,
    checked: 1, retained: 1, windows_full: 0, conflicts: 0, coverage: "complete"
  }
};
const csrf = "c1.test." + "z".repeat(43);
const accounts: AccountSession[] = [];
beforeEach(() => { vi.stubGlobal("crypto", webcrypto); });
afterEach(() => {
  cleanup();
  accounts.splice(0).forEach(account => account.dispose());
  vi.unstubAllGlobals();
});

function json(data: unknown, pin?: string, warnings: unknown[] = []) {
  const headers = new Headers({ "Content-Type": "application/json" });
  if (pin !== undefined) headers.set("X-GML-Result-Challenge", pin);
  return new Response(JSON.stringify({ data, errors: [], warnings }), { headers });
}

async function setup(first: () => Response, confirm: (init: RequestInit) => Response | Promise<Response> = () => json(ack),
  waitHint?: string) {
  const calls: { path: string; init: RequestInit }[] = [];
  const date = (offset: number) => new Date(Date.now() + offset).toISOString();
  const session = { session_id: "00000000-0000-0000-0000-000000000002",
    created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) };
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    if (path === "/api/v1/session") {
      const reply = json({ authenticated: true, csrf_token: csrf, session });
      if (waitHint) reply.headers.set("X-GML-Name-Wait", waitHint);
      return reply;
    }
    calls.push({ path, init });
    return calls.length === 1 ? first() : confirm(init);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  return { account, calls, workflow: createReportWorkflow(account) };
}

const namePin = "0" + "a".repeat(63);
function orderedReply(data: unknown, pin = namePin, mode = "ordered-v1") {
  const reply = json(data, pin);
  reply.headers.set("X-GML-Profile-Selection", mode);
  return reply;
}

it.each([
  ["en", "en", "Game name", "Search games", "Unified game identity matches"],
  ["zh-CN", "zh-Hans", "游戏名称", "搜索游戏", "统一游戏身份匹配"]
] as const)("sends both exact name searches with the %s interface language and no extra hints",
  async (locale, language, label, action, heading) => {
    const titles = ["Synthetic Lantern II", "Signalrush!"];
    const result = (title: string) => {
      const data = trial();
      data.matches.requested_name = title;
      data.matches.requested_language = language;
      return json(data);
    };
    const { account, calls } = await setup(() => result(titles[0]), () => result(titles[1]));
    vi.stubGlobal("fetch", withEmptyCapacity(globalThis.fetch));
    render(<InterfaceLanguageProvider initialLanguage={locale}>
      <MemoryRouter><AccountSessionProvider account={account}>
        <GameResearchWorkspace active />
      </AccountSessionProvider></MemoryRouter>
    </InterfaceLanguageProvider>);
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    const input = screen.getByLabelText(label);
    const submit = screen.getByRole("button", { name: action });
    for (const title of titles) {
      fireEvent.change(input, { target: { value: title } });
      fireEvent.click(submit);
      expect(await screen.findByRole("heading", { name: heading })).toBeVisible();
    }
    // The server defaults omitted platform, region and release_or_edition hints to null.
    expect(calls.map(({ path, init }) => [path, init.method, JSON.parse(String(init.body))])).toStrictEqual(
      titles.map(game_name => [search, "POST", { game_name, language }])
    );
  });

it("offers original IGDB rows only after acknowledgement and submits the chosen non-first row once", async () => {
  const data = { ...trial(), matches: { ...createRankedGameIdentityMatches(), requested_language: "en" } };
  const received = deferred<Response>(), details = deferred<Response>(), confirmed = deferred<Response>();
  const pin = "0" + "b".repeat(63);
  const shown = { ...profile, title: "Synthetic Lantern Two", igdb_id: 102 };
  const nextTitle = "Synthetic Lantern B";
  const replies = [received.promise, details.promise, confirmed.promise,
    json({ ...data, matches: { ...data.matches, requested_name: nextTitle } })];
  const { account, calls } = await setup(() => orderedReply(data), () => {
    const next = replies.shift();
    if (!next) throw Error("Unexpected extra call.");
    return next;
  });
  vi.stubGlobal("fetch", withEmptyCapacity(globalThis.fetch));
  render(<MemoryRouter><AccountSessionProvider account={account}>
    <GameResearchWorkspace active />
  </AccountSessionProvider></MemoryRouter>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  fireEvent.change(screen.getByLabelText("Game name"), { target: { value: request.game_name } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  await waitFor(() => expect(calls.map(c => c.path)).toEqual([search, prepare]));
  expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
  expect(JSON.parse(String(calls[1].init.body))).toEqual({
    ...ack, challenge: namePin, receipt: await nameReceipt(namePin, data.matches, { ...request, language: "en" })
  });
  await act(async () => { received.resolve(json({ ...ack, challenge: namePin })); });
  const options = await screen.findAllByRole("button", { name: /Check game details/ });
  expect(options).toHaveLength(2);
  expect(options[0]).toHaveTextContent("IGDB game ID 101");
  expect(options[1]).toHaveTextContent("IGDB game ID 102");
  expect(calls).toHaveLength(2);
  const name = screen.getByLabelText("Game name");
  const submit = screen.getByRole("button", { name: "Search games" });
  const clear = screen.getByRole("button", { name: "Clear game research" });
  const assertHeld = (count: number) => {
    expect(name).toBeDisabled();
    expect(submit).toBeDisabled();
    expect(clear).toBeDisabled();
    expect(screen.queryByText("Verify a game by source ID")).toBeNull();
    expect(screen.queryByRole("button", { name: "Cancel game search" })).toBeNull();
    fireEvent.change(name, { target: { value: nextTitle } });
    fireEvent.click(clear);
    fireEvent.click(submit);
    fireEvent.submit(name.closest("form")!);
    expect(name).toHaveValue(request.game_name);
    expect(calls).toHaveLength(count);
    expect(calls[count - 1].init.signal?.aborted).toBe(false);
  };
  fireEvent.click(options[1]);
  fireEvent.click(options[0]);
  await waitFor(() => expect(calls).toHaveLength(3));
  assertHeld(3);
  await act(async () => { details.resolve(json(shown, pin)); });
  await waitFor(() => expect(calls).toHaveLength(4));
  assertHeld(4);
  await act(async () => { confirmed.resolve(json({ ...ack, challenge: pin })); });
  expect(await screen.findByText("Profile received.")).toBeVisible();
  expect(calls.map(c => c.path)).toEqual([search, prepare, prepare, prepare]);
  expect(JSON.parse(String(calls[2].init.body))).toEqual({
    action: "review_profile", igdb_id: 102, selected_title: shown.title,
    selection: { challenge: namePin, candidate: "idc-000000000102" }
  });
  expect(JSON.parse(String(calls[3].init.body))).toEqual({
    ...ack, challenge: pin, receipt: await profileReceipt(pin, shown, 102, shown.title)
  });
  expect(screen.queryByRole("button", { name: /Check game details|Check another game/ })).toBeNull();
  expect(name).toBeEnabled();
  expect(clear).toBeEnabled();
  expect(submit).toBeEnabled();
  fireEvent.change(name, { target: { value: nextTitle } });
  fireEvent.click(submit);
  await waitFor(() => expect(submit).toBeEnabled());
  expect(calls.map(c => c.path)).toEqual([search, prepare, prepare, prepare, search]);
  expect(JSON.parse(String(calls[4].init.body)).game_name).toBe(nextTitle);
});

// Public template inputs from activated-feature-access and edition-base-research.
// The returned lists, release claims and task challenges below are synthetic.
const products = [
  { game: 228525, title: "Hades II", uid: "1145350" },
  { game: 361826, title: "Denshattack!", uid: "2524850" }
];

function qualifiedList({ game, title, uid } = products[0]) {
  const matches = createRankedGameIdentityMatches();
  const row = matches.provider_records[2];
  if (row.provider !== "igdb") throw Error("Expected an IGDB row.");
  matches.requested_name = matches.matches[0].display_title = row.display_title = title;
  row.provider_record_id = game;
  row.entity_class = "unknown";
  row.platforms = ["PC (Microsoft Windows)"];
  row.external_identifiers = [{ source: "Steam", uid, name: null }];
  row.release_assessment = { version: "windows-release-v1", kind: "Main Game", verdict: "insufficient",
    coverage: "missing", source: "none", overall: null, checked: 0, retained: 0, windows_full: 0, conflicts: 0 };
  return { data: { ...trial(), matches }, row, input: { ...request, game_name: title } };
}

function waitHeader(seconds: number) {
  const pins = products.map(({ title }) => createHash("sha256").update(JSON.stringify([
    "ordinary-name-search-v1", { game_name: title, language: "en", mode: "name",
      platform: null, region: null, release_or_edition: null }
  ])).digest("hex"));
  return ["z10", "180", Math.floor(Date.now() / 1000) + seconds, ...pins].join(".");
}

const readbackNotice = "This search supports a separate result check.";

const bindNotice = "Search once to wait for the service. The search will start automatically when it is ready.";

async function installedSearch(
  pair?: (step: number, release: (ms: number) => void, requestId: string) => Promise<void | Response>,
  choiceSeconds = 450
) {
  // The original page is already open when the temporary receiver comes up.
  const { account } = await setup(() => { throw Error("Unexpected legacy call."); });
  const session = account.snapshot().session;
  const capability = { hint: waitHeader(600), method: "", ready: "" };
  const calls: { path: string; id: string | null; step: string | null; body: Record<string, unknown> }[] = [];
  let tick = performance.now();
  const timer = vi.spyOn(performance, "now");
  timer.mockImplementation(() => tick);
  const ids = new Map<string, number>();
  vi.stubGlobal("fetch", withEmptyCapacity(async (input, init) => {
    const path = String(input);
    if (path === "/api/v1/session") {
      const reply = json({ authenticated: true, csrf_token: csrf, session });
      if (capability.hint) reply.headers.set("X-GML-Name-Wait", capability.hint);
      if (capability.method) reply.headers.set("X-GML-Standing-Read", capability.method);
      if (capability.ready) reply.headers.set("X-GML-Standing-Ready", capability.ready);
      return reply;
    }
    const headers = new Headers(init?.headers);
    const step = headers.get("X-GML-Standing-Action"), id = headers.get("Idempotency-Key");
    const body = JSON.parse(String(init?.body));
    calls.push({ path, step, id, body });
    if (!step && body.action === "confirm_delivery") {
      const response = json({ ...ack, challenge: body.challenge });
      if (body.challenge.startsWith("0")) {
        response.headers.set("Date", new Date().toUTCString());
        response.headers.set("X-GML-Selection-Until",
          ["z24", body.challenge, Math.floor(Date.now() / 1000) + choiceSeconds].join("."));
      }
      return response;
    }
    if (!id) throw Error("Unexpected long request.");
    if (pair && step === "ready-v1") {
      const date = new Date(Date.now()).toUTCString();
      const streamed = await pair(body.step, ms => { tick += ms; }, id);
      if (streamed) return streamed;
      const until = [Date.now() + 8000, 8000];
      return new Response("   " + JSON.stringify({ step: body.step, request: id, until }), {
        headers: { "Content-Type": "application/json", Date: date, "Cache-Control": "no-store",
          "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store", "X-GML-Standing-Ready": "pair-ms-v1" }
      });
    }
    if (step === "submit-v1") {
      ids.set(id, ids.size);
      tick += 1100; // The response crosses the read interval.
      return new Response(JSON.stringify({ state: "registered", request: id }), {
        status: 202, headers: { "Cache-Control": "no-store", "Content-Type": "application/json" }
      });
    }
    if (step !== "read-v1" || !ids.has(id)) throw Error("Unexpected read.");
    const order = ids.get(id)!;
    const product = products[Math.floor(order / 2)];
    const { data } = qualifiedList(product);
    data.matches.requested_language = "en";
    const suffix = "abcd"[order].repeat(63);
    const reply = path === search ? orderedReply(data, "0" + suffix, "ordered-z1")
      : json({ ...profile, igdb_id: product.game, title: product.title }, "1" + suffix);
    if (path === search) reply.headers.set("X-GML-Relation-States", "0" + suffix + ".nnn");
    reply.headers.set("X-GML-Standing-Result", id);
    reply.headers.set("Cache-Control", "no-store");
    return reply;
  }));
  render(<MemoryRouter><AccountSessionProvider account={account}>
    <GameResearchWorkspace active />
  </AccountSessionProvider></MemoryRouter>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  const change = (value: string) => fireEvent.change(screen.getByLabelText("Game name"), { target: { value } });
  change(products[0].title);
  expect(screen.queryByText(readbackNotice)).toBeNull();
  const check = () => act(async () => { await account.check(); });
  capability.method = "bound-v1";
  if (pair) capability.ready = "pair-ms-v1";
  await check();
  expect(await screen.findByText(pair ? bindNotice : readbackNotice)).toBeVisible();
  return { calls, check, capability, account, change, timer };
}

it("stops a disconnected readiness wait during a session check without claiming a search was sent", async () => {
  const { calls, account, timer } = await installedSearch(() => new Promise<void>(() => undefined));
  const fresh = deferred<void>();
  try {
    const submit = screen.getByRole("button", { name: "Search games" });
    fireEvent.click(submit);
    await waitFor(() => expect(calls.map(c => c.step)).toEqual(["ready-v1"]));
    const waiting = "Waiting for the service. No search sent yet.";
    expect(screen.getByText(waiting)).toBeVisible();
    expect(screen.queryByText("Searching")).toBeNull();
    expect(screen.queryByText(/Looking up the game identity/)).toBeNull();
    const original = globalThis.fetch;
    vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
      if (input === "/api/v1/session") await fresh.promise;
      return original(input, init);
    });
    let check!: Promise<void>;
    await act(async () => {
      check = account.check();
      expect(account.snapshot().status).toBe("checking");
      window.dispatchEvent(new Event("offline"));
    });
    await act(async () => { fresh.resolve(); await check; });
    expect(account.snapshot().status).toBe("authenticated");
    expect(await screen.findByText(/The previous action is unconfirmed. Do not repeat it./)).toBeVisible();
    expect(screen.queryByText(waiting)).toBeNull();
    expect(screen.queryByText("Searching")).toBeNull();
    expect(screen.queryByRole("button", { name: "Cancel game search" })).toBeNull();
    expect(screen.getByRole("button", { name: "Clear game research" })).toBeEnabled();
    expect(calls.map(c => c.step)).toEqual(["ready-v1"]);
  } finally { fresh.resolve(); timer.mockRestore(); }
});

it("prebinds only steps one and four across 31 s and 80 s waits, with one submission each", async () => {
  const first = deferred<void>(), fourth = deferred<void>();
  const now = vi.spyOn(Date, "now");
  const { calls, change, check, timer } = await installedSearch(async (step, advance) => {
    const ms = step === 1 ? 31_000 : 80_000;
    await (step === 1 ? first : fourth).promise;
    advance(ms);
    now.mockReturnValue(Date.now() + ms);
  });
  try {
    const submit = screen.getByRole("button", { name: "Search games" });
    fireEvent.click(submit);
    fireEvent.click(submit);
    await screen.findByText("Waiting for the service. No search sent yet.");
    await waitFor(() => expect(calls).toHaveLength(1));
    await check();
    expect(calls).toHaveLength(1);
    await act(async () => first.resolve());
    const choice = await screen.findByRole("button", { name: /Check game details/ });
    fireEvent.click(choice);
    await screen.findByText("Profile received.");
    change(products[1].title);
    expect(await screen.findByText(readbackNotice)).toBeVisible();
    fireEvent.click(submit);
    await screen.findByText("Choose once to wait for the service. The profile check will start automatically when it is ready.");
    const last = screen.getByRole("button", { name: /Check game details/ });
    fireEvent.click(last);
    fireEvent.click(last);
    await screen.findByText("Waiting for the service. No profile request sent yet.");
    await waitFor(() => expect(calls).toHaveLength(11));
    await check();
    await act(async () => fourth.resolve());
    await screen.findByText("Profile received.");
    expect(calls.map(c => c.step)).toEqual([
      "ready-v1", "submit-v1", "read-v1", null, "submit-v1", "read-v1", null,
      "submit-v1", "read-v1", null, "ready-v1", "submit-v1", "read-v1", null
    ]);
    expect(new Set(calls.map(c => c.id).filter(Boolean)).size).toBe(4);
    for (const [index, step, path] of [[0, 1, search], [10, 4, prepare]] as const) {
      const sent = calls[index + 1];
      expect(calls[index]).toStrictEqual({ path, step: "ready-v1", id: sent.id, body: {
        action: "standing_ready", step, intent: createHash("sha256").update(JSON.stringify(sent.body)).digest("hex")
      } });
      expect(calls[index + 2].id).toEqual(sent.id);
    }
  } finally { timer.mockRestore(); now.mockRestore(); }
});

// The response stream opens after a slow connection and starts with a
// keepalive. The two arrival times bracket a separate sender ACK. It is
// never a browser input or a reason to renew the original deadline.
it.each(["timely", "late first", "late fourth", "choice ended"] as const)(
  "uses the original control stream at both READY steps with a slow clock (%s)", async fault => {
    const first = deferred<void>(), fourth = deferred<void>();
    const now = vi.spyOn(Date, "now").mockReturnValue(Date.now());
    const { calls, change, timer } = await installedSearch(async (step, advance, id) => {
      const local = Date.now();
      const service = local + 1000;
      const at = (ms: number) => {
        advance(ms);
        now.mockReturnValue(Date.now() + ms);
      };
      at(8434);
      const streamed = new ReadableStream<Uint8Array>({
        start(controller) {
          const bytes = new TextEncoder();
          controller.enqueue(bytes.encode(" "));
          return (step === 1 ? first : fourth).promise.then(() => {
            const stale = fault === (step === 1 ? "late first" : "late fourth");
            // Release at +78.254 s. Normal frames reach the page before
            // and after +78.520 s. A short lease ends during delivery.
            const lag = stale || step === 4 ? 500 : 100;
            const until = stale ? [service + 78_600, 345] : [service + 82_633, 4378];
            at(78_254 + lag - 8434);
            controller.enqueue(bytes.encode(JSON.stringify({ step, request: id, until })));
            controller.close();
          });
        }
      });
      return new Response(streamed, { headers: {
        "Content-Type": "application/json", Date: new Date(service + 8434).toUTCString(),
        "Cache-Control": "no-store", "CDN-Cache-Control": "no-store",
        "Cloudflare-CDN-Cache-Control": "no-store", "X-GML-Standing-Ready": "pair-ms-v1"
      } });
    }, fault === "choice ended" ? 60 : 450);
    try {
      const searchOnce = screen.getByRole("button", { name: "Search games" });
      fireEvent.click(searchOnce);
      await screen.findByText("Waiting for the service. No search sent yet.");
      await waitFor(() => expect(calls.map(c => c.step)).toEqual(["ready-v1"]));
      await act(async () => first.resolve());
      if (fault === "late first") {
        await screen.findByText(/The match search failed safely/);
        expect(calls.map(c => c.step)).toEqual(["ready-v1"]);
        return;
      }
      fireEvent.click(await screen.findByRole("button", { name: /Check game details/ }));
      await screen.findByText("Profile received.");
      change(products[1].title);
      await screen.findByText(readbackNotice);
      fireEvent.click(searchOnce);
      await screen.findByText("Choose once to wait for the service. The profile check will start automatically when it is ready.");
      fireEvent.click(screen.getByRole("button", { name: /Check game details/ }));
      await screen.findByText("Waiting for the service. No profile request sent yet.");
      const before = ["ready-v1", "submit-v1", "read-v1", null, "submit-v1", "read-v1", null,
        "submit-v1", "read-v1", null, "ready-v1"];
      await waitFor(() => expect(calls.map(c => c.step)).toEqual(before));
      expect(calls[0].id).toBe(calls[1].id);
      await act(async () => fourth.resolve());
      if (fault === "timely") {
        await screen.findByText("Profile received.");
        expect(calls.map(c => c.step)).toEqual([...before, "submit-v1", "read-v1", null]);
        expect(calls[10].id).toBe(calls[11].id);
        expect(new Set(calls.map(c => c.id).filter(Boolean)).size).toBe(4);
      } else {
        await screen.findByText(/Result unconfirmed. Do not resubmit/);
        expect(calls.map(c => c.step)).toEqual(before);
      }
    } finally { first.resolve(); fourth.resolve(); timer.mockRestore(); now.mockRestore(); }
  });

it("uses one short submission, a bound read and one confirmation for each legacy form action", async () => {
  const { calls, change, check, timer } = await installedSearch();
  try {
    change("Different title");
    expect(screen.queryByText(readbackNotice)).toBeNull();
    for (const { title } of products) {
      change(title);
      expect(await screen.findByText(readbackNotice)).toBeVisible();
      fireEvent.click(screen.getByRole("button", { name: "Search games" }));
      await screen.findByRole("button", { name: /Check game details/ });
      await check();
      expect(screen.getByLabelText("IGDB search fields")).toBeVisible();
      fireEvent.click(screen.getByRole("button", { name: /Check game details/ }));
      expect(await screen.findByText("Profile received.")).toBeVisible();
    }
    expect(calls).toHaveLength(12);
    expect(new Set(calls.map(c => c.id).filter(Boolean)).size).toBe(4);
    for (const [index, path] of [search, prepare, search, prepare].entries()) {
      const [send, read, confirm] = calls.slice(index * 3, index * 3 + 3);
      const { title } = products[Math.floor(index / 2)];
      expect(send).toMatchObject({ path, step: "submit-v1" });
      if (path === search) expect(send.body).toStrictEqual({ game_name: title, language: "en" });
      else expect(send.body).toMatchObject({ action: "review_profile", selected_title: title });
      expect(read).toEqual({ path, step: "read-v1", id: send.id, body: { action: "standing_status" } });
      expect(confirm).toMatchObject({ path: prepare, step: null, id: null, body: { action: "confirm_delivery" } });
    }
  } finally { timer.mockRestore(); }
});

it.each(["both", "read", "hint"])("fails closed after a same-login check loses %s headers", async fault => {
  const { calls, check, account, capability, timer } = await installedSearch();
  try {
    const epoch = account.snapshot().epoch;
    if (fault !== "read") capability.hint = "";
    if (fault !== "hint") capability.method = "";
    await check();
    expect(account.snapshot().epoch).toBe(epoch);
    expect(screen.queryByText(readbackNotice)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Search games" })).toBeEnabled());
    expect(calls).toHaveLength(0);
  } finally { timer.mockRestore(); }
});

it.each(["withdrawn", "rebound"])("rejects a %s delivery before taking or locking the choice", async fault => {
  const { calls, check, capability, timer } = await installedSearch();
  try {
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    const old = await screen.findByRole("button", { name: /Check game details/ });
    const original = { ...capability };
    expect(screen.getByLabelText("IGDB search fields")).toBeVisible();
    if (fault === "withdrawn") capability.method = "";
    else capability.hint = capability.hint.slice(0, -64) + "b".repeat(64);
    await check();
    expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
    expect(screen.queryByLabelText("IGDB search fields")).toBeNull();
    Object.assign(capability, original);
    await check();
    fireEvent.click(old);
    expect(screen.queryByLabelText("IGDB search fields")).toBeNull();
    expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Search games" })).toBeEnabled();
    expect(calls).toHaveLength(3);
  } finally { timer.mockRestore(); }
});

it.each([
  [0, 145_000, 180_000], [1, 10_000, 130_000], [0, 110_000, 150_000], [1, 110_000, 150_000]
])("bounds slot %i selection after a %i ms search, including confirmation", async (index, delay, end) => {
  vi.useFakeTimers({ now: Date.UTC(2026, 11, 31) });
  try {
    const { data, input } = qualifiedList(products[index]);
    input.language = data.matches.requested_language = "en";
    const { account, calls, workflow } = await setup(() => {
      vi.advanceTimersByTime(delay);
      return orderedReply(data, namePin, "ordered-z1");
    }, () => {
      vi.advanceTimersByTime(5000);
      return json({ ...ack, challenge: namePin });
    }, waitHeader(end === 150_000 ? 150 : 600));
    const result = await workflow.resolveGameIdentityMatches(input);
    if (!isTrialSearch(result.data, input)) throw Error("Expected original list.");
    const offer = orderedProfileFor(account, result.data.matches);
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
    expect(JSON.parse(String(calls[0].init.body))).toStrictEqual(input);
    if (end === 150_000 && index === 0) {
      // The server cutoff remains binding even if the wall clock advances independently.
      if (!offer || offer.rows.length !== 1) throw Error("Expected the qualified row.");
      const row = offer.rows[0];
      vi.setSystemTime(Date.UTC(2026, 11, 31) + end);
      expect(offer.take(account, row)).toBeNull();
      return;
    }
    vi.advanceTimersByTime(end - delay - 5001);
    expect(offer?.rows).toStrictEqual([{ id: products[index].game, name: input.game_name }]);
    vi.advanceTimersByTime(1);
    expect(offer?.closed.aborted).toBe(true);
    expect(offer?.rows).toEqual([]);
  } finally { vi.useRealTimers(); }
});

const selectionStart = Date.UTC(2027, 0, 1);

it.each([[180_000, 145_000], [240_000, 145_000], [240_000, 205_000]] as const)(
  "keeps field and choice limits separate for a %i ms wait and %i ms response", async (nameWaitMs, delay) => {
  vi.useFakeTimers({ now: selectionStart });
  try {
    const { data, input } = qualifiedList(products[0]);
    const { account } = await setup(() => { throw Error("No request expected."); });
    const deliver = beginProfileSearch(account);
    const at = (seconds: number) => ({ utcMs: selectionStart + seconds * 1000, monotonicMs: seconds * 1000 });
    vi.advanceTimersByTime(80_000 + delay);
    const bindChoice = vi.fn(() => ({ confirmed() {} }));
    await deliver(data.matches, namePin, input.game_name, ["n", "n", "n"],
      { ...at(80 + delay / 1000 + 120), submitted: at(80), scope: at(900), bindChoice, nameWaitMs }, at(800));
    const offer = orderedProfileFor(account, data.matches);
    expect(bindChoice).toHaveBeenCalledTimes(1);
    if (delay < 180_000) {
      vi.advanceTimersByTime(180_000 - delay - 1);
      expect(offer?.relations?.read(account)).toEqual(["n", "n", "n"]);
      vi.advanceTimersByTime(1);
    }
    expect(offer?.relations?.read(account)).toBeUndefined();
    vi.advanceTimersByTime(600_000 - Math.max(180_000, delay) - 1);
    expect(offer?.rows).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(offer?.closed.aborted).toBe(true);
    expect(offer?.rows).toHaveLength(0);
  } finally { vi.useRealTimers(); }
});

async function confirmedChoice(index: number, seconds: number, scope: number, fault = "") {
  const { data, input, row } = qualifiedList(products[index]);
  if (fault !== "language") input.language = data.matches.requested_language = "en";
  if (fault === "template") row.provider_record_id++;
  const { workflow, account, calls } = await setup(() => {
    vi.advanceTimersByTime(index === 0 ? 10_000 : 100_000);
    const result = orderedReply(data, namePin, fault === "blocked" ? "ordered-z1-blocked" : "ordered-z1");
    result.headers.set("X-GML-Relation-States", namePin + ".nnn");
    return result;
  }, () => {
    if (fault === "late") vi.advanceTimersByTime(80_000);
    const reply = json({ ...ack, challenge: namePin });
    const pin = fault === "binding" ? "0" + "b".repeat(63) : namePin;
    const until = selectionStart / 1000 + seconds;
    if (fault !== "missingDate") {
      const utc = new Date(Date.now() - 1000).toUTCString();
      reply.headers.set("Date", fault === "badDate" ? "invalid" : utc);
    }
    reply.headers.set("X-GML-Selection-Until", fault === "malformed" ? "z24" : ["z24", pin, until].join("."));
    return reply;
  }, fault === "hint" ? undefined : waitHeader(scope));
  const result = await workflow.resolveGameIdentityMatches(input);
  if (!isTrialSearch(result.data, input)) throw Error("Expected the original list.");
  expect(JSON.stringify(result)).not.toContain(namePin);
  const offer = orderedProfileFor(account, result.data.matches);
  if (!offer) throw Error("Expected a scoped offer.");
  return { account, calls, offer, candidate: row.source_candidate_id };
}

it.each([0, 1])("clears fields on the original clock but retains one confirmed choice for slot %i", async index => {
  vi.useFakeTimers({ now: selectionStart });
  try {
    const { account, calls, offer, candidate } = await confirmedChoice(index, 400, 600);
    const { game, title, uid } = products[index];
    const expected = createHash("sha256").update(JSON.stringify([
      "z-choice-client-v1", namePin, game, candidate, title, uid, true, true, false, false, false
    ])).digest("hex");
    render(<ProfileReview account={account} ordered={offer} />);
    const end = index === 0 ? 130_000 : 180_000;
    act(() => vi.advanceTimersByTime(selectionStart + end - Date.now() - 1));
    expect(screen.getByLabelText("IGDB search fields")).toBeVisible();
    act(() => vi.advanceTimersByTime(1));
    expect(offer.relations?.read(account)).toBeUndefined();
    expect(offer.relations?.expires.aborted).toBe(true);
    expect(screen.queryByLabelText("IGDB search fields")).toBeNull();
    act(() => vi.advanceTimersByTime(399_999 - end));
    expect(screen.getByRole("button", { name: /Check game details/ })).toBeEnabled();
    const [row] = offer.rows;
    expect(row).toEqual({ id: game, name: title });
    act(() => {
      expect(offer.take(account, row)).toEqual({ challenge: namePin, candidate, qualification: expected });
    });
    expect(offer.take(account, row)).toBeNull();
    expect(offer.rows).toEqual([]);
    expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
  } finally { vi.useRealTimers(); }
});

it.each([[360, 800, 360], [800, 300, 300], [800, 900, 600]])(
  "expires the choice at the earliest of confirmation %i, original hint %i and the request cap", async (held, scope, end) => {
    vi.useFakeTimers({ now: selectionStart });
    try {
      const { account, calls, offer } = await confirmedChoice(0, held, scope);
      vi.advanceTimersByTime(end * 1000 - 10_001);
      expect(offer.closed.aborted).toBe(false);
      const [row] = offer.rows;
      expect(row.id).toBe(products[0].game);
      vi.advanceTimersByTime(1);
      expect(offer.closed.aborted).toBe(true);
      expect(offer.rows).toEqual([]);
      expect(offer.take(account, row)).toBeNull();
      expect(calls.map(c => c.path)).toEqual([search, prepare]);
    } finally { vi.useRealTimers(); }
  });

it.each(["binding", "malformed", "expired", "hint", "language", "late", "template", "blocked",
  "invalidate", "offline", "badDate", "missingDate"])(
  "does not release a confirmed choice on %s", async fault => {
    vi.useFakeTimers({ now: selectionStart });
    try {
      const { account, calls, offer } = await confirmedChoice(1, fault === "expired" ? 100 : 600, 800, fault);
      if (fault === "invalidate" || fault === "offline") {
        vi.advanceTimersByTime(120_000);
        expect(offer.rows).toHaveLength(1);
        if (fault === "offline") window.dispatchEvent(new Event("offline"));
        else account.invalidate();
      }
      expect(offer.closed.aborted).toBe(true);
      expect(offer.rows).toEqual([]);
      expect(calls.map(c => c.path)).toEqual([search, prepare]);
    } finally { vi.useRealTimers(); }
  });

it.each([
  "first", "third", "other", "hint", "language", "scope", "expired", "refresh", "exactLookup", "prepareTrial"
])("only extends the two matching searches on the original session (%s)", async scenario => {
  vi.useFakeTimers({ now: Date.UTC(2026, 11, 31) });
  const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  try {
    const raw = waitHeader(scenario === "expired" ? 0 : 600);
    const { account } = await setup(() => json({}), undefined,
      scenario === "scope" ? raw.replace("z10.", "z9.") : raw);
    const pending = deferred<void>();
    const fetcher = vi.fn(async (path: string) => {
      if (path === "/api/v1/session") return json({
        authenticated: true, csrf_token: csrf, session: account.snapshot().session
      });
      pending.resolve();
      return new Promise<Response>(() => undefined);
    });
    vi.stubGlobal("fetch", fetcher);
    if (scenario === "refresh") await account.check();
    const operation = scenario === "exactLookup" || scenario === "prepareTrial" ? scenario : "search";
    const body = { game_name: scenario === "other" ? "Other" : products[Number(scenario === "third")].title,
      language: scenario === "language" ? "en-US" : "en", ...(scenario === "hint" && { region: "US" }) };
    const reply = account.transport.request(operation, (_): _ is never => false, account.lease(), { body });
    await pending.promise;
    const wait = scenario === "first" || scenario === "third" ? 195_000 : operation === "prepareTrial" ? 315_000 : 135_000;
    await vi.advanceTimersByTimeAsync(wait);
    expect(await reply).toMatchObject({ ok: false, failure: {
      code: "response_timeout", diagnostic: { operation, deadlineMs: wait }
    } });
    expect(fetcher).toHaveBeenCalledTimes(scenario === "refresh" ? 2 : 1);
  } finally { warn.mockRestore(); vi.useRealTimers(); }
});

it.each(products)("binds the qualified non-first row for $game only on explicit choice", async product => {
  const { data, row, input } = qualifiedList(product);
  const detailPin = "0" + "b".repeat(63);
  const { game, title, uid } = product;
  const replies = [json({ ...ack, challenge: namePin }), json({ ...profile, igdb_id: game, title }, detailPin),
    json({ ...ack, challenge: detailPin })];
  const { workflow, account, calls } = await setup(() => orderedReply(data, namePin, "ordered-z1"), () => replies.shift()!);
  const result = await workflow.resolveGameIdentityMatches(input);
  if (!isTrialSearch(result.data, input)) throw Error("Expected the original search.");
  const offer = orderedProfileFor(account, result.data.matches);
  expect(offer?.rows).toEqual([{ id: game, name: title }]);
  expect(result.data.matches.provider_records).toEqual(data.matches.provider_records);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ ...ack, challenge: namePin,
    receipt: await nameReceipt(namePin, data.matches, input) });
  render(<ProfileReview account={account} ordered={offer} />);
  const button = screen.getByRole("button", { name: /Check game details/ });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Profile received."));
  const candidate = row.source_candidate_id;
  const qualification = createHash("sha256").update(JSON.stringify([
    "z-choice-client-v1", namePin, game, candidate, title, uid, true, true, false, false, false
  ])).digest("hex");
  expect(JSON.parse(String(calls[2].init.body))).toEqual({
    action: "review_profile", igdb_id: game, selected_title: title, selection: { challenge: namePin, candidate, qualification }
  });
  expect(calls.map(c => c.path)).toEqual([search, prepare, prepare, prepare]);
  expect(JSON.stringify(result)).not.toContain(qualification);
  expect(offer?.rows).toEqual([]);
});

it("acknowledges a blocked original list without offering the apparently eligible row or manual entry", async () => {
  const { data, input } = qualifiedList();
  input.language = data.matches.requested_language = "en";
  const { account, calls } = await setup(() => orderedReply(data, namePin, "ordered-z1-blocked"),
    () => json({ ...ack, challenge: namePin }));
  vi.stubGlobal("fetch", withEmptyCapacity(globalThis.fetch));
  render(<MemoryRouter><AccountSessionProvider account={account}>
    <GameResearchWorkspace active />
  </AccountSessionProvider></MemoryRouter>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  fireEvent.change(screen.getByLabelText("Game name"), { target: { value: input.game_name } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  expect(await screen.findByText(/This selection is no longer available/)).toBeVisible();
  expect(screen.getByRole("heading", { name: "Unified game identity matches" })).toBeVisible();
  expect(screen.queryByText("Verify a game by source ID")).toBeNull();
  expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ ...ack, challenge: namePin,
    receipt: await nameReceipt(namePin, data.matches, input) });
});

it("confirms an empty IGDB list before showing three unknown fields without enabling selection", async () => {
  const data = trial();
  data.matches.requested_name = products[0].title;
  data.matches.requested_language = "en";
  data.matches.provider_records = [];
  data.matches.matches = [];
  for (const status of data.matches.provider_statuses) {
    status.status = "empty";
    status.record_count = 0;
    status.message = null;
  }
  const reply = orderedReply(data, namePin, "ordered-z1-blocked");
  reply.headers.set("X-GML-Relation-States", namePin + ".uuu");
  const confirmed = deferred<Response>();
  const { account, calls } = await setup(() => reply, () => confirmed.promise);
  vi.stubGlobal("fetch", withEmptyCapacity(globalThis.fetch));
  render(<MemoryRouter><AccountSessionProvider account={account}>
    <GameResearchWorkspace active />
  </AccountSessionProvider></MemoryRouter>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  fireEvent.change(screen.getByLabelText("Game name"), { target: { value: data.matches.requested_name } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  await waitFor(() => expect(calls.map(c => c.path)).toEqual([search, prepare]));
  expect(screen.queryByLabelText("IGDB search fields")).toBeNull();
  const receipt = createHash("sha256").update(JSON.stringify(["gml-client-name-v1", namePin, []])).digest("hex");
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ ...ack, challenge: namePin, receipt });
  await act(async () => { confirmed.resolve(json({ ...ack, challenge: namePin })); });
  const fields = await screen.findByLabelText("IGDB search fields");
  expect(within(fields).getAllByText("Unknown")).toHaveLength(3);
  expect(screen.getByText(/This selection is no longer available/)).toBeVisible();
  expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
  expect(screen.queryByText("Verify a game by source ID")).toBeNull();
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
});

it.each([
  ["en", "IGDB search fields", "mnv", ["Field missing", "Explicitly empty", "Value present"]],
  ["zh-CN", "IGDB 搜索字段", "vnm", ["有值", "明确为空", "字段缺失"]],
  ["zh-TW", "IGDB 搜尋欄位", "uuu", ["未知", "未知", "未知"]]
] as const)("shows only the confirmed field states in %s even when selection stays blocked",
  async (language, label, codes, expected) => {
    const { data, input } = qualifiedList();
    const reply = orderedReply(data, namePin, "ordered-z1-blocked");
    reply.headers.set("X-GML-Relation-States", namePin + "." + codes);
    const { workflow, account, calls } = await setup(() => reply, () => json({ ...ack, challenge: namePin }));
    const result = await workflow.resolveGameIdentityMatches(input);
    if (!isTrialSearch(result.data, input)) throw Error("Expected the original search.");
    const offer = orderedProfileFor(account, result.data.matches);
    if (!offer?.relations) throw Error("Expected an independent field readback.");
    expect(offer.closed.aborted).toBe(true);
    expect(offer.rows).toEqual([]);
    expect(JSON.stringify(result)).not.toContain("relationStates");
    expect(JSON.stringify(result)).not.toContain(namePin);
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
    expect(JSON.parse(String(calls[1].init.body))).toEqual({ ...ack, challenge: namePin,
      receipt: await nameReceipt(namePin, data.matches, input) });
    const other = await setup(() => json(ack));
    expect(offer.relations.read(other.account)).toBeUndefined();
    render(<InterfaceLanguageProvider initialLanguage={language}>
      <ProfileReview account={account} ordered={offer} />
    </InterfaceLanguageProvider>);
    const fields = screen.getByLabelText(label);
    expect(within(fields).getAllByRole("definition").map(node => node.textContent)).toEqual(expected);
    expect(screen.queryByRole("button")).toBeNull();
    act(() => offer.discard());
    expect(offer.relations.read(account)).toBeUndefined();
    expect(screen.queryByLabelText(label)).toBeNull();
  });

it.each([
  ["bound", namePin + ".nnn"], ["absent", ""], ["wrong", "0" + "b".repeat(63) + ".nnn"],
  ["mixed unknown", namePin + ".unv"], ["invalid", namePin + ".nxv"], ["extra", namePin + ".nnnv"],
  ["duplicate", namePin + ".nnn," + namePin + ".nnn"], ["legacy", namePin + ".nnn"]
])("keeps field metadata separate from selection eligibility (%s)", async (kind, value) => {
  const { data, input } = qualifiedList(products[1]);
  const reply = orderedReply(data, namePin, kind === "legacy" ? "ordered-v1" : "ordered-z1");
  if (value) reply.headers.set("X-GML-Relation-States", value);
  const { workflow, account, calls } = await setup(() => reply, () => json({ ...ack, challenge: namePin }));
  const result = await workflow.resolveGameIdentityMatches(input);
  if (!isTrialSearch(result.data, input)) throw Error("Expected the original search.");
  const offer = orderedProfileFor(account, result.data.matches);
  if (!offer) throw Error("Expected an offer.");
  expect(offer.relations?.read(account)).toEqual(kind === "bound" ? ["n", "n", "n"] : undefined);
  const selected = offer.rows.find(row => row.id === products[1].game);
  if (!selected) throw Error("Missing original choice.");
  expect(offer.take(account, selected)?.challenge).toBe(namePin);
  expect(offer.relations?.read(account)).toBeUndefined();
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
});

it("hides a bound field readback when acknowledgement fails", async () => {
  const { data, input } = qualifiedList();
  const reply = orderedReply(data, namePin, "ordered-z1");
  reply.headers.set("X-GML-Relation-States", namePin + ".nnn");
  const { workflow, account, calls } = await setup(() => reply, () => json(ack));
  const result = await workflow.resolveGameIdentityMatches(input);
  if (!isTrialSearch(result.data, input)) throw Error("Expected the original search.");
  const offer = orderedProfileFor(account, result.data.matches);
  expect(offer?.closed.aborted).toBe(true);
  expect(offer?.relations).toBeUndefined();
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
});

it.each([
  "name", "title", "id", "platform", "class", "kind", "assessment", "edition", "version", "parent",
  "base", "Steam", "missing Steam", "ambiguous Steam", "late"
])(
  "keeps a qualified search read-only on mismatched %s", async fault => {
    const { data, row, input } = qualifiedList();
    const ref = { provider_record_id: 987, name: "Synthetic parent" };
    switch (fault) {
      case "name": input.game_name = data.matches.requested_name = "Synthetic Lantern"; break;
      case "title": row.display_title += " II"; break;
      case "id": row.provider_record_id++; break;
      case "platform": row.platforms = ["PC"]; break;
      case "class": row.entity_class = "bundle"; break;
      case "kind": row.release_assessment!.kind = "Game"; break;
      case "assessment": delete row.release_assessment; break;
      case "edition": row.release_assessment!.verdict = "different-edition"; break;
      case "version": row.provider_relation_context.version_title = "Deluxe"; break;
      case "parent": row.provider_relation_context.parent_game = ref; break;
      case "base": row.provider_relation_context.version_parent = ref; break;
      case "Steam": row.external_identifiers[0].uid = products[1].uid; break;
      case "missing Steam": row.external_identifiers = []; break;
      case "ambiguous Steam": row.external_identifiers.push({ source: "steam", uid: "7", name: null }); break;
    }
    const { workflow, account, calls } = await setup(() => orderedReply(data, namePin, "ordered-z1"),
      () => json({ ...ack, challenge: namePin }));
    const clock = vi.spyOn(Date, "now");
    let expiredWhileHashing = false;
    try {
      if (fault === "late") vi.stubGlobal("crypto", {
        randomUUID: () => webcrypto.randomUUID(),
        subtle: { digest: (algorithm: string, bytes: ArrayBuffer) => {
          if (new TextDecoder().decode(bytes).includes("z-choice-client-v1")) {
            expiredWhileHashing = true;
            clock.mockReturnValue(Date.now() + 120_001);
          }
          return webcrypto.subtle.digest(algorithm, bytes);
        } }
      });
      const result = await workflow.resolveGameIdentityMatches(input);
      if (!isTrialSearch(result.data, input)) throw Error("Expected the original search.");
      expect(expiredWhileHashing).toBe(fault === "late");
      const offer = orderedProfileFor(account, result.data.matches);
      expect(offer?.closed.aborted).toBe(true);
      expect(offer?.rows).toEqual([]);
      expect(calls.map(c => c.path)).toEqual([search, prepare]);
    } finally { clock.mockRestore(); }
  });

it.each(["absent", "unknown", "wrong challenge", "missing challenge"])(
  "does not offer a selection on %s", async fault => {
    const { workflow, account, calls } = await setup(() => {
      if (fault === "absent") return json(trial(), namePin);
      const reply = orderedReply(trial(), fault === "wrong challenge" ? challenge : namePin,
        fault === "unknown" ? "ordered-v2" : "ordered-v1");
      if (fault === "missing challenge") reply.headers.delete("X-GML-Result-Challenge");
      return reply;
    }, () => json({ ...ack, challenge: namePin }));
    const result = await workflow.resolveGameIdentityMatches(request);
    if (!isTrialSearch(result.data, request)) throw Error("Expected the original search.");
    const offered = orderedProfileFor(account, result.data.matches);
    if (fault === "absent" || fault === "unknown") {
      expect(offered).toBeUndefined();
      expect(calls.map(c => c.path)).toEqual([search, prepare]);
    } else {
      expect(offered?.closed.aborted).toBe(true);
      expect(offered?.rows).toEqual([]);
      expect(calls.map(c => c.path)).toEqual([search]);
    }
  });

async function openList(next: () => Response | Promise<Response>) {
  const data = { ...trial(), matches: { ...createRankedGameIdentityMatches(), requested_language: "en" } };
  const scope = await setup(() => orderedReply(data), next);
  vi.stubGlobal("fetch", withEmptyCapacity(globalThis.fetch));
  const page = (show: boolean) => <MemoryRouter><AccountSessionProvider account={scope.account}>
    {show && <GameResearchWorkspace active />}
  </AccountSessionProvider></MemoryRouter>;
  const { rerender } = render(page(true));
  await waitFor(() => expect(scope.account.snapshot().status).toBe("authenticated"));
  fireEvent.change(screen.getByLabelText("Game name"), { target: { value: request.game_name } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  await waitFor(() => expect(scope.calls.map(c => c.path)).toEqual([search, prepare]));
  return { ...scope, show: (visible: boolean) => rerender(page(visible)) };
}

it.each(["lost", "late"])("keeps the declared list read-only after a %s name acknowledgement", async fault => {
  const receipt = deferred<Response>();
  const { calls } = await openList(() => receipt.promise);
  const clock = vi.spyOn(Date, "now");
  try {
    if (fault === "late") clock.mockReturnValue(Date.now() + 120_001);
    await act(async () => { receipt.resolve(fault === "lost" ? Response.error() : json({ ...ack, challenge: namePin })); });
    expect(await screen.findByText(/This selection is no longer available/)).toBeVisible();
    expect(screen.getByRole("heading", { name: "Unified game identity matches" })).toBeVisible();
    expect(screen.queryByText("Verify a game by source ID")).toBeNull();
    expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
    for (const button of screen.getAllByRole("button", { name: /^Select / })) {
      expect(button).toBeDisabled();
      fireEvent.click(button);
    }
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
  } finally { clock.mockRestore(); }
});

it.each(["lost", "unmount", "invalidate"])("does not replay a submitted profile on %s", async fault => {
  const pin = "0" + "b".repeat(63);
  const receipt = deferred<Response>();
  const replies = [json({ ...ack, challenge: namePin }), json(profile, pin), receipt.promise];
  const { account, calls, show, workflow } = await openList(() => replies.shift()!);
  fireEvent.click((await screen.findAllByRole("button", { name: /Check game details/ }))[0]);
  await waitFor(() => expect(calls).toHaveLength(4));
  if (fault === "lost") {
    await act(async () => { receipt.resolve(Response.error()); });
    expect(await screen.findByText(/Result unconfirmed/)).toBeVisible();
  } else {
    show(false);
    expect(calls[3].init.signal?.aborted).toBe(true);
    if (fault === "invalidate") await act(async () => { await account.revalidate(); });
    await act(async () => { receipt.resolve(json({ ...ack, challenge: pin })); });
    show(true);
  }
  const submit = screen.getByRole("button", { name: "Search games" });
  expect(screen.queryByRole("button", { name: /Check game details/ })).toBeNull();
  expect(screen.queryByText("Profile received.")).toBeNull();
  if (fault === "invalidate") {
    expect(submit).toBeEnabled();
    expect(screen.getByLabelText("Game name")).toHaveValue("");
  } else {
    expect(submit).toBeDisabled();
    await expect(workflow.resolveGameIdentityMatches(request)).rejects.toMatchObject({ name: "AbortError" });
    await expect(workflow.prepareTrial(selection)).rejects.toMatchObject({ name: "AbortError" });
  }
  expect(calls.map(c => c.path)).toEqual([search, prepare, prepare, prepare]);
});

it.each(["edit", "clear", "unmount"])("destroys an unsubmitted selection on %s", async action => {
  const lookup = vi.spyOn(await import("./standingDelivery"), "orderedProfileFor");
  try {
    const { account, calls, show } = await openList(() => json({ ...ack, challenge: namePin }));
    await screen.findAllByRole("button", { name: /Check game details/ });
    const last = lookup.mock.results.at(-1);
    if (last?.type !== "return" || !last.value) throw Error("Expected an active selection.");
    const offer = last.value;
    const original = offer.rows[0];
    expect(offer.rows).toHaveLength(2);
    if (action === "edit") fireEvent.change(screen.getByLabelText("Game name"), { target: { value: "B" } });
    else if (action === "clear") fireEvent.click(screen.getByRole("button", { name: "Clear game research" }));
    else show(false);
    expect(offer.closed.aborted).toBe(true);
    expect(offer.rows).toEqual([]);
    expect(offer.take(account, original)).toBeNull();
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
  } finally { lookup.mockRestore(); }
});

it.each(["replace", "invalidate", "cancel", "expire"])(
  "clears a confirmed choice on %s without reusing a same-game row", async fault => {
    const second = "0" + "c".repeat(63);
    const responses = [json({ ...ack, challenge: namePin }), orderedReply(trial(), second),
      json({ ...ack, challenge: second })];
    const { account, calls, workflow } = await setup(() => orderedReply(trial()), () => responses.shift()!);
    const controller = new AbortController();
    const result = await workflow.resolveGameIdentityMatches(request, controller.signal);
    if (!isTrialSearch(result.data, request)) throw Error("Expected the original search.");
    const first = orderedProfileFor(account, result.data.matches);
    if (!first) throw Error("Expected an acknowledged list.");
    expect(JSON.stringify(result)).not.toContain(namePin);
    expect(orderedProfileFor(account, structuredClone(result.data.matches))).toBeUndefined();
    const original = first.rows[0];
    const clock = vi.spyOn(Date, "now");
    try {
      if (fault === "replace") {
        const next = await workflow.resolveGameIdentityMatches(request);
        if (!isTrialSearch(next.data, request)) throw Error("Expected another search.");
        const current = orderedProfileFor(account, next.data.matches);
        if (!current) throw Error("Expected another acknowledged list.");
        expect(current.rows[0]).toEqual(original);
        expect(current.take(account, original)).toBeNull();
      } else if (fault === "cancel") controller.abort();
      else if (fault === "invalidate") {
        account.invalidate();
        expect(orderedProfileFor(account, result.data.matches)).toBeUndefined();
      } else clock.mockReturnValue(Date.now() + 120_001);
      expect(first.take(account, original)).toBeNull();
      expect(first.closed.aborted).toBe(true);
      expect(first.rows).toEqual([]);
      expect(calls.map(c => c.path)).toEqual(fault === "replace" ? [search, prepare, search, prepare] : [search, prepare]);
    } finally { clock.mockRestore(); }
  });

const identityChallenge = "2" + "a".repeat(63);
const selection = { igdb_id: 101, selected_title: "Synthetic Lantern", language: "en" } as const;
function prepared() {
  const now = Date.now();
  return { operation: "joint_game_identity_manifest",
    selection: { igdb_id: 101, selected_title: selection.selected_title, research_object_revision: 17 },
    requested_streams: ["igdb", "wikidata", "steam_store", "steam_reviews", "opencritic", "itad"],
    verified_at: new Date(now - 5000).toISOString(), expires_at: new Date(now + 60000).toISOString(),
    private_access: true, trial_ends_at: null, bound_streams: ["igdb"], binding_exclusions: [],
    steam_candidate: null, fresh_source_requests: 4, report_generated: false };
}

it("acknowledges the actual private identity once without forwarding its contents", async () => {
  const data = prepared();
  const response = { ...ack, challenge: identityChallenge };
  const { calls, workflow } = await setup(() => json(data, identityChallenge), () => json(response));
  const reply = await workflow.prepareTrial(selection);
  expect(reply).toEqual({ data, warnings: [], errors: [] });
  expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
  expect(JSON.parse(String(calls[0].init.body))).toEqual(selection);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ ...response,
    receipt: await identityReceipt(identityChallenge, data, selection) });
});

it("preserves the exact validated title on both sides of identity confirmation", async () => {
  const data = prepared();
  const selected_title = "\u2066Synthetic\u2069 灯";
  const localized = { ...data, selection: { ...data.selection, selected_title } };
  const bound = await identityReceipt(identityChallenge, localized, { ...selection, selected_title });
  expect(bound).not.toBe(await identityReceipt(identityChallenge, data, selection));
  await expect(identityReceipt(identityChallenge, localized, { ...selection, selected_title: "Synthetic 灯" }))
    .rejects.toThrow("Unverified product receipt.");
});

it("commits multilingual Steam aliases verbatim without changing the profile text policy", async () => {
  const data = prepared();
  const withAlias = (alias: string) => ({
    ...data, bound_streams: ["igdb", "steam_store", "steam_reviews"],
    steam_candidate: {
      title: selection.selected_title, source_url: "https://www.igdb.com/games/synthetic-lantern",
      binding: {
        stream: "steam_store", method: "official_cross_id", provider_id: "1001",
        verified_title_aliases: [alias], evidence_references: ["igdb:101"], game_type: "base_game",
        edition: "base_game", platform: "provider_native", region: "provider_native"
      }
    }
  });
  const digest = (alias: string) => identityReceipt(identityChallenge, withAlias(alias), selection);
  const plain = await digest("Lantern 灯");
  expect(await digest("\u2066Lantern\u2069 灯")).not.toBe(plain);
  for (const invalid of ["Lantern\u0000", "Lantern\ud800", " ", "灯".repeat(241)]) {
    await expect(digest(invalid)).rejects.toThrow("Unverified product receipt.");
  }
});

it("never confirms an unrelated, incomplete, stale or unchallenged preparation", async () => {
  const data = prepared();
  for (const [value, pin] of [
    [data, undefined], [data, "bad"], [data, challenge], [{ ...data, fresh_source_requests: 0 }, identityChallenge],
    [{ ...data, bound_streams: [] }, identityChallenge], [{ ...data, requested_streams: ["igdb"] }, identityChallenge],
    [{ ...data, private_access: false, trial_ends_at: data.expires_at }, identityChallenge],
    [{ ...data, selection: { ...data.selection, igdb_id: 202 } }, identityChallenge],
    [{ ...data, expires_at: new Date(Date.now() - 1000).toISOString() }, identityChallenge]
  ] as const) {
    const { workflow, calls } = await setup(() => json(value, pin));
    const reply = await workflow.prepareTrial(selection);
    expect(calls.map(c => c.path)).toEqual([prepare]);
    if (!pin) expect(reply).toEqual({ data, warnings: [], errors: [] });
    else expect(reply.errors.length + reply.warnings.length).toBeGreaterThan(0);
  }
});

it("does not consume an identity challenge on the name lane", async () => {
  const { calls, account, workflow } = await setup(() => json(prepared(), identityChallenge),
    () => json({ ...ack, challenge: identityChallenge }));
  expect(await confirmDelivery(account, account.lease(), new AbortController().signal, identityChallenge,
    { lane: "name", data: trial().matches, request })).toBe(false);
  expect(calls).toHaveLength(0);
  expect((await workflow.prepareTrial(selection)).data).not.toBeNull();
  expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
});

it("requires a bound or explicitly excluded source and its actual Steam candidate", async () => {
  const data = prepared();
  await expect(identityReceipt(identityChallenge, data, { ...selection, wikidata_qid: "Q42" })).rejects.toThrow();
  await expect(identityReceipt(identityChallenge, { ...data, bound_streams: ["igdb", "steam_store"] },
    selection)).rejects.toThrow();
  await expect(identityReceipt(identityChallenge, { ...data, binding_exclusions: [
    { stream: "wikidata", reason: "binding_unverified" }
  ] }, { ...selection, exclude_ambiguous_wikidata: true })).resolves.toMatch(/^[a-f0-9]{64}$/);
});

it("uses the original microseconds and checks expiry again after confirmation", async () => {
  const data = prepared();
  const clock = vi.spyOn(Date, "now");
  try {
    clock.mockReturnValue(Date.parse("2026-12-26T12:00:00Z"));
    data.verified_at = "2026-12-26T12:00:00.000001Z";
    data.expires_at = "2026-12-26T12:01:00.000000Z";
    await expect(identityReceipt(identityChallenge, data, selection)).rejects.toThrow();
    clock.mockReturnValue(Date.parse(data.expires_at) - 1);
    const { workflow, calls } = await setup(() => json(data, identityChallenge), () => {
      clock.mockReturnValue(Date.parse(data.expires_at));
      return json({ ...ack, challenge: identityChallenge });
    });
    const reply = await workflow.prepareTrial(selection);
    expect(reply.data).toBeNull();
    expect(reply.errors[0].category).toBe("identity_delivery_unconfirmed");
    expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
  } finally { clock.mockRestore(); }
});

it("holds the next step on confirmation loss without repeating the preparation or receipt", async () => {
  const data = prepared();
  const { calls, workflow } = await setup(() => json(data, identityChallenge), () => { throw Error("Disconnected"); });
  const reply = await workflow.prepareTrial(selection);
  expect(reply.data).toBeNull();
  expect(reply.errors[0].message).toContain("Do not repeat");
  expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
});

it.each(["expire", "invalidate", "abort"])("stops before identity confirmation on %s during hashing", async fault => {
  const data = prepared();
  const { account, calls, workflow } = await setup(() => json(data, identityChallenge));
  const controller = new AbortController();
  const now = vi.spyOn(Date, "now");
  try {
    const digest = vi.fn(async () => {
      if (fault === "expire") now.mockReturnValue(Date.parse(data.expires_at));
      else if (fault === "invalidate") account.invalidate();
      else controller.abort();
      return new Uint8Array(32).fill(1).buffer;
    });
    vi.stubGlobal("crypto", { randomUUID: () => webcrypto.randomUUID(), subtle: { digest } });
    const result = workflow.prepareTrial(selection, controller.signal);
    if (fault === "expire") expect((await result).errors[0].message).toContain("Do not repeat");
    else await expect(result).rejects.toMatchObject({ name: "AbortError" });
    expect(digest).toHaveBeenCalledOnce();
    expect(calls.map(c => c.path)).toEqual([prepare]);
  } finally { now.mockRestore(); }
});

it("acknowledges validated private search once with only the challenge and locally computed digest", async () => {
  const data = trial();
  const { calls, workflow } = await setup(() => json(data, challenge));
  const reply = await workflow.resolveGameIdentityMatches(request);
  expect(reply).toEqual({ data, warnings: [], errors: [] });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
  const { init } = calls[1];
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", cache: "no-store", redirect: "error" });
  expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
  expect(JSON.parse(String(init.body))).toEqual({ ...ack, receipt: await nameReceipt(challenge, data.matches, request) });
});

it.each([
  { index: 1, id: 102, title: "Synthetic Lantern Two", wrongId: false },
  { index: 0, id: 101, title: "Synthetic Lantern", wrongId: false },
  { index: 1, id: 102, title: "Synthetic Lantern Two", wrongId: true }
])("confirms the ordered list before explicit profile entry for $id, wrong ID returned $wrongId", async ({
  index, id, title, wrongId
}) => {
  const data = { ...trial(), matches: createRankedGameIdentityMatches() };
  const pin = "b".repeat(64);
  const shown = { ...profile, igdb_id: wrongId ? 101 : id, title };
  const responses = [json(ack), json(shown, pin), json({ ...ack, challenge: pin })];
  const { account, calls, workflow } = await setup(() => json(data, challenge), () => {
    const response = responses.shift();
    if (!response) throw new Error("Unexpected additional request.");
    return response;
  });

  const reply = await workflow.resolveGameIdentityMatches(request);
  expect(reply).toEqual({ data, warnings: [], errors: [] });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
  const vector = ["gml-client-name-v1", "a".repeat(64), [[101, "idc-000000000101"], [102, "idc-000000000102"]]];
  expect(JSON.parse(String(calls[1].init.body))).toEqual({
    ...ack, receipt: createHash("sha256").update(JSON.stringify(vector)).digest("hex")
  });

  // The operator explicitly enters one returned row. Eligibility belongs to the receiver.
  if (!isTrialSearch(reply.data, request)) throw new Error("Expected a validated name search.");
  const row = reply.data.matches.provider_records.filter(record => record.provider === "igdb")[index];
  expect(row).toMatchObject({ provider_record_id: id, display_title: title });
  render(<ProfileReview account={account} />);
  const [name, number] = screen.getAllByRole("textbox");
  fireEvent.change(name, { target: { value: row.display_title } });
  fireEvent.change(number, { target: { value: String(row.provider_record_id) } });
  const button = screen.getByRole("button");
  fireEvent.click(button);
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(
    wrongId ? "Do not resubmit." : "Profile received."
  ));
  fireEvent.click(button);
  expect(JSON.parse(String(calls[2].init.body))).toEqual({
    action: "review_profile", igdb_id: id, selected_title: title
  });
  expect(calls.map(c => c.path)).toEqual(wrongId ? [search, prepare, prepare] : [search, prepare, prepare, prepare]);
  if (!wrongId) {
    expect(JSON.parse(String(calls[3].init.body))).toEqual({
      action: "confirm_delivery", challenge: pin, receipt: await profileReceipt(pin, shown, id, title)
    });
  }
});

it("preserves old paths and does not confirm unrelated, malformed or degraded results", async () => {
  const fallback = trial();
  const records = fallback.matches;
  records.provider_records.pop();
  Object.assign(records.provider_statuses[1], { status: "failed", record_count: 0, error_category: "identity_timeout" });
  Object.assign(records.matches[0], { match_classification: "single_source",
    member_record_ids: [records.provider_records[0].record_id], match_reason_codes: [], match_explanations: [] });
  Object.assign(records.matches[0].capabilities, { source_coverage_available: ["wikidata"],
    runtime_report_reason_code: "current_wikidata_profile_report_on_primary_route",
    runtime_report_explanation: "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route." });
  for (const [data, pin] of [
    [trial(), undefined], [trial().matches, challenge], [trial(), "bad"], [trial(), "0".repeat(64)], [fallback, challenge]
  ] as const) {
    const { workflow, calls } = await setup(() => json(data, pin));
    const result = await workflow.resolveGameIdentityMatches(request);
    expect(result.data).toEqual(data);
    if (pin === undefined) expect(result.warnings).toEqual([]);
    expect(calls.map(c => c.path)).toEqual([search]);
  }
});

it.each(["mismatch", "extra", "warning", "lost", "denied"])(
  "keeps the search and current login without replay after %s", async fault => {
    const data = trial();
    const { account, calls, workflow } = await setup(() => json(data, challenge), init => {
      if (fault === "lost") throw new Error("Synthetic disconnect");
      if (fault === "denied") return new Response(JSON.stringify({ data: null, warnings: [],
        errors: [{ code: "forbidden", message: "The research request was not authorized." }] }), {
        status: 403, headers: { "Content-Type": "application/json", "X-GML-Error-Class": "precondition",
          "X-GML-Request-ID": new Headers(init.headers).get("X-GML-Request-ID")! }
      });
      if (fault === "warning") return json(ack, undefined, [
        { code: "identity_partial", message: "The result contains partial provider identity coverage." }
      ]);
      return json(fault === "extra" ? { ...ack, other: 1 } : { ...ack, challenge: "b".repeat(64) });
    });
    const result = await workflow.resolveGameIdentityMatches(request);
    expect(result.data).toEqual(data);
    expect(result.warnings[0].message).toContain("Do not repeat");
    expect(account.snapshot().status).toBe("authenticated");
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
  }
);

it("deduplicates concurrent confirmations even if the first response cannot be verified", async () => {
  const { account, calls } = await setup(() => json({ ...ack, challenge: "b".repeat(64) }));
  const permit = account.lease(), signal = new AbortController().signal;
  const confirm = () => confirmDelivery(account, permit, signal, challenge, { lane: "name", data: trial().matches, request });
  expect(await Promise.all([confirm(), confirm()])).toEqual([false, false]);
  expect(calls.map(c => c.path)).toEqual([prepare]);
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(yes => { resolve = yes; });
  return { resolve, promise };
}

it.each(["same", "changed", "denied"] as const)(
  "holds the product profile through a foreground check and releases only to the same login (%s)", async outcome => {
    const business = deferred<Response>(), fresh = deferred<Response>(), confirmed = deferred<Response>();
    const active = { authenticated: true, csrf_token: csrf, session: {
      session_id: "00000000-0000-0000-0000-000000000002", created_at: "2026-09-11T00:00:00Z",
      last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z"
    } };
    const posts: RequestInit[] = [];
    let sessions = 0;
    vi.stubGlobal("fetch", withDisabledAccountExtensions(withEmptyCapacity(async (path, init) => {
      if (path === "/api/v1/session") return ++sessions === 1 ? json(active) : fresh.promise;
      if (path !== prepare || init?.method !== "POST") throw Error("Unexpected path");
      posts.push(init);
      return posts.length === 1 ? business.promise : confirmed.promise;
    })));
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
    accounts.push(account);
    render(<MemoryRouter initialEntries={["/account?quality-study=profile-review"]}>
      <AccountSessionProvider account={account}><App /></AccountSessionProvider>
    </MemoryRouter>);
    const title = await screen.findByLabelText("Exact title");
    const epoch = account.snapshot().epoch;
    fireEvent.change(title, { target: { value: profile.title } });
    fireEvent.change(screen.getByLabelText("IGDB game ID"), { target: { value: "101" } });
    fireEvent.click(screen.getByRole("button", { name: "Check game details" }));
    expect(posts).toHaveLength(1);
    const foreground = () => {
      for (const state of ["hidden", "visible"] as const) {
        vi.spyOn(document, "visibilityState", "get").mockReturnValue(state);
        document.dispatchEvent(new Event("visibilitychange"));
      }
    };
    act(() => { foreground(); foreground(); });
    expect(sessions).toBe(2);
    expect(title).toBeInTheDocument();
    expect(title).not.toBeVisible();
    expect(title.closest("[inert]")).not.toBeNull();
    expect(posts[0].signal?.aborted).toBe(false);
    await act(async () => { business.resolve(json(profile, challenge)); });
    expect(posts).toHaveLength(1);
    expect(screen.queryByText("2021-01-01")).toBeNull();
    await act(async () => {
      fresh.resolve(outcome === "denied"
        ? Response.json({ data: null, warnings: [], errors: [{ code: "forbidden" }] }, { status: 403 })
        : json(outcome === "changed" ? { ...active, csrf_token: "c1.test." + "x".repeat(43) } : active));
      await account.check();
    });
    if (outcome !== "same") {
      expect(account.snapshot().epoch).not.toBe(epoch);
      expect(title).not.toBeInTheDocument();
      expect(posts).toHaveLength(1);
      expect(screen.queryByText("2021-01-01")).toBeNull();
      return;
    }
    expect(screen.getByLabelText("Exact title")).toBe(title);
    await waitFor(() => expect(posts).toHaveLength(2));
    expect(JSON.parse(String(posts[1].body))).toEqual({
      ...ack, receipt: await profileReceipt(challenge, profile, profile.igdb_id, profile.title)
    });
    await act(async () => { confirmed.resolve(json(ack)); });
    expect(await screen.findByText("2021-01-01")).toBeVisible();
    expect(screen.getByText("Profile received.")).toBeVisible();
    expect(posts).toHaveLength(2);
  }
);

it.each(["success", "digest failure", "lost confirmation"] as const)(
  "preserves validated search results across a foreground check during receipt processing (%s)", async outcome => {
    const { account, calls, workflow } = await setup(() => json(trial(), challenge), () => {
      if (outcome === "lost confirmation") {
        void account.check();
        throw Error("Lost receipt");
      }
      return json(ack);
    });
    const fresh = deferred<void>(), held = deferred<void>();
    const lease = account.lease.bind(account);
    vi.spyOn(account, "lease").mockImplementation(() => {
      const permit = lease();
      return { ...permit, confirmed: (signal) => { held.resolve(); return permit.confirmed!(signal); } };
    });
    const fetcher = globalThis.fetch;
    vi.stubGlobal("fetch", async (path: RequestInfo | URL, init?: RequestInit) => {
      if (path === "/api/v1/session") await fresh.promise;
      return fetcher(path, init);
    });
    vi.stubGlobal("crypto", {
      randomUUID: () => webcrypto.randomUUID(),
      subtle: { digest: async (algorithm: string, input: ArrayBuffer) => {
        if (outcome !== "lost confirmation") void account.check();
        if (outcome === "digest failure") throw Error("Digest unavailable");
        return webcrypto.subtle.digest(algorithm, input);
      } }
    });
    const result = workflow.resolveGameIdentityMatches(request);
    const settled = result.then(reply => ({ reply }), () => ({ reply: null }));
    expect(await Promise.race([held.promise.then(() => "held"), settled])).toBe("held");
    const sent = [search, prepare];
    expect(calls.map(c => c.path)).toEqual(outcome === "lost confirmation" ? sent : [search]);
    fresh.resolve();
    const { reply } = await settled;
    expect(reply?.data).toEqual(trial());
    if (outcome === "success") expect(reply?.warnings).toHaveLength(0);
    else expect(reply?.warnings[0].message).toContain("Do not repeat");
    expect(calls.map(c => c.path)).toEqual(outcome === "digest failure" ? [search] : sent);
  }
);

it.each(["abort", "invalidate"])("stops before the confirmation write on %s during hashing", async fault => {
  const { account, calls, workflow } = await setup(() => json(trial(), challenge));
  const controller = new AbortController();
  vi.stubGlobal("crypto", {
    randomUUID: () => webcrypto.randomUUID(),
    subtle: { digest: async () => {
      if (fault === "abort") controller.abort();
      else account.invalidate();
      return new Uint8Array(32).fill(1).buffer;
    } }
  });
  await expect(workflow.resolveGameIdentityMatches(request, controller.signal)).rejects.toMatchObject({ name: "AbortError" });
  expect(calls.map(c => c.path)).toEqual([search]);
});

it("discards a late confirmation after a session change and never repeats it", async () => {
  const { account, calls, workflow } = await setup(() => json(trial(), challenge), () => {
    account.invalidate();
    return json(ack);
  });
  await expect(workflow.resolveGameIdentityMatches(request)).rejects.toMatchObject({ name: "AbortError" });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
});

it.each([true, false])("confirms the actual supplemented profile once, acknowledgement matches %s", async matched => {
  const { account, calls } = await setup(() => json(profile, challenge),
    () => json(matched ? ack : { ...ack, action: "review_profile" }));
  render(<ProfileReview account={account} />);
  const [name, id] = screen.getAllByRole("textbox");
  fireEvent.change(name, { target: { value: profile.title } });
  fireEvent.change(id, { target: { value: "101" } });
  const button = screen.getByRole("button");
  fireEvent.click(button);
  fireEvent.click(button);
  expect(await screen.findByText("2021-01-01")).toBeVisible();
  expect(screen.getByRole("status")).toHaveTextContent(matched ? "Profile received." : "Do not resubmit.");
  expect(screen.getByRole("button", { name: "Check another game" })).toHaveProperty("disabled", !matched);
  expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({
    ...ack, receipt: await profileReceipt(challenge, profile, profile.igdb_id, profile.title)
  });
});

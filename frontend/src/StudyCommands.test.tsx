/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import StudyCommands from "./StudyCommands";

const registration = "e".repeat(64);
const ticket = "00000000-0000-0000-0000-000000000001";
const permission = "00000000-0000-0000-0000-000000000002";
const csrf = "c1.test." + "c".repeat(43);
const initial = { status: "enter", lane: 1, cursor: "a".repeat(64), ticket: null, head: null, contacts: 0 };
const ready = { ...initial, status: "advance", cursor: "b".repeat(64), ticket, head: "c".repeat(64) };
const recorded = { status: "recorded" };
const accounts: AccountSession[] = [];
afterEach(() => act(() => accounts.splice(0).forEach(account => account.dispose())));

async function setup(...steps: unknown[]) {
  const calls: Record<string, string>[] = [];
  const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
  vi.stubGlobal("fetch", async (url: RequestInfo, init: RequestInit) => {
    if (String(url) === "/api/v1/session") {
      const date = (offset: number) => new Date(Date.now() + offset).toISOString();
      return json({ authenticated: true, csrf_token: csrf, session: { session_id: permission,
        created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) } });
    }
    const body = JSON.parse(String(init.body));
    calls.push(body);
    expect(String(url)).toBe("/api/v1/quality-study");
    expect(init.credentials).toBe("same-origin");
    expect(init.cache).toBe("no-store");
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
    expect(body).toMatchObject({ registration, experiment: "controlled-pair-v1" });
    const next = steps.shift();
    return json(typeof next === "function" ? await next(calls) : next);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  const { unmount } = render(<StudyCommands account={account} />);
  const digest = screen.getByRole("textbox");
  fireEvent.change(digest, { target: { value: "bad" } });
  expect(screen.getByRole("status")).toHaveTextContent("64 lowercase");
  expect(screen.getByText("Submit plan")).toBeDisabled();
  fireEvent.change(digest, { target: { value: registration } });
  expect(calls).toHaveLength(0);
  return { calls, unmount, account };
}

const click = async (text: string) => { fireEvent.click(await screen.findByText(text)); };
const start = async () => { await click("Check status"); await click("Run this window"); };

it("requires an explicit withdrawal reconciliation and never advances the ticket", async () => {
  const pending = { ...ready, status: "release" };
  const { calls } = await setup(pending, { status: "released" }, pending);
  await click("Check status");
  await screen.findByText("Release unsent reservation");
  const note = screen.getByRole("status");
  expect(note).toHaveFocus();
  expect(note).not.toHaveTextContent("Model contacts");
  expect(screen.getByText("Release unsent reservation")).toHaveAccessibleDescription(/will not restart/);
  expect(screen.queryByText("Run this window")).toBeNull();
  expect(calls).toHaveLength(1);
  await click("Release unsent reservation");
  await screen.findByText(/Verify the ledger independently/);
  expect(calls.map(c => c.action)).toEqual(["read", "release"]);
  expect(calls[1]).toMatchObject({ ticket, expected: ready.cursor });
  await click("Check status");
  await screen.findByText(/Release recorded/);
  expect(calls.map(c => c.action)).toEqual(["read", "release", "read"]);
  expect(screen.queryByText("Release unsent reservation")).toBeNull();
});

it("does not reinterpret a normal step receipt as release or repeat a failed release", async () => {
  const pending = { ...ready, status: "release" };
  const { calls } = await setup(pending, recorded, { ...pending, cursor: "d".repeat(64) });
  await click("Check status");
  await screen.findByText("Release unsent reservation");
  await click("Release unsent reservation");
  await screen.findByText(/Release unconfirmed.*Do not resubmit/);
  await click("Check status");
  await screen.findByText(/Release unconfirmed.*Do not resubmit/);
  expect(calls.map(c => c.action)).toEqual(["read", "release", "read"]);
  expect(screen.queryByText("Release unsent reservation")).toBeNull();
});

it("separates the plan, registration, operator decision and first dispatch", async () => {
  const { calls } = await setup(recorded, recorded, initial, recorded,
    (log: Record<string, string>[]) => ({ ...ready, ticket: log[3].ticket }));
  await click("Submit plan");
  await screen.findByText(/Plan submitted/);
  expect(screen.queryByText("Submit plan")).toBeNull();
  await click("Register approved plan");
  const input = await screen.findByLabelText("Operator decision ID");
  expect(screen.getByText("Open approved window")).toBeDisabled();
  fireEvent.change(input, { target: { value: permission } });
  await click("Open approved window");
  await screen.findByText("Run this window");
  expect(calls.map(c => c.action)).toEqual(["stage", "register", "read", "enter", "read"]);
  expect(calls[3]).toMatchObject({ permission, expected: initial.cursor, lane: "1" });
  expect(calls[3].ticket).toMatch(/^[a-f0-9-]{36}$/);
  expect(calls[3].ticket).not.toBe(permission);
  expect(screen.queryByDisplayValue(permission)).toBeNull();
  expect(screen.getByRole("status")).toHaveFocus();
});

it.each([1, 2])("opens only the exact server-planned research ticket %i", async lane => {
  const planned = "00000000-0000-0000-0000-000000000003";
  const before = lane === 1 ? initial : { ...ready, status: "enter" };
  const { calls } = await setup({ ...before, planned, lane }, recorded,
    { ...ready, lane, ticket: planned, status: lane === 1 ? "blocked" : "advance" });
  await click("Check status");
  const input = await screen.findByLabelText("Operator decision ID");
  fireEvent.change(input, { target: { value: permission } });
  await click("Open approved window");
  await screen.findByText(lane === 1 ? /Stopped for verification/ : "Run this window");
  expect(calls.map(c => c.action)).toEqual(["read", "enter", "read"]);
  expect(calls[1]).toMatchObject({ ticket: planned, permission, lane: String(lane), expected: before.cursor });
  expect(screen.queryByDisplayValue(permission)).toBeNull();
});

it.each([{ ...initial, planned: "bad" }, { ...ready, planned: ticket },
  { ...ready, status: "enter", lane: 2, planned: ticket }])("rejects a misplaced planned ticket %#", async value => {
  const { calls } = await setup(value);
  await click("Check status");
  await screen.findByText(/Result unconfirmed/);
  expect(calls.map(c => c.action)).toEqual(["read"]);
});

it("waits on the signed draft without repeating preparation, then uses the new cursor", async () => {
  const startReview = { ...ready, status: "inventory", review: "prepare" };
  const held = { ...startReview, review: "waiting" };
  const approved = { ...ready, status: "inventory", cursor: "f".repeat(64) };
  const { calls } = await setup(startReview, { status: "wait" }, held, held, approved, recorded,
    { ...ready, cursor: "1".repeat(64) });
  await click("Check status");
  await click("Start independent check");
  await screen.findByText(/Awaiting independent sign-off/);
  expect(screen.getByRole("status")).toHaveFocus();
  expect(screen.queryByText(/Start independent check|Apply approved scoring list|Run this window/)).toBeNull();
  await click("Check status");
  await screen.findByText(/Awaiting independent sign-off/);
  expect(calls.map(c => c.action)).toEqual(["read", "inventory", "read", "read"]);
  await click("Check status");
  await click("Apply approved scoring list");
  await screen.findByText("Run this window");
  expect(calls.map(c => c.action)).toEqual(["read", "inventory", "read", "read", "read", "inventory", "read"]);
  expect(calls.filter(c => c.action === "inventory").map(c => c.expected)).toEqual([ready.cursor, approved.cursor]);
});

it.each([{ ...ready, status: "inventory", review: "prepare" }, { ...ready, status: "inventory" },
  { ...ready, status: "inventory", ticket: permission, cursor: "f".repeat(64) }])(
  "does not repeat preparation or apply a stale or unrelated decision %#", async invalid => {
    const held = { ...ready, status: "inventory", review: "waiting" };
    const { calls } = await setup(held, invalid);
    await click("Check status");
    await screen.findByText(/Awaiting independent sign-off/);
    await click("Check status");
    await screen.findByText(/Result unconfirmed/);
    expect(screen.queryByText(/Start independent check|Apply approved scoring list/)).toBeNull();
    expect(calls.map(c => c.action)).toEqual(["read", "read"]);
  }
);

it.each([{ ...ready, review: "prepare" }, { ...ready, status: "inventory", review: "waiting", lane: 2 },
  { ...ready, status: "inventory", review: "prepare", contacts: 1 },
  { ...ready, status: "inventory", review: "other" }])("rejects an unrelated review state %#", async invalid => {
  const { calls } = await setup(invalid);
  await click("Check status");
  await screen.findByText(/Result unconfirmed/);
  expect(calls).toHaveLength(1);
});

it.each([["wait", { ...ready, status: "inventory", review: "waiting", ticket: permission }],
  ["wait", { ...ready, status: "inventory", review: "waiting", head: "f".repeat(64) }],
  ["recorded", null]])("stops on changed or unconfirmed lease %#", async (status, next) => {
  const { calls } = await setup({ ...ready, status: "inventory", review: "prepare" }, { status }, next);
  await click("Check status");
  await click("Start independent check");
  await screen.findByText(/Result unconfirmed/);
  expect(calls.filter(c => c.action === "inventory")).toHaveLength(1);
});

it("yields before fresh comparison and waits for a dedicated check after the third answer", async () => {
  const fresh = { ...ready, lane: 2, contacts: 23 };
  const second = { ...fresh, contacts: 24, cursor: "9".repeat(64) };
  const draft = { ...second, contacts: 28, status: "inventory", cursor: "d".repeat(64), head: "e".repeat(64) };
  const signed = { ...draft, cursor: "1".repeat(64) };
  const { calls } = await setup(fresh, { status: "wait" }, second, second,
    { status: "wait" }, second, second, { status: "answered" }, { ...draft, review: "prepare" },
    { status: "wait" }, { ...draft, review: "waiting" }, signed, recorded, { ...second, contacts: 28 });
  await click("Check status");
  await click("Run this window");
  await screen.findByText(/Paused/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.getByRole("status")).toHaveTextContent(/independent observer/);
  // The next two starts represent independent comparison and approval handoffs.
  await click("Check status");
  await screen.findByText(/Before collecting/);
  await click("Run this window");
  await screen.findByText(/Paused/);
  await click("Check status");
  await click("Run this window");
  await click("Start independent check");
  await screen.findByText(/Awaiting independent sign-off/);
  await click("Check status");
  await click("Apply approved scoring list");
  await screen.findByText("Run this window");
  expect(calls.filter(c => c.action === "advance")).toHaveLength(3);
  expect(calls.filter(c => c.action === "inventory").map(c => c.expected)).toEqual([draft.cursor, signed.cursor]);
});

it("lets the next review begin after a confirmed first inventory mark", async () => {
  const first = { ...ready, status: "inventory" };
  const signed = { ...first, cursor: "1".repeat(64) };
  const second = { ...first, lane: 2, ticket: permission, contacts: 28, review: "prepare" };
  await setup({ ...first, review: "waiting" }, signed, recorded,
    { ...ready, cursor: "2".repeat(64), head: "d".repeat(64) }, second);
  await click("Check status");
  await screen.findByText(/Awaiting independent sign-off/);
  await click("Check status");
  await click("Apply approved scoring list");
  await screen.findByText("Run this window");
  await click("Check status");
  await screen.findByText("Start independent check");
});

it("blocks a stale first game receipt during the second independent review", async () => {
  const first = { ...ready, status: "inventory" };
  await setup({ ...first, lane: 2, contacts: 27, review: "waiting" }, first);
  await click("Check status");
  await screen.findByText(/Awaiting independent sign-off/);
  await click("Check status");
  await screen.findByText(/Result unconfirmed/);
  expect(screen.queryByText(/Apply approved scoring list|Start independent check/)).toBeNull();
});

it.each([{ lane: 2, contacts: 2 }, { lane: 3, contacts: 7 }])("rejects an impossible draft %#", async value => {
  await setup({ ...ready, ...value, status: "inventory", review: "prepare" });
  await click("Check status");
  await screen.findByText(/Result unconfirmed/);
});

it("binds each operation to a fresh position, stops for inventory and waits before resuming", async () => {
  const moved = { ...ready, cursor: "d".repeat(64), contacts: 1 };
  const inventory = { ...moved, cursor: "f".repeat(64), status: "inventory" };
  const { calls } = await setup(ready, recorded, moved, { status: "answered" }, inventory,
    recorded, { ...moved, cursor: "1".repeat(64) });
  await start();
  await click("Apply approved scoring list");
  await screen.findByText("Run this window");
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "advance", "read", "inventory", "read"]);
  expect(calls.filter(c => c.expected).map(c => [c.ticket, c.expected])).toEqual([
    [ticket, ready.cursor], [ticket, moved.cursor], [ticket, inventory.cursor]
  ]);
});

it.each([
  [{ status: "unknown" }, null], [{ status: "invalid" }, null], [{ status: "failed" }, null],
  [{ status: "recorded", text: "restricted" }, null],
  [recorded, ready], [recorded, { ...ready, ticket: permission, cursor: initial.cursor }],
  [recorded, { ...ready, lane: 2, cursor: initial.cursor }], [recorded, { ...ready, ticket: null }],
  [recorded, { ...ready, cursor: initial.cursor, text: "restricted" }]
])("stops on ambiguity, stale state and unrelated replies %#", async (receipt, next) => {
  const { calls } = await setup(ready, receipt, next);
  await start();
  await screen.findByText(/Result unconfirmed/);
  expect(screen.queryByText(/restricted|Run this window|Submit plan/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(next ? ["read", "advance", "read"] : ["read", "advance"]);
});

it.each([
  ["unknown", "Dispatch or outcome is uncertain"],
  ["invalid", "did not pass verification"],
  ["failed", "This step failed"],
  ["admission", "Execution paused"],
  ["complete", "Execution paused"]
])("recognizes a %s receipt but never advances or resubmits it", async (status, message) => {
  const { calls } = await setup(ready, { status }, ready);
  await start();
  await screen.findByText(/Do not resubmit/);
  expect(screen.getByRole("status")).toHaveTextContent(message);
  expect(screen.queryByText(/failed validation|Run this window|Submit plan/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
});

it("does not treat malformed status replies as a recognized halt", async () => {
  const { calls } = await setup(ready, { status: "unknown", detail: "restricted" });
  await start();
  await screen.findByText(/failed validation/);
  expect(screen.queryByText(/restricted|Do not resubmit/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
});

// Keep a request open until the user explicitly pauses.
function pendingStep() {
  let resolve!: (receipt: typeof recorded) => void;
  const promise = new Promise<typeof recorded>(done => { resolve = done; });
  return { resolve, promise };
}

it("does not continue on a wait or across a closed window", async () => {
  const { calls } = await setup(ready, { status: "wait" }, ready, ready, { status: "closed" },
    { ...ready, status: "enter", lane: 0, cursor: initial.cursor });
  await start();
  await screen.findByText(/Paused/);
  expect(screen.queryByText("Run this window")).toBeNull();
  await start();
  await screen.findByLabelText("Operator decision ID");
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "read", "advance", "read"]);
});

it("stops before another command when paused", async () => {
  const pending = pendingStep();
  const { calls } = await setup(ready, () => pending.promise, { ...ready, cursor: initial.cursor });
  await start();
  await waitFor(() => expect(calls).toHaveLength(2));
  await click("Pause after this step");
  pending.resolve(recorded);
  await screen.findByText(/Paused/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.queryByText("Run this window")).toBeNull();
});

it.each(["session", "route"])("does not resume across a %s boundary", async kind => {
  const pending = pendingStep();
  const { calls, unmount, account } = await setup(ready, () => pending.promise);
  await start();
  await waitFor(() => expect(calls).toHaveLength(2));
  await act(async () => {
    if (kind === "route") unmount(); else account.invalidate("Stopped");
    pending.resolve(recorded);
    await pending.promise;
  });
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { createHash } from "node:crypto";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport, type PanelStartMs } from "./bffTransport";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { command, type Instruction } from "./studyProgress";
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

const setup = (...steps: unknown[]) => setupWithWait(undefined, ...steps);
async function setupWithWait(waitMs: PanelStartMs | undefined, ...steps: unknown[]) {
  const calls: Record<string, string>[] = [];
  const identity = { id: permission };
  const checks: number[] = [];
  const issued = Date.now();
  const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
  vi.stubGlobal("fetch", async (url: RequestInfo, init: RequestInit) => {
    if (String(url) === "/api/v1/session") {
      checks.push(calls.length);
      const date = (offset: number) => new Date(issued + offset).toISOString();
      return json({ authenticated: true, csrf_token: csrf, session: { session_id: identity.id,
        created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) } });
    }
    const body = JSON.parse(String(init.body));
    calls.push(body);
    expect(String(url)).toBe("/api/v1/quality-study");
    expect(init.credentials).toBe("same-origin");
    expect(init.cache).toBe("no-store");
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
    if (body.action === "locate") expect(body).toEqual({ experiment: "controlled-pair-v1", action: "locate" });
    else expect(body).toMatchObject({ registration, experiment: "controlled-pair-v1" });
    const next = steps.shift();
    const value = typeof next === "function" ? await next(calls, new Headers(init.headers).get("X-GML-Request-ID")) : next;
    return value instanceof Response ? value : json(value);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }, waitMs));
  accounts.push(account);
  await account.check();
  const { unmount } = render(<StudyCommands account={account} />);
  const digest = screen.getByRole("textbox");
  fireEvent.change(digest, { target: { value: "bad" } });
  expect(screen.getByRole("status")).toHaveTextContent("64 lowercase");
  expect(screen.getByText("Submit plan")).toBeDisabled();
  fireEvent.change(digest, { target: { value: registration } });
  expect(calls).toHaveLength(0);
  return { calls, unmount, account, checks, identity };
}

const click = async (text: string) => { fireEvent.click(await screen.findByText(text)); };
const start = async () => { await click("Check status"); await click("Run this window"); };

const collect = "Start comparison data collection";
const comparison = { ...ready, lane: 2, contacts: 25, collection: "ready" };
const signedCollection = { ...comparison, cursor: "d".repeat(64), collection: "approved" };
const progress = (status: string) => ({ status, ticket, cursor: comparison.cursor });
const lostReply = () => { throw new TypeError("private transport detail"); };
const advanceTime = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };
afterEach(() => { vi.useRealTimers(); });

const resumable = { ...comparison, collection: "resumable" };
const located = { found: true, registration };

const startPanel = "Start background review";
const panel = { ...ready, lane: 0, panel: "absent" };
const panelReceipt = { status: "accepted", ticket, cursor: panel.cursor };
const acceptedPanel = { ...panel, status: "blocked", panel: "accepted", cursor: "d".repeat(64) };
const completePanel = { ...ready, lane: 0, status: "complete", subjects: 2, contacts: 36, cursor: "f".repeat(64) };
const previewed = { status: "previewed" };

it.each([
  { language: "en", read: "Check status", note: "Request checks passed. No review window opened or model request sent." },
  { language: "zh-CN", read: "核对状态", note: "请求预检通过。未开启盲评时段，也未发送模型请求。" },
  { language: "zh-TW", read: "核對狀態", note: "請求預檢通過。未開啟盲評時段，也未送出模型請求。" }
] as const)("ends a manual preview without offering an action in $language", async ({ language, read, note }) => {
  const { calls, account, unmount } = await setup(previewed);
  unmount();
  render(<InterfaceLanguageProvider initialLanguage={language}><StudyCommands account={account} /></InterfaceLanguageProvider>);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: registration } });
  await click(read);
  await screen.findByText(note);
  expect(screen.queryByRole("button")).toBeNull();
  expect(calls).toEqual([{ experiment: "controlled-pair-v1", registration, action: "read" }]);
});

it("rejects additional preview fields without exposing them", async () => {
  const { calls } = await setup({ ...previewed, details: "restricted" });
  await click("Check status");
  await screen.findByText(/failed validation/);
  expect(screen.queryByText(/restricted|Request checks passed|Register approved|Start background/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read"]);
});

it("rejects a preview during recovery of a durable task", async () => {
  const { calls, account, unmount } = await setup(located, previewed);
  unmount();
  render(<StudyCommands account={account} restore />);
  await screen.findByText(/failed validation/);
  expect(screen.queryByText(/Request checks passed|Register approved|Start background/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["locate", "read"]);
});

it("rejects a preview as proof of a registered plan", async () => {
  const { calls } = await setup(recorded, previewed);
  await click("Register approved plan");
  await screen.findByText(/failed validation/);
  expect(screen.queryByText(/Request checks passed|Register approved|Start background/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["register", "read"]);
});

it("hands off blind review once and leaves the browser idle until a read-only return", async () => {
  const { calls, account, unmount } = await setup(panel, panelReceipt, located, acceptedPanel, completePanel);
  await click("Check status");
  const button = await screen.findByRole("button", { name: startPanel });
  expect(button).toHaveAccessibleDescription(/page closed.*charges/);
  expect(screen.queryByText("Run this window")).toBeNull();
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(180_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Blind review accepted.*close this page/);
  expect(screen.queryByText(/Pause after|Start background|Open edition/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
  expect(calls[1]).toMatchObject({ ticket, expected: panel.cursor });
  unmount();
  render(<StudyCommands account={account} restore />);
  await advanceTime(30_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Blind review accepted/);
  expect(screen.queryByText(/Start background|Run this window|Open edition/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "locate", "read"]);
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Review recorded/);
  expect(screen.getByText("Open edition")).toBeEnabled();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "locate", "read", "read"]);
});

it("reads the original ticket after a lost start reply and ignores the late acknowledgement", async () => {
  let finish!: (value: unknown) => void;
  const delayed = new Promise(resolve => { finish = resolve; });
  const { calls } = await setupWithWait(30_000, panel, () => delayed, { ...acceptedPanel, panel: "reconcile" });
  await click("Check status");
  const button = await screen.findByText(startPanel);
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(29_999);
  expect(screen.getByRole("status")).toHaveTextContent(/Submitting the blind review request once/);
  expect(screen.queryByText("Pause after this step")).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
  await advanceTime(1);
  finish(panelReceipt);
  await advanceTime(120_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Verify dispatch and charges independently/);
  expect(screen.queryByText(/Blind review accepted|Start background|Run this window/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
});

it("waits for the same session at mount and only discovers the task once", async () => {
  const { calls, account, unmount } = await setup(located, signedCollection);
  unmount();
  const pending = account.check();
  expect(account.snapshot().status).toBe("checking");
  render(<StudyCommands account={account} restore />);
  expect(calls).toHaveLength(0);
  await act(async () => { await pending; });
  await screen.findByText(/Independent sign-off confirmed/);
  await act(async () => { await account.check(); });
  expect(calls.map(c => c.action)).toEqual(["locate", "read"]);
});

it("retries discovery and the first read independently after reopening, without a write", async () => {
  const { calls, account, unmount } = await setup(lostReply, located, lostReply,
    { ...comparison, collection: "running" }, progress("approved"), signedCollection);
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(999);
  expect(calls.map(c => c.action)).toEqual(["locate"]);
  await advanceTime(1);
  expect(calls.map(c => c.action)).toEqual(["locate", "locate", "read"]);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  fireEvent(window, new Event("online"));
  await advanceTime(8000);
  expect(calls.map(c => c.action)).toEqual(["locate", "locate", "read", "read", "progress", "read"]);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
});

it.each(["locate", "read"])("bounds %s recovery even across repeated online events", async phase => {
  const prefix = phase === "read" ? [located] : [];
  const { calls, account, unmount } = await setup(...prefix, ...Array(4).fill(lostReply));
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(6999);
  expect(calls).toHaveLength(prefix.length + 3);
  await advanceTime(1);
  fireEvent(window, new Event("online"));
  fireEvent(window, new Event("online"));
  await advanceTime(10_000);
  expect(calls.map(c => c.action)).toEqual([...prefix.map(() => "locate"), ...Array(4).fill(phase)]);
  expect(screen.getByRole("status")).toHaveTextContent(/not resubmitted.*refresh this page/);
  expect(screen.getByRole("status")).not.toHaveTextContent(/No automatic retry/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
});

it("times out a lost initial read after 30 seconds and discards its late reply", async () => {
  let finish!: (value: unknown) => void;
  const pending = new Promise(resolve => { finish = resolve; });
  const { calls, account, unmount } = await setup(located, () => pending, signedCollection);
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(30_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Progress check timed out/);
  await advanceTime(1000);
  finish(comparison);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
  expect(calls.map(c => c.action)).toEqual(["locate", "read", "read"]);
  expect(screen.queryByText(collect)).toBeNull();
});

it("cancels discovery backoff on manual selection", async () => {
  const { calls, account, unmount } = await setup(lostReply, located);
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(0);
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: "8".repeat(64) } });
  fireEvent(window, new Event("online"));
  await advanceTime(10_000);
  expect(calls.map(c => c.action)).toEqual(["locate"]);
  expect(input).toHaveValue("8".repeat(64));
});

it.each(["locate", "read"])("abandons %s recovery when the session changes", async phase => {
  const prefix = phase === "read" ? [located] : [];
  const { calls, account, identity, unmount } = await setup(...prefix, lostReply, signedCollection);
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(0);
  identity.id = ticket;
  await act(async () => { await account.check(); });
  fireEvent(window, new Event("online"));
  await advanceTime(8000);
  expect(calls.map(c => c.action)).toEqual([...prefix.map(() => "locate"), phase]);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
});

it.each(["locate", "read"])("never retries a trusted %s refusal on reconnect", async phase => {
  const denied = (_: unknown, id: string) => new Response(
    JSON.stringify({ data: null, errors: [{ code: "forbidden" }], warnings: [] }),
    { status: 403, headers: { "Content-Type": "application/json", "X-GML-Request-ID": id, "X-GML-Error-Class": "authorization_denied" } });
  const prefix = phase === "read" ? [located] : [];
  const { calls, account, unmount } = await setup(...prefix, denied);
  unmount();
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/requires current approval/);
  fireEvent(window, new Event("online"));
  await advanceTime(8000);
  expect(calls.map(c => c.action)).toEqual([...prefix.map(() => "locate"), phase]);
});

it("does not restart a located collection when its first read unexpectedly reports ready", async () => {
  const { calls, account, unmount } = await setup(located, comparison);
  unmount();
  render(<StudyCommands account={account} restore />);
  await screen.findByText(/Collection status unconfirmed/);
  expect(calls.map(c => c.action)).toEqual(["locate", "read"]);
  expect(screen.queryByText(collect)).toBeNull();
});

it.each([
  { next: acceptedPanel, text: /Blind review accepted/ },
  { next: { ...acceptedPanel, panel: "inactive" }, text: /Blind review is inactive/ },
  { next: { ...acceptedPanel, panel: "reconcile" }, text: /Blind review may still be running/ },
  { next: panel, text: /Blind review status unconfirmed/ },
  { next: { ...ready, lane: 0 }, text: /Blind review status unconfirmed/ },
  { next: completePanel, text: /Review recorded/ }
])("only reads a located panel after reopening %#", async ({ next, text }) => {
  const { calls, account, unmount } = await setup(located, next);
  unmount();
  render(<StudyCommands account={account} restore />);
  await screen.findByText(text);
  expect(screen.queryByText(/Start background|Run this window|Submit plan|Register approved/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["locate", "read"]);
});

it.each([panel, { ...acceptedPanel, ticket: permission }, { ...ready, lane: 0, status: "blocked" },
  { ...completePanel, ticket: permission }, comparison])("blocks an ambiguous blind review readback %#", async next => {
  const { calls } = await setup(panel, lostReply, next);
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/Blind review status unconfirmed/);
  expect(screen.queryByText(/Start background|Run this window|Start comparison|Open edition/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
});

it.each([recorded, { ...panelReceipt, cursor: initial.cursor }, { ...panelReceipt, ticket: permission },
  { ...panelReceipt, details: "restricted" }])("rejects the wrong blind review receipt %#", async reply => {
  const { calls } = await setup(panel, reply);
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/failed validation/);
  expect(screen.queryByText(/restricted|Blind review accepted|Start background|Run this window/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
});

const pendingPanel = { ...acceptedPanel, panel: "recovering" };
const intent = { ...panelReceipt, status: "recovering" };
const after = (ms: number, value: unknown) => () => new Promise(resolve => setTimeout(resolve, ms, value));

it.each(([30_000, 120_000, 180_000] as const).flatMap(limit =>
  [30_023, 60_000, 119_999, 120_000, 120_001, 150_000, 180_000].map(delay => ({ limit, delay }))
))("waits $limit ms for a $delay ms panel start with one advance", async ({ limit, delay }) => {
  const { calls } = await setupWithWait(limit, panel, after(delay, intent), acceptedPanel);
  await click("Check status");
  const button = await screen.findByText(startPanel);
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.useFakeTimers();
  fireEvent.click(button);
  fireEvent.click(button);
  await advanceTime(Math.min(limit, delay) - 1);
  expect(screen.getByRole("status")).toHaveFocus();
  expect(screen.getByRole("status")).toHaveTextContent(/Submitting the blind review request once/);
  await advanceTime(Math.abs(limit - delay) + 1);
  const timedOut = delay >= limit;
  expect(calls.map(c => c.action)).toEqual(timedOut ? ["read", "advance", "read"] : ["read", "advance"]);
  expect(screen.getByRole("status")).toHaveTextContent(timedOut ? /Blind review accepted/ : /Start request recorded/);
  expect(screen.queryByText(startPanel)).toBeNull();
  expect(log).toHaveBeenCalledTimes(timedOut ? 1 : 0);
  if (timedOut) {
    expect(JSON.parse(log.mock.calls[0][1])).toMatchObject({
      phase: "waiting_headers", deadlineMs: limit, elapsedMs: limit, operation: "panelStart", reason: "timeout"
    });
  }
});

it("bounds a delayed response body with the original start deadline, then checks status separately", async () => {
  const stream = new ReadableStream<Uint8Array>();
  const headers = { "Content-Type": "application/json" };
  const { calls } = await setup(panel, after(100_000, new Response(stream, { headers })), after(51_000, pendingPanel));
  await click("Check status");
  const button = await screen.findByText(startPanel);
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(119_999);
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
  await advanceTime(1);
  expect(screen.getByRole("status")).toHaveTextContent(/Timed out waiting for a start receipt/);
  expect(JSON.parse(log.mock.calls[0][1])).toMatchObject({
    phase: "reading_body", deadlineMs: 120_000, elapsedMs: 120_000, operation: "panelStart", reason: "timeout"
  });
  await advanceTime(51_000);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.getByRole("status")).toHaveTextContent(/Start request recorded.*Do not resubmit/);
  expect(screen.queryByText(startPanel)).toBeNull();
});

it("uses a single read budget across panel reconnection and backoff", async () => {
  const { calls, account, unmount } = await setup({ ...located, panel: true },
    async () => { await after(40_000, null)(); return lostReply(); }, after(80_000, acceptedPanel));
  unmount();
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  vi.useFakeTimers();
  render(<StudyCommands account={account} restore />);
  await advanceTime(119_999);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  await advanceTime(1);
  expect(screen.getByRole("status")).toHaveTextContent(/not resubmitted/);
  expect(JSON.parse(log.mock.calls[1][1])).toMatchObject({
    deadlineMs: 79_000, elapsedMs: 79_000, operation: "panelRead", reason: "timeout"
  });
  fireEvent(window, new Event("online"));
  await advanceTime(240_000);
  expect(calls.map(c => c.action)).toEqual(["locate", "read", "read"]);
  expect(screen.queryByText(/Blind review accepted|Start background/)).toBeNull();
});

it.each([
  [200, "", "panel_missing_body"], [204, null, "panel_missing_body"], [200, '{"data":', "panel_decode"],
  [502, "<html>upstream error</html>", null], [504, "gateway", null]
] as const)("finds the original panel after an unreadable %i response %#", async (status, body, check) => {
  const headers = { "Content-Type": status >= 500 ? "text/html" : "application/json" };
  const { calls } = await setup(panel, new Response(body, { status, headers }), acceptedPanel);
  const log = vi.spyOn(console, "warn").mockImplementation(() => undefined);
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/Blind review accepted/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.queryByText(startPanel)).toBeNull();
  expect(JSON.parse(log.mock.calls[0][1])).toMatchObject({ operation: "panelStart", httpStatus: status, check });
});

const panelDenied = (_: unknown, id: string) => new Response(
  JSON.stringify({ data: null, errors: [{ code: "forbidden" }], warnings: [] }),
  { status: 403, headers: { "Content-Type": "application/json", "X-GML-Request-ID": id, "X-GML-Error-Class": "authorization_denied" } });

const registrationCursor = (seal: string) =>
  createHash("sha256").update(JSON.stringify(["panel-registration-v2", seal])).digest("hex");
const waitingForLink = { ...ready, status: "blocked", cursor: registrationCursor(registration) };

it.each([
  { language: "en", register: "Register approved plan", read: "Check status", note: /Plan registered.*sealed research/ },
  { language: "zh-CN", register: "登记已批准的计划", read: "核对状态", note: /计划已登记.*已封存的研究成果/ },
  { language: "zh-TW", register: "登記已核准的計畫", read: "核對狀態", note: /計畫已登記.*已封存的研究成果/ }
] as const)("shows only a status check while the sealed pair is being linked in $language",
async ({ language, register, read, note }) => {
  const { calls, account, unmount } = await setup(recorded, waitingForLink, waitingForLink);
  unmount();
  render(<InterfaceLanguageProvider initialLanguage={language}><StudyCommands account={account} /></InterfaceLanguageProvider>);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: registration } });
  for (const action of [register, read]) {
    await click(action);
    await screen.findByText(note);
    expect(screen.getByRole("status")).not.toHaveTextContent(/Stopped|已停止|Research 1|研究 1/);
    expect(screen.getByRole("button")).toHaveAccessibleName(read);
  }
  expect(calls.map(c => c.action)).toEqual(["register", "read", "read"]);
});

it.each([
  { ...waitingForLink, cursor: registrationCursor("a".repeat(64)) },
  { ...waitingForLink, contacts: 1 },
  { ...waitingForLink, lane: 2 }
])("keeps a different blocked read distinct from registration %#", async value => {
  const { calls } = await setup(value);
  await click("Check status");
  await screen.findByText(/Stopped for verification/);
  expect(calls.map(c => c.action)).toEqual(["read"]);
});

it("drops a previous registration message if a fresh authenticated read is denied", async () => {
  const { calls } = await setup(waitingForLink, panelDenied);
  await click("Check status");
  await screen.findByText(/Plan registered/);
  await click("Check status");
  await screen.findByText(/requires current approval/);
  expect(screen.queryByText(/Plan registered|Start background|Register approved/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "read"]);
});

it.each([
  // A 403 alone cannot determine what the server accepted.
  { next: panel, text: /requires current approval/ },
  { next: acceptedPanel, text: /Blind review accepted/ },
  { next: pendingPanel, text: /Start request recorded/ },
  { next: panelDenied, text: /requires current approval/ },
  { next: { ...acceptedPanel, ticket: permission }, text: /Blind review status unconfirmed/ }
])("reconciles an HTTP 403 start under current authority with a single read %#", async ({ next, text }) => {
  const { calls } = await setup(panel, panelDenied, next, panel);
  await click("Check status");
  await click(startPanel);
  await screen.findByText(text);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(calls[2]).toEqual(calls[0]);
  expect(screen.queryByText(startPanel)).toBeNull();
  await click("Check status");
  await screen.findByText(/Blind review status unconfirmed/);
  expect(screen.queryByText(startPanel)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "read"]);
});

it.each(["start", "read"])("invalidates the session at 401 headers during panel %s and stops", async phase => {
  const unauthorized = new Response("{}", { status: 401, headers: { "Content-Type": "application/json" } });
  const { calls, account } = await setup(panel, ...(phase === "start" ? [unauthorized] : [lostReply, unauthorized]));
  await click("Check status");
  const button = await screen.findByText(startPanel);
  const epoch = account.snapshot().epoch;
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(150_000);
  expect(account.snapshot()).toMatchObject({ status: "anonymous", epoch: epoch + 1 });
  expect(calls.map(c => c.action)).toEqual(phase === "start" ? ["read", "advance"] : ["read", "advance", "read"]);
  expect(screen.queryByText(/Start background|Blind review accepted/)).toBeNull();
});

it("waits for fresh session verification before checking an unclassified 403", async () => {
  const denied = new Response("{}", { status: 403, headers: { "Content-Type": "application/json" } });
  const { calls, account, checks } = await setup(panel, denied, acceptedPanel);
  const epoch = account.snapshot().epoch;
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/Blind review accepted/);
  expect(account.snapshot()).toMatchObject({ status: "authenticated", epoch });
  expect(checks).toEqual([0, 2]);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.queryByText(startPanel)).toBeNull();
});

it("does not check a refused start after the original login is replaced", async () => {
  const { calls, account, identity } = await setup(panel, () => {
    identity.id = ticket;
    return new Response("{}", { status: 403, headers: { "Content-Type": "application/json" } });
  });
  await click("Check status");
  const button = await screen.findByText(startPanel);
  vi.useFakeTimers();
  const epoch = account.snapshot().epoch;
  fireEvent.click(button);
  await advanceTime(150_000);
  expect(account.snapshot().epoch).not.toBe(epoch);
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
  expect(screen.queryByText(/Start background|Blind review accepted/)).toBeNull();
});

it("keeps a newly recorded panel read-only after late or conflicting readbacks", async () => {
  const { calls, account } = await setup(panel, intent, pendingPanel, acceptedPanel, { ...acceptedPanel, ticket: permission });
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/Start request recorded/);
  await expect(command(account, registration, { action: "advance", position: panel } as Instruction,
    new AbortController().signal, vi.fn(), () => false, vi.fn())).rejects.toThrow("Only check the original panel.");
  await click("Check status");
  await screen.findByText(/Start request recorded/);
  await click("Check status");
  await screen.findByText(/Blind review accepted/);
  await click("Check status");
  await screen.findByText(/Blind review status unconfirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "read", "read"]);
  expect(screen.queryByText(startPanel)).toBeNull();
});

it.each([
  { language: "en", state: /Start request recorded.*Do not resubmit/ },
  { language: "zh-CN", state: /已登记盲评启动请求.*勿重复提交/ },
  { language: "zh-TW", state: /已登記盲評啟動請求.*勿重複送出/ }
] as const)("restores a pending start read-only in $language", async ({ language, state }) => {
  const { calls, account, unmount } = await setup({ ...located, panel: true }, pendingPanel);
  unmount();
  render(<InterfaceLanguageProvider initialLanguage={language}><StudyCommands account={account} restore /></InterfaceLanguageProvider>);
  await screen.findByText(state);
  expect(screen.getAllByRole("button")).toHaveLength(1);
  expect(calls.map(c => c.action)).toEqual(["locate", "read"]);
});

it.each([{ ...located, panel: false }, { ...located, panel: true, extra: 1 }, { found: false, panel: true }])(
  "rejects a malformed panel discovery %#", async next => {
    const { calls, account, unmount } = await setup(next);
    unmount();
    render(<StudyCommands account={account} restore />);
    await screen.findByText(/failed validation/);
    expect(calls.map(c => c.action)).toEqual(["locate"]);
  });

it.each([{ ...pendingPanel, contacts: 1 }, { ...pendingPanel, status: "advance" },
  { ...panel, panel: "accepted" }, { ...acceptedPanel, lane: 2 }, { ...acceptedPanel, panel: "absent" },
  { ...acceptedPanel, panel: "other" }, { ...completePanel, panel: "accepted" }])(
  "rejects a mismatched panel and phase %#", async next => {
    const { calls } = await setup(next);
    await click("Check status");
    await screen.findByText(/failed validation/);
    expect(screen.queryByText(/Start background|Run this window|Open edition/)).toBeNull();
    expect(calls.map(c => c.action)).toEqual(["read"]);
  });

it("lets the user stop a slow status read without discarding the original blind review", async () => {
  const { calls } = await setup(panel, panelDenied, after(20_433, pendingPanel), panel, acceptedPanel);
  await click("Check status");
  const button = await screen.findByText(startPanel);
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(1500);
  expect(screen.getByRole("status")).toHaveTextContent(/Start returned HTTP 403/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  fireEvent.click(screen.getByText("Stop checking progress"));
  expect(screen.getByRole("status")).toHaveFocus();
  expect(screen.getByRole("status")).toHaveTextContent(/Progress checks stopped.*does not cancel/);
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: "" } });
  fireEvent.change(input, { target: { value: registration } });
  expect(screen.getAllByRole("button")).toHaveLength(1);
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Blind review status unconfirmed/);
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(21_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Blind review accepted/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "read", "read"]);
});

it("recovers the original panel on reconnect after the usual backoffs without a second write", async () => {
  const { calls } = await setup(panel, lostReply, lostReply, acceptedPanel);
  await click("Check status");
  const button = await screen.findByText(startPanel);
  const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(23_000);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  online.mockReturnValue(true);
  fireEvent(window, new Event("online"));
  fireEvent(window, new Event("online"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Blind review accepted/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "read"]);
});

it("keeps the receipt byte cap and prevents replay after a malformed receipt", async () => {
  const oversize = new Response(" ".repeat(16_385), { headers: { "Content-Type": "application/json" } });
  const { calls } = await setup(panel, oversize, panel);
  await click("Check status");
  await click(startPanel);
  await screen.findByText(/failed validation/);
  expect(screen.getByRole("status")).toHaveTextContent(/Do not resubmit/);
  await click("Check status");
  await screen.findByText(/Blind review status unconfirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  expect(screen.queryByText(startPanel)).toBeNull();
});

it("keeps a legacy manual panel separate from an explicit background start", async () => {
  const { calls } = await setup({ ...ready, lane: 0 }, recorded,
    { ...panel, cursor: initial.cursor });
  await start();
  await screen.findByText(startPanel);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
});

it("never sends an obsolete recovery instruction from an untyped caller", async () => {
  const { account, calls } = await setup();
  const stale = { action: "resume", ticket, expected: comparison.cursor } as unknown as Instruction;
  await expect(command(account, registration, stale, new AbortController().signal,
    vi.fn(), () => false, vi.fn())).rejects.toThrow("Unsupported study command.");
  expect(calls).toEqual([]);
});

it("restores the signed-in account's durable task without stored identifiers or a new submission", async () => {
  const { calls, account, unmount } = await setup({ found: true, registration },
    { ...comparison, collection: "running" }, progress("approved"), signedCollection);
  unmount();
  render(<StudyCommands account={account} restore />);
  await screen.findByText(/Independent sign-off confirmed/);
  expect(calls.map(c => c.action)).toEqual(["locate", "read", "progress", "read"]);
  expect(screen.getByRole("textbox")).toHaveValue(registration);
});

it("finds the same panel without another start when the page closed before acknowledgement", async () => {
  let finish!: (data: unknown) => void;
  const delayed = new Promise(resolve => { finish = resolve; });
  const { calls, unmount, account } = await setup(panel, () => delayed, located, acceptedPanel);
  await click("Check status");
  await click(startPanel);
  await waitFor(() => expect(calls).toHaveLength(2));
  unmount();
  render(<StudyCommands account={account} restore />);
  await screen.findByText(/Blind review accepted/);
  await act(async () => { finish(panelReceipt); await delayed; });
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "locate", "read"]);
  expect(screen.queryByText(/Start background|Run this window/)).toBeNull();
});

it("never carries blind review recovery across a different login", async () => {
  const { calls, unmount, account, identity } = await setup(panel, lostReply, lostReply, { found: false });
  await click("Check status");
  const button = await screen.findByText(startPanel);
  vi.useFakeTimers();
  fireEvent.click(button);
  await advanceTime(0);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  identity.id = ticket;
  await act(async () => { await account.check(); });
  unmount();
  render(<StudyCommands account={account} restore />);
  fireEvent(window, new Event("online"));
  await advanceTime(8000);
  expect(screen.getByRole("textbox")).toHaveValue("");
  expect(screen.queryByText(/Blind review accepted|Start background|Run this window/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "locate"]);
});

it("keeps a late discovery from replacing a manual choice", async () => {
  let finish!: (data: unknown) => void;
  const pending = new Promise(resolve => { finish = resolve; });
  const { calls, account, unmount } = await setup(() => pending);
  unmount();
  render(<StudyCommands account={account} restore />);
  await waitFor(() => expect(calls).toHaveLength(1));
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: "8".repeat(64) } });
  await act(async () => { finish({ found: true, registration }); await pending; });
  expect(input).toHaveValue("8".repeat(64));
  expect(calls.map(c => c.action)).toEqual(["locate"]);
});

it("distinguishes a server outcome that needs checking from a lost connection", async () => {
  const unsure = (_: unknown, id: string) => new Response(
    JSON.stringify({ data: null, errors: [{ code: "service_unavailable" }], warnings: [] }),
    { status: 503, headers: { "Content-Type": "application/json", "X-GML-Request-ID": id, "X-GML-Error-Class": "outcome_unknown" } });
  const { calls } = await setup(comparison, progress("accepted"), unsure, progress("unknown"));
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/service could not confirm/);
  await advanceTime(4000);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress", "progress"]);
});

it("submits once and only reads while the service waits for observation and takes over", async () => {
  const { calls, checks } = await setup(comparison, progress("accepted"), progress("observing"),
    progress("observing"), progress("resumable"), progress("running"), progress("proposed"),
    progress("approved"), signedCollection);
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(0);
  expect(checks).toEqual([0, 3]);
  expect(screen.getByRole("status")).toHaveTextContent(/new independent observation.*Do not resubmit/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress", "progress"]);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/service is taking over.*Do not resubmit/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Collection accepted/);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Waiting for independent sign-off/);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
  expect(calls).toHaveLength(9);
  for (const call of calls.slice(2, -1)) expect(call).toEqual({ ...calls[1], action: "progress" });
  expect(calls.at(-1)?.action).toBe("read");
  expect(checks).toEqual([0, 3]);
});

it("rechecks only the original task after a lost reply, route change and repeated handoff statuses", async () => {
  const { calls, account, checks, unmount } = await setup(resumable, progress("resumable"),
    lostReply, progress("resumable"), progress("resumable"), progress("approved"), signedCollection);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  unmount();
  render(<StudyCommands account={account} />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: registration } });
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/service is taking over/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "progress", "progress", "progress", "progress", "progress", "read"]);
  for (const call of calls.slice(1, -1)) expect(call).toEqual({ ...calls[0], action: "progress", ticket, expected: comparison.cursor });
  expect(checks).toEqual([0, 2, 4]);
});

it.each(["resumable", "observing"])("drops %s progress after a session changes during confirmation", async collection => {
  const { calls, checks, identity, account } = await setup({ ...comparison, collection }, progress(collection));
  const permit = account.lease();
  identity.id = ticket;
  await click("Check status");
  await screen.findByText(/Collection status unconfirmed/);
  expect(permit.current()).toBe(false);
  expect(checks).toEqual([0, 2]);
  expect(calls.map(c => c.action)).toEqual(["read", "progress"]);
});

it.each([progress("unknown"), progress("ready"), { ...progress("resumable"), ticket: permission },
  { ...progress("resumable"), cursor: initial.cursor }, { ...progress("observing"), ticket: permission },
  { ...progress("observing"), cursor: initial.cursor }])(
  "stops after an uncertain or unrelated second status %#", async result => {
    const { calls, checks } = await setup(resumable, progress("resumable"), result);
    await click("Check status");
    await screen.findByText(/unconfirmed/);
    expect(checks).toEqual([0, 2]);
    expect(calls.map(c => c.action)).toEqual(["read", "progress", "progress"]);
    expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  }
);

it.each(["resumable", "observing", "running"])("rejects %s after a proposal", async status => {
  const { calls, checks } = await setup(resumable, progress("proposed"), progress(status));
  vi.useFakeTimers();
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Collection status unconfirmed/);
  expect(checks).toEqual([0]);
  expect(calls.map(c => c.action)).toEqual(["read", "progress", "progress"]);
});

it("does not follow a stale handoff after a lost sign-off read and remount", async () => {
  const { calls, account, unmount } = await setup(
    resumable, progress("approved"), lostReply, progress("observing")
  );
  vi.useFakeTimers();
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  unmount();
  render(<StudyCommands account={account} />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: registration } });
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Collection status unconfirmed/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "progress", "read", "progress"]);
});

it("stops local checks when the operator pauses during the second read", async () => {
  let release!: (value: unknown) => void;
  const pending = new Promise(resolve => { release = resolve; });
  const { calls } = await setup(resumable, progress("resumable"), () => pending);
  await click("Check status");
  await waitFor(() => expect(calls).toHaveLength(3));
  await click("Stop checking progress");
  release(progress("resumable"));
  await screen.findByText(/does not cancel collection/);
  expect(calls.map(c => c.action)).toEqual(["read", "progress", "progress"]);
});

it("requires an explicit start and a new cursor after independent collection sign-off", async () => {
  const previous = { ...ready, lane: 2, contacts: 24, cursor: "8".repeat(64) };
  const { calls } = await setup(previous, { status: "answered" }, comparison, progress("accepted"),
    progress("approved"), signedCollection, { status: "wait" }, { ...previous, contacts: 25 });
  await start();
  expect(await screen.findByText(collect)).toHaveAccessibleDescription(/observer.*charges/);
  expect(screen.getByRole("status")).toHaveFocus();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read"]);
  await click(collect);
  await screen.findByText(/Independent sign-off confirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "read", "advance", "progress", "read"]);
  expect(calls[3]).toMatchObject({ ticket, expected: comparison.cursor });
  expect(calls[4]).toEqual({ ...calls[3], action: "progress" });
  await click("Run this window");
  await screen.findByText(/Paused/);
  expect(calls.filter(c => c.action === "advance").map(c => c.expected))
    .toEqual([previous.cursor, comparison.cursor, signedCollection.cursor]);
});

it("recovers lost submission and progress replies by reading only the original request", async () => {
  const { calls } = await setup(comparison, lostReply, lostReply, progress("running"),
    progress("proposed"), progress("approved"), signedCollection);
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  expect(screen.queryByText(/private transport detail/)).toBeNull();
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Collection accepted/);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Waiting for independent sign-off/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress", "progress", "progress", "progress", "read"]);
  for (const call of calls.slice(2, -1)) expect(call).toEqual({ ...calls[1], action: "progress" });
});

it("reconnects after the status connection drops 62 seconds into an accepted collection", async () => {
  const disconnect = () => new Promise((_resolve, reject) =>
    setTimeout(() => reject(new TypeError("synthetic disconnect")), 2000));
  const { calls } = await setup(comparison, progress("accepted"), ...Array(15).fill(progress("running")),
    disconnect, progress("proposed"), progress("approved"), signedCollection);
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(61_999);
  expect(screen.getByRole("status")).toHaveTextContent(/Collection accepted/);
  await advanceTime(1);
  expect(screen.getByRole("status")).toHaveTextContent(/Connection or reply lost/);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Waiting for independent sign-off/);
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/Independent sign-off confirmed/);
  expect(calls.filter(c => c.action === "advance")).toHaveLength(1);
  expect(calls.at(-1)?.action).toBe("read");
  for (const call of calls.slice(2, -1)) expect(call).toEqual({ ...calls[1], action: "progress" });
});

it("keeps the request binding after local polling expires and rechecks without resubmitting", async () => {
  const { calls } = await setup(comparison, progress("accepted"), ...Array(60).fill(progress("running")),
    progress("unknown"));
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(240_000);
  expect(screen.getByRole("status")).toHaveTextContent(/Progress checks timed out/);
  expect(calls.filter(c => c.action === "progress")).toHaveLength(60);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/outcome is uncertain/);
  expect(calls.at(-1)).toEqual({ ...calls[1], action: "progress" });
  expect(calls.filter(c => c.action === "advance")).toHaveLength(1);
});

it("times out an unacknowledged submission at 30 seconds and never replays it after a late response", async () => {
  let finish!: (value: unknown) => void;
  const delayed = new Promise(resolve => { finish = resolve; });
  const { calls } = await setup(comparison, () => delayed, progress("ready"), progress("running"), progress("unknown"));
  await click("Check status");
  await screen.findByText(collect);
  vi.useFakeTimers();
  fireEvent.click(screen.getByText(collect));
  await advanceTime(29_999);
  expect(calls.map(c => c.action)).toEqual(["read", "advance"]);
  await advanceTime(1);
  expect(screen.getByRole("status")).toHaveTextContent(/Acceptance unconfirmed/);
  finish(progress("accepted"));
  await advanceTime(8_000);
  expect(screen.getByRole("status")).toHaveTextContent(/outcome is uncertain/);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress", "progress", "progress"]);
});

it("reconnects to an already running collection and pauses only local checks", async () => {
  const { calls } = await setup({ ...comparison, collection: "running" }, progress("proposed"),
    progress("sealed"), { ...ready, lane: 2, contacts: 25, cursor: initial.cursor, head: "f".repeat(64) });
  vi.useFakeTimers();
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(screen.getByRole("status")).toHaveTextContent(/Waiting for independent sign-off/);
  fireEvent.click(screen.getByText("Stop checking progress"));
  await advanceTime(4000);
  expect(screen.getByRole("status")).toHaveTextContent(/does not cancel collection/);
  fireEvent.click(screen.getByText("Check status"));
  await advanceTime(0);
  expect(calls.map(c => c.action)).toEqual(["read", "progress", "progress", "read"]);
  expect(screen.getByText("Run this window")).toBeEnabled();
});

it.each(["authorization_denied", "precondition"])("stops polling on a trusted %s refusal", async reason => {
  const denied = (_calls: unknown, id: string) => new Response(
    JSON.stringify({ data: null, errors: [{ code: "forbidden" }], warnings: [] }),
    { status: 403, headers: { "Content-Type": "application/json", "X-GML-Request-ID": id, "X-GML-Error-Class": reason } });
  const { calls, account } = await setup(comparison, progress("accepted"), denied);
  await click("Check status");
  await click(collect);
  await screen.findByText(reason === "authorization_denied" ? /requires current approval/ : /step is not ready/);
  expect(account.snapshot().status).toBe("authenticated");
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress"]);
  expect(screen.queryByText(/Run this window|Start comparison/)).toBeNull();
});

it.each([
  [{ ...progress("accepted"), ticket: permission }, null, null],
  [progress("accepted"), { ...progress("approved"), cursor: initial.cursor }, null],
  [progress("accepted"), { ...progress("running"), text: "restricted" }, null],
  [progress("accepted"), progress("approved"), { ...signedCollection, cursor: comparison.cursor }],
  [progress("accepted"), progress("approved"), { ...signedCollection, contacts: 26 }],
  [progress("accepted"), progress("approved"), { ...signedCollection, ticket: permission }],
  [progress("accepted"), progress("approved"), { ...signedCollection, head: initial.cursor }]
])("rejects mismatched collection responses without advancing %#", async (reply, check, next) => {
  const { calls } = await setup(comparison, reply, check, next);
  await click("Check status");
  await click(collect);
  await screen.findByText(/unconfirmed/);
  expect(screen.queryByText(/restricted|Run this window|Start comparison/)).toBeNull();
  expect(calls.filter(c => c.action === "advance")).toHaveLength(1);
});

it.each([{ lane: 1 }, { status: "inventory" }, { collection: "unknown" }, { collection: "other" },
  { lane: 1, collection: "observing" }, { status: "blocked", collection: "resumable" }])(
  "rejects an unrelated collection phase %#", async changed => {
    const { calls } = await setup({ ...comparison, ...changed });
    await click("Check status");
    await screen.findByText(/Result unconfirmed/);
    expect(calls.map(c => c.action)).toEqual(["read"]);
  }
);

it("discards late progress when the original session has ended", async () => {
  let finish!: (value: unknown) => void;
  const delayed = new Promise(resolve => { finish = resolve; });
  const { calls, account } = await setup(comparison, progress("accepted"), () => delayed, signedCollection);
  await click("Check status");
  await click(collect);
  await waitFor(() => expect(calls).toHaveLength(3));
  await act(async () => {
    account.invalidate();
    finish(progress("approved"));
    await delayed;
  });
  expect(calls.map(c => c.action)).toEqual(["read", "advance", "progress"]);
  expect(screen.queryByText(/Independent sign-off confirmed|Run this window|Start comparison/)).toBeNull();
});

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

it.each([
  { next: panel, valid: true },
  { next: { ...panel, ticket: permission }, valid: false },
  { next: { ...panel, contacts: 1 }, valid: false },
  { next: { ...ready, lane: 0 }, valid: false }
])("requires the planned blind review ticket and a separate verified start %#", async ({ next, valid }) => {
  const before = { ...ready, lane: 0, status: "enter", ticket: "00000000-0000-0000-0000-000000000003",
    cursor: initial.cursor, planned: ticket };
  const { calls } = await setup(before, recorded, next, panelReceipt);
  await click("Check status");
  fireEvent.change(await screen.findByLabelText("Operator decision ID"), { target: { value: permission } });
  await click("Open approved window");
  await screen.findByText(valid ? startPanel : /Result unconfirmed/);
  expect(calls.map(c => c.action)).toEqual(["read", "enter", "read"]);
  expect(calls[1]).toMatchObject({ ticket, permission, lane: "0", expected: before.cursor });
  expect(screen.queryByText("Run this window")).toBeNull();
  if (!valid) {
    expect(screen.queryByText(startPanel)).toBeNull();
    return;
  }
  await click(startPanel);
  await screen.findByText(/Blind review accepted/);
  expect(calls.map(c => c.action)).toEqual(["read", "enter", "read", "advance"]);
  expect(calls[3]).toEqual({ action: "advance", experiment: "controlled-pair-v1",
    registration, ticket, expected: panel.cursor });
});

it.each([{ ...initial, planned: "bad" }, { ...ready, planned: ticket },
  { ...ready, status: "enter", lane: 0, planned: ticket },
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

it.each([[2, 1], [2, 2], [3, 0]])("checks %i inherited answers with %i current contacts", async (inherited, contacts) => {
  const draft = { ...ready, lane: 2, status: "inventory", contacts };
  const { calls } = await setup({ ...draft, inherited, review: "prepare" },
    { status: "wait" }, { ...draft, inherited, review: "waiting" }, { ...draft, cursor: "d".repeat(64) });
  await click("Check status");
  await click("Start independent check");
  await screen.findByText(/Awaiting independent sign-off/);
  await click("Check status");
  expect(await screen.findByText("Apply approved scoring list")).toBeEnabled();
  expect(calls.map(c => c.action)).toEqual(["read", "inventory", "read", "read"]);
});

it.each([{ lane: 2, contacts: 2 }, { lane: 3, contacts: 7 }, { lane: 2, contacts: 0, inherited: 2 },
  { lane: 2, contacts: 2, inherited: 1 }, { lane: 1, contacts: 0, inherited: 2 },
  { lane: 1, contacts: 0, inherited: 3 }, { lane: 2, contacts: 1, inherited: 3 }, { lane: 2, contacts: 0, inherited: 4 }
])("rejects an impossible draft %#", async value => {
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

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import { BffTransport } from "./bffTransport";
import { createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, selectedIgdbResearchObject, selectedIgdbSteamResearchObject } from "./test/automaticResearchReportFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const json = (data: unknown, errors: unknown[] = [], status = 200) => new Response(
  JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((yes) => { resolve = yes; });
  return { promise, resolve };
}
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((account) => account.dispose())); accounts.length = 0; vi.restoreAllMocks(); vi.useRealTimers(); });

async function waitingFor(family: "feedback" | "store") {
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  const response = deferred<Response>();
  const settled = vi.fn();
  const start = Date.now();
  const paired = {
    operation: family === "feedback" ? "research_report_igdb_steam_store_player_feedback_browser_page_pairing"
      : "research_report_igdb_steam_store_browser_page_pairing",
    pairing_id: "B".repeat(22), pairing_token: "C".repeat(43), bridge_nonce: "D".repeat(22),
    expires_at: new Date(start + 1000).toISOString(), capture_protocol: "steam_store_browser_parser_capsule_v1",
    research_object: { igdb_id: selectedIgdbSteamResearchObject.igdbId,
      selected_title: selectedIgdbSteamResearchObject.selectedTitle, steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
      steam_expected_title: selectedIgdbSteamResearchObject.steamExpectedTitle,
      research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision }
  };
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(json(active));
    if (String(input) === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention: {
      policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }));
    const body = JSON.parse(String(init?.body));
    if (body.handoff_stage === "begin") return Promise.resolve(json(paired));
    if (body.handoff_stage === "submit") return response.promise;
    return Promise.resolve(json(null, [{ code: "source_age_gate_required",
      message: "Steam requires an age-gate action. Explicitly begin browser continuation in this application session." }], 409));
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
  vi.setSystemTime(start);
  const content = (revision = selectedIgdbSteamResearchObject.researchObjectRevision, shown = true, bound = true) => <AccountSessionBoundary account={account}>
    <AutomaticResearchReportWorkspace active surface={shown ? "selected" : "hidden"} selectedResearchObject={selectedIgdbResearchObject}
      selectedIgdbSteamResearchObject={bound ? { ...selectedIgdbSteamResearchObject, researchObjectRevision: revision } : null}
      onClearSteamBinding={() => view.rerender(content(revision, shown, false))}
      onSteamReportResultChange={settled} />
  </AccountSessionBoundary>;
  let view!: ReturnType<typeof render>;
  await act(async () => { view = render(content()); });
  await act(async () => { fireEvent.click(screen.getByText(family === "store" ? "Generate Steam Store report" : "Generate report", { selector: "button" })); });
  let queuedExpiry!: () => void;
  const schedule = setTimeout;
  const expirySpy = vi.spyOn(window, "setTimeout").mockImplementation((handler, delay, ...args) => {
    if (delay === 1000 && typeof handler === "function") queuedExpiry = () => handler(...args);
    return schedule(handler, delay, ...args);
  });
  try {
    await act(async () => { fireEvent.click(screen.getByText("Prepare browser handoff", { selector: "button" })); });
  } finally { expirySpy.mockRestore(); }
  expect(document.getElementById("gmi-steam-page-handoff-marker")).toHaveAttribute("data-expires-at", paired.expires_at);
  expect(queuedExpiry).toBeTypeOf("function");
  const message = { type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
    capture_protocol: paired.capture_protocol, pairing_id: paired.pairing_id, bridge_nonce: paired.bridge_nonce,
    steam_app_id: paired.research_object.steam_app_id, research_object_revision: paired.research_object.research_object_revision,
    page_url: "https://store.steampowered.com/app/" + paired.research_object.steam_app_id + "/",
    page_html: "<html>Synthetic initial capture</html>" };
  const send = () => window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
  const submissions = () => fetcher.mock.calls.filter(([, init]) => init?.body && JSON.parse(String(init.body)).handoff_stage === "submit");
  const { history_capture: omitted, ...result } = family === "feedback"
    ? createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData()
    : createSelectedIgdbSteamBrowserResearchReportRunData();
  expect(omitted).toBe("not_configured");
  const success = () => json({ result, history_capture: { status: "saved", report_id: result.run_metadata.report_id,
    detail_path: "/api/v1/reports/" + result.run_metadata.report_id } });
  const begins = () => fetcher.mock.calls.filter(([, init]) => init?.body && JSON.parse(String(init.body)).handoff_stage === "begin");
  return { account, fetcher, response, settled, start, send, queuedExpiry, submissions, begins, success, view, content };
}

describe.each(["feedback", "store"] as const)("G18F.2 %s settlement through the real workspace and BFF transport", (family) => {
  const waiting = () => waitingFor(family);
  it.each(["idle", "checking"] as const)("expires an unconsumed pairing while %s without dispatch", async (state) => {
    const flow = await waiting(), fresh = deferred<Response>();
    expect(screen.queryByText("Expired")).toBeNull();
    let checking: Promise<void> | undefined;
    if (state === "checking") {
      flow.fetcher.mockReturnValueOnce(fresh.promise);
      act(() => { checking = flow.account.check(); });
      act(flow.send);
    }
    await act(async () => { await vi.advanceTimersByTimeAsync(1001); });
    act(flow.send);
    expect(flow.submissions()).toHaveLength(0);
    if (checking) await act(async () => { fresh.resolve(json(active)); await checking; });
    expect(screen.getByText("Expired")).toBeVisible();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    act(flow.send);
    expect(flow.submissions()).toHaveLength(0);
    expect(flow.begins()).toHaveLength(1);
  });
  it.each(["capture first", "timer first"] as const)("settles the queued callback race once: %s", async (order) => {
    const flow = await waiting();
    act(() => {
      vi.setSystemTime(flow.start + 999);
      if (order === "capture first") { flow.send(); flow.send(); }
      vi.setSystemTime(flow.start + 1001);
      flow.queuedExpiry();
      flow.send();
    });
    if (order === "capture first") {
      expect(flow.submissions()).toHaveLength(1);
      expect(flow.submissions()[0][1]!.signal!.aborted).toBe(false);
      expect(screen.queryByText("Expired")).toBeNull();
      expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
      await act(async () => { flow.response.resolve(flow.success()); });
      expect(flow.settled).toHaveBeenCalledTimes(1);
      act(() => { flow.queuedExpiry(); flow.send(); });
      expect(screen.getByText("Completed")).toBeVisible();
      expect(flow.submissions()).toHaveLength(1);
    } else {
      expect(screen.getByText("Expired")).toBeVisible();
      expect(flow.submissions()).toHaveLength(0);
    }
  });
  it.each(["response first", "check first"] as const)("holds the submitted result across expiry and a same-session check: %s", async (order) => {
    const flow = await waiting(), fresh = deferred<Response>(), held = deferred<void>();
    const lease = flow.account.lease.bind(flow.account);
    vi.spyOn(flow.account, "lease").mockImplementation(() => {
      const permit = lease();
      return { ...permit, confirmed: (signal) => { held.resolve(); return permit.confirmed!(signal); } };
    });
    act(flow.send);
    const signal = flow.submissions()[0][1]!.signal!;
    flow.fetcher.mockReturnValueOnce(fresh.promise);
    let checking!: Promise<void>;
    act(() => { checking = flow.account.check(); });
    await act(async () => { await vi.advanceTimersByTimeAsync(1001); });
    expect(signal.aborted).toBe(false);
    expect(flow.settled).not.toHaveBeenCalled();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(screen.queryByRole("region", { name: "Protected report workspace" })).toBeNull();
    act(flow.send);
    expect(flow.submissions()).toHaveLength(1);
    if (order === "response first") {
      await act(async () => { flow.response.resolve(flow.success()); await held.promise; });
      expect(flow.settled).not.toHaveBeenCalled();
      expect(screen.queryByText("Report generated and saved to your history")).toBeNull();
      await act(async () => { fresh.resolve(json(active)); await checking; });
    } else {
      await act(async () => { fresh.resolve(json(active)); await checking; });
      await act(async () => { flow.response.resolve(flow.success()); });
    }
    expect(flow.settled).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Report generated and saved to your history")).toBeVisible();
    expect(flow.fetcher).toHaveBeenCalledTimes(7);
    expect(flow.fetcher.mock.calls.filter(([input]) => String(input) === "/api/v1/reports")).toHaveLength(2);
  });
  it.each(["rotated c1", "new account", "pagehide"] as const)("rejects the original response and queued expiry after %s", async (change) => {
    const flow = await waiting(), fresh = deferred<Response>();
    act(flow.send);
    const signal = flow.submissions()[0][1]!.signal!;
    flow.fetcher.mockReturnValueOnce(fresh.promise);
    let checking!: Promise<void>;
    act(() => { checking = flow.account.check(); });
    if (change === "pagehide") act(() => window.dispatchEvent(new Event("pagehide")));
    const next = change === "rotated c1" ? { ...active, csrf_token: "c1.next." + "b".repeat(43) }
      : change === "new account" ? { ...active, session: { ...active.session, session_id: "00000000-0000-0000-0000-000000000002" } } : active;
    await act(async () => { fresh.resolve(json(next)); await checking; });
    await act(async () => { await vi.advanceTimersByTimeAsync(1001); flow.queuedExpiry(); flow.response.resolve(flow.success()); });
    expect(signal.aborted).toBe(true);
    expect(flow.settled).not.toHaveBeenCalled();
    expect(screen.queryByText("Report generated and saved to your history")).toBeNull();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(screen.queryByText("Expired")).toBeNull();
    act(flow.send);
    expect(flow.submissions()).toHaveLength(1);
    expect(flow.begins()).toHaveLength(1);
  });
  it.each(["scope revision", "navigation", "unmount", "explicit binding change"] as const)("aborts a dispatched request after %s without relying on its marker", async (change) => {
    const flow = await waiting();
    act(flow.send);
    const signal = flow.submissions()[0][1]!.signal!;
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    act(() => {
      if (change === "scope revision") flow.view.rerender(flow.content(selectedIgdbSteamResearchObject.researchObjectRevision + 1));
      else if (change === "navigation") flow.view.rerender(flow.content(undefined, false));
      else if (change === "unmount") flow.view.unmount();
      else fireEvent.click(screen.getByText("Change binding", { selector: "button" }));
    });
    expect.soft(signal.aborted).toBe(true);
    await act(async () => { await vi.advanceTimersByTimeAsync(1001); flow.queuedExpiry(); flow.response.resolve(flow.success()); });
    expect(flow.settled).not.toHaveBeenCalled();
    expect(screen.queryByText("Report generated and saved to your history")).toBeNull();
    expect(screen.queryByText("Expired")).toBeNull();
    expect(flow.submissions()).toHaveLength(1);
  });
  it.each(["closed response", "network unavailable", "request deadline"] as const)(
    "keeps %s terminal without automatically recreating the flow", async (failure) => {
    const flow = await waiting();
    act(flow.send);
    const signal = flow.submissions()[0][1]!.signal!;
    await act(async () => { await vi.advanceTimersByTimeAsync(1001); });
    expect(signal.aborted).toBe(false);
    if (failure === "request deadline") {
      const headers = flow.submissions()[0][1]!.headers as Record<string, string>;
      expect(headers["Idempotency-Key"]).toMatch(/^[0-9a-f-]{36}$/);
      // A dispatched tracked product survives the old ten-minute response limit.
      await act(async () => { await vi.advanceTimersByTimeAsync(598999); });
      expect(signal.aborted).toBe(false);
      expect(flow.submissions()).toHaveLength(1);
      // Its server budget is thirty minutes; only final-status receipt gets grace.
      await act(async () => { await vi.advanceTimersByTimeAsync(1229999); });
      expect(signal.aborted).toBe(false);
      expect(flow.settled).not.toHaveBeenCalled();
      await act(async () => { await vi.advanceTimersByTimeAsync(1); });
      expect(signal.aborted).toBe(true);
    } else {
      await act(async () => { flow.response.resolve(failure === "closed response"
        ? json(null, [{ code: "continuation_unavailable", message: "The continuation is unavailable or stale." }], 409)
        : new Response(null, { status: 502 })); });
    }
    expect(flow.settled).not.toHaveBeenCalled();
    expect(screen.queryByText("Expired")).toBeNull();
    expect(screen.queryByText("Report generated and saved to your history")).toBeNull();
    if (failure !== "closed response") expect(screen.getByText(failure === "request deadline"
      ? "The request timed out. The server may still be processing it. No automatic retry was made."
      : "The response failed validation and was not displayed. No automatic retry was made.")).toBeVisible();
    act(() => { flow.send(); flow.queuedExpiry(); });
    expect(flow.submissions()).toHaveLength(1);
    expect(flow.begins()).toHaveLength(1);
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
  });
  it("settles one admitted pending submission after the original pairing expiry", async () => {
    const flow = await waiting();
    await act(async () => { await vi.advanceTimersByTimeAsync(900); flow.send(); flow.send(); });
    expect(flow.submissions()).toHaveLength(1);
    const signal = flow.submissions()[0][1]!.signal!;
    await act(async () => { await vi.advanceTimersByTimeAsync(101); });
    const abortedAtExpiry = signal.aborted;
    const expiredAtExpiry = screen.queryByText("Expired") !== null;
    expect.soft(abortedAtExpiry).toBe(false);
    expect.soft(expiredAtExpiry).toBe(false);
    await act(async () => { flow.response.resolve(flow.success()); });
    console.info("G18F.2 expiry observation", JSON.stringify({ submissions: flow.submissions().length,
      abortedAtExpiry, expiredAtExpiry, acceptedResults: flow.settled.mock.calls.length }));
    expect.soft(flow.settled).toHaveBeenCalledTimes(1);
    expect.soft(screen.queryByText("Report generated and saved to your history")).not.toBeNull();
    act(flow.send);
    expect(flow.submissions()).toHaveLength(1);
  });
});

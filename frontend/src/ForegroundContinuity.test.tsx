/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { withEmptyCapacity } from "./test/capacityFetchFixture";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { withDisabledAccountExtensions } from "./test/disabledAccountExtensions";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import { createSelectedIgdbWikidataResearchReportRunData } from "./test/automaticResearchReportFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((account) => account.dispose())); accounts.length = 0; });
function foreground() {
  act(() => {
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
    document.dispatchEvent(new Event("visibilitychange"));
  });
}
async function selectedWorkspace(bindSteam = true) {
  const matches = createGameIdentityMatchResolveData(); matches.requested_language = "en";
  const fresh = deferred<Response>();
  const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockResolvedValueOnce(json(matches)).mockReturnValue(fresh.promise);
  vi.stubGlobal("fetch", withDisabledAccountExtensions(withEmptyCapacity(fetcher)));
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<StrictMode><AccountSessionProvider account={account}><App /></AccountSessionProvider></StrictMode>);
  fireEvent.click(screen.getByRole("link", { name: "Research" }));
  await act(async () => { await vi.dynamicImportSettled(); });
  const input = await screen.findByLabelText<HTMLInputElement>("Game name");
  expect(input).toHaveRole("textbox");
  fireEvent.change(input, { target: { value: "Synthetic Lantern" } });
  const search = within(input.form!).getByRole("button", { name: "Search games" });
  await act(async () => { fireEvent.click(search); });
  const select = screen.getByText("Select Synthetic Lantern", { selector: "button" });
  expect(select).toHaveRole("button"); expect(select).toHaveAccessibleName("Select Synthetic Lantern"); expect(select).toBeVisible();
  fireEvent.click(select);
  if (bindSteam) {
    fireEvent.change(screen.getByLabelText("Steam AppID"), { target: { value: "1145360" } });
    fireEvent.change(screen.getByLabelText("Expected Steam display title"), { target: { value: "Synthetic Lantern" } });
    const review = screen.getByText("Review Steam binding", { selector: "button" });
    expect(review).toHaveRole("button"); expect(review).toHaveAccessibleName("Review Steam binding"); expect(review).toBeVisible();
    fireEvent.click(review);
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Confirm binding" }));
    expect(screen.getByText("Steam binding confirmed")).toBeVisible();
  }
  expect(fetcher).toHaveBeenCalledTimes(2);
  return { account, fresh, fetcher, input };
}

describe("G18F.1 foreground continuity through the real App and BFF transport", () => {
  it("preserves an explicit selection and Steam binding across a fresh same-session foreground check", { timeout: 15_000 }, async () => {
    const { account, fresh, fetcher, input } = await selectedWorkspace();
    const epoch = account.snapshot().epoch;
    const workspace = input.closest("section[aria-label='Protected report workspace']")!;
    expect(workspace).not.toHaveAttribute("style");
    foreground();
    expect(workspace).not.toHaveAttribute("hidden");
    expect(workspace).not.toHaveAttribute("inert");
    expect(workspace).not.toHaveAttribute("style");
    expect(input).toBeVisible(); expect(input).toBeDisabled();
    expect(account.snapshot().status).toBe("checking");
    expect(screen.getByRole("region", { name: "Protected report workspace" })).toBeVisible();
    expect(() => account.lease()).toThrow();
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(fetcher.mock.calls[2][0]).toBe("/api/v1/session");
    await act(async () => { fresh.resolve(json(active)); await account.check(); });
    expect(screen.getByLabelText("Game name")).toBe(input);
    expect(input).toHaveValue("Synthetic Lantern");
    expect(input.closest("section[aria-label='Protected report workspace']")).toBe(workspace);
    expect(workspace).not.toHaveAttribute("hidden");
    expect(workspace).not.toHaveAttribute("inert");
    expect(workspace).not.toHaveAttribute("style");
    expect(input).toBeVisible();
    expect(screen.getByText("Steam binding confirmed")).toBeVisible();
    expect(account.snapshot().epoch).toBe(epoch);
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
  it("coalesces foreground bursts and preserves binding across normal touch and explicit Check session", { timeout: 10_000 }, async () => {
    const { account, fresh, fetcher, input } = await selectedWorkspace();
    const cleanup = vi.fn(); account.cleanupOnInvalidation(cleanup);
    const broadcast = vi.fn(); account.setBroadcast(broadcast);
    const epoch = account.snapshot().epoch, lease = account.lease();
    for (let i = 0; i < 12; i++) foreground();
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(input.closest("[inert]")).toBeNull(); expect(input).toBeVisible(); expect(input).toBeDisabled();
    fireEvent.click(input.form!.querySelector("button[type=submit]")!);
    expect(fetcher).toHaveBeenCalledTimes(3);
    const touched = { ...active, session: { ...active.session, last_seen_at: "2026-09-11T01:30:00Z", idle_expires_at: "2026-09-11T02:30:00Z" } };
    await act(async () => { fresh.resolve(json(touched)); await account.check(); });
    expect(account.snapshot().session).toEqual(touched.session);
    expect(lease.current()).toBe(true); expect(cleanup).not.toHaveBeenCalled();
    fetcher.mockResolvedValueOnce(json(touched));
    fireEvent.click(screen.getByRole("link", { name: "Account" }));
    fireEvent.click(screen.getByText("Technical details"));
    fireEvent.click(screen.getByRole("button", { name: "Check login status" }));
    await act(async () => { await account.check(); });
    expect(account.snapshot().epoch).toBe(epoch);
    fireEvent.click(screen.getByRole("link", { name: "Research" }));
    expect(screen.getByText("Steam binding confirmed")).toBeVisible();
    expect(screen.getByLabelText("Game name")).toBe(input);
    expect(fetcher).toHaveBeenCalledTimes(4); expect(broadcast).not.toHaveBeenCalled();
  });
  it.each([
    ["different session", { ...active, session: { ...active.session, session_id: "00000000-0000-0000-0000-000000000002" } }],
    ["same row with rotated c1", { ...active, csrf_token: "c1.next." + "b".repeat(43) }],
    ["changed creation", { ...active, session: { ...active.session, created_at: "2026-09-10T23:00:00Z" } }],
    ["changed absolute expiry", { ...active, session: { ...active.session, absolute_expires_at: "2026-09-13T00:00:00Z" } }],
    ["anonymous", { authenticated: false, csrf_token: null, session: null }],
    ["invalid DTO", { ...active, unexpected: true }]
  ])("destroys the real selected workspace after %s and never revives it", async (_label, data) => {
    const { account, fresh, fetcher, input } = await selectedWorkspace();
    const cleanup = vi.fn(); account.cleanupOnInvalidation(cleanup);
    foreground();
    await act(async () => { fresh.resolve(json(data)); await account.check(); });
    expect(input).not.toBeInTheDocument(); expect(cleanup).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Steam binding confirmed")).not.toBeInTheDocument();
    fetcher.mockResolvedValueOnce(json(active));
    await act(async () => { await account.check(); });
    expect(screen.getByLabelText("Game name")).toHaveValue("");
    expect(screen.queryByText("Steam binding confirmed")).not.toBeInTheDocument();
  });
  it("retains report evidence after closing its private drawer during a check without repeating generation", async () => {
    const { account, fresh, fetcher, input } = await selectedWorkspace(false);
    const { history_capture: omitted, ...result } = createSelectedIgdbWikidataResearchReportRunData();
    expect(omitted).toBe("not_configured");
    fetcher.mockResolvedValueOnce(json({ result, history_capture: {
      status: "saved", report_id: result.run_metadata.report_id, detail_path: "/api/v1/reports/" + result.run_metadata.report_id
    } }));
    const generate = screen.getByText("Generate report", { selector: "button" });
    expect(generate).toHaveRole("button"); expect(generate).toHaveAccessibleName("Generate report"); expect(generate).toBeVisible();
    await act(async () => { fireEvent.click(generate); });
    const heading = await screen.findByText("Combined IGDB + Wikidata conflict-aware report");
    expect(heading).toHaveRole("heading"); expect(heading).toBeVisible();
    const inspect = document.querySelector<HTMLButtonElement>('button[aria-label^="Inspect evidence for "]')!;
    expect(inspect).toHaveRole("button"); expect(inspect).toHaveAccessibleName(/^Inspect evidence for /); expect(inspect).toBeVisible();
    fireEvent.click(inspect);
    const inspector = await screen.findByRole("region", { name: /^Evidence for / });
    const evidenceText = inspector.textContent;
    expect(inspector).toBeVisible();
    foreground();
    expect(heading).toBeVisible(); expect(inspector).not.toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await act(async () => { fresh.resolve(json(active)); await account.check(); });
    expect(screen.getByLabelText("Game name")).toBe(input);
    expect(heading).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(inspect);
    const reopened = await screen.findByRole("region", { name: /^Evidence for / });
    expect(reopened).toBeVisible(); expect(reopened.textContent).toBe(evidenceText);
    expect(fetcher).toHaveBeenCalledTimes(4);
    expect(fetcher.mock.calls.filter(([url]) => String(url).includes("available-sources"))).toHaveLength(1);
  }, 7500);
  it("removes the binding portal while checking and rejects its retained confirmation control", async () => {
    const { account, fresh, fetcher } = await selectedWorkspace(false);
    fireEvent.change(screen.getByLabelText("Steam AppID"), { target: { value: "1145360" } });
    fireEvent.change(screen.getByLabelText("Expected Steam display title"), { target: { value: "Synthetic Lantern" } });
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    const confirm = screen.getByRole("button", { name: "Confirm binding" });
    foreground();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    fireEvent.click(confirm);
    await act(async () => { fresh.resolve(json(active)); await account.check(); });
    expect(screen.queryByText("Steam binding confirmed")).not.toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    fireEvent.click(confirm);
    expect(screen.queryByText("Steam binding confirmed")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm binding" }));
    expect(screen.getByText("Steam binding confirmed")).toBeVisible();
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
});

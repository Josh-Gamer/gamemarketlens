/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { SavedReportCapacity } from "./SavedReportCapacity";
import { createReportWorkflow } from "./reportWorkflow";
import { historyPage, ordinaryRetention, pagedDetail, reportCursor, testRetention } from "./test/pagedHistoryFixture";

const details = Array.from({ length: 12 }, (_, index) => pagedDetail(index + 1));
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  session: { session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-11T00:00:00Z", last_seen_at: "2026-09-11T01:00:00Z",
    idle_expires_at: "2026-09-11T01:30:00Z", absolute_expires_at: "2026-09-11T04:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function setup(retention = testRetention, custom?: (path: string) => Promise<Response> | undefined) {
  let retained = [...details];
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input), override = custom?.(path);
    if (override) return override;
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports?view=capacity") return Promise.resolve(json({ active_count: retained.length, retention }));
    if (path === "/api/v1/reports") return Promise.resolve(json(historyPage(retained, 0, retention)));
    if (path.startsWith("/api/v1/reports?after=")) {
      const after = path.slice("/api/v1/reports?after=".length);
      const index = retained.findIndex(item => reportCursor(item.summary.report_id) === after);
      expect(index).toBeGreaterThanOrEqual(0);
      return Promise.resolve(json(historyPage(retained, index + 1, retention)));
    }
    const detail = retained.find(item => path === "/api/v1/reports/" + item.summary.report_id);
    if (detail && init?.method === "DELETE") {
      retained = retained.filter(item => item !== detail);
      return Promise.resolve(json({ operation: "delete", outcome: "completed", report_id: detail.summary.report_id }));
    }
    if (detail) return Promise.resolve(json(detail));
    throw new Error("Unexpected paging request " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  return { account, fetcher };
}
function view(account: AccountSession, requestedReportId?: string) {
  return <StrictMode><AccountSessionBoundary account={account}>
    <SavedReportCapacity onManage={() => undefined} />
    <RecentReportsWorkspace managing requestedReportId={requestedReportId} />
  </AccountSessionBoundary></StrictMode>;
}
function list() { return within(screen.getByRole("region", { name: "Active saved reports" })); }

describe("designated-account report library", () => {
  it("reads only metadata for capacity and keeps unlimited creation distinct from revoked capacity", async () => {
    const { account, fetcher } = setup(); await account.check();
    const workflow = createReportWorkflow(account);
    await workflow.listReports(undefined, true);
    expect(workflow.capacityStore.snapshot()).toEqual({ status: "ready", count: 12, limit: null });
    expect(workflow.canGenerate()).toBe(true);
    expect(fetcher.mock.calls.map(([path]) => String(path))).toEqual(["/api/v1/session", "/api/v1/reports?view=capacity"]);
    const other = setup(ordinaryRetention); await other.account.check();
    const revoked = createReportWorkflow(other.account); await revoked.listReports(undefined, true);
    expect(revoked.capacityStore.snapshot()).toEqual({ status: "ready", count: 12, limit: 5 });
    expect(revoked.canGenerate()).toBe(false);
  });
  it("loads twelve reports in three explicit pages and distinguishes a partial filter", async () => {
    const { account, fetcher } = setup(); render(view(account));
    await screen.findByText("5 of 12 reports loaded");
    expect(screen.getByText("Saved reports: 12. No report storage limit.")).toBeVisible();
    expect(list().getAllByRole("button", { name: /^Open saved report:/ })).toHaveLength(5);
    expect(fetcher.mock.calls.some(([path]) => String(path).includes("?after="))).toBe(false);
    const filter = list().getByRole("searchbox", { name: "Filter loaded reports" });
    fireEvent.change(filter, { target: { value: "report 12" } });
    expect(list().getByText("No loaded reports match. Load more reports or change the filter.")).toBeVisible();
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded");
    const finalPage = list().getByRole("button", { name: "Load more reports" });
    finalPage.focus(); fireEvent.click(finalPage);
    await screen.findByText("2 more reports loaded.");
    expect(list().getByRole("button", { name: "Open saved report: Synthetic report 12" })).toHaveFocus();
    expect(list().queryByRole("button", { name: "Load more reports" })).not.toBeInTheDocument();
    fireEvent.change(filter, { target: { value: "" } });
    expect(list().getByRole("searchbox", { name: "Find in your library" })).toBe(filter);
    expect(list().getAllByRole("button", { name: /^Open saved report:/ })).toHaveLength(12);
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("?after=")).map(([path]) => String(path)))
      .toEqual([4, 9].map(index => "/api/v1/reports?after=" + reportCursor(details[index].summary.report_id)));
  });
  it("preserves keyboard focus during a pending page and respects a move to the filter", async () => {
    let finish!: (response: Response) => void;
    const pending = new Promise<Response>(resolve => { finish = resolve; });
    const lastPath = "/api/v1/reports?after=" + reportCursor(details[9].summary.report_id);
    const { account, fetcher } = setup(testRetention, path => path === lastPath ? pending : undefined);
    render(view(account));
    await screen.findByText("5 of 12 reports loaded");
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded");

    const more = list().getByRole("button", { name: "Load more reports" });
    more.focus(); fireEvent.click(more);
    const loading = await list().findByRole("button", { name: "Loading reports…" });
    expect(loading).toHaveFocus();
    expect(loading).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(loading);
    expect(fetcher.mock.calls.filter(([path]) => String(path) === lastPath)).toHaveLength(1);
    const filter = list().getByRole("searchbox", { name: "Filter loaded reports" });
    filter.focus();
    await act(async () => { finish(json(historyPage(details, 10))); });
    await screen.findByText("2 more reports loaded.");
    expect(filter).toHaveFocus();
  });
  it("focuses the filter after the final page when no new report matches", async () => {
    const { account } = setup(); render(view(account));
    await screen.findByText("5 of 12 reports loaded");
    const filter = list().getByRole("searchbox", { name: "Filter loaded reports" });
    fireEvent.change(filter, { target: { value: "no synthetic match" } });
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded");
    const more = list().getByRole("button", { name: "Load more reports" });
    more.focus(); fireEvent.click(more);
    await screen.findByText("2 more reports loaded.");
    expect(filter).toHaveFocus();
    expect(list().getByText("No saved reports match this filter. Try a different game title.")).toBeVisible();
  });
  it("opens an older report URL without traversing the preceding pages", async () => {
    const { account, fetcher } = setup(), id = details[10].summary.report_id;
    render(view(account, id));
    await screen.findByText("Synthetic report 11 opened from read-only history.");
    expect(screen.queryByText("This report is not available in your library.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete saved report" })).toBeEnabled();
    expect(fetcher.mock.calls.filter(([path]) => String(path) === "/api/v1/reports/" + id)).toHaveLength(1);
    expect(fetcher.mock.calls.some(([path]) => String(path).includes("?after="))).toBe(false);
  });
  it("preserves the first page on a failed continuation and waits for another explicit click", async () => {
    let fail = true, pageCalls = 0;
    const { account } = setup(testRetention, path => {
      if (!path.includes("?after=")) return undefined;
      pageCalls++;
      return fail ? Promise.resolve(new Response("offline fixture failure", { status: 503 })) : undefined;
    });
    render(view(account)); await screen.findByText("5 of 12 reports loaded");
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await waitFor(() => expect(list().getByRole("button", { name: "Load more reports" })).toBeEnabled());
    expect(list().getAllByRole("button", { name: /^Open saved report:/ })).toHaveLength(5);
    expect(screen.getByText("Saved report capacity could not be confirmed. Refresh before creating a report.")).toBeVisible();
    expect(pageCalls).toBe(1);
    fail = false;
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded"); expect(pageCalls).toBe(2);
  });
  it("deletes a later-page report once, preserves other reports and refreshes authoritative capacity", async () => {
    const { account, fetcher } = setup(); render(view(account));
    await screen.findByText("5 of 12 reports loaded");
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded");
    fireEvent.click(list().getByRole("button", { name: "Delete saved report: Synthetic report 6" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByText("This deletes this saved report and its server originals. Parent and child reports are not deleted.")).toBeVisible();
    fireEvent.click(dialog.getByRole("button", { name: "Confirm delete" }));
    await screen.findByText("5 of 11 reports loaded");
    expect(screen.getByText("Saved reports: 11. No report storage limit.")).toBeVisible();
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 11 reports loaded");
    expect(list().queryByRole("button", { name: "Open saved report: Synthetic report 6" })).not.toBeInTheDocument();
    expect(list().getByRole("button", { name: "Open saved report: Synthetic report 11" })).toBeVisible();
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
  });
  it("keeps revoked overfull history readable and explains how many reports can remain", async () => {
    const { account } = setup(ordinaryRetention); render(view(account));
    await screen.findByText("5 of 12 reports loaded");
    expect(screen.getByText("Saved reports: 12/5. Reduce saved reports to fewer than five before creating a new one.")).toBeVisible();
    fireEvent.click(list().getByRole("button", { name: "Load more reports" }));
    await screen.findByText("10 of 12 reports loaded");
    expect(list().getByRole("button", { name: "Open saved report: Synthetic report 10" })).toBeEnabled();
  });
  it("rejects a late page after the account's hard boundary without adopting old capacity", async () => {
    let finish!: (response: Response) => void;
    const pending = new Promise<Response>(resolve => { finish = resolve; });
    const { account } = setup(testRetention, path => path.includes("?after=") ? pending : undefined);
    await account.check();
    const workflow = createReportWorkflow(account); await workflow.listReports();
    const old = workflow.listReports(undefined, false, reportCursor(details[4].summary.report_id));
    const denied = expect(old).rejects.toHaveProperty("name", "AbortError");
    account.invalidate("Synthetic account change");
    finish(json(historyPage(details, 5))); await denied;
    expect(workflow.capacityStore.snapshot()).toEqual({ status: "unknown", count: null, limit: null });
    expect(workflow.canGenerate()).toBe(false);
  });
});

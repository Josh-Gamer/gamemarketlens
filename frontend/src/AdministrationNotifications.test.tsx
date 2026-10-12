/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountMenu } from "./AccountMenu";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationIncidents } from "./AdministrationIncidents";
import { adminIncident, adminJson, adminSession, ADMIN_NOW } from "./test/administrationFixtures";
import type { NotificationState } from "./administrationNotificationWire";
import type { NotificationBatchRequest, NotificationBatchStatus } from "./administrationNotificationBatchWire";

function NotificationView({ account, denied }: { account: AccountSession; denied: () => void }) {
  const entry = useAdministrationEntry()?.entry;
  return entry?.status === "ready" && entry.access.reauthenticated
    ? <AdministrationIncidents account={account} denied={denied} notifications /> : null;
}
const accounts: AccountSession[] = [];
afterEach(() => { cleanup(); accounts.splice(0).forEach(account => account.dispose()); vi.unstubAllGlobals(); });
function deferred<T>() {
  let resolve!: (value: T) => void;
  return { promise: new Promise<T>(done => { resolve = done; }), resolve: (value: T) => resolve(value) };
}
function setup(override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined) {
  const state: NotificationState = {
    incident_id: adminIncident.incident_id, owner_user_id: adminIncident.owner_user_id,
    revision: 1, notification_revision: 1, notification_kind: "fault", attention_mask: 1,
    acknowledged_revision: 0, acknowledged_mask: 0, unread: true, cost_state: "pending_cost",
    pending_since: "2026-10-09T01:00:00Z", recent_incidents: 1, work_state: "review"
  };
  let tick = Date.parse(ADMIN_NOW);
  const clock = () => new Date(tick += 1000).toISOString();
  let selection: NotificationBatchRequest | null = null, status: NotificationBatchStatus | null = null;
  let loseApply = false, failPage = false;
  function page() {
    const observed_at = clock();
    return { page: { observed_at, items: [{ ...adminIncident, revision: state.revision,
      acknowledged_revision: state.acknowledged_revision }], next_cursor: null },
      states: [structuredClone(state)], summary: { observed_at, has_unread: state.unread } };
  }
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const chosen = override?.(path, init); if (chosen) return chosen;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/administration/access")) return adminJson({ capabilities: ["observe"], reauthenticated: true, notifications_enabled: true });
    if (path.endsWith("/summary")) return adminJson({ observed_at: clock(), has_unread: state.unread });
    if (path.endsWith("/notifications")) return failPage ? adminJson(null, 503, "service_unavailable") : adminJson(page());
    if (path.endsWith("/notification-prepare")) {
      selection = JSON.parse(init.body as string) as NotificationBatchRequest;
      const observed_at = clock();
      status ??= { snapshot: { snapshot_id: selection.request_id, scope: selection.scope, observed_at,
        expires_at: new Date(Date.parse(observed_at) + 300000).toISOString(), item_count: 1 },
        observed_at, state: "ready", receipt: null };
      return adminJson(status);
    }
    if (path.endsWith("/notification-apply") && status && selection) {
      const packet = JSON.parse(init.body as string) as { request_id: string };
      state.acknowledged_revision = selection.items[0]?.revision ?? 1; state.acknowledged_mask = 1;
      state.unread = state.notification_revision > state.acknowledged_revision;
      status = { ...status, state: "applied", observed_at: clock(), receipt: { snapshot_id: status.snapshot.snapshot_id,
        request_id: packet.request_id, acknowledged_at: clock(), acknowledged_count: 1 } };
      status.observed_at = clock();
      if (loseApply) throw new TypeError("Synthetic lost response");
      return adminJson(status);
    }
    if (path.endsWith("/notification-status")) return adminJson(status);
    throw new Error("Unexpected synthetic request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  const denied = vi.fn();
  function tree(show = true) {
    return <MemoryRouter><AccountSessionProvider account={account}><AdministrationProvider account={account}>
      <AccountMenu account={account} />{show && <NotificationView account={account} denied={denied} />}
    </AdministrationProvider></AccountSessionProvider></MemoryRouter>;
  }
  const rendered = render(tree());
  return { account, state, fetcher, page, denied, hide: () => rendered.rerender(tree(false)),
    show: () => rendered.rerender(tree()), loseApply: () => { loseApply = true; }, failPage: (value: boolean) => { failPage = value; } };
}
const calls = (fetcher: ReturnType<typeof setup>["fetcher"], suffix: string) =>
  fetcher.mock.calls.filter(([path]) => path.endsWith(suffix));
async function capture(scope = "Mark this page as read") {
  const button = await screen.findByRole("button", { name: scope });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  return await screen.findByRole("button", { name: "Confirm mark as read" });
}
describe("notification read workflow", () => {
  it("moves focus into the confirmation and returns it to its initiating button", async () => {
    setup();
    await capture();
    expect(screen.getByRole("heading", { name: "Mark observed notifications as read" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "Dismiss selection" }));
    expect(screen.getByRole("button", { name: "Mark this page as read" })).toHaveFocus();
    expect(screen.queryByRole("button", { name: "Confirm mark as read" })).not.toBeInTheDocument();
  });
  it("captures exact page fences, preserves a concurrent final outcome and leaves cost work unchanged", async () => {
    const f = setup();
    const confirm = await capture();
    expect(calls(f.fetcher, "/notification-apply")).toHaveLength(0);
    const body = JSON.parse(calls(f.fetcher, "/notification-prepare")[0][1].body as string);
    expect(body).toEqual({ scope: "page", request_id: expect.any(String), items: [{
      incident_id: adminIncident.incident_id, revision: 1, notification_revision: 1, notification_kind: "fault", attention_mask: 1
    }] });
    f.state.revision = 2; f.state.notification_revision = 2; f.state.notification_kind = "outcome";
    fireEvent.click(confirm); fireEvent.click(confirm);
    await screen.findByText("Read status saved. Newer notifications remain unread.");
    expect(await screen.findByText(/Important result/)).toBeInTheDocument();
    expect(screen.getByText(/Review needed/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Signed in" })).toHaveAccessibleDescription("Unread management updates");
    expect(calls(f.fetcher, "/notification-apply")).toHaveLength(1);
    expect(f.fetcher.mock.calls.some(([path]) => /allowance|recovery-check|research-reports|rotate/.test(path))).toBe(false);
  });
  it("all read captures at the server and clears only unread, while work remains", async () => {
    const f = setup();
    fireEvent.click(await capture("Mark all as read"));
    await screen.findByText("Read status saved. Newer notifications remain unread.");
    expect(JSON.parse(calls(f.fetcher, "/notification-prepare")[0][1].body as string)).toMatchObject({ scope: "all", items: [] });
    await waitFor(() => expect(screen.getByRole("button", { name: "Signed in" })).not.toHaveAccessibleDescription("Unread management updates"));
    expect(screen.getByText("Review needed")).toBeInTheDocument();
    expect(screen.getByText("Read")).toBeInTheDocument();
  });
  it("does not relight a read notification for process-only journal progress", async () => {
    const f = setup();
    fireEvent.click(await capture());
    await screen.findByText("Read status saved. Newer notifications remain unread.");
    f.state.revision = 8;
    fireEvent.click(screen.getByRole("button", { name: "Refresh incidents" }));
    await screen.findByText("Read");
    expect(screen.queryByText("Unread")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mark this page as read" })).toBeDisabled();
    expect(f.state.cost_state).toBe("pending_cost");
  });
  it("recovers a lost apply receipt after leaving and reopening without resubmission", async () => {
    const f = setup(); f.loseApply();
    fireEvent.click(await capture());
    await screen.findByText("The read operation could not be confirmed. Check its saved result before submitting again.");
    f.hide(); f.show();
    fireEvent.click(await screen.findByRole("button", { name: "Check saved read result" }));
    await screen.findByText("Read status saved. Newer notifications remain unread.");
    expect(calls(f.fetcher, "/notification-prepare")).toHaveLength(1);
    expect(calls(f.fetcher, "/notification-apply")).toHaveLength(1);
    expect(calls(f.fetcher, "/notification-status")).toHaveLength(1);
  });
  it("rejects a receipt for another request and offers only read recovery", async () => {
    const f = setup(path => path.endsWith("/notification-apply") ? adminJson({ bad: "receipt" }) : undefined);
    fireEvent.click(await capture());
    await screen.findByText("The read operation could not be confirmed. Check its saved result before submitting again.");
    expect(screen.queryByRole("button", { name: "Confirm mark as read" })).not.toBeInTheDocument();
    expect(calls(f.fetcher, "/notification-apply")).toHaveLength(1);
  });
  it("retains unread on a failed list refresh and restores it with the same-snapshot summary", async () => {
    const f = setup(); await screen.findByText("Unread");
    f.failPage(true); fireEvent.click(screen.getByRole("button", { name: "Refresh incidents" }));
    await screen.findByText("Management information could not be read. No change was submitted.");
    expect(screen.getByRole("button", { name: "Signed in" })).toHaveAccessibleDescription("Unread management updates");
    f.failPage(false);
    fireEvent.click(screen.getByRole("button", { name: "Retry read" }));
    await screen.findByText("Unread");
    expect(screen.queryByText("Management information could not be read. No change was submitted.")).not.toBeInTheDocument();
  });
  it("cannot clear a newer page notification with an older delayed summary", async () => {
    const late = deferred<Response>();
    setup(path => path.endsWith("/summary") ? late.promise : undefined);
    await screen.findByText("Unread");
    await act(async () => late.resolve(adminJson({ observed_at: ADMIN_NOW, has_unread: false })));
    expect(screen.getByRole("button", { name: "Signed in" })).toHaveAccessibleDescription("Unread management updates");
  });
});

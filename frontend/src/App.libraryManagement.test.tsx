/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
// As in App.routes, transform real lazy entries outside the navigation deadline.
// Keep the actual Suspense boundary, session and list requests in the test.
import "./lazy/CapacityEntry";
import "./lazy/RecentReportsEntry";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { jointDetail, jointFixture } from "./test/jointFixture";

const saved = jointDetail(jointFixture());
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose()));
  accounts.length = 0; window.history.replaceState(null, "", "/");
});
function mount(path: string, authenticated = true) {
  window.history.replaceState(null, "", path);
  const now = Date.now();
  let deleted = false;
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(authenticated ? {
      authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 300000).toISOString(), absolute_expires_at: new Date(now + 3600000).toISOString()
      }
    } : { authenticated: false, csrf_token: null, session: null }));
    if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_sign_up_enabled: false }));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: deleted ? [] : [saved.summary], active_count: deleted ? 0 : 1, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }));
    if (path === `/api/v1/reports/${saved.summary.report_id}/presentation?read=saved&view=thumbnail`) return Promise.resolve(
      new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
        { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === "/api/v1/reports/" + saved.summary.report_id && init?.method === "DELETE") {
      deleted = true; return Promise.resolve(json({ operation: "delete", outcome: "completed", report_id: saved.summary.report_id }));
    }
    throw new Error("Unexpected UX request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<AccountSessionProvider account={account}><App /></AccountSessionProvider>);
  return { account, fetcher };
}
it("navigates from research, toggles row actions in the library and refreshes capacity after confirmed deletion", async () => {
  const { fetcher } = mount("/research");
  // The capacity control and Library are both lazy route boundaries.
  const capacity = await screen.findByRole("region", { name: "Saved report capacity" }, { timeout: 3000 });
  fireEvent.click(within(capacity).getByRole("button", { name: "Manage saved reports" }));
  // Wait for the lazy library before walking its accessible control tree.
  await screen.findByText("Clockwork Orchard", {}, { timeout: 3000 });
  const library = within(screen.getByRole("region", { name: "Recent reports" }));
  expect(library.getByRole("button", { name: "Open saved report: Clockwork Orchard" })).toBeVisible();
  expect(window.location.pathname).toBe("/library");
  expect(library.queryByRole("button", { name: /^Delete saved report:/ })).not.toBeInTheDocument();
  const manage = within(screen.getByRole("region", { name: "Saved report capacity" })).getByRole("button", { name: "Manage saved reports" });
  fireEvent.click(manage);
  expect(manage).toHaveAccessibleName("Done managing");
  expect(manage).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(manage);
  expect(library.queryByRole("button", { name: /^Delete saved report:/ })).not.toBeInTheDocument();
  fireEvent.click(manage);
  const remove = library.getByRole("button", { name: /^Delete saved report:/ });
  fireEvent.click(remove);
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await waitFor(() => expect(remove).toHaveFocus());
  fireEvent.click(remove);
  fireEvent.click(screen.getByRole("button", { name: "Confirm delete" }));
  await screen.findByText("Saved reports: 0/5.");
  expect(await screen.findByText("No recent reports have been saved yet.")).toBeVisible();
  expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path, init]) => String(path).includes(saved.summary.report_id) && init?.method !== "DELETE").map(([path]) => String(path)))
    .toEqual([`/api/v1/reports/${saved.summary.report_id}/presentation?read=saved&view=thumbnail`]);
});
it("starts authorization once through the branded login route from one deliberate click, without collecting a password", async () => {
  const { account } = mount("/account", false);
  const authorization = vi.spyOn(account, "startAuthorization").mockResolvedValue(undefined);
  const signIn = await screen.findByRole("button", { name: "Sign in" });
  expect(authorization).not.toHaveBeenCalled();
  fireEvent.click(signIn);
  expect(window.location.pathname).toBe("/login");
  expect(screen.getByRole("heading", { name: "Sign in to GameMarketLens" })).toBeVisible();
  expect(document.querySelector('input[type="password"]')).toBeNull();
  await waitFor(() => expect(authorization).toHaveBeenCalledOnce());
  expect(authorization.mock.calls[0][0]).toBe("signIn");
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AllowanceNotices } from "./AllowanceNotices";
import { allowanceNoticesEnvelope, type AllowanceNotice, type AllowanceNotices as NoticePage } from "./allowanceNoticeWire";
import { adminJson, adminSession, ADMIN_NOW } from "./test/administrationFixtures";

const notice: AllowanceNotice = { notification_id: "00000000-0000-0000-0000-000000000051",
  created_at: ADMIN_NOW, acknowledged_at: null, day: "2026-10-11", policy_version: "public-five-stage-2026-10-10-v1",
  previous: { successful_reports: 5, paid_attempts: 8, risk_units: 10000000000 },
  proposed: { successful_reports: 6, paid_attempts: 9, risk_units: 11000000000 },
  expires_at: "2026-10-12T00:00:00Z", revision: 1, reason: "service_incident" };
const initial: NoticePage = { observed_at: ADMIN_NOW, unread_count: 1, items: [notice], next_cursor: null };
const accounts: AccountSession[] = [];
afterEach(() => { cleanup(); accounts.splice(0).forEach(account => account.dispose()); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
async function setup(override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const overridden = override?.(path, init); if (overridden) return overridden;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path === "/api/v1/account/allowance-notices/read") return adminJson(initial);
    throw new Error("Unexpected synthetic notice request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  render(<AllowanceNotices account={account} />);
  return { account, fetcher };
}
it("automatically reads only the current owner's notices and never invokes administrator or model operations", async () => {
  const { account, fetcher } = await setup();
  await screen.findByText("Unread notices: 1");
  expect(screen.getByText("USD 11.00")).toBeInTheDocument();
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session", "/api/v1/account/allowance-notices/read"]);
  expect(fetcher.mock.calls[1][1].body).toBe("{}");
  expect(fetcher.mock.calls[1][1].headers).toMatchObject({ "X-GMI-CSRF": adminSession.csrf_token });
  act(() => account.invalidate("Synthetic sign out"));
  expect(screen.queryByText("USD 11.00")).not.toBeInTheDocument();
});
it("acknowledges once after an explicit click and independently reads the saved acknowledgement", async () => {
  let saved = false;
  const { fetcher } = await setup((path, init) => {
    if (path.endsWith("/acknowledge")) {
      expect(JSON.parse(init.body as string)).toEqual({ notification_id: notice.notification_id });
      saved = true; return adminJson({ notification_id: notice.notification_id, acknowledged_at: ADMIN_NOW });
    }
    if (saved && path.endsWith("/read")) return adminJson({ ...initial, unread_count: 0, items: [{ ...notice, acknowledged_at: ADMIN_NOW }] });
  });
  const button = await screen.findByRole("button", { name: "Mark notice as read" });
  act(() => { fireEvent.click(button); fireEvent.click(button); });
  await screen.findByText("Unread notices: 0");
  expect(screen.queryByRole("button", { name: "Mark notice as read" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/acknowledge"))).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/read"))).toHaveLength(2);
});
it("keeps an acknowledgement disconnect local and retries only the read", async () => {
  const { fetcher } = await setup(path => path.endsWith("/acknowledge") ? Promise.reject(new TypeError("Synthetic disconnect")) : undefined);
  fireEvent.click(await screen.findByRole("button", { name: "Mark notice as read" }));
  await screen.findByText("The read acknowledgement could not be confirmed. Refresh notices to check its saved state.");
  fireEvent.click(screen.getByRole("button", { name: "Retry read" }));
  await screen.findByText("Unread notices: 1");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/acknowledge"))).toHaveLength(1);
});
it("does not mislabel a notice permission refusal as a failed login and removes it after a successful read", async () => {
  let refused = true;
  const { account, fetcher } = await setup(path => path.endsWith("/read") && refused ? adminJson(null, 403, "access_denied") : undefined);
  await screen.findByText("Access to allowance notices was refused. Your other account functions remain available.");
  expect(account.snapshot().status).toBe("authenticated");
  refused = false; fireEvent.click(screen.getByRole("button", { name: "Retry read" }));
  await screen.findByText("Unread notices: 1");
  expect(screen.queryByText(/Access to allowance notices was refused/)).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/session")).toHaveLength(1);
});
it("treats the verified pre-adoption 404 as unavailable capability rather than an empty notice result", async () => {
  const { fetcher } = await setup(path => path.endsWith("/read") ? adminJson(null, 404, "not_found") : undefined);
  await waitFor(() => expect(screen.queryByText("Reading allowance notices…")).not.toBeInTheDocument());
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/read"))).toHaveLength(1);
  expect(screen.queryByText("No allowance notices were found.")).not.toBeInTheDocument();
});
it("discards a late read when the account has changed", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const { account } = await setup(path => path.endsWith("/read") ? pending : undefined);
  act(() => account.invalidate("Synthetic account switch"));
  await act(async () => finish(adminJson(initial)));
  expect(screen.queryByText("USD 11.00")).not.toBeInTheDocument();
});
it("rejects duplicate, future, overfull, cross-day and unordered notices plus forged paging", () => {
  const guard = allowanceNoticesEnvelope(null), envelope = (data: unknown) => ({ data, warnings: [], errors: [] });
  expect(guard(envelope(initial))).toBe(true);
  for (const bad of [
    { ...initial, unread_count: 0 }, { ...initial, items: [notice, notice] },
    { ...initial, items: [{ ...notice, day: "2026-10-10" }] },
    { ...initial, observed_at: "2026-10-11T00:00:00Z" },
    { ...initial, next_cursor: { created_at: ADMIN_NOW, notification_id: notice.notification_id } },
    { ...initial, items: [{ ...notice, proposed: notice.previous }] },
    { ...initial, items: [{ ...notice, acknowledged_at: "2026-10-11T02:00:00Z" }] }
  ]) expect(guard(envelope(bad))).toBe(false);
  const many = Array.from({ length: 50 }, (_, index) => ({ ...notice, notification_id: "00000000-0000-0000-0000-" + (1000 - index).toString().padStart(12, "0") }));
  const cursor = { created_at: ADMIN_NOW, notification_id: many[49].notification_id };
  const valid = { ...initial, unread_count: 50, items: many, next_cursor: cursor };
  expect(guard(envelope(valid))).toBe(true);
  expect(guard(envelope({ ...valid, items: [...many].reverse() }))).toBe(false);
  expect(guard(envelope({ ...valid, items: [...many, notice] }))).toBe(false);
  expect(allowanceNoticesEnvelope(cursor)(envelope(valid))).toBe(false);
});

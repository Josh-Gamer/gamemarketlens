/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationAccounts } from "./AdministrationAccounts";
import { accountPageEnvelope, type AccountQuery } from "./administrationAccountWire";
import { adminJson, adminSession, ADMIN_NOW, ADMIN_OWNER } from "./test/administrationFixtures";
import { adminAllowance, adminAllowanceReceipt } from "./test/administrationAllowanceFixture";
import { accountPage, SECOND_ACCOUNT } from "./test/administrationAccountFixture";

const sessions: AccountSession[] = [];
afterEach(() => { cleanup(); sessions.splice(0).forEach(value => value.dispose()); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function Surface({ account }: { account: AccountSession }) {
  const entry = useAdministrationEntry();
  return entry?.entry.status === "ready" ? <AdministrationAccounts account={account} denied={entry.deny} /> : null;
}
async function setup(override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const overridden = override?.(path, init); if (overridden) return overridden;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson({ capabilities: ["adjust_allowance", "observe"], reauthenticated: true,
      notifications_enabled: false, observed_at: ADMIN_NOW, sensitive_expires_at: "2026-10-11T01:04:00Z" });
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    const body = JSON.parse(init.body as string);
    if (path.endsWith("/accounts")) return adminJson(accountPage(body));
    if (path.endsWith("/allowance/read")) return adminJson({ ...adminAllowance, target_user_id: body.target_user_id,
      usage: { ...adminAllowance.usage, owner_user_id: body.target_user_id } });
    if (path.endsWith("/preview") || path.endsWith("/change")) return adminJson(adminAllowanceReceipt(body));
    throw new Error("Unexpected selector operation: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  sessions.push(account); await account.check();
  render(<AdministrationProvider account={account}><Surface account={account} /></AdministrationProvider>);
  return { account, fetcher };
}
async function choose(email: string) {
  fireEvent.click(await screen.findByRole("button", { name: "Select account: " + email }));
}
it("searches only on submit and selects an account without an incident before reading its allowance", async () => {
  const { fetcher } = await setup();
  const input = await screen.findByLabelText("Search by email or account reference");
  await screen.findByText("one@example.invalid");
  fireEvent.change(input, { target: { value: "two@" } });
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/accounts"))).toHaveLength(1);
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/allowance/read"))).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Search accounts" }));
  await waitFor(() => expect(screen.queryByText("one@example.invalid")).not.toBeInTheDocument());
  await choose("two@example.invalid");
  await screen.findByLabelText("Complete reports");
  expect(screen.getByRole("heading", { name: "Selected account" })).toHaveFocus();
  expect(JSON.parse(fetcher.mock.calls.find(([path]) => path.endsWith("/allowance/read"))![1].body as string))
    .toEqual({ target_user_id: SECOND_ACCOUNT });
  expect(fetcher.mock.calls.some(([path]) => /incidents\/(read|state|admission|timeline)|preview|change/.test(path))).toBe(false);
});
it("clears the prior draft when selecting another account and binds the new preview and write", async () => {
  const { fetcher } = await setup();
  await choose("one@example.invalid");
  fireEvent.change(await screen.findByLabelText("Complete reports"), { target: { value: "99" } });
  fireEvent.click(screen.getByRole("button", { name: "Choose another account" }));
  expect(screen.getByLabelText("Search by email or account reference")).toHaveFocus();
  await choose("two@example.invalid");
  expect(await screen.findByLabelText("Complete reports")).toHaveValue("5");
  fireEvent.change(screen.getByLabelText("Complete reports"), { target: { value: "6" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview adjustment" }));
  fireEvent.click(await screen.findByRole("button", { name: "Confirm daily allowance adjustment" }));
  await screen.findByText("Adjustment saved with its audit record and account notification. Usage and reservations are unchanged.");
  const writes = fetcher.mock.calls.filter(([path]) => /preview|change/.test(path));
  expect(writes).toHaveLength(2);
  expect(writes[0][1].body).toBe(writes[1][1].body);
  expect(JSON.parse(writes[0][1].body as string)).toMatchObject({
    state: { target_user_id: SECOND_ACCOUNT }, change: { target_user_id: SECOND_ACCOUNT, values: { successful_reports: 6 } }
  });
});
it("ignores a late allowance response after switching target", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  await setup((path, init) => path.endsWith("/allowance/read") && JSON.parse(init.body as string).target_user_id === ADMIN_OWNER ? pending : undefined);
  await choose("one@example.invalid");
  fireEvent.click(screen.getByRole("button", { name: "Choose another account" }));
  await choose("two@example.invalid");
  await screen.findByLabelText("Complete reports");
  await act(async () => finish(adminJson({ ...adminAllowance, current: { ...adminAllowance.current, successful_reports: 99 } })));
  expect(screen.getByLabelText("Complete reports")).toHaveValue("5");
  expect(screen.getByText("two@example.invalid")).toBeInTheDocument();
});
it("retains an uncertain exact submission until its receipt resolves before switching", async () => {
  let attempts = 0;
  const { fetcher } = await setup(path => path.endsWith("/change") && ++attempts === 1
    ? Promise.reject(new TypeError("Synthetic disconnect")) : undefined);
  await choose("two@example.invalid");
  fireEvent.change(await screen.findByLabelText("Complete reports"), { target: { value: "6" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview adjustment" }));
  fireEvent.click(await screen.findByRole("button", { name: "Confirm daily allowance adjustment" }));
  const replay = await screen.findByRole("button", { name: "Resubmit the same adjustment" });
  expect(screen.getByRole("button", { name: "Choose another account" })).toBeDisabled();
  fireEvent.click(replay);
  await waitFor(() => expect(screen.getByRole("button", { name: "Choose another account" })).toBeEnabled());
  const writes = fetcher.mock.calls.filter(([path]) => path.endsWith("/change"));
  expect(writes).toHaveLength(2); expect(writes[0][1].body).toBe(writes[1][1].body);
});
it("shows exemption and inactive policy accurately without attempting an allowance write", async () => {
  const { fetcher } = await setup((path, init) => path.endsWith("/accounts")
    ? adminJson(accountPage(JSON.parse(init.body as string), false)) : undefined);
  await choose("long-term@example.invalid");
  expect(screen.getByText("This long-term account has no personal daily allowance to adjust.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Choose another account" }));
  await choose("two@example.invalid");
  expect(screen.getByText("Daily allowance policy is not active. No adjustment is available.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => /allowance\/(read|preview|change)$/.test(path))).toBe(false);
});
it("keeps failed search local, then removes the failure after an explicit read-only retry", async () => {
  let fail = true;
  const { fetcher } = await setup(path => path.endsWith("/accounts") && fail ? adminJson(null, 503, "service_unavailable") : undefined);
  const retry = await screen.findByRole("button", { name: "Retry read" });
  fail = false; fireEvent.click(retry);
  await screen.findByText("two@example.invalid");
  expect(screen.queryByRole("button", { name: "Retry read" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/accounts"))).toHaveLength(2);
});
it("paginates with the exact cursor and resets to the first page for a new search", async () => {
  const rows = Array.from({ length: 22 }, (_, index) => ({
    user_id: "00000000-0000-0000-0000-" + String(100 + index).padStart(12, "0"),
    verified_email: "page-" + index + "@example.invalid", exempt: false
  }));
  const { fetcher } = await setup((path, init) => {
    if (!path.endsWith("/accounts")) return;
    const query = JSON.parse(init.body as string) as AccountQuery;
    const eligible = rows.filter(row => (!query.search || row.verified_email.includes(query.search)) &&
      (!query.after_user_id || row.user_id > query.after_user_id));
    return adminJson({ ...query, observed_at: ADMIN_NOW, policy_active: true,
      items: eligible.slice(0, 20), next_user_id: eligible.length > 20 ? eligible[19].user_id : null });
  });
  await screen.findByText("page-0@example.invalid");
  fireEvent.click(screen.getByRole("button", { name: "Next accounts" }));
  await screen.findByText("page-20@example.invalid");
  expect(screen.queryByText("page-0@example.invalid")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Next accounts" })).not.toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls.filter(([path]) => path.endsWith("/accounts")).at(-1)![1].body as string))
    .toEqual({ search: "", after_user_id: rows[19].user_id });
  fireEvent.click(screen.getByRole("button", { name: "Back to first page" }));
  await screen.findByText("page-0@example.invalid");
  fireEvent.click(screen.getByRole("button", { name: "Next accounts" }));
  await screen.findByText("page-20@example.invalid");
  fireEvent.change(screen.getByLabelText("Search by email or account reference"), { target: { value: "page-1@" } });
  fireEvent.click(screen.getByRole("button", { name: "Search accounts" }));
  await screen.findByText("page-1@example.invalid");
  expect(JSON.parse(fetcher.mock.calls.filter(([path]) => path.endsWith("/accounts")).at(-1)![1].body as string))
    .toEqual({ search: "page-1@", after_user_id: null });
  expect(screen.queryByRole("button", { name: "Back to first page" })).not.toBeInTheDocument();
});

it("validates query binding, ordered unique pages and the next cursor", () => {
  const query: AccountQuery = { search: "", after_user_id: null };
  const envelope = (data: unknown) => ({ data, warnings: [], errors: [] });
  const guard = accountPageEnvelope(query), page = accountPage(query);
  expect(guard(envelope(page))).toBe(true);
  expect(guard(envelope({ ...page, search: "other" }))).toBe(false);
  expect(guard(envelope({ ...page, items: [...page.items].reverse() }))).toBe(false);
  expect(guard(envelope({ ...page, items: [page.items[0], page.items[0]] }))).toBe(false);
  expect(guard(envelope({ ...page, next_user_id: page.items[0].user_id }))).toBe(false);
});

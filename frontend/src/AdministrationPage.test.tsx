/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountMenu } from "./AccountMenu";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider } from "./AdministrationContext";
import AdministrationPage from "./AdministrationPage";
import { isProviderHealth } from "./administrationProviderWire";
import { translateUi } from "./i18n/InterfaceLanguage";
import {
  ADMIN_INCIDENT, ADMIN_NOW, ADMIN_OWNER, adminAdmission, adminAttention, adminIncident,
  adminJson, adminOperation, adminSession, adminTimeline
} from "./test/administrationFixtures";

const accounts: AccountSession[] = [];
afterEach(() => {
  cleanup(); accounts.splice(0).forEach(account => account.dispose());
  vi.unstubAllGlobals(); vi.restoreAllMocks();
});
function deferred<T>() {
  let resolve!: (value: T) => void;
  return { promise: new Promise<T>(done => { resolve = done; }), resolve: (value: T) => resolve(value) };
}
function setup(override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined) {
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const chosen = override?.(path, init); if (chosen) return chosen;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path === "/api/v1/administration/access") return adminJson({ capabilities: ["observe"], reauthenticated: true });
    if (path.endsWith("/incidents/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: true });
    if (path.endsWith("/incidents/read")) return adminJson({ observed_at: ADMIN_NOW, items: [adminIncident], next_cursor: null });
    if (path.endsWith("/incidents/attention")) return adminJson(adminAttention);
    if (path.endsWith("/incidents/state")) return adminJson(adminOperation);
    if (path.endsWith("/incidents/admission")) return adminJson(adminAdmission);
    if (path.endsWith("/incidents/timeline")) return adminJson(adminTimeline);
    throw new Error("Unexpected synthetic request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<MemoryRouter initialEntries={["/administration"]}>
    <AccountSessionProvider account={account}><AdministrationProvider account={account}>
      <AccountMenu account={account} /><AdministrationPage />
    </AdministrationProvider></AccountSessionProvider>
  </MemoryRouter>);
  return { account, fetcher };
}
function executionFees() {
  return within(screen.getByRole("region", { name: "Execution and fees" }));
}
async function expand() {
  fireEvent.click(await screen.findByRole("button", { name: "View incident details" }));
  await executionFees().findByText("Unknown — not zero");
}
describe("provider activity", () => {
  const data = {
    observed_at: ADMIN_NOW, provider: "igdb", scheduled: 0, complete_inventory: false, capacity_available: null,
    study: { permits: 5, missing_or_failed_cleanup: 1, last_permit: ADMIN_NOW },
    discovery: { permits: 4, issue: 1, validate: 1, business: 1, cleanup: 1, unobserved: 0, last_permit: ADMIN_NOW },
    reviewed: { orders: 1, withdrawn: 0, open: 0, cleanup_confirmed: 1, destroyed: 1,
      unreconciled: 0, unknown: 0, latest: ADMIN_NOW }
  };
  it("reads on demand with no supplier traffic and separates permits from confirmation", async () => {
    const path = "/api/v1/administration/incidents/provider-health";
    const { fetcher } = setup(url => url === path ? adminJson(data) : undefined);
    const toggle = await screen.findByText("Twitch and IGDB activity");
    const reads = () => fetcher.mock.calls.filter(([url]) => url === path);
    expect(reads()).toHaveLength(0);
    fireEvent.click(toggle);
    const panel = within(await screen.findByRole("region", { name: "Recorded provider activity" }));
    expect(await panel.findByText(/Application capacity is unknown/)).toBeInTheDocument();
    expect(panel.getByText("Revocation attempts")).toBeInTheDocument();
    expect(panel.queryByText("Internal risk reviews")).not.toBeInTheDocument();
    expect(panel.getByText("Confirmed revocations")).toBeInTheDocument();
    expect(reads()).toHaveLength(1);
    const count = fetcher.mock.calls.length;
    fireEvent.click(panel.getByRole("button", { name: "Refresh status" }));
    await panel.findByText("Confirmed revocations");
    expect(fetcher.mock.calls.slice(count).map(([url]) => url)).toEqual([path]);
    expect(reads().every(([, init]) => init.body === "{}")).toBe(true);
  });
  const pending = {
    kind: "study", started: "2026-09-20T01:00:00Z", next_at: "2026-11-19T01:00:00Z",
    phase: "pending", revoked: false, held: true, entries: 0, changed: null
  };
  const retired = {
    kind: "discovery", started: "2026-07-01T01:00:00Z", next_at: null,
    phase: "retired", revoked: true, held: false, entries: 2, changed: "2026-09-29T01:00:00Z"
  };
  it("keeps internal reviews separate from supplier records and reads only on expansion", async () => {
    const path = "/api/v1/administration/incidents/provider-health";
    const { fetcher } = setup(url => url === path ? adminJson({ ...data, disposition: [retired, pending] }) : undefined);
    const toggle = await screen.findByText("Twitch and IGDB activity");
    expect(fetcher.mock.calls.filter(([url]) => url === path)).toHaveLength(0);
    fireEvent.click(toggle);
    const panel = within(await screen.findByRole("region", { name: "Recorded provider activity" }));
    await panel.findByText("Internal risk reviews");
    expect(panel.getByText(/Application capacity is unknown/)).toBeInTheDocument();
    expect(panel.getByText("Unresolved experiment permits").nextElementSibling).toHaveTextContent("1");
    const first = within(panel.getByText("Discovery cleanup unconfirmed").parentElement!);
    expect(first.getByText("90-day internal reservation ended")).toBeInTheDocument();
    expect(first.getByText("Extra restriction from this incident").nextElementSibling).toHaveTextContent("No");
    expect(first.getByText("Individual risk reservations").nextElementSibling).toHaveTextContent("0");
    expect(first.getByText("Internal authorization withdrawn").nextElementSibling).toHaveTextContent("Yes");
    expect(first.getByText("No further milestone")).toBeInTheDocument();
    const second = within(panel.getByText("Study token issuance unknown").parentElement!);
    expect(second.getByText("Awaiting 60-day review")).toBeInTheDocument();
    expect(second.getByText("Extra restriction from this incident").nextElementSibling).toHaveTextContent("Yes");
    expect(second.getByText("Individual risk reservations").nextElementSibling).toHaveTextContent("1");
    expect(second.getByText("Safety check blocks processing").nextElementSibling).toHaveTextContent("Yes");
    expect(second.getByText("Next milestone due").nextElementSibling?.querySelector("time"))
      .toHaveAttribute("datetime", pending.next_at);
    const calls = fetcher.mock.calls.filter(([url]) => url === path);
    expect(calls).toHaveLength(1);
    expect(calls[0][1].headers).toMatchObject({ "X-GML-Provider-View": "disposition-v1" });
  });
  it("translates the status of each internal review independently", () => {
    for (const language of ["zh-CN", "zh-TW"] as const) {
      for (const label of ["Internal risk reviews", "Discovery cleanup unconfirmed", "Study token issuance unknown",
        "60-day review complete", "90-day internal reservation ended", "Extra restriction from this incident",
        "Individual risk reservations", "Safety check blocks processing"]) {
        expect(translateUi(label, language)).not.toBe(label);
        expect(translateUi(label, "en")).toBe(label);
      }
    }
  });
  it("validates optional internal records without inferring an empty result", () => {
    const valid = (disposition: unknown) => isProviderHealth({ ...data, disposition });
    expect(valid([])).toBe(true);
    expect(valid([pending, retired])).toBe(true);
    const reviewed = { ...retired, phase: "reviewed", entries: 1, next_at: retired.changed,
      changed: "2026-08-30T01:00:00Z" };
    expect(valid([reviewed])).toBe(true);
    for (const rows of [null, {}, [pending, pending], [pending, retired, reviewed]]) expect(valid(rows)).toBe(false);
    for (const patch of [
      { token: "synthetic" }, { entries: true }, { kind: "other" }, { entries: -1 }, { entries: 3 },
      { phase: "reviewed" }, { held: "true" }, { revoked: 1 }, { next_at: null },
      { started: "2026-09-20T02:00:00+01:00" }, { next_at: "2026-11-19T01:00:00.000001Z" }, { changed: ADMIN_NOW }
    ]) expect(valid([{ ...pending, ...patch }])).toBe(false);
    expect(valid([{ ...retired, changed: "2026-09-29T00:59:59.999999Z" }])).toBe(false);
    expect(valid([{ ...retired, changed: "2026-10-11T01:00:00.000001Z" }])).toBe(false);
  });
  it("rejects extra fields, invented capacity and inconsistent or stale counts", () => {
    expect(isProviderHealth(data)).toBe(true);
    for (const patch of [
      { application: "private" }, { capacity_available: 0 }, { complete_inventory: true },
      { study: { ...data.study, last_permit: null } },
      { scheduled: -1 }, { reviewed: { ...data.reviewed, latest: "2099-02-01T00:00:00Z" } },
      { reviewed: { ...data.reviewed, unreconciled: 1 } }, { discovery: { ...data.discovery, issue: 2 } }
    ]) expect(isProviderHealth({ ...data, ...patch })).toBe(false);
  });
});

describe("protected management incident views", () => {
  it.each([["observe"], ["adjust_allowance", "manual_recovery", "observe"]])(
    "requires purpose-bound confirmation before any protected data read for %j", async (...capabilities) => {
      const { account, fetcher } = setup(path => path.endsWith("/administration/access")
        ? adminJson({ capabilities, reauthenticated: false }) : undefined);
      expect(await screen.findByRole("button", { name: "Confirm sign-in for management" })).toBeEnabled();
      expect(screen.getByText("Confirm your sign-in to view management information. This confirmation does not adjust allowances or settle fees.")).toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Account allowances" })).not.toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Incidents and recovery" })).not.toBeInTheDocument();
      expect(account.snapshot().status).toBe("authenticated");
      fireEvent.click(screen.getByRole("button", { name: "Signed in" }));
      expect(await screen.findByRole("menuitem", { name: "Management center" })).toBeInTheDocument();
      expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
        "/api/v1/session", "/api/v1/administration/access"
      ]);
    });
  it("only reads confirmed details on explicit expansion and never runs a mutation from reads", async () => {
    const { fetcher } = setup();
    const expandButton = await screen.findByRole("button", { name: "View incident details" });
    expect(fetcher.mock.calls.map(([path]) => path).sort()).toEqual([
      "/api/v1/session", "/api/v1/administration/access", "/api/v1/administration/incidents/read",
      "/api/v1/administration/incidents/summary"
    ].sort());
    fireEvent.click(expandButton);
    await executionFees().findByText("Unknown — not zero");
    expect(await screen.findByText("No daily usage record is stored. This is not a zero-usage receipt.")).toBeInTheDocument();
    const admission = screen.getByRole("region", { name: "Account admission" });
    for (const label of ["Account conservative budget consumption", "Platform conservative budget consumption"]) {
      const term = within(admission).getByText(label, { selector: "dt" });
      expect(term.nextElementSibling).toHaveTextContent("Unknown — not zero");
    }
    expect(await screen.findByRole("button", { name: "Mark observed updates as read" })).toBeEnabled();
    expect(screen.getByText("Cost uncertainty has persisted for at least 24 hours.")).toBeInTheDocument();
    expect(fetcher.mock.calls).toHaveLength(8);
    const paths = fetcher.mock.calls.map(([path]) => path);
    expect(paths.some(path => /acknowledge|recovery-check|allowance|rotate|research-reports/.test(path))).toBe(false);
    for (const [path, init] of fetcher.mock.calls.filter(([path]) => path.includes("/incidents/"))) {
      expect(init.method).toBe("POST");
      expect(init.headers).toMatchObject({ "X-GMI-CSRF": adminSession.csrf_token });
      if (path.endsWith("/state") || path.endsWith("/admission")) expect(JSON.parse(init.body as string)).toEqual({ incident_id: ADMIN_INCIDENT });
    }
  });
  it("keeps an admission read failure local and clears its notice after a read-only retry", async () => {
    let failed = true;
    const { fetcher } = setup(path => path.endsWith("/incidents/admission") && failed ?
      adminJson(null, 503, "service_unavailable") : undefined);
    await expand();
    const panel = screen.getByRole("region", { name: "Account admission" });
    expect(await within(panel).findByText("Management information could not be read. No change was submitted.")).toBeInTheDocument();
    expect(executionFees().getByText("Unknown — not zero")).toBeInTheDocument();
    failed = false;
    fireEvent.click(within(panel).getByRole("button", { name: "Retry read" }));
    await within(panel).findByText("No daily usage record is stored. This is not a zero-usage receipt.");
    expect(within(panel).queryByText("Management information could not be read. No change was submitted.")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/incidents/admission"))).toHaveLength(2);
    expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/incidents/state"))).toHaveLength(1);
  });
  it("refuses foreign incident data instead of rendering it", async () => {
    setup(path => path.endsWith("/incidents/state") ?
      adminJson({ ...adminOperation, owner_user_id: ADMIN_INCIDENT }) : undefined);
    fireEvent.click(await screen.findByRole("button", { name: "View incident details" }));
    const panel = screen.getByRole("region", { name: "Execution and fees" });
    await within(panel).findByText("The management response failed validation and was not displayed.");
    expect(within(panel).queryByText("USD 0.287076")).not.toBeInTheDocument();
  });
  it("submits one bound read marker after a click, then reads its state without settling fees", async () => {
    const pending = deferred<Response>(); let read = false;
    const { fetcher } = setup(path => {
      if (path.endsWith("/acknowledge-attention")) return pending.promise;
      if (read && path.endsWith("/summary")) return adminJson({ observed_at: "2026-10-11T01:00:01Z", has_unread: false });
      if (read && path.endsWith("/attention")) return adminJson({
        ...adminAttention, acknowledged_revision: 1, acknowledged_mask: 3, unread: false
      });
    });
    await expand();
    const button = await screen.findByRole("button", { name: "Mark observed updates as read" });
    expect(screen.getByRole("button", { name: "Signed in" })).toHaveAccessibleDescription("Unread management updates");
    fireEvent.click(button); fireEvent.click(button);
    const calls = fetcher.mock.calls.filter(([path]) => path.endsWith("/acknowledge-attention"));
    expect(calls).toHaveLength(1);
    expect(JSON.parse(calls[0][1].body as string)).toEqual({
      incident_id: ADMIN_INCIDENT, revision: 1, attention_mask: 3, request_id: expect.stringMatching(/^[0-9a-f-]{36}$/)
    });
    read = true;
    await act(async () => pending.resolve(adminJson({
      incident_id: ADMIN_INCIDENT, acknowledged_revision: 1, acknowledged_mask: 3
    })));
    await screen.findByText("Read status saved. Fees and account admission are unchanged.");
    expect(await screen.findByText("Read")).toBeInTheDocument();
    expect(screen.queryByText("New journal updates")).not.toBeInTheDocument();
    expect(executionFees().getByText("Unknown — not zero")).toBeInTheDocument();
    expect(fetcher.mock.calls.some(([path]) => path.includes("recovery-check"))).toBe(false);
    await waitFor(() => expect(screen.getByRole("button", { name: "Signed in" })).not.toHaveAccessibleDescription("Unread management updates"));
    for (const suffix of ["/state", "/admission", "/timeline"])
      expect(fetcher.mock.calls.filter(([path]) => path.endsWith(suffix))).toHaveLength(1);
  });
  it("clears details and menu entry when a management read returns 403 without signing out", async () => {
    let revoked = false;
    const { account } = setup(path => revoked && path.endsWith("/incidents/state") ?
      adminJson(null, 403, "access_denied") : undefined);
    await expand(); revoked = true;
    fireEvent.click(within(screen.getByRole("region", { name: "Execution and fees" })).getByRole("button", { name: "Refresh status" }));
    await screen.findByText("Management access was refused. Your normal account access is unchanged.");
    expect(screen.queryByText(ADMIN_OWNER)).not.toBeInTheDocument();
    expect(account.snapshot().status).toBe("authenticated");
    fireEvent.click(screen.getByRole("button", { name: "Signed in" }));
    expect(await screen.findByRole("menuitem", { name: "Sign out" })).toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: /Management center/ })).not.toBeInTheDocument();
  });
  it("does not leak a late read after account invalidation", async () => {
    const pending = deferred<Response>();
    const { account } = setup(path => path.endsWith("/incidents/state") ? pending.promise : undefined);
    fireEvent.click(await screen.findByRole("button", { name: "View incident details" }));
    await screen.findByText("This account has repeated recent incidents.");
    act(() => account.invalidate("Synthetic account boundary"));
    await act(async () => pending.resolve(adminJson(adminOperation)));
    expect(screen.queryByText("Unknown — not zero")).not.toBeInTheDocument();
    expect(screen.queryByText(ADMIN_OWNER)).not.toBeInTheDocument();
  });
  it("hides the menu entry for an ordinary account and makes no management data reads", async () => {
    const { account, fetcher } = setup(path => path.endsWith("/administration/access") ? adminJson(null, 403, "access_denied") : undefined);
    await screen.findByText("Management access was refused. Your normal account access is unchanged.");
    expect(account.snapshot().status).toBe("authenticated");
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session", "/api/v1/administration/access"]);
  });
});

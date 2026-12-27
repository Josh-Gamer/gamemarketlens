/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationAllowance } from "./AdministrationAllowance";
import { adminJson, adminSession, ADMIN_NOW, ADMIN_OWNER } from "./test/administrationFixtures";
import { adminAllowance, adminAllowanceReceipt } from "./test/administrationAllowanceFixture";
import { allowanceReceiptEnvelope, allowanceSubmission, parseAllowanceUsd, type AllowanceSubmission } from "./administrationAllowanceWire";

const accounts: AccountSession[] = [];
afterEach(() => { cleanup(); accounts.splice(0).forEach(account => account.dispose()); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function Surface({ account }: { account: AccountSession }) {
  const entry = useAdministrationEntry();
  return entry?.entry.status === "ready" ? <AdministrationAllowance account={account} denied={entry.deny} ownerId={ADMIN_OWNER} /> : null;
}
async function setup(options: { fresh?: boolean; exempt?: boolean;
  override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined } = {}) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const overridden = options.override?.(path, init); if (overridden) return overridden;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson({ capabilities: ["adjust_allowance", "observe"], reauthenticated: options.fresh ?? true,
      notifications_enabled: false, observed_at: ADMIN_NOW,
      sensitive_expires_at: options.fresh === false ? null : "2026-10-11T01:04:00Z" });
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    if (path.endsWith("/allowance/read")) return adminJson({ ...adminAllowance, exempt: options.exempt ?? false });
    if (path.endsWith("/allowance/preview")) return adminJson(adminAllowanceReceipt(JSON.parse(init.body as string)));
    throw new Error("Unexpected synthetic allowance request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  render(<AdministrationProvider account={account}><Surface account={account} /></AdministrationProvider>);
  fireEvent.click(await screen.findByRole("button", { name: "Read current allowance" }));
  await screen.findByText("Current allowance");
  return { account, fetcher };
}
async function preview() {
  fireEvent.change(screen.getByLabelText("Complete reports"), { target: { value: "6" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview adjustment" }));
  return screen.findByRole("button", { name: "Confirm daily allowance adjustment" });
}
it("moves keyboard focus to the preview and returns it to the draft when editing", async () => {
  await setup();
  await preview();
  // The confirmation button can mount before the proposal's focus effect runs.
  const heading = screen.getByRole("heading", { name: "Before adjustment" });
  await waitFor(() => expect(heading).toHaveFocus());
  fireEvent.click(screen.getByRole("button", { name: "Edit proposal" }));
  expect(screen.getByLabelText("Complete reports")).toHaveFocus();
  expect(screen.getByLabelText("Complete reports")).toHaveValue("6");
});
it.each(["input", "preview", "outside"] as const)("keeps draft expiry focus local from %s", async target => {
  const { fetcher } = await setup();
  const control = target === "input" ? screen.getByLabelText("Complete reports") :
    screen.getByRole("button", { name: target === "preview" ? "Preview adjustment" : "Refresh allowance" });
  control.focus();
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  const notice = screen.getByText("Confirm your sign-in to preview and submit an allowance adjustment.");
  expect(target === "outside" ? control : notice).toHaveFocus();
  expect(fetcher.mock.calls.some(([path]) => /preview|change/.test(path))).toBe(false);
});

it("keeps observed-only and exempt allowances free of sensitive actions", async () => {
  const { fetcher } = await setup({ fresh: false });
  expect(screen.getByText("Confirm your sign-in to preview and submit an allowance adjustment.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Preview adjustment" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => /preview|change|reauthenticate/.test(path))).toBe(false);
});
it("does not offer an adjustment for an exempt long-term account", async () => {
  const { fetcher } = await setup({ exempt: true });
  expect(screen.getByText("This long-term account has no personal daily allowance to adjust.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => /preview|change/.test(path))).toBe(false);
});
it("binds preview and one explicit submission to the exact day, usage, policy, reason and request", async () => {
  let finish!: (value: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const { fetcher } = await setup({ override: path => path.endsWith("/change") ? pending : undefined });
  const confirm = await preview();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/change"))).toBe(false);
  const packet = fetcher.mock.calls.find(([path]) => path.endsWith("/preview"))![1].body;
  expect(JSON.parse(packet as string)).toMatchObject({
    state: adminAllowance, change: { target_user_id: ADMIN_OWNER, day: adminAllowance.day,
      expected_usage: adminAllowance.usage, expected_revision: 0, reason: "service_incident",
      policy_version: adminAllowance.policy.version, values: { ...adminAllowance.current, successful_reports: 6 } }
  });
  fireEvent.click(confirm); fireEvent.click(confirm);
  const changes = fetcher.mock.calls.filter(([path]) => path.endsWith("/change"));
  expect(changes).toHaveLength(1); expect(changes[0][1].body).toBe(packet);
  expect(changes[0][1].headers).toMatchObject({ "X-GMI-CSRF": adminSession.csrf_token });
  await act(async () => finish(adminJson(adminAllowanceReceipt(JSON.parse(packet as string)))));
  expect(await screen.findByText("Adjustment saved with its audit record and account notification. Usage and reservations are unchanged.")).toBeInTheDocument();
  await within(screen.getByRole("region", { name: "Current allowance readback" })).findByText("USD 10.00");
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/allowance/read"))).toHaveLength(2);
});
it("preserves an uncertain submission and only resubmits the same bytes after another explicit click", async () => {
  let attempts = 0;
  const { fetcher } = await setup({ override: (path, init) => {
    if (!path.endsWith("/change")) return;
    return ++attempts === 1 ? Promise.reject(new TypeError("Synthetic lost response")) :
      adminJson(adminAllowanceReceipt(JSON.parse(init.body as string)));
  } });
  fireEvent.click(await preview());
  const retry = await screen.findByRole("button", { name: "Resubmit the same adjustment" });
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/change"))).toHaveLength(1);
  expect(screen.queryByText("Adjustment saved with its audit record and account notification. Usage and reservations are unchanged.")).not.toBeInTheDocument();
  await within(screen.getByRole("region", { name: "Current allowance readback" })).findByText("USD 10.00");
  fireEvent.click(retry);
  await screen.findByText("Adjustment saved with its audit record and account notification. Usage and reservations are unchanged.");
  const changes = fetcher.mock.calls.filter(([path]) => path.endsWith("/change"));
  expect(changes).toHaveLength(2); expect(changes[0][1].body).toBe(changes[1][1].body);
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/preview"))).toHaveLength(1);
});
it.each(["saved", "unknown"] as const)("keeps an existing %s submission visible when sensitive confirmation expires", async outcome => {
  const { fetcher } = await setup({ override: (path, init) => path.endsWith("/change")
    ? outcome === "saved" ? adminJson(adminAllowanceReceipt(JSON.parse(init.body as string))) : Promise.reject(new TypeError("offline"))
    : undefined });
  fireEvent.click(await preview());
  const notice = outcome === "saved"
    ? "Adjustment saved with its audit record and account notification. Usage and reservations are unchanged."
    : "The adjustment may have been saved. The current allowance below is a separate read, not a receipt for this submission.";
  await screen.findByText(notice);
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  expect(screen.getByText(notice)).toBeInTheDocument();
  expect(screen.getByText("Confirm your sign-in to preview and submit an allowance adjustment.")).toBeInTheDocument();
  if (outcome === "unknown") expect(screen.getByRole("button", { name: "Resubmit the same adjustment" })).toBeDisabled();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/change"))).toHaveLength(1);
});
it("refuses an expired confirmation click even before the browser expiry timer runs", async () => {
  const { fetcher } = await setup();
  const confirm = await preview();
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  fireEvent.click(confirm);
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/change"))).toBe(false);
  expect(confirm).toBeDisabled();
  const edit = screen.getByRole("button", { name: "Edit proposal" });
  expect(edit).toBeDisabled();
  fireEvent.click(edit);
  expect(screen.getByRole("heading", { name: "Before adjustment" })).toBeInTheDocument();
  expect(screen.queryByLabelText("Complete reports")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/preview"))).toHaveLength(1);
  expect(screen.getByText("Confirm your sign-in to preview and submit an allowance adjustment.")).toBeInTheDocument();
});

it("refuses a changed or foreign preview and does not enable confirmation", async () => {
  const { fetcher } = await setup({ override: (path, init) => path.endsWith("/preview") ? adminJson({
    ...adminAllowanceReceipt(JSON.parse(init.body as string)), target_user_id: "00000000-0000-0000-0000-000000000099"
  }) : undefined });
  fireEvent.change(screen.getByLabelText("Complete reports"), { target: { value: "6" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview adjustment" }));
  await screen.findByText("The allowance preview could not be confirmed. No adjustment was submitted.");
  expect(screen.queryByRole("button", { name: "Confirm daily allowance adjustment" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/change"))).toBe(false);
});

it.each([
  { label: "legacy", balance: {}, below: "0.288075999", exact: "0.288076", units: 288_076_000 },
  { label: "explicit zero", balance: { assessed_units: 0 }, below: "0.288075999", exact: "0.288076", units: 288_076_000 },
  { label: "mixed", balance: { assessed_units: 8_000_000 }, below: "0.296075999", exact: "0.296076", units: 296_076_000 },
  { label: "held risk moved to assessment", balance: { held_units: 32_000_000, assessed_units: 255_076_000 },
    below: "0.288075999", exact: "0.288076", units: 288_076_000 }
])("checks the fee floor before preview for $label usage", async ({ balance, below, exact, units }) => {
  const usage = { ...adminAllowance.usage, ...balance };
  const { fetcher } = await setup({ override: (path, init) => {
    if (path.endsWith("/allowance/read")) return adminJson({ ...adminAllowance, usage });
    if (path.endsWith("/allowance/preview")) {
      const reply = adminAllowanceReceipt(JSON.parse(init.body as string));
      return adminJson({ ...reply, committed: { ...reply.committed, risk_units: units },
        remaining: { ...reply.remaining, risk_units: 0 } });
    }
  } });
  const risk = screen.getByLabelText("Fee risk limit (USD)");
  const button = screen.getByRole("button", { name: "Preview adjustment" });
  fireEvent.change(risk, { target: { value: below } });
  fireEvent.click(button);
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/preview"))).toBe(false);
  expect(screen.getByRole("alert")).toBeInTheDocument();

  fireEvent.change(risk, { target: { value: exact } });
  fireEvent.click(button);
  expect(await screen.findByRole("button", { name: "Confirm daily allowance adjustment" })).toBeEnabled();
  const previews = fetcher.mock.calls.filter(([path]) => path.endsWith("/preview"));
  expect(previews).toHaveLength(1);
  expect(JSON.parse(previews[0][1].body as string).change).toMatchObject({ expected_usage: usage, values: { risk_units: units } });
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/change"))).toBe(false);
});

it("refuses values below reservations and a proposal that crossed UTC midnight", async () => {
  const { fetcher } = await setup();
  fireEvent.change(screen.getByLabelText("Complete reports"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview adjustment" }));
  expect(await screen.findByText("Enter valid totals that cover existing usage and reservations.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/preview"))).toBe(false);
  const confirm = await preview();
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-12T00:00:00Z"));
  fireEvent.click(confirm);
  expect(await screen.findByText("This UTC day has ended. Refresh the allowance before making a change.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/change"))).toBe(false);
});
it("cannot retain a preview after the account is invalidated or publish a late submission result", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const { account, fetcher } = await setup({ override: path => path.endsWith("/change") ? pending : undefined });
  fireEvent.click(await preview());
  const body = fetcher.mock.calls.find(([path]) => path.endsWith("/change"))![1].body as string;
  act(() => account.invalidate("Synthetic owner change"));
  await act(async () => finish(adminJson(adminAllowanceReceipt(JSON.parse(body)))));
  expect(screen.queryByText(ADMIN_OWNER)).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Confirm daily allowance adjustment" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/allowance/read"))).toHaveLength(1);
});
it("accepts exact USD precision and rejects rounded, non-finite or over-limit amounts", () => {
  expect(parseAllowanceUsd("0.000000001")).toBe(1);
  expect(parseAllowanceUsd("8999999.999999999")).toBe(8_999_999_999_999_999);
  for (const value of ["NaN", "1e2", "-1", "01", "1.0000000001", "9000000.000000001"]) expect(parseAllowanceUsd(value)).toBeNull();
  const submission: AllowanceSubmission = allowanceSubmission(adminAllowance, { ...adminAllowance.current, successful_reports: 6 }, "service_incident");
  const valid = adminAllowanceReceipt(submission), guard = allowanceReceiptEnvelope(submission);
  const envelope = (data: unknown) => ({ data, warnings: [], errors: [] });
  expect(guard(envelope(valid))).toBe(true);
  expect(guard(envelope({ ...valid, next_revision: 2 }))).toBe(false);
  expect(guard(envelope({ ...valid, committed: { ...valid.committed, risk_units: 0 } }))).toBe(false);
});

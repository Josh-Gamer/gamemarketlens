/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationManualRecovery } from "./AdministrationManualRecovery";
import { manualRefusal, manualPreviewEnvelope, manualStatusEnvelope, type ManualPreview, type ManualRequest, type ManualStatus } from "./administrationRecoveryWire";
import { adminJson, adminSession, adminOperation, ADMIN_NOW, ADMIN_OWNER, ADMIN_OPERATION, ADMIN_INCIDENT } from "./test/administrationFixtures";

const preview: ManualPreview = {
  target: { incident_id: ADMIN_INCIDENT, operation_kind: "translation", operation_id: ADMIN_OPERATION, stage: "translation" },
  owner_user_id: ADMIN_OWNER, policy_version: "manual-response-review-v1", enabled: true,
  observed_at: ADMIN_NOW, held_units: 287076000, slot_released: true, response_available: true,
  automatic_active: false, manual_requests: 0, pending_request: false, next_allowed_at: null, snapshot_sha256: "a".repeat(64)
};
function result(packet: ManualRequest): ManualStatus {
  return { receipt: { request_id: packet.request_id, target: packet.target, owner_user_id: ADMIN_OWNER,
    policy_version: "manual-response-review-v1", reason: packet.reason, attempt: 1, held_units: preview.held_units,
    requested_at: ADMIN_NOW, expires_at: "2026-10-11T01:05:00Z" },
  observed_at: ADMIN_NOW, state: "finished", outcome: "transport_unavailable" };
}
const accounts: AccountSession[] = [];
afterEach(() => { cleanup(); accounts.splice(0).forEach(account => account.dispose()); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function Surface({ account }: { account: AccountSession }) {
  const entry = useAdministrationEntry();
  return entry?.entry.status === "ready" ? <AdministrationManualRecovery account={account} denied={entry.deny} operation={adminOperation} /> : <p>{entry?.entry.status}</p>;
}
async function setup(options: { fresh?: boolean; enabled?: boolean; denied?: boolean;
  override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined } = {}) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const overridden = options.override?.(path, init); if (overridden) return overridden;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson({ capabilities: ["manual_recovery", "observe"], reauthenticated: options.fresh ?? true,
      notifications_enabled: false, observed_at: ADMIN_NOW,
      sensitive_expires_at: options.fresh === false ? null : "2026-10-11T01:04:00Z" });
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    if (path.endsWith("/recovery-preview")) return adminJson({ ...preview, enabled: options.enabled ?? true });
    throw new Error("Unexpected synthetic manual request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  render(<AdministrationProvider account={account}><Surface account={account} /></AdministrationProvider>);
  fireEvent.click(await screen.findByRole("button", { name: /Inspect manual-check eligibility/ }));
  await screen.findByText(options.denied ? "denied" : "Manual checks already requested");
  return { account, fetcher };
}
it.each([
  { enabled: false, fresh: true, message: "Manual cost checks are not enabled." },
  { enabled: true, fresh: false, message: "Confirm your sign-in before requesting a manual cost check." }
])("keeps checks unavailable for $message", async options => {
  const { fetcher } = await setup(options);
  expect(screen.getByText(options.message)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Request one saved-response check" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/recovery-check"))).toBe(false);
});
it("binds one explicit check to the current stage and reads a lost response without another check", async () => {
  let packet!: ManualRequest;
  const { fetcher } = await setup({ override: (path, init) => {
    if (path.endsWith("/recovery-check")) { packet = JSON.parse(init.body as string); return Promise.reject(new TypeError("Synthetic disconnect")); }
    if (path.endsWith("/recovery-status")) return adminJson(result(packet));
  } });
  const button = screen.getByRole("button", { name: "Request one saved-response check" });
  act(() => { fireEvent.click(button); fireEvent.click(button); });
  await screen.findByText("The check may have started. Read its status; no check will be repeated automatically.");
  expect(packet).toMatchObject({ target: preview.target, snapshot_sha256: preview.snapshot_sha256, reason: "support_review" });
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/recovery-check"))).toHaveLength(1);
  expect(fetcher.mock.calls.find(([path]) => path.endsWith("/recovery-check"))![1].headers).toMatchObject({ "X-GMI-CSRF": adminSession.csrf_token });
  expect(screen.queryByRole("button", { name: "Refresh status" })).not.toBeInTheDocument();
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  expect(screen.getByText("The check may have started. Read its status; no check will be repeated automatically.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Read check status" }));
  const status = await screen.findByRole("region", { name: "Saved manual-check status" });
  await within(status).findByText("The provider could not be reached. Cost uncertainty remains.");
  fireEvent.click(within(status).getByRole("button", { name: "Refresh status" }));
  await within(status).findByText("The manual check finished.");
  const reads = fetcher.mock.calls.filter(([path]) => path.endsWith("/recovery-status"));
  expect(reads).toHaveLength(2); expect(reads[0][1].body).toBe(JSON.stringify({ request_id: packet.request_id }));
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/recovery-check"))).toHaveLength(1);
});
it("does not invent a manual-check request when a suspended tab submits after expiry", async () => {
  const { fetcher } = await setup();
  const button = screen.getByRole("button", { name: "Request one saved-response check" });
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  fireEvent.click(button);
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/recovery-check"))).toBe(false);
  expect(screen.queryByText("Manual-check reference")).not.toBeInTheDocument();
  expect(screen.getByText("Confirm your sign-in before requesting a manual cost check.")).toBeInTheDocument();
});

it.each(["submit", "reason", "outside"] as const)("keeps expiry focus local from %s", async target => {
  const { fetcher } = await setup();
  const control = target === "reason" ? screen.getByRole("combobox", { name: "Manual-check reason" }) :
    screen.getByRole("button", { name: target === "submit" ? "Request one saved-response check" : "Choose a stage" });
  control.focus();
  vi.mocked(Date.now).mockReturnValue(Date.parse("2026-10-11T01:04:00Z"));
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  const notice = screen.getByText("Confirm your sign-in before requesting a manual cost check.");
  expect(target === "outside" ? control : notice).toHaveFocus();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/recovery-check"))).toBe(false);
  expect(screen.queryByText("Manual-check reference")).not.toBeInTheDocument();
});

it("discards a pending check result after account invalidation", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const { account, fetcher } = await setup({ override: path => path.endsWith("/recovery-check") ? pending : undefined });
  fireEvent.click(screen.getByRole("button", { name: "Request one saved-response check" }));
  const packet = JSON.parse(fetcher.mock.calls.find(([path]) => path.endsWith("/recovery-check"))![1].body as string);
  act(() => account.invalidate("Synthetic account change"));
  await act(async () => finish(adminJson(result(packet))));
  expect(screen.queryByText("The manual check finished.")).not.toBeInTheDocument();
  expect(screen.queryByText(ADMIN_OPERATION)).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/recovery-status"))).toBe(false);
});
it("refuses foreign previews and clears management state on a real permission refusal", async () => {
  const { account, fetcher } = await setup({ denied: true, override: path => path.endsWith("/recovery-preview") ? adminJson(null, 403, "access_denied") : undefined });
  expect(screen.queryByRole("button", { name: "Request one saved-response check" })).not.toBeInTheDocument();
  expect(account.snapshot().status).toBe("authenticated");
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/recovery-check"))).toBe(false);
  const envelope = (data: unknown) => ({ data, warnings: [], errors: [] });
  expect(manualPreviewEnvelope(preview.target, ADMIN_OWNER)(envelope({ ...preview, owner_user_id: ADMIN_OPERATION }))).toBe(false);
});
it("does not allow policy, execution, response, automatic work, pending work or time limits to be bypassed", () => {
  for (const change of [
    { enabled: false }, { slot_released: false }, { held_units: 0 }, { response_available: false },
    { automatic_active: true }, { pending_request: true }, { manual_requests: 4 },
    { manual_requests: 1, next_allowed_at: "2026-10-11T01:30:00Z" }
  ]) expect(manualRefusal({ ...preview, ...change })).not.toBeNull();
  const packet: ManualRequest = { request_id: "00000000-0000-0000-0000-000000000041", target: preview.target, snapshot_sha256: preview.snapshot_sha256, reason: "support_review" };
  const value = result(packet), envelope = (data: unknown) => ({ data, warnings: [], errors: [] });
  expect(manualStatusEnvelope(packet, preview)(envelope(value))).toBe(true);
  for (const receipt of [
    { ...value.receipt, request_id: ADMIN_OPERATION }, { ...value.receipt, held_units: 0 },
    { ...value.receipt, attempt: 2 }, { ...value.receipt, expires_at: "2026-10-11T01:06:00Z" }
  ]) expect(manualStatusEnvelope(packet, preview)(envelope({ ...value, receipt }))).toBe(false);
});

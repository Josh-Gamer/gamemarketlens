/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { administrationDeadline, administrationRemaining } from "./administrationFreshness";
import { isAdministrationAccess, type AdministrationAccess } from "./administrationWire";
import { useAdministrationAccess } from "./useAdministrationAccess";
import { adminJson, adminSession, ADMIN_NOW } from "./test/administrationFixtures";

const access: AdministrationAccess = {
  capabilities: ["adjust_allowance", "manual_recovery", "observe"], reauthenticated: true,
  notifications_enabled: false, observed_at: ADMIN_NOW, sensitive_expires_at: "2026-10-11T01:04:00Z"
};
const accounts: AccountSession[] = [];
afterEach(() => {
  cleanup(); accounts.splice(0).forEach(account => account.dispose());
  vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

it.each([
  { ...access, observed_at: null },
  { ...access, reauthenticated: false },
  { ...access, sensitive_expires_at: ADMIN_NOW },
  { ...access, sensitive_expires_at: "2026-10-12T01:00:00.000001Z" },
  { ...access, sensitive_expires_at: "2026-10-11T01:04:00+01:00" },
  { ...access, authenticated_at: ADMIN_NOW },
  { ...access, confirmation_covers_reads: true, sensitive_expires_at: null },
  { ...access, confirmation_covers_reads: "true" },
])("rejects malformed, expanded or private freshness payload %#", value => {
  expect(isAdministrationAccess(value)).toBe(false);
});

it("keeps the legacy five-minute bound when optional capabilities are present", () => {
  const start = { monotonic: 0, wall: 0 };
  const legacy = { ...access, risk_inventory_enabled: true, web_accounting_enabled: true,
    sensitive_expires_at: "2026-10-11T01:05:00Z" };
  expect(isAdministrationAccess(legacy)).toBe(true);
  expect(administrationDeadline(legacy, start)?.duration).toBe(300000);
  for (const value of [
    { ...legacy, sensitive_expires_at: "2026-10-11T01:05:00.000001Z" },
    { ...legacy, sensitive_expires_at: "2026-10-12T01:00:00Z" },
    { ...legacy, confirmation_covers_reads: true as const, sensitive_expires_at: "2026-10-12T01:00:00.000001Z" },
  ]) {
    expect(isAdministrationAccess(value)).toBe(false);
    expect(administrationDeadline(value, start)).toBeNull();
  }
});

it("uses the full day only for a confirmation covering reads and expires at its original deadline", () => {
  const daily = { ...access, confirmation_covers_reads: true as const, sensitive_expires_at: "2026-10-12T01:00:00Z" };
  expect(isAdministrationAccess(daily)).toBe(true);
  const start = { monotonic: 100, wall: 1000 };
  const deadline = administrationDeadline(daily, start);
  const day = 24 * 60 * 60 * 1000;
  expect(administrationRemaining(deadline, { monotonic: start.monotonic + day - 1, wall: start.wall })).toBe(1);
  expect(administrationRemaining(deadline, { monotonic: start.monotonic + day, wall: start.wall })).toBe(0);
});

it("accepts old observation and expired/null timing without inventing sensitive authority", () => {
  for (const value of [
    { capabilities: ["observe"], reauthenticated: true },
    { ...access, observed_at: null, sensitive_expires_at: null },
    { ...access, sensitive_expires_at: null }
  ]) {
    expect(isAdministrationAccess(value)).toBe(true);
    expect(administrationDeadline(value as AdministrationAccess, { monotonic: 1, wall: 5 })).toBeNull();
  }
});

it("deducts full read latency independently of local clock offset and never extends after clock rollback", () => {
  const deadline = administrationDeadline(access, { monotonic: 100, wall: 1000 });
  expect(administrationRemaining(deadline, { monotonic: 1100, wall: 2000 })).toBe(239000);
  expect(administrationRemaining(deadline, { monotonic: 2100, wall: -5000 })).toBe(238000);
  // Wall time also detects suspended monotonic clocks.
  expect(administrationRemaining(deadline, { monotonic: 2100, wall: 241000 })).toBe(0);
  expect(administrationRemaining(deadline, { monotonic: 2100, wall: 2000 })).toBe(0);
});

async function setup(value: AdministrationAccess = access) {
  vi.useFakeTimers({ toFake: ["Date", "performance", "setTimeout", "clearTimeout"] });
  vi.setSystemTime(ADMIN_NOW);
  const fetcher = vi.fn(async (path: string) => {
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson(value);
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    throw new Error("Unexpected management operation");
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const hook = renderHook(() => useAdministrationAccess(account));
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  expect(hook.result.current.entry.status).toBe("ready");
  return { ...hook, account, fetcher };
}

it("expires the form at the exact bound without hiding observations or requesting a mutation", async () => {
  const { result, rerender, fetcher } = await setup();
  expect(result.current.sensitiveFresh).toBe(true);
  await act(async () => { await vi.advanceTimersByTimeAsync(239999); });
  expect(result.current.canUseSensitiveAccess()).toBe(true);
  rerender();
  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  expect(result.current.sensitiveFresh).toBe(false);
  expect(result.current.canUseSensitiveAccess()).toBe(false);
  expect(result.current.entry).toMatchObject({ status: "ready", access: { reauthenticated: true }, unread: false });
  expect(fetcher).toHaveBeenCalledTimes(3);
});

it("ends management reads and sensitive actions together when the server binds both to the deadline", async () => {
  const { result, fetcher } = await setup({ ...access, confirmation_covers_reads: true });
  expect(result.current.entry).toMatchObject({ status: "ready", access: { reauthenticated: true } });
  await act(async () => { await vi.advanceTimersByTimeAsync(240000); });
  expect(result.current.entry).toMatchObject({ status: "ready", access: { reauthenticated: false }, unread: null });
  expect(result.current.canUseSensitiveAccess()).toBe(false);
  act(() => result.current.refreshSummary());
  expect(fetcher).toHaveBeenCalledTimes(3);
});

it("blocks a stale click before a throttled expiry timer fires", async () => {
  const { result, fetcher } = await setup(access);
  vi.setSystemTime("2026-10-11T01:06:00Z");
  expect(result.current.canUseSensitiveAccess()).toBe(false);
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  expect(result.current.sensitiveFresh).toBe(false);
  expect(result.current.entry.status).toBe("ready");
  expect(fetcher).toHaveBeenCalledTimes(3);
});

it("keeps a legacy server readable but never promotes its observation flag to sensitive freshness", async () => {
  const { result } = await setup({ capabilities: ["observe"], reauthenticated: true });
  expect(result.current.entry.status).toBe("ready");
  expect(result.current.sensitiveFresh).toBe(false);
});

it("a read-only refresh of the same server deadline does not renew it", async () => {
  const { result, fetcher } = await setup();
  await act(async () => { await vi.advanceTimersByTimeAsync(239000); });
  fetcher.mockImplementation(async (path: string) => path.endsWith("/access")
    ? adminJson({ ...access, observed_at: "2026-10-11T01:03:59Z" })
    : adminJson({ observed_at: ADMIN_NOW, has_unread: false }));
  act(() => result.current.retry());
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  expect(result.current.sensitiveFresh).toBe(true);
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(result.current.sensitiveFresh).toBe(false);
});

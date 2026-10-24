/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { jointDetail, jointFixture } from "./test/jointFixture";

const saved = jointDetail(jointFixture()), id = saved.summary.report_id;
const retention = { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  window.history.replaceState(null, "", "/"); });
function setup(owned = true) {
  window.history.replaceState(null, "", `/reports/${id}`);
  const now = Date.now();
  const current = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
    last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
    absolute_expires_at: new Date(now + 3600000).toISOString() } };
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    const savedImage = path === `/api/v1/reports/${id}/presentation?read=saved` ||
      path === `/api/v1/reports/${id}/presentation?read=saved&view=thumbnail`;
    expect(init?.method ?? "GET").toBe(savedImage ? "POST" : "GET");
    if (path === "/api/v1/session") return pending;
    if (path === "/api/v1/research-products") return Promise.resolve(json({
      operation: "research_job_list", available: false, jobs: []
    }));
    if (path === "/api/v1/administration/access") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === "/api/v1/reports") return Promise.resolve(json({
      reports: owned ? [saved.summary] : [], active_count: owned ? 1 : 0, next_cursor: null, retention }));
    if (path === `/api/v1/reports/${id}`) return Promise.resolve(owned ? json(saved) : new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === `/api/v1/reports/${id}/news`) {
      expect(owned).toBe(true); expect(init?.body).toBeUndefined();
      return Promise.resolve(json({ report_id: id, original_sha256: saved.artifacts.json.sha256, news: null }));
    }
    if (path === `/api/v1/reports/${id}/artwork`) {
      expect(owned).toBe(true); expect(init?.body).toBeUndefined();
      return Promise.resolve(json({ enabled: false,
        web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } }));
    }
    if (path === `/api/v1/reports/${id}/presentation?read=saved` ||
        path === `/api/v1/reports/${id}/presentation?read=saved&view=thumbnail`) return Promise.resolve(
      new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "image_not_saved" }] }),
        { status: 404, headers: { "Content-Type": "application/json" } }));
    throw new Error("Unexpected route request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<StrictMode><AccountSessionProvider account={account}><App /></AccountSessionProvider></StrictMode>);
  return { account, fetcher, admit: async () => { await act(async () => { finish(json(current)); }); } };
}
it("preserves the initial saved-report URL through StrictMode admission and reads only the owned original", async () => {
  const { fetcher, admit } = setup();
  expect(window.location.pathname).toBe(`/reports/${id}`);
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session"]);
  await admit();
  // Wait for the lazy reader's concrete completion instead of repeatedly walking
  // the full role tree while its module and protected original are loading.
  await screen.findByText("Clockwork Orchard opened from read-only history.", {}, { timeout: 3000 });
  expect(screen.getByLabelText("Joint report contents", { selector: "nav" })).toBeVisible();
  expect(window.location.pathname).toBe(`/reports/${id}`);
  expect(fetcher.mock.calls.filter(([path]) => String(path) === `/api/v1/reports/${id}`)).toHaveLength(1);
  expect(fetcher.mock.calls.map(([path, init]) => [String(path), init?.method ?? "GET"])
    .filter(([path, method]) => {
      if (path === `/api/v1/reports/${id}/presentation?read=saved`) return method !== "POST";
      return method !== "GET" || !["/api/v1/reports", `/api/v1/reports/${id}`,
        `/api/v1/reports/${id}/strategy`, `/api/v1/reports/${id}/translation?language=en`,
        `/api/v1/reports/${id}/news`, `/api/v1/reports/${id}/artwork`,
        "/api/v1/session", "/api/v1/administration/access", "/api/v1/research-products"].includes(path);
    })).toEqual([]);
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products")).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation?read=saved&view=thumbnail"))).toHaveLength(0);
  const priorLists = fetcher.mock.calls.filter(([path]) => String(path) === "/api/v1/reports").length;
  fireEvent.click(within(screen.getByLabelText("Product destinations", { selector: "nav" })).getByRole("link", { name: "Library" }));
  await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path) === "/api/v1/reports")).toHaveLength(priorLists + 1));
  expect(await screen.findByRole("button", { name: "Open saved report: Clockwork Orchard" })).toBeVisible();
  await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation?read=saved&view=thumbnail"))).toHaveLength(1));
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation"))
    .every(([path]) => String(path).includes("?read=saved"))).toBe(true);
  await act(async () => { window.history.back(); });
  await waitFor(() => expect(window.location.pathname).toBe(`/reports/${id}`));
  expect(await screen.findByLabelText("Joint report contents", { selector: "nav" })).toBeVisible();
});
it("shows an unavailable report only after the owner-scoped detail endpoint denies it", async () => {
  const { fetcher, admit } = setup(false); await admit();
  expect(await screen.findByRole("heading", { name: "This report is not available in your library." })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => String(path) === `/api/v1/reports/${id}`)).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path]) =>
    [`/api/v1/reports/${id}/news`, `/api/v1/reports/${id}/artwork`].includes(String(path)))).toHaveLength(0);
});
it("clears the report address and private content at a later hard boundary", async () => {
  const { account, fetcher, admit } = setup(); await admit();
  await screen.findByRole("navigation", { name: "Joint report contents" });
  const count = fetcher.mock.calls.length;
  act(() => account.invalidate("Synthetic cross-tab account change"));
  await waitFor(() => expect(window.location.pathname).toBe("/research"));
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledTimes(count);
});

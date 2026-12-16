/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
// Transform both real lazy modules during setup, outside the route-read budget.
// React.lazy, Suspense, StrictMode and all protected requests remain exercised.
import "./lazy/RecentReportsEntry";
import "./lazy/CapacityEntry";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { historyPage, pagedDetail, testRetention } from "./test/pagedHistoryFixture";
import { completedLanguage, languageRevision } from "./test/reportLanguageVersionsFixture";

const saved = jointDetail(jointFixture()), id = saved.summary.report_id;
const retention = { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  window.history.replaceState(null, "", "/"); });
function setup(owned = true, read?: () => Promise<Response>, paged = false) {
  window.history.replaceState(null, "", paged ? "/research" : `/reports/${id}`);
  const records = paged ? [saved, ...Array.from({ length: 5 }, (_, index) => {
    const other = pagedDetail(index + 1);
    return { ...other, summary: { ...other.summary, operation: saved.summary.operation,
      report_family: saved.summary.report_family } };
  })] : [];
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
    if (path === "/api/v1/session") return paged ? pending.then(response => response.clone()) : pending;
    if (paged && path === "/api/v1/reports?view=capacity") {
      return Promise.resolve(json({ active_count: records.length, retention: testRetention }));
    }
    if (paged && path === "/api/v1/reports") return Promise.resolve(json(historyPage(records)));
    if (paged && path === "/api/v1/reports?after=" + historyPage(records).next_cursor) {
      return Promise.resolve(json(historyPage(records, 5)));
    }
    if (path === "/api/v1/research-products") return Promise.resolve(json({
      operation: "research_job_list", available: false, jobs: []
    }));
    if (path === "/api/v1/administration/access") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === "/api/v1/reports") return Promise.resolve(json({
      reports: owned ? [saved.summary] : [], active_count: owned ? 1 : 0, next_cursor: null, retention }));
    if (path === `/api/v1/reports/${id}`) return read ? read() : Promise.resolve(owned ? json(saved) : new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === `/api/v1/reports/${id}/commercial`) {
      expect(owned).toBe(true); expect(init?.body).toBeUndefined();
      return Promise.resolve(json({ report_id: id, original_sha256: saved.artifacts.json.sha256, commercial: null }));
    }
    if (path === `/api/v1/reports/${id}/news`) {
      expect(owned).toBe(true); expect(init?.body).toBeUndefined();
      return Promise.resolve(json({ report_id: id, original_sha256: saved.artifacts.json.sha256, news: null
      }));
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
  return { ...mountApplication(), fetcher, admit: async () => { await act(async () => { finish(json(current)); }); } };
}
function mountApplication() {
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  const view = render(<StrictMode><AccountSessionProvider account={account}><App /></AccountSessionProvider></StrictMode>);
  return { account, view };
}
it("preserves the initial saved-report URL through StrictMode admission and reads only the owned original", async () => {
  const { fetcher, admit } = setup();
  expect(window.location.pathname).toBe(`/reports/${id}`);
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session"]);
  await admit();
  // Prove successful reading from the rendered report, independently of announcements.
  expect(await screen.findByLabelText("Joint report contents", { selector: "nav" }, { timeout: 3000 })).toBeVisible();
  expect(window.location.pathname).toBe(`/reports/${id}`);
  expect(fetcher.mock.calls.filter(([path]) => String(path) === `/api/v1/reports/${id}`)).toHaveLength(1);
  expect(fetcher.mock.calls.map(([path, init]) => [String(path), init?.method ?? "GET"])
    .filter(([path, method]) => {
      if (path === `/api/v1/reports/${id}/presentation?read=saved`) return method !== "POST";
      return method !== "GET" || !["/api/v1/reports", `/api/v1/reports/${id}`,
        `/api/v1/reports/${id}/strategy`, `/api/v1/reports/${id}/translation?language=en`,
        `/api/v1/reports/${id}/news`, `/api/v1/reports/${id}/commercial`, `/api/v1/reports/${id}/artwork`,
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
}, 10_000);
it("keeps a text-only library visit private through paging, revalidation, refresh and return", async () => {
  const { account, fetcher, admit } = setup(true, undefined, true);
  const images = () => fetcher.mock.calls.map(([path]) => String(path)).filter(path => path.includes("/presentation"));
  await admit();
  fireEvent.click(await screen.findByRole("button", { name: "Browse library without thumbnails" }, { timeout: 3000 }));
  await screen.findByText("5 of 6 reports loaded", {}, { timeout: 3000 });
  expect(window.location.pathname + window.location.search).toBe("/library");
  expect(screen.getByText(/Library thumbnails are off for this visit/)).toBeVisible();
  const library = () => within(screen.getByRole("region", { name: "Recent reports" }));
  fireEvent.change(library().getByRole("searchbox", { name: "Filter loaded reports" }),
    { target: { value: "Synthetic report 5" } });
  fireEvent.click(library().getByRole("button", { name: "Load more reports" }));
  await screen.findByText("Synthetic report 5");
  fireEvent.change(library().getByRole("searchbox", { name: "Find in your library" }), { target: { value: "" } });
  await act(async () => { await account.check(); });
  expect(account.snapshot().status).toBe("authenticated");
  fireEvent.click(await library().findByRole("button", { name: "Refresh" }));
  await screen.findByText("5 of 6 reports loaded");
  expect(images()).toEqual([]);
  fireEvent.click(library().getByRole("button", { name: "Open saved report: Clockwork Orchard" }));
  expect(await screen.findByLabelText("Joint report contents", { selector: "nav" }, { timeout: 3000 })).toBeVisible();
  const selected = `/api/v1/reports/${id}/presentation?read=saved`;
  await waitFor(() => expect(images()).toEqual([selected]));
  fireEvent.click(screen.getByRole("button", { name: "Return to report library" }));
  await screen.findByText("5 of 6 reports loaded");
  expect(screen.getByText(/Library thumbnails are off for this visit/)).toBeVisible();
  expect(images()).toEqual([selected]);
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/reports/report-") &&
    !String(path).startsWith(`/api/v1/reports/${id}`))).toEqual([]);
}, 15_000);
it("retains a private library across a pinned reading, remount and return, then restores normal browsing", async () => {
  let serial = 0;
  vi.stubGlobal("URL", Object.defineProperties(class extends URL {}, {
    createObjectURL: { value: () => "blob:" + window.location.origin + "/synthetic-" + ++serial },
    revokeObjectURL: { value: vi.fn() }
  }));
  const { fetcher, admit, view } = setup(true, undefined, true);
  const fallback = fetcher.getMockImplementation()!;
  const base = `/api/v1/reports/${id}`, hero = base + "/presentation?read=saved";
  const savedReads = [hero, hero + "&view=positioning", hero + "&view=experience"];
  const images = () => fetcher.mock.calls.map(([path]) => String(path)).filter(path => path.includes("/presentation"));
  const revision = "&revision=" + languageRevision(1);
  const ready = { state: "ready", can_prepare: false };
  fetcher.mockImplementation(async (input, init) => {
    const path = String(input);
    if (path === base + "/translation?language=en" || path === base + "/translation?language=en" + revision) {
      return json(completedLanguage("en", 1, jointFixture()));
    }
    if (path === base + "/artwork") return json({ enabled: true, web: ready, pdf: ready });
    if (savedReads.includes(path)) return new Response(new Uint8Array([255, 216, 255, 217]), { headers: {
      Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
      "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": path === hero ? "cover" : "screenshot",
      "X-GML-Image-Synthetic": "true", "Cache-Control": "no-store", "CDN-Cache-Control": "no-store",
      "Cloudflare-CDN-Cache-Control": "no-store",
      "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().slice(0, 19) + "Z"
    } });
    if (path.endsWith("?read=saved&view=thumbnail")) return new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "image_not_saved" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } });
    return fallback(input, init);
  });
  await admit();
  fireEvent.click(await screen.findByRole("button", { name: "Browse library without thumbnails" }, { timeout: 3000 }));
  fireEvent.click(await screen.findByRole("button", { name: "Open saved report: Clockwork Orchard" }, { timeout: 3000 }));
  await waitFor(() => expect(window.location.search).toBe("?language=en" + revision), { timeout: 3000 });
  await waitFor(() => expect(view.container.querySelectorAll(".gml-private-visual img")).toHaveLength(3));
  expect(images().sort()).toEqual([...savedReads].sort());
  // Recreate the router and session on the replaced history entry with no component state.
  view.unmount();
  const reopened = mountApplication();
  await waitFor(() => expect(reopened.view.container.querySelectorAll(".gml-private-visual img")).toHaveLength(3),
    { timeout: 3000 });
  fireEvent.click(screen.getByRole("button", { name: "Return to report library" }));
  await screen.findByText("5 of 6 reports loaded");
  expect(screen.getByText(/Library thumbnails are off for this visit/)).toBeVisible();
  expect(images().sort()).toEqual([...savedReads, ...savedReads].sort());
  expect(fetcher.mock.calls.filter(([path, init]) => init?.method === "POST" &&
    !savedReads.includes(String(path)))).toEqual([]);
  const navigate = (name: string) => fireEvent.click(
    within(screen.getByLabelText("Product destinations", { selector: "nav" })).getByRole("link", { name }));
  navigate("Research");
  await screen.findByRole("button", { name: "Browse library without thumbnails" });
  navigate("Library");
  await waitFor(() => expect(images()).toContain(hero + "&view=thumbnail"));
  expect(screen.queryByText(/Library thumbnails are off for this visit/)).not.toBeInTheDocument();
}, 20_000);
it.each(["success", "unavailable"] as const)("does not announce an opened report before its %s read resolves", async outcome => {
  let finish!: (value: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const read = vi.fn(() => pending);
  const { admit } = setup(true, read);
  await admit();
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  expect(screen.getByText("Opening saved report…")).toBeVisible();
  expect(screen.queryByText("Saved report opened.")).not.toBeInTheDocument();
  expect(screen.queryByText("Clockwork Orchard opened from read-only history.")).not.toBeInTheDocument();
  await act(async () => finish(outcome === "success" ? json(saved) : new Response(
    JSON.stringify({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }),
    { status: 503, headers: { "Content-Type": "application/json" } })));
  await waitFor(() => expect(screen.queryByText("Opening saved report…")).not.toBeInTheDocument());
  expect(screen.queryByText("Saved report opened.")).not.toBeInTheDocument();
  if (outcome === "success") expect(screen.getByLabelText("Joint report contents", { selector: "nav" })).toBeVisible();
  else expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
});
it("keeps an owner-denied report unavailable without a success announcement", async () => {
  const { fetcher, admit } = setup(false); await admit();
  expect(screen.queryByText("Saved report opened.")).not.toBeInTheDocument();
  expect(await screen.findByRole("heading", { name: "This report is not available in your library." })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => String(path) === `/api/v1/reports/${id}`)).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path]) =>
    [`/api/v1/reports/${id}/news`, `/api/v1/reports/${id}/commercial`,
      `/api/v1/reports/${id}/artwork`].includes(String(path)))).toHaveLength(0);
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

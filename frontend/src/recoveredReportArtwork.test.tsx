/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { ReportHeader } from "./components/ReportHeader";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { ResearchProductRecovery } from "./ResearchProductRecovery";
import { createProductRequests, PRODUCT_JOURNAL_KEY } from "./researchProductRequests";
import type { ResearchProductStatus } from "./researchProductStatus";
import { jointFixture } from "./test/jointFixture";
import { syntheticProductStatus } from "./test/researchProductStatusFixture";

const ID = "10000000-0000-4000-8000-000000000001", report = jointFixture();
const REPORT = report.report.report_id, imagePath = "/api/v1/reports/" + REPORT + "/presentation";
const accounts: AccountSession[] = [];
const json = (data: unknown, status = 200, errors: unknown[] = []) =>
  new Response(JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
const completed = (): ResearchProductStatus => syntheticProductStatus(ID, REPORT, "completed", Date.now());
function storeFor(result = completed(), access = { current: true, alive: true }) {
  const journal = { getItem: () => JSON.stringify([ID]), setItem: vi.fn(), removeItem: vi.fn() };
  const read = vi.fn(async () => ({ ok: true as const, data: result, warnings: [] }));
  return { store: createProductRequests(read, () => access.current, () => access.alive, journal), read, journal, access };
}
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  sessionStorage.removeItem(PRODUCT_JOURNAL_KEY); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

it.each(["completed", "partial"] as const)("hands off only the opened %s new report, once and in memory", async state => {
  const result = completed(); result.state = state;
  if (state === "partial") result.stages.at(-1)!.state = "failed";
  const { store, read, journal } = storeFor(result);
  await store.ensure();
  expect(store.takeRecoveredArtwork(REPORT)).toBe(false);
  store.prepareReportOpening("unknown"); expect(store.takeRecoveredArtwork(REPORT)).toBe(false);
  store.prepareReportOpening(ID);
  expect(store.takeRecoveredArtwork("report-ffffffffffff")).toBe(false);
  expect(store.takeRecoveredArtwork(REPORT)).toBe(true);
  store.prepareReportOpening(ID);
  expect(store.takeRecoveredArtwork(REPORT)).toBe(false);
  expect(read).toHaveBeenCalledOnce();
  expect(journal.setItem).not.toHaveBeenCalled();
});

it.each(["translation", "strategy", "running", "failed", "synthesis_failed", "unobserved"] as const)(
  "does not treat %s as a recovered new report", async mode => {
    const result = completed();
    if (mode === "translation") result.stages = [{ stage: "language", state: "complete" }];
    if (mode === "strategy") result.stages = result.stages.filter(row => row.stage.startsWith("strategic"));
    if (mode === "running" || mode === "failed") { result.state = mode; result.report_id = null; }
    if (mode === "synthesis_failed") { result.state = "partial"; result.stages[1].state = "failed"; }
    const { store } = storeFor(result);
    if (mode !== "unobserved") await store.ensure();
    store.prepareReportOpening(ID);
    expect(store.takeRecoveredArtwork(REPORT)).toBe(false);
  });

it.each(["checking", "expired_epoch", "clear", "reload"] as const)("does not transfer first acquisition through %s", async boundary => {
  const { store, access } = storeFor();
  await store.ensure(); store.prepareReportOpening(ID);
  if (boundary === "checking") access.current = false;
  if (boundary === "expired_epoch") access.alive = false;
  if (boundary === "clear") store.clear();
  if (boundary === "reload") {
    const reloaded = storeFor(); await reloaded.store.ensure();
    expect(reloaded.store.takeRecoveredArtwork(REPORT)).toBe(false);
  } else expect(store.takeRecoveredArtwork(REPORT)).toBe(false);
});

async function renderRecovery(options: { translation?: boolean; initialRoute?: string; failImage?: boolean } = {}) {
  sessionStorage.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify([ID]));
  const paths: string[] = [], result = completed(), now = Date.now();
  if (options.translation) result.stages = [{ stage: "language", state: "complete" }];
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input); paths.push(path);
    if (path === "/api/v1/session") return json({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
      last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
      absolute_expires_at: new Date(now + 3600000).toISOString()
    } });
    if (path === "/api/v1/reports") return json({ reports: [], active_count: 0, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } });
    if (path === "/api/v1/research-products") {
      expect(init?.method).toBe("GET");
      return json({ operation: "research_job_list", available: false, jobs: [] });
    }
    if (path === "/api/v1/research-products/" + ID) return json(result);
    // These retained cases exercise the explicit SC41 compatibility response.
    if (path === `/api/v1/reports/${REPORT}/artwork`) return json({
      enabled: false, web: { state: "unavailable", can_prepare: false },
      pdf: { state: "unavailable", can_prepare: false }
    });
    expect([imagePath, imagePath + "?read=saved"]).toContain(path);
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("X-GMI-CSRF")).toBe("c1.test." + "a".repeat(43));
    if (options.failImage) return json(null, 503, [{ code: "image_read_unavailable" }]);
    return new Response(new Uint8Array([0xff, 0xd8, 0xff, 0xd9]), { headers: {
      Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
      "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": "cover", "X-GML-Image-Synthetic": "true",
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
      "X-GML-Image-Expires": new Date(now + 300000).toISOString().replace(/\.\d{3}Z$/, "Z")
    } });
  });
  vi.stubGlobal("fetch", fetcher);
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => "blob:" + window.location.origin + "/synthetic" });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  render(<StrictMode><MemoryRouter initialEntries={[options.initialRoute ?? "/recovery"]}>
    <InterfaceLanguageProvider initialLanguage="en"><AccountSessionProvider account={account}>
      <Routes>
        <Route path="/recovery" element={<ResearchProductRecovery />} />
        <Route path="/reports/:id" element={<>
          <Link to="/recovery">Return to request</Link>
          <ReportHeader value={report} saved reportId={REPORT} enabled headingId="report-title">
            <p>The saved report and its evidence remain readable.</p>
          </ReportHeader>
        </>} />
      </Routes>
    </AccountSessionProvider></InterfaceLanguageProvider>
  </MemoryRouter></StrictMode>);
  return { account, images: () => paths.filter(path => path.includes("/presentation")), paths };
}

it("carries the recovery link into the real saved header; remount and repeated opening read saved bytes", async () => {
  const { images, paths } = await renderRecovery();
  fireEvent.click(await screen.findByRole("link", { name: "Open saved report" }));
  await screen.findByAltText(report.report.research_object.title + " · cover");
  expect(images()).toEqual([imagePath]);
  fireEvent.click(screen.getByRole("link", { name: "Return to request" }));
  fireEvent.click(await screen.findByRole("link", { name: "Open saved report" }));
  await screen.findByAltText(report.report.research_object.title + " · cover");
  expect(images()).toEqual([imagePath, imagePath + "?read=saved"]);
  expect(paths.filter(path => path.includes("research-products"))).toEqual([
    "/api/v1/research-products/" + ID, "/api/v1/research-products"
  ]);
});

it.each(["ordinary", "translation"] as const)("keeps the %s saved reader on saved-only requests", async mode => {
  const { images } = await renderRecovery({ translation: mode === "translation",
    initialRoute: mode === "ordinary" ? "/reports/" + REPORT : undefined });
  if (mode === "translation") fireEvent.click(await screen.findByRole("link", { name: "Open saved report" }));
  await screen.findByAltText(report.report.research_object.title + " · cover");
  expect(images()).toEqual([imagePath + "?read=saved"]);
});

it("never retries initial acquisition after an unknown response, including double-click recovery", async () => {
  const { images, account } = await renderRecovery({ failImage: true });
  fireEvent.click(await screen.findByRole("link", { name: "Open saved report" }));
  const retry = await screen.findByRole("button", { name: "Retry artwork reading" });
  fireEvent.click(retry); fireEvent.click(retry);
  await waitFor(() => expect(images()).toEqual([imagePath, imagePath + "?read=saved"]));
  expect(screen.getByText("The saved report and its evidence remain readable.")).toBeVisible();
  act(() => account.invalidate());
  expect(screen.queryByText("Loading permitted artwork…")).not.toBeInTheDocument();
});

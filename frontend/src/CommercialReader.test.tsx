/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider, PrivateWorkspace } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportResult } from "./JointReportResult";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { historyPage, testRetention } from "./test/pagedHistoryFixture";
import fixture from "./test/commercialReportFixture.json";
import { CommercialSection } from "./CommercialReader";
import { commercialGuard } from "./commercialWire";
import { commercialNumber } from "./commercialReaderCopy";
import { audienceReaderFixture } from "./test/audienceReaderFixture";
import { playReaderFixture } from "./test/playReaderFixture";

const accounts: AccountSession[] = [];
const json = (data: unknown, status = 200) => new Response(JSON.stringify({ data, warnings: [],
  errors: status === 200 ? [] : [{ code: "service_unavailable" }] }),
  { status, headers: { "Content-Type": "application/json" } });
beforeEach(() => Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() }));
afterEach(() => { act(() => accounts.forEach(a => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });
async function mount(read?: (data: unknown) => Promise<Response>, absence = false,
  includeAudience = false, includePlay = false) {
  const original = jointFixture(); original.reader_language = "en";
  const detail = jointDetail(original), id = original.report.report_id;
  const data = includePlay ? playReaderFixture() : includeAudience ? audienceReaderFixture() : structuredClone(fixture);
  if (!data.commercial) throw Error("Reader test needs material");
  data.report_id = id; data.original_sha256 = detail.artifacts.json.sha256;
  data.commercial.original_sha256 = data.original_sha256;
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json({ authenticated: true,
      csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-10-08T00:00:00Z",
        last_seen_at: "2026-10-08T00:00:00Z", idle_expires_at: "2026-10-08T00:30:00Z",
        absolute_expires_at: "2026-10-08T04:00:00Z" } }));
    if (path === "/api/v1/reports/" + id + "/commercial") {
      expect(init?.method).toBe("GET"); expect(init?.body).toBeUndefined();
      return read ? read(data) : Promise.resolve(json(absence ? { ...data, commercial: null } : data));
    }
    if (path.endsWith("/news")) return Promise.resolve(json({
      report_id: id, original_sha256: data.original_sha256, news: null }));
    if (path.endsWith("/strategy")) return Promise.resolve(json({
      report_id: id, original_sha256: data.original_sha256, state: "failed",
      attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null
    }));
    if (path.endsWith("/presentation?read=saved")) return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path.endsWith("/artwork")) return Promise.resolve(json({ enabled: false,
      web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false } }));
    if (path === "/api/v1/reports") return Promise.resolve(json(historyPage([detail])));
    if (path === "/api/v1/reports?view=capacity") return Promise.resolve(json({ active_count: 1, retention: testRetention }));
    throw new Error("Unexpected reader request: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const rendered = render(<InterfaceLanguageProvider initialLanguage="en"><AccountSessionProvider account={account}>
    <PrivateWorkspace preserveReading><JointReportResult value={original} saved={detail} /></PrivateWorkspace>
  </AccountSessionProvider></InterfaceLanguageProvider>);
  return { ...rendered, fetcher, account, data };
}
it("keeps the base readable during commercial wait, then navigates exact evidence and returns", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const view = await mount(() => pending);
  expect(view.container.querySelector("#joint-executive_summary")).toBeVisible();
  expect(screen.getByText("Reading saved commercial material…")).toBeVisible();
  await act(async () => { finish(json(view.data)); await pending; });
  const section = within(view.container.querySelector("#joint-commercial_context") as HTMLElement);
  const links = await section.findAllByRole("button", { name: /Read commercial source/ });
  const toc = within(view.container.querySelector(".gml-report-toc") as HTMLElement);
  const header = within(view.container.querySelector(".gml-report-header") as HTMLElement);
  expect(toc.getByRole("heading", { name: "Contents · 15 sections" })).toBeVisible();
  expect(header.getByText("15 sections")).toBeVisible();
  const definitions = section.getByText(/Sales count direct store purchases/);
  expect(definitions).toHaveTextContent("Owners include people who activated a key.");
  expect(definitions).toHaveTextContent("Players are owners who played at least once.");
  expect(definitions).toHaveTextContent("Completion time requires separate evidence.");
  expect(section.getAllByText(/18.93/).length).toBeGreaterThan(0);
  fireEvent.click(links[3]);
  await waitFor(() => expect(document.activeElement?.id).toContain("-commercial-evidence-"));
  expect(document.activeElement?.textContent).toContain("18.925 hours");
  fireEvent.click(within(document.activeElement as HTMLElement).getByRole("button", { name: "Return to scale and play investment" }));
  expect(document.activeElement).toHaveAccessibleName("Read commercial source [G4]");
  fireEvent.click(document.getElementById("joint-tab-evidence")!);
  const descriptionId = view.data.commercial?.phases[0].material?.subjects[0].description?.evidence_id;
  const description = document.getElementById("joint-commercial-evidence-" + descriptionId)!;
  fireEvent.click(within(description).getByRole("button", { name: "Return to scale and play investment" }));
  const restoredChapter = within(document.getElementById("joint-commercial_context")!);
  const returned = restoredChapter.getByRole("button", { name: "Read commercial source [G5]" });
  expect(returned).toHaveFocus();
  expect(returned.closest("details")).toHaveAttribute("open");
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/commercial"))).toHaveLength(1);
});
it("keeps an uncertain commercial read local and retries only the saved read with focus return", async () => {
  let available = false;
  const view = await mount(async data => available ? json(data) : json(null, 503));
  const section = within(view.container.querySelector("#joint-commercial_context") as HTMLElement);
  const retry = await section.findByRole("button", { name: "Read saved material again" });
  expect(view.container.querySelector("#joint-executive_summary")).toBeVisible();
  expect(section.getByText(/could not be confirmed/)).toBeVisible();
  available = true; retry.focus(); fireEvent.click(retry);
  await section.findAllByRole("button", { name: /Read commercial source/ });
  expect(document.activeElement?.textContent).toContain("Gamalytic estimates");
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/commercial"))).toHaveLength(2);
  expect(view.fetcher.mock.calls.every(([path, init]) => init?.method === "GET" ||
    String(path).endsWith("/presentation?read=saved") && init?.method === "POST")).toBe(true);
});
it("keeps old reports at their original chapter count and excludes late data after account invalidation", async () => {
  const old = await mount(undefined, true);
  const contents = within(old.container.querySelector(".gml-report-toc") as HTMLElement);
  await contents.findByRole("heading", { name: "Contents · 14 sections" });
  expect(old.container.querySelector("#joint-commercial_context")).toBeNull();
  old.unmount();
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const view = await mount(() => pending);
  act(() => view.account.dispose());
  await act(async () => { finish(json(view.data)); await pending; });
  expect(screen.queryByText("Clockwork Orchard")).not.toBeInTheDocument();
  expect(view.container.querySelector("#joint-executive_summary")).toBeNull();
});

it("reads paired audience evidence through the protected report with focus return and no new collection", async () => {
  const view = await mount(undefined, false, true);
  // Scope the asynchronous wait to the TOC instead of repeatedly walking the
  // entire report (including every hidden evidence and artwork control).
  const toc = view.container.querySelector(".gml-report-toc") as HTMLElement;
  await within(toc).findByRole("heading", { name: "Contents · 16 sections" });
  const chapter = () => within(view.container.querySelector("#joint-audience_context") as HTMLElement);
  const commercial = within(view.container.querySelector("#joint-commercial_context") as HTMLElement);
  expect(chapter().getByText("20.13%")).toBeVisible();
  expect(commercial.queryByText("20.13%")).toBeNull();
  fireEvent.click(chapter().getByRole("button", { name: "Read language evidence [L1]" }));
  await waitFor(() => expect(document.activeElement?.id).toBe("joint-audience-evidence-subject-0"));
  fireEvent.click(within(document.activeElement as HTMLElement).getByRole("button", { name: "Return to audience and languages" }));
  await waitFor(() => expect(document.activeElement?.id).toBe("joint-audience_context"));
  fireEvent.click(chapter().getByRole("button", { name: /Read country evidence/ }));
  await waitFor(() => expect(document.activeElement?.id).toContain("-commercial-evidence-"));
  expect(within(document.activeElement as HTMLElement).getByText("20.125%")).toBeVisible();
  fireEvent.click(within(document.activeElement as HTMLElement).getByRole("button", { name: "Return to audience and languages" }));
  expect(document.activeElement).toHaveAccessibleName(/Read country evidence/);
  expect(document.activeElement?.closest("section")).toHaveAttribute("id", "joint-audience_context");
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/commercial"))).toHaveLength(1);
  expect(view.fetcher.mock.calls.every(([path, init]) => init?.method === "GET" ||
    String(path).endsWith("/presentation?read=saved") && init?.method === "POST")).toBe(true);
  act(() => view.account.dispose());
  expect(view.container.querySelector("#joint-audience_context")).toBeNull();
});

it("returns play evidence to its original chapter and clears protected material when the account ends", async () => {
  const view = await mount(undefined, false, true, true);
  const toc = within(view.container.querySelector(".gml-report-toc") as HTMLElement);
  await toc.findByRole("heading", { name: "Contents · 16 sections" });
  const chapter = within(view.container.querySelector("#joint-core_experience_and_differentiation") as HTMLElement);
  expect(chapter.getByRole("table", { name: "PC" })).toBeVisible();
  fireEvent.click(chapter.getByRole("button", { name: "Read play evidence [L1]" }));
  await waitFor(() => expect(document.activeElement?.id).toBe("joint-audience-evidence-subject-0"));
  const evidence = within(document.activeElement as HTMLElement);
  expect(evidence.getByRole("table", { name: "PC" })).toBeVisible();
  fireEvent.click(evidence.getByRole("button", { name: "Return to Play modes and player limits" }));
  await waitFor(() => expect(document.activeElement?.id).toBe("joint-core_experience_and_differentiation"));
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/commercial"))).toHaveLength(1);
  expect(view.fetcher.mock.calls.every(([path, init]) => init?.method === "GET" ||
    String(path).endsWith("/presentation?read=saved") && init?.method === "POST")).toBe(true);
  act(() => view.account.dispose());
  expect(view.container.querySelector("#joint-core_experience_and_differentiation")).toBeNull();
});

it.each(["en", "zh-CN", "zh-TW"] as const)("presents saved failures and numeric scope in %s without hiding surviving metrics", language => {
  const data = structuredClone(fixture);
  Object.assign(data.commercial.phases[1].material.subjects[0], {
    state: "failed", reason: "transport_error", source: null, description: null, metrics: [], field_gaps: []
  });
  if (!commercialGuard(data.report_id)(data)) throw new Error("Fixture must remain valid");
  const view = render(<CommercialSection state={{ data, busy: false, unconfirmed: false,
    canRead: true, refresh: async () => undefined }} language={language} onInspect={vi.fn()} />);
  expect(view.container.querySelectorAll("dl")).toHaveLength(1);
  expect(screen.getByRole("heading", { name: language === "en" ? "Reference game 1" :
    language === "zh-CN" ? "参考游戏 1" : "參考遊戲 1" })).toBeVisible();
  expect(view.container.textContent).toContain("18.93");
  expect(view.container.textContent).not.toContain("USD");
  expect(view.container.textContent).toContain(language === "en" ? "Other saved evidence remains available" :
    language === "zh-CN" ? "其他已保存证据仍可阅读" : "其他已儲存證據仍可閱讀");
  expect(commercialNumber("0", language)).toBe("0");
});

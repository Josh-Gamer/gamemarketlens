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
import { newsFixture, datedNewsFixture, repeatedWebsiteFixture } from "./test/newsFixture";
import { NewsSection } from "./NewsReader";
import type { NewsPresentation } from "./newsWire";

const accounts: AccountSession[] = [];
const json = (data: unknown, status = 200) => new Response(JSON.stringify({ data, warnings: [],
  errors: status === 200 ? [] : [{ code: "service_unavailable" }] }),
  { status, headers: { "Content-Type": "application/json" } });
beforeEach(() => Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() }));
afterEach(() => { act(() => accounts.forEach(a => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });

async function mount(read?: () => Promise<Response>, news: NewsPresentation | null = newsFixture()) {
  const original = jointFixture(); original.reader_language = "en";
  const detail = jointDetail(original), id = original.report.report_id;
  const data = { report_id: id, original_sha256: detail.artifacts.json.sha256, news };
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json({ authenticated: true,
      csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-10-08T00:00:00Z",
        last_seen_at: "2026-10-08T00:00:00Z", idle_expires_at: "2026-10-08T00:30:00Z",
        absolute_expires_at: "2026-10-08T04:00:00Z" } }));
    if (path === "/api/v1/reports/" + id + "/news") {
      expect(init?.method).toBe("GET"); expect(init?.body).toBeUndefined();
      return read ? read() : Promise.resolve(json(data));
    }
    if (path === "/api/v1/reports/" + id + "/strategy") return Promise.resolve(json({
      report_id: id, original_sha256: detail.artifacts.json.sha256, state: "failed",
      attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null
    }));
    if (path === "/api/v1/reports/" + id + "/presentation?read=saved") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === "/api/v1/reports/" + id + "/artwork") return Promise.resolve(json({
      enabled: false, web: { state: "unavailable", can_prepare: false }, pdf: { state: "unavailable", can_prepare: false }
    }));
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
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  return { ...rendered, fetcher, account, data };
}
it("keeps the root readable while C is pending; saved events survive strategy failure with evidence focus return", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const news = newsFixture(), first = news.events[0];
  news.events.push({ ...first, event: { ...first.event, event_id: "event-followup" } });
  const view = await mount(() => pending, news);
  expect(view.container.querySelector("#joint-executive_summary")).toBeVisible();
  expect(screen.getByText(/Reading saved events/)).toBeVisible();
  await act(async () => { finish(json(view.data)); await pending; });
  const references = await within(view.container.querySelector("#joint-recent_developments") as HTMLElement)
    .findAllByRole("button", { name: /Read source excerpt/ });
  const toc = within(view.container.querySelector(".gml-report-toc") as HTMLElement);
  expect(toc.getByText("Timeline entries: 3")).toBeVisible();
  const origin = references[references.length - 1];
  expect(origin.textContent).toBe(references[0].textContent);
  fireEvent.click(origin);
  await waitFor(() => expect(document.activeElement?.id).toContain("-news-evidence-"));
  expect(screen.getAllByText("A fictional update adds a practice area.").length).toBeGreaterThan(0);
  const excerptPanel = document.activeElement as HTMLElement;
  fireEvent.click(within(excerptPanel).getByRole("button", { name: "Return to recent events" }));
  const followup = view.container.querySelector("#joint-news-event-event-followup") as HTMLElement;
  expect(within(followup).getByRole("button", { name: /Read source excerpt/ })).toHaveFocus();
  fireEvent.click(view.container.querySelector("#joint-tab-evidence")!);
  const direct = view.container.querySelector("#" + excerptPanel.id) as HTMLElement;
  fireEvent.click(within(direct).getByRole("button", { name: "Return to recent events" }));
  expect(view.container.querySelector("#joint-recent_developments")).toHaveFocus();
  expect(view.container.querySelector("#joint-executive_summary")).toBeVisible();
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/news"))).toHaveLength(1);
});
it("opens the repeated excerpt cited by an event and returns to that citation", async () => {
  const news = repeatedWebsiteFixture();
  const view = await mount(undefined, news);
  const chapter = () => within(view.container.querySelector("#joint-recent_developments") as HTMLElement);
  const citation = await chapter().findByRole("button", { name: "Read source excerpt 2" });
  fireEvent.click(citation);
  const cited = view.container.querySelector("#joint-news-evidence-e-web-second") as HTMLElement;
  expect(cited).toHaveFocus();
  expect(within(cited).getByText(news.evidence[1].evidence.statement, { selector: "blockquote" })).toBeVisible();
  expect(within(cited).getByRole("link", { name: "Open source article" })).toHaveAttribute("href", news.evidence[1].evidence.source_url);
  fireEvent.click(within(cited).getByRole("button", { name: "Return to recent events" }));
  expect(chapter().getByRole("button", { name: "Read source excerpt 2" })).toHaveFocus();
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/news"))).toHaveLength(1);
});
it("read failure stays local and explicit retry reads once without generation", async () => {
  let restored = false;
  const view = await mount(async () => restored ? json(view.data) : json(null, 503));
  const recent = within(view.container.querySelector("#joint-recent_developments") as HTMLElement);
  const retry = await recent.findByRole("button", { name: "Read saved events again" });
  expect(view.container.querySelector("#joint-executive_summary")).toBeVisible();
  expect(screen.queryByText(/No publishable event/)).not.toBeInTheDocument();
  restored = true; retry.focus(); fireEvent.click(retry);
  await recent.findAllByRole("button", { name: /Read source excerpt/ });
  expect(document.activeElement?.textContent).toContain("Events reported");
  expect(view.fetcher.mock.calls.filter(([path]) => String(path).endsWith("/news"))).toHaveLength(2);
  expect(view.fetcher.mock.calls.every(([path, init]) => init?.method === "GET" ||
    String(path).endsWith("/presentation?read=saved") && init?.method === "POST")).toBe(true);
});
it.each([
  ["en", "The independent event review did not run for this report."],
  ["zh-CN", "本次报告的近期动态未进行独立审查。"],
  ["zh-TW", "本次報告的近期動態未進行獨立審查。"],
] as const)("shows a confirmed unstarted review without a review action in %s", (language, message) => {
  const state = { data: { report_id: "report-0123456789ab", original_sha256: "a".repeat(64),
    news: null, review_status: "not_run" as const }, busy: false, unconfirmed: false,
    canRead: true, refresh: vi.fn(), continueReview: vi.fn() };
  const view = render(<NewsSection state={state} language={language} prefix="test" onInspect={vi.fn()} />);
  expect(view.container).toHaveTextContent(message);
  expect(within(view.container).queryByRole("button")).toBeNull();
});
it("distinguishes missing saved review and rejects late content after session invalidation", async () => {
  const historical = await mount(undefined, null);
  await waitFor(() => expect(screen.queryByText(/Reading saved events/)).not.toBeInTheDocument());
  expect(screen.queryByText(/No publishable event/)).not.toBeInTheDocument();
  expect(await screen.findByText("No event review result was saved with this report.")).toBeVisible();
  historical.unmount();
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const view = await mount(() => pending);
  act(() => view.account.dispose());
  await act(async () => { finish(json(view.data)); await pending; });
  expect(screen.queryByText("Retained update.")).not.toBeInTheDocument();
  expect(view.container.querySelector("#joint-executive_summary")).toBeNull();
});
it.each([
  ["en", "no events eligible for inclusion", "unavailable under this reading permission"],
  ["zh-CN", "没有符合收录条件的动态", "当前阅读权限下无法展示"],
  ["zh-TW", "沒有符合收錄條件的動態", "目前閱讀權限下無法顯示"],
] as const)("separates review exclusions from reading permissions in %s", (language, rejected, restricted) => {
  const news = datedNewsFixture();
  const saved = { ...news, events: [], excluded_events: news.events.length, withheld_events: 0 };
  const state = { data: { report_id: "report-0123456789ab", original_sha256: "a".repeat(64), news: saved },
    busy: false, unconfirmed: false, refresh: vi.fn(), canRead: true };
  const view = render(<NewsSection state={state} language={language} prefix="test" onInspect={vi.fn()} />);
  expect(view.container).toHaveTextContent(rejected);
  view.rerender(<NewsSection state={{ ...state, data: { ...state.data, news: { ...saved, withheld_events: 1 } } }}
    language={language} prefix="test" onInspect={vi.fn()} />);
  expect(view.container).toHaveTextContent(restricted);
  expect(view.container).not.toHaveTextContent(rejected);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("renders precise planned dates and scoped source gaps in %s", language => {
  const news = datedNewsFixture();
  news.collection[1] = { ...news.collection[1], state: "failed", reason: "news_timeout", permitted_excerpt_count: null, visible_excerpt_count: 0 };
  const subject = news.collection[1].subject_id;
  news.events = news.events.filter(r => r.event.subject_id !== subject);
  news.evidence = news.evidence.filter(r => r.evidence.subject_id !== subject);
  // Use the dated row independently for the calendar layout, then the surviving row for the gap.
  const dated = datedNewsFixture();
  const state = { data: { report_id: "report-0123456789ab", original_sha256: "a".repeat(64), news: dated },
    busy: false, unconfirmed: false, refresh: vi.fn(), canRead: true };
  const view = render(<NewsSection state={state} language={language} prefix="test" onInspect={vi.fn()} />);
  expect(view.container.querySelector('time[datetime="2026-11"]')).toHaveTextContent("2026-11");
  expect(view.container.querySelector('time[datetime="2026-11-01"]')).toBeNull();
  expect(view.container.textContent).not.toContain("2026-11-01");
  view.rerender(<NewsSection state={{ ...state, data: { ...state.data, news } }} language={language} prefix="test" onInspect={vi.fn()} />);
  expect(view.container.querySelectorAll("ol > li")).toHaveLength(1);
  expect(view.container.textContent).toMatch(/Coverage is limited|覆盖有限|涵蓋有限/);
});

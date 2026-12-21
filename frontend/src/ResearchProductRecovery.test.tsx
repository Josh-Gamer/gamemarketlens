/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { ResearchProductRecovery, recoveryMessage } from "./ResearchProductRecovery";
import { syntheticJob } from "./test/researchProductJobFixture";
import { PRODUCT_JOURNAL_KEY } from "./researchProductRequests";
import type { ResearchProductStatus } from "./researchProductStatus";

const ID = "10000000-0000-4000-8000-000000000001", REPORT = "report-0123456789ab";
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
  absolute_expires_at: "2026-09-12T00:00:00Z" } };
const response = (data: unknown, status = 200, errors: unknown[] = []) =>
  new Response(JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
function product(state: ResearchProductStatus["state"] = "completed",
  stageState?: ResearchProductStatus["stages"][number]["state"]): Response {
  return response({ operation: "research_product_status", request_id: ID, state,
    report_id: state === "failed" ? null : REPORT, created_at: "2026-10-08T12:00:00Z",
    closed_at: state === "running" ? null : "2026-10-08T12:10:00Z",
    stages: [{ stage: "language", state: stageState ?? (state === "completed" ? "complete" : "uncertain") }] },
  state === "running" ? 202 : 200);
}
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  sessionStorage.removeItem(PRODUCT_JOURNAL_KEY); vi.restoreAllMocks();
});
function setup(read: () => Promise<Response>, language: InterfaceLanguage = "en", enabled = true, cached = true,
  action?: (path: string, init?: RequestInit) => Promise<Response>, list?: () => Promise<Response>,
  readerReports?: readonly { id: string; title: string }[]) {
  if (cached) sessionStorage.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify([ID]));
  const fetcher = vi.fn((path: string, _init?: RequestInit) => {
    if (path === "/api/v1/session") return Promise.resolve(response(active));
    if (path === "/api/v1/reports") return Promise.resolve(response({
      reports: [], active_count: 0, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    }));
    if (path === "/api/v1/research-products") return list ? list() : Promise.resolve(response({
      operation: "research_job_list", available: false, jobs: []
    }));
    if (path === "/api/v1/research-products/" + ID) return read();
    if (action && ["/cancel", "/reauthorize"].some(suffix => path === "/api/v1/research-products/" + ID + suffix))
      return action(path, _init);
    throw new Error("Unexpected fixture request.");
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<MemoryRouter><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}>
      <section hidden><h1 id="research-heading" tabIndex={-1}>Research</h1></section>
      <h1 id="recent-reports-heading" tabIndex={-1}>Library</h1>
      <ResearchProductRecovery active={enabled} readerReports={readerReports} />
    </AccountSessionProvider>
  </InterfaceLanguageProvider></MemoryRouter>);
  return { account, fetcher };
}
const completedCopy = "Request completed. Saved results are available.";

it.each([
  ["en", "Waiting for source usage confirmation. Saved work is retained. You can leave this page and return later; do not submit the request again.", "Waiting for source usage confirmation", "Recent requests", "Cancel this request", "Open saved report"],
  ["zh-CN", "正在等待来源用量确认。已保存的内容会保留。可以离开此页，稍后回来查看；请勿重复提交。", "等待来源用量确认", "近期请求", "取消此请求", "打开已保存的报告"],
  ["zh-TW", "正在等待來源用量確認。已儲存的內容會保留。可以離開此頁，稍後回來查看；請勿重複提交。", "等待來源用量確認", "近期請求", "取消此請求", "開啟已儲存的報告"]
] as const)("recovers a source-accounting wait without dispatching in %s", async (language, message, label, recent, cancel, open) => {
  const status = { ...syntheticJob("recovering"), report_id: REPORT, waiting_for: "source_accounting" as const };
  const { operation: _operation, status_url: _url, ...job } = status;
  const { fetcher } = setup(async () => response(status, 202), language, true, false, undefined,
    async () => response({ operation: "research_job_list", available: true, jobs: [job] }));
  expect(await screen.findByText(message)).toBeVisible();
  fireEvent.click(screen.getByText(recent));
  expect(screen.getByText(label, { exact: false, selector: "strong" })).toBeVisible();
  expect(screen.getByRole("button", { name: cancel })).toBeEnabled();
  expect(screen.getByRole("link", { name: open })).toHaveAttribute("href", "/reports/" + REPORT);
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
  const row = { requestId: ID, phase: "waiting" as const, status, reads: 1, failure: null };
  expect(recoveryMessage({ ...row, phase: "unavailable" })).toBe("The request status could not be read. This check did not start new research.");
  expect(recoveryMessage({ ...row, status: { ...status, cancellation_requested_at: "2026-10-18T10:02:00Z" } }))
    .toBe("Cancellation requested. Waiting for server confirmation; saved work and charges are retained.");
});

it.each(["en", "zh-CN", "zh-TW"] as const)("reads the existing task immediately after foreground authentication in %s", async language => {
  let finished = false, visible = true;
  vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visible ? "visible" : "hidden");
  const read = vi.fn(async () => product(finished ? "completed" : "running"));
  const { account, fetcher } = setup(read, language);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products")).toHaveLength(1));
  let confirm!: (value: Response) => void;
  const pendingSession = new Promise<Response>(resolve => { confirm = resolve; });
  fetcher.mockImplementationOnce(() => pendingSession);
  visible = false;
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  finished = true;
  visible = true;
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  expect(account.snapshot().status).toBe("checking");
  expect(read).toHaveBeenCalledTimes(1);
  await act(async () => { confirm(response(active)); });
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  const label = language === "en" ? completedCopy : language === "zh-CN"
    ? "请求已完成，可以打开已保存的结果。" : "請求已完成，可以開啟已儲存的結果。";
  expect(screen.getByText(label)).toBeVisible();
  expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it.each([
  ["en", "Request accepted. Waiting for its turn; processing has not started.", "Recent requests"],
  ["zh-CN", "请求已接纳，正在排队，尚未开始处理。", "近期请求"],
  ["zh-TW", "請求已接納，正在排隊，尚未開始處理。", "近期請求"]
] as const)("finds accepted tasks after reload with no local journal in %s", async (language, message, recent) => {
  const { operation: _op, status_url: _url, ...job } = syntheticJob();
  const { fetcher } = setup(async () => response(syntheticJob(), 202), language, true, false, undefined,
    async () => response({ operation: "research_job_list", available: true, jobs: [job] }));
  expect(await screen.findByText(message)).toBeVisible();
  const summary = screen.getByText(recent);
  expect(summary.closest("details")).not.toHaveAttribute("open");
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it("keeps recovered requests inside the reader disclosure and reveals only the selected request", async () => {
  const secondReport = "report-0123456789ac";
  const otherId = "20000000-0000-4000-8000-000000000002";
  const { operation, status_url, ...saved } = syntheticJob("completed");
  const past = { ...saved, request_id: otherId, report_id: secondReport };
  const list = async () => response({ operation: "research_job_list", available: true, jobs: [saved, past] });
  const { fetcher } = setup(async () => response({ ...saved, operation, status_url }), "en", true, true,
    undefined, list, [{ id: REPORT, title: "OpenTTD" }, { id: secondReport, title: "Stardew Valley" }]);
  const summary = await screen.findByText("Recent requests");
  const disclosure = summary.closest("details")!;
  await within(disclosure).findByText(/Stardew Valley/);
  expect(disclosure.open).toBe(false);
  expect(screen.queryByText(completedCopy)).toBeNull();
  fireEvent.click(summary);
  const items = within(disclosure).getAllByRole("listitem");
  expect(items).toHaveLength(2);
  expect(items[0]).toHaveTextContent("OpenTTD");
  expect(items[1]).toHaveTextContent("Stardew Valley");
  const show = within(items[0]).getByRole("button");
  fireEvent.click(show);
  expect(show).toHaveAttribute("aria-expanded", "true");
  expect(await within(items[0]).findByText(completedCopy)).toBeVisible();
  expect(within(items[0]).getByText(ID, { exact: false })).toBeVisible();
  expect(items[1]).not.toHaveTextContent(otherId);
  fireEvent.click(show);
  expect(show).toHaveAttribute("aria-expanded", "false");
  expect(screen.queryByText(completedCopy)).toBeNull();
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it("keeps an unconfirmed local request inspectable on the reader if discovery is unavailable", async () => {
  setup(async () => product(), "en", true, true, undefined,
    async () => response(null, 503, [{ code: "research_product_unavailable" }]), []);
  const summary = await screen.findByText("Recent requests");
  const disclosure = summary.closest("details")!;
  const failure = await within(disclosure).findByText(/Recent requests could not be checked/);
  expect(failure).not.toBeVisible();
  fireEvent.click(summary);
  expect(failure).toBeVisible();
  expect(within(disclosure).getAllByRole("button", { name: "Check recent requests" })).toHaveLength(1);
  fireEvent.click(within(disclosure).getByRole("button", { name: "View request status" }));
  expect(within(disclosure).getByText(ID, { exact: false })).toBeVisible();
});

it("keeps a finished server task out of banners until explicitly inspected", async () => {
  const { operation: _op, status_url: _url, ...job } = syntheticJob("completed");
  setup(async () => response(syntheticJob("completed")), "en", true, false, undefined,
    async () => response({ operation: "research_job_list", available: true, jobs: [job] }));
  const summary = await screen.findByText("Recent requests");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  fireEvent.click(summary);
  fireEvent.click(screen.getByRole("button", { name: "View request status" }));
  expect(await screen.findByText(completedCopy)).toBeVisible();
  await waitFor(() => expect(screen.getByRole("status")).toHaveFocus());
});

it.each([
  ["en", "Recent requests", "Cancel this request", "Retry status read", "Last confirmed status:", "Current stage: composing the report"],
  ["zh-CN", "近期请求", "取消此请求", "重试读取状态", "上次确认的状态：", "当前阶段：整理报告"],
  ["zh-TW", "近期請求", "取消此請求", "重試讀取狀態", "上次確認的狀態：", "目前階段：整理報告"]
] as const)("marks the previous status after an unconfirmed action and clears it after a successful read in %s",
  async (language, recent, cancel, retry, lastConfirmed, stage) => {
    const { operation: _op, status_url: _url, ...job } = syntheticJob();
    const action = vi.fn(async () => response(null, 503, [{ code: "service_unavailable" }]));
    const { fetcher } = setup(async () => response(syntheticJob("processing"), 202), language, true, false, action,
      async () => response({ operation: "research_job_list", available: true, jobs: [job] }));
    fireEvent.click(await screen.findByText(recent));
    expect(screen.queryByText(lastConfirmed, { exact: false, selector: "strong" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: cancel }));
    expect(await screen.findByText(lastConfirmed, { exact: false, selector: "strong" })).toBeVisible();
    expect(screen.queryByRole("button", { name: cancel })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: retry }));
    expect(await screen.findByText(stage)).toBeVisible();
    expect(screen.queryByText(lastConfirmed, { exact: false, selector: "strong" })).not.toBeInTheDocument();
    expect(action).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST").map(([path]) => path))
      .toEqual(["/api/v1/research-products/" + ID + "/cancel"]);
  });

it("keeps the mutation uncertainty visible when its read-only check is refused", async () => {
  const { operation: _op, status_url: _url, ...job } = syntheticJob();
  const action = vi.fn(async () => { throw new TypeError("Simulated lost reply"); });
  const read = vi.fn(async () => response(null, 403, [{ code: "forbidden" }]));
  setup(read, "en", true, false, action, async () => response({ operation: "research_job_list", available: true, jobs: [job] }));
  fireEvent.click(await screen.findByText("Recent requests"));
  fireEvent.click(screen.getByRole("button", { name: "Cancel this request" }));
  fireEvent.click(await screen.findByRole("button", { name: "Retry status read" }));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  await screen.findByText("The status check was refused. Check your access before continuing.");
  expect(screen.getByText("The previous action is unconfirmed. Do not repeat it. Check the existing task status only.")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Cancel this request" })).toBeNull();
  expect(action).toHaveBeenCalledTimes(1);
});

it("marks retained list entries when refreshing recent requests fails", async () => {
  const { operation: _op, status_url: _url, ...job } = syntheticJob("completed");
  const list = vi.fn().mockResolvedValueOnce(response({ operation: "research_job_list", available: true, jobs: [job] }))
    .mockResolvedValueOnce(response(null, 503, [{ code: "research_product_unavailable" }]));
  const { fetcher } = setup(async () => product(), "en", true, false, undefined, list);
  fireEvent.click(await screen.findByText("Recent requests"));
  expect(screen.queryByText("Last confirmed status:", { exact: false, selector: "strong" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Check recent requests" }));
  expect(await screen.findByText("Last confirmed status:", { exact: false, selector: "strong" })).toBeVisible();
  expect(screen.getByText("Completed", { exact: false, selector: "strong" })).toBeVisible();
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it("shows unknown discovery separately and retries only on request", async () => {
  const list = vi.fn().mockResolvedValueOnce(response(null, 503, [{ code: "research_product_unavailable" }]))
    .mockResolvedValueOnce(response({ operation: "research_job_list", available: true, jobs: [] }));
  const { fetcher } = setup(async () => product(), "zh-CN", true, false, undefined, list);
  expect(await screen.findByText("暂时无法查询近期请求。已接纳的任务可能仍在排队或处理，请勿为查找任务而重复提交。")).toBeVisible();
  expect(list).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "查询近期请求" }));
  expect(await screen.findByText("近期请求")).toBeVisible();
  expect(list).toHaveBeenCalledTimes(2);
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it.each([
  ["en", "This request ended without saving a new report. Other saved reports are unchanged. No automatic retry was made.", "Dismiss request notice"],
  ["zh-CN", "本次请求已结束，未新增已保存报告。其他已保存报告不受影响，也未自动重试。", "关闭请求提示"],
  ["zh-TW", "本次請求已結束，未新增已儲存報告。其他已儲存報告不受影響，也未自動重試。", "關閉請求提示"]
] as const)("keeps a real failed request scoped to its own outcome in %s", async (language, copy, dismiss) => {
  const { fetcher } = setup(async () => product("failed"), language);
  expect(await screen.findByText(copy)).toBeVisible();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: dismiss }));
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it.each([
  ["en", "Request accepted. Waiting for its turn; processing has not started."],
  ["zh-CN", "请求已接纳，正在排队，尚未开始处理。"],
  ["zh-TW", "請求已接納，正在排隊，尚未開始處理。"]
] as const)("shows confirmed queue acceptance in %s without pretending processing began", async (language, copy) => {
  const { fetcher } = setup(async () => response(syntheticJob(), 202), language);
  expect(await screen.findByText(copy)).toBeVisible();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
});

it("uses a deliberate continue action for the same paused task, with focus retained", async () => {
  const action = vi.fn().mockResolvedValue(response(syntheticJob(), 202));
  setup(async () => response(syntheticJob("awaiting_auth"), 202), "zh-TW", true, true, action);
  fireEvent.click(await screen.findByRole("button", { name: "繼續既有請求" }));
  expect(await screen.findByText("請求已接納，正在排隊，尚未開始處理。")).toBeVisible();
  expect(screen.getByRole("status")).toHaveFocus();
  expect(action).toHaveBeenCalledTimes(1);
  expect(action.mock.calls[0][0]).toBe("/api/v1/research-products/" + ID + "/reauthorize");
  expect(action.mock.calls[0][1]).toMatchObject({ method: "POST", body: "{}" });
  expect(action.mock.calls[0][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
});

it("shows a requested cancellation until the server confirms closure", async () => {
  const stopped = { ...syntheticJob("recovering"), cancellation_requested_at: "2026-10-18T10:02:00Z" };
  const action = vi.fn().mockResolvedValue(response(stopped, 202));
  setup(async () => response(syntheticJob(), 202), "en", true, true, action);
  fireEvent.click(await screen.findByRole("button", { name: "Cancel this request" }));
  expect(await screen.findByText("Cancellation requested. Waiting for server confirmation; saved work and charges are retained.")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Cancel this request" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Dismiss request notice" })).not.toBeInTheDocument();
  expect(action).toHaveBeenCalledTimes(1);
});

it("shows a server stage only after work started", async () => {
  setup(async () => response(syntheticJob("processing"), 202), "zh-CN");
  expect(await screen.findByText("当前阶段：整理报告")).toBeVisible();
  expect(screen.getByText("正在处理请求。本页只查询已有任务的状态。")).toBeVisible();
});

it("does not turn a claim, cancellation request or failed read into completed work", () => {
  const status = syntheticJob("processing");
  const row = { requestId: ID, phase: "waiting" as const, status, reads: 0, failure: null };
  expect(recoveryMessage({ ...row, status: { ...status, phase: null,
    execution_started_at: null, execution_deadline: null } })).toBe("Request accepted. Preparing to begin processing.");
  expect(recoveryMessage({ ...row, status: { ...status, cancellation_requested_at: "2026-10-18T10:02:00Z" } }))
    .toBe("Cancellation requested. Waiting for server confirmation; saved work and charges are retained.");
  expect(recoveryMessage({ ...row, phase: "unavailable" })).toBe("The request status could not be read. This check did not start new research.");
  expect(recoveryMessage({ ...row, status: syntheticJob("recovering") }))
    .toBe("The server is checking interrupted work. Saved results and unresolved charges are retained. No new request was started.");
});

it("distinguishes content omissions, interrupted work, missing context and an unavailable read", () => {
  const status = syntheticJob("partial");
  const row = { requestId: ID, phase: "finished" as const, status, reads: 1, failure: null };
  expect(recoveryMessage({ ...row, status: { ...status, reading_outcome: "outputs_received" } }))
    .toMatch(/^Report saved. You can start reading./);
  expect(recoveryMessage({ ...row, status: { ...status, reading_outcome: "interrupted" } }))
    .toMatch(/^Processing ended before all requested work was ready./);
  expect(recoveryMessage(row)).toContain("reason this request ended is not available here");
  expect(recoveryMessage({ ...row, phase: "unavailable" }))
    .toBe("The request status could not be read. This check did not start new research.");
  expect(status.state).toBe("partial");
});

it("keeps uncertain legacy output distinct from interrupted or received output", () => {
  const status: ResearchProductStatus = { operation: "research_product_status", request_id: ID,
    state: "partial", report_id: REPORT, created_at: "2026-10-08T12:00:00Z",
    closed_at: "2026-10-08T12:10:00Z", stages: [{ stage: "language", state: "uncertain" }] };
  const row = { requestId: ID, phase: "finished" as const, status, reads: 1, failure: null };
  expect(recoveryMessage(row)).toContain("reason this request ended is not available here");
  expect(recoveryMessage({ ...row, status: { ...status, stages: [{ stage: "language", state: "failed" }] } }))
    .toMatch(/^Processing ended before all requested work was ready./);
  expect(recoveryMessage({ ...row, status: { ...status, stages: [{ stage: "language", state: "output_received" }] } }))
    .toMatch(/^Report saved. You can start reading./);
});

describe("product recovery in the protected workspace", () => {
  it.each([
    ["en", "Processing ended before all requested work was ready. The saved report is available to read; no automatic retry is scheduled.", "Open saved report"],
    ["zh-CN", "处理已结束，但尚有请求的内容未能完成。可以阅读已保存的报告；系统不会自动重试。", "打开已保存的报告"],
    ["zh-TW", "處理已結束，但尚有請求的內容未能完成。可以閱讀已儲存的報告；系統不會自動重試。", "開啟已儲存的報告"]
  ] as const)("restores a partial result honestly in %s without a new model request", async (language, copy, link) => {
    const { fetcher } = setup(async () => product("partial", "failed"), language);
    expect(await screen.findByText(copy)).toBeVisible();
    expect(screen.getByRole("link", { name: link })).toHaveAttribute("href", "/reports/" + REPORT);
    expect(screen.queryByText(completedCopy)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry status read" })).not.toBeInTheDocument();
    expect(fetcher.mock.calls.map(([path, init]) => [path, init?.method])).toEqual([
      ["/api/v1/session", "GET"], ["/api/v1/reports", "GET"], ["/api/v1/research-products/" + ID, "GET"],
      ["/api/v1/research-products", "GET"]]);
  });
  it("keeps a denied status read separate from a valid session and does not retry it on reconnect", async () => {
    const read = vi.fn(async () => response(null, 403, [{ code: "forbidden" }]));
    const { account, fetcher } = setup(read);
    expect(await screen.findByText("This action was refused. Check your access before continuing.")).toBeVisible();
    expect(account.snapshot().status).toBe("authenticated");
    expect(screen.queryByText("This page will check again automatically. Do not resubmit your request.")).toBeNull();
    act(() => window.dispatchEvent(new Event("online")));
    expect(read).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/session")).toHaveLength(2);
    expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
  });
  it.each([
    ["en", "This page will check again automatically. Do not resubmit your request.", "The connection was interrupted. The task may still be running.", "Open saved report"],
    ["zh-CN", "本页会自动继续查询进度。请勿重复提交请求。", "连接中断，任务可能仍在执行。", "打开已保存的报告"],
    ["zh-TW", "本頁會自動繼續查詢進度。請勿重複提交請求。", "連線中斷，任務可能仍在執行。", "開啟已儲存的報告"]
  ] as const)("resumes the original task after reconnect and links a partial report by GET alone in %s",
    async (language, notice, interrupted, link) => {
      const read = vi.fn().mockRejectedValueOnce(new TypeError("offline"))
        .mockResolvedValueOnce(product("partial", "failed"));
      const { fetcher } = setup(read, language);
      expect(await screen.findByText(interrupted)).toBeVisible();
      expect(screen.getByText(notice)).toBeVisible();
      expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBe(JSON.stringify([ID]));
      act(() => {
        window.dispatchEvent(new Event("online"));
        window.dispatchEvent(new Event("online"));
      });
      expect(await screen.findByRole("link", { name: link })).toHaveAttribute("href", "/reports/" + REPORT);
      expect(screen.queryByText(notice)).toBeNull();
      expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
      expect(read).toHaveBeenCalledTimes(2);
      expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
    });
  it("recovers a manual read locally and returns keyboard focus when its notice is dismissed", async () => {
    let recovered = false;
    const { fetcher } = setup(async () => recovered ? product() :
      response(null, 503, [{ code: "service_unavailable" }]));
    const retry = await screen.findByRole("button", { name: "Retry status read" });
    expect(screen.getByText("The request status could not be read. This check did not start new research.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open saved report" })).not.toBeInTheDocument();
    const notice = retry.closest('[role="status"]');
    retry.focus(); recovered = true; fireEvent.click(retry);
    expect(await screen.findByText(completedCopy)).toBeVisible();
    expect(notice).toHaveFocus();
    expect(screen.queryByRole("button", { name: "Retry status read" })).not.toBeInTheDocument();
    expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
    const dismiss = screen.getByRole("button", { name: "Dismiss request notice" });
    dismiss.focus(); fireEvent.click(dismiss);
    expect(screen.queryByText(completedCopy)).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Library" })).toHaveFocus();
    expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
    expect(fetcher).toHaveBeenCalledTimes(5);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products/" + ID)).toHaveLength(2);
  });
  it("does not add a permanent status or export step when no recovery reference exists", async () => {
    const read = vi.fn(async () => product()), { account, fetcher } = setup(read, "en", true, false);
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(read).not.toHaveBeenCalled();
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session", "/api/v1/reports", "/api/v1/research-products"]);
  });
  it("does not read or poll parked workspaces", async () => {
    const read = vi.fn(async () => product()), { account } = setup(read, "en", false);
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(read).not.toHaveBeenCalled();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
  it("clears the previous account result and authorizes the opaque reference again", async () => {
    let changed = false;
    const { account, fetcher } = setup(async () => changed
      ? response(null, 404, [{ code: "report_not_found" }]) : product("running"));
    expect(await screen.findByRole("link", { name: "Open saved report" })).toBeVisible();
    changed = true; act(() => account.invalidate());
    expect(screen.queryByRole("link", { name: "Open saved report" })).not.toBeInTheDocument();
    await act(async () => { await account.check(); });
    expect(await screen.findByText("This request could not be read for the current account. Open the report library to check saved results.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open saved report" })).not.toBeInTheDocument();
    expect(fetcher.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true);
  });
});

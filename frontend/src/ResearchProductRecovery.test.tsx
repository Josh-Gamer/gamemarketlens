/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { ResearchProductRecovery } from "./ResearchProductRecovery";
import { PRODUCT_JOURNAL_KEY } from "./researchProductRequests";
import type { ResearchProductStatus } from "./researchProductStatus";

const ID = "10000000-0000-4000-8000-000000000001", REPORT = "report-0123456789ab";
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
  absolute_expires_at: "2026-09-12T00:00:00Z" } };
const response = (data: unknown, status = 200, errors: unknown[] = []) =>
  new Response(JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
function product(state: ResearchProductStatus["state"] = "completed"): Response {
  return response({ operation: "research_product_status", request_id: ID, state,
    report_id: state === "failed" ? null : REPORT, created_at: "2026-10-08T12:00:00Z",
    closed_at: state === "running" ? null : "2026-10-08T12:10:00Z",
    stages: [{ stage: "language", state: state === "completed" ? "complete" : "uncertain" }] },
  state === "running" ? 202 : 200);
}
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  sessionStorage.removeItem(PRODUCT_JOURNAL_KEY); vi.restoreAllMocks();
});
function setup(read: () => Promise<Response>, language: InterfaceLanguage = "en", enabled = true, cached = true) {
  if (cached) sessionStorage.setItem(PRODUCT_JOURNAL_KEY, JSON.stringify([ID]));
  const fetcher = vi.fn((path: string, _init?: RequestInit) => {
    if (path === "/api/v1/session") return Promise.resolve(response(active));
    if (path === "/api/v1/reports") return Promise.resolve(response({
      reports: [], active_count: 0, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false }
    }));
    if (path === "/api/v1/research-products/" + ID) return read();
    throw new Error("Unexpected fixture request.");
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<MemoryRouter><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}>
      <section hidden><h1 id="research-heading" tabIndex={-1}>Research</h1></section>
      <h1 id="recent-reports-heading" tabIndex={-1}>Library</h1>
      <ResearchProductRecovery active={enabled} />
    </AccountSessionProvider>
  </InterfaceLanguageProvider></MemoryRouter>);
  return { account, fetcher };
}
const completedCopy = "Request completed. Saved results are available.";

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

describe("product recovery in the protected workspace", () => {
  it.each([
    ["en", "Some results were saved, but required stages did not complete. Open the saved report to review its limitations.", "Open saved report"],
    ["zh-CN", "部分结果已保存，但必要阶段未全部完成。请打开已保存的报告查看限制。", "打开已保存的报告"],
    ["zh-TW", "部分結果已儲存，但必要階段未全部完成。請開啟已儲存的報告查看限制。", "開啟已儲存的報告"]
  ] as const)("restores a partial result honestly in %s without a new model request", async (language, copy, link) => {
    const { fetcher } = setup(async () => product("partial"), language);
    expect(await screen.findByText(copy)).toBeVisible();
    expect(screen.getByRole("link", { name: link })).toHaveAttribute("href", "/reports/" + REPORT);
    expect(screen.queryByText(completedCopy)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry status read" })).not.toBeInTheDocument();
    expect(fetcher.mock.calls.map(([path, init]) => [path, init?.method])).toEqual([
      ["/api/v1/session", "GET"], ["/api/v1/reports", "GET"], ["/api/v1/research-products/" + ID, "GET"]]);
  });
  it("recovers a failed read locally and returns keyboard focus when its notice is dismissed", async () => {
    let recovered = false;
    const { fetcher } = setup(async () => recovered ? product() :
      response(null, 503, [{ code: "service_unavailable" }]));
    const retry = await screen.findByRole("button", { name: "Retry status read" });
    expect(screen.getByText("The request status could not be read. No new research was started.")).toBeVisible();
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
    expect(fetcher).toHaveBeenCalledTimes(4);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products/" + ID)).toHaveLength(2);
  });
  it("does not add a permanent status or export step when no recovery reference exists", async () => {
    const read = vi.fn(async () => product()), { account, fetcher } = setup(read, "en", true, false);
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(read).not.toHaveBeenCalled();
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session", "/api/v1/reports"]);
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

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportResult } from "./JointReportResult";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { completedLanguage, languageRevision, pendingLanguage } from "./test/reportLanguageVersionsFixture";
import { strategyGuard, type StrategyData } from "./strategyWire";
import type { ReportLanguage } from "./reportLanguage";
import receipt from "./test/strategy-http.json";
import { historyPage, testRetention } from "./test/pagedHistoryFixture";

const original = jointFixture(), saved = jointDetail(original), id = saved.summary.report_id;
const accounts: AccountSession[] = [];
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { headers: { "Content-Type": "application/json" } });
afterEach(() => { act(() => accounts.forEach(a => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });

function strategy(present: boolean, closed = false): StrategyData {
  // Bind the retained synthetic analysis to this synthetic reader fixture only.
  const data = structuredClone(receipt.data) as StrategyData;
  data.report_id = id; data.original_sha256 = saved.artifacts.json.sha256;
  const target = data.analysis!.scope.subjects[0];
  target.original_report_id = id; target.original_sha256 = data.original_sha256;
  data.analysis!.evidence.filter(e => e.subject_id === target.subject_id)
    .forEach(e => { e.original_sha256 = data.original_sha256; });
  if (!present) Object.assign(data, { analysis: null, state: closed ? "closed" : "not_requested",
    saved_attempt_id: null, attempt_id: null, cost: null, execution_available: !closed });
  if (!strategyGuard(id)(data)) throw new Error("Invalid synthetic reader binding");
  return data;
}

async function mount(options: {
  present?: boolean; closed?: boolean; capture?: boolean; language?: ReportLanguage;
  legacy?: boolean; originalFallback?: boolean; languageRead?: () => Promise<Response>;
  read?: () => Promise<Response>;
} = {}) {
  const language = options.language ?? "en", data = strategy(options.present ?? false, options.closed);
  const value = structuredClone(original); value.descriptor.report_language = language;
  if (options.legacy) delete value.descriptor.report_language;
  const detail = jointDetail(value), translated = completedLanguage(language);
  const expectedHash = data.analysis?.analysis_sha256 ?? "none";
  const pdfBytes = new TextEncoder().encode("%PDF-1.7 synthetic transport boundary");
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json({ authenticated: true,
      csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001",
        created_at: "2026-10-08T00:00:00Z", last_seen_at: "2026-10-08T00:00:00Z",
        idle_expires_at: "2026-10-08T00:30:00Z", absolute_expires_at: "2026-10-08T04:00:00Z"
      } }));
    if (path === "/api/v1/reports/" + id + "/commercial") {
      expect(init?.method).toBe("GET"); expect(init?.body).toBeUndefined();
      return Promise.resolve(json({ report_id: id, original_sha256: detail.artifacts.json.sha256, commercial: null }));
    }
    if (path === "/api/v1/reports/" + id + "/news") return Promise.resolve(json({
      report_id: id, original_sha256: detail.artifacts.json.sha256, news: null }));
    if (path === "/api/v1/reports/" + id + "/strategy") {
      expect(init?.method).toBe("GET");
      return options.read ? options.read() : Promise.resolve(json(data));
    }
    if (path === "/api/v1/reports/" + id) return Promise.resolve(json(detail));
    if (path === "/api/v1/reports") return Promise.resolve(json(historyPage([detail])));
    if (path === "/api/v1/reports?view=capacity") return Promise.resolve(json({ active_count: 1, retention: testRetention }));
    if (path === "/api/v1/reports/" + id + "/presentation?read=saved") return Promise.resolve(new Response(JSON.stringify({
      data: null, warnings: [], errors: [{ code: "report_not_found" }]
    }), { status: 404, headers: { "Content-Type": "application/json" } }));
    if (path === "/api/v1/reports/" + id + "/translation?language=" + (options.legacy ? "en" : language))
      return options.languageRead ? options.languageRead() : Promise.resolve(json(options.legacy || options.originalFallback ? pendingLanguage(options.legacy ? "en" : language) : { ...translated,
        report: { ...value, reader_language: language, presentation: translated.report!.presentation } }));
    expect(path).toBe("/api/v1/reports/" + id + "/pdf" + (options.legacy || options.originalFallback ? "?view=original" : "?language=" + language + "&revision=" + languageRevision(1)));
    expect(init?.headers).toMatchObject({ "X-GML-Strategy-SHA256": expectedHash,
      "X-GML-Commercial-Selection": "none" });
    return Promise.resolve(new Response(pdfBytes, { headers: {
      "Content-Type": "application/pdf", "Content-Length": String(pdfBytes.length),
      "Content-Disposition": 'attachment; filename="GameMarketLens-' + id + '.pdf"',
      "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
      "X-GML-Strategy-SHA256": expectedHash, "X-GML-News-SHA256": "none",
      "X-GML-Commercial-Selection": "none"
    } }));
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const rendered = render(<InterfaceLanguageProvider initialLanguage={language}><AccountSessionBoundary account={account}>
    <JointReportResult value={value} {...options.capture ? { capture: { kind: "protected" as const,
      value: { status: "saved" as const, report_id: id, detail_path: "/api/v1/reports/" + id } } } : { saved: detail }} />
  </AccountSessionBoundary></InterfaceLanguageProvider>);
  const header = rendered.container.querySelector("header")!;
  const pdf = header.querySelector<HTMLButtonElement>("#joint-pdf")!;
  return { ...rendered, fetcher, account, pdf, header, data };
}

it.each((["en", "zh-CN", "zh-TW"] as const).flatMap(language =>
  [true, false].map(capture => ({ language, capture }))))(
  "$language capture=$capture: reads automatically and exports the exact saved analysis revision", async ({ language, capture }) => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn(() => "blob:synthetic") });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    const { pdf, header, container, fetcher, unmount, data } = await mount({ present: true, capture, language });
    await waitFor(() => expect(pdf).toBeEnabled());
    expect(header.querySelector(".gml-report-read-error")).toBeNull();
    expect(container.querySelector("form, input[type=datetime-local], textarea")).toBeNull();
    expect(container.textContent).not.toMatch(/Read saved status|读取保存状态|讀取儲存狀態|Create a strategic analysis|创建战略分析|建立策略分析/);
    for (const figure of data.analysis!.figures) {
      const rendered = container.querySelector('figure[aria-labelledby="joint-' + figure.figure_id + '"]');
      if (figure.kind === "positioning_matrix") {
        const disclosure = rendered!.closest("details")!;
        expect(disclosure).not.toHaveAttribute("open");
        expect(rendered).not.toBeVisible();
        const summary = disclosure.querySelector("summary")!;
        expect(summary).toHaveTextContent(language === "en" ? "Compare retained source descriptions" :
          language === "zh-CN" ? "核对各作品的来源描述" : "核對各作品的來源描述");
        fireEvent.click(summary);
        expect(disclosure).toHaveAttribute("open");
      }
      expect(rendered).toBeVisible();
      expect(within(rendered as HTMLElement).getByRole("table")).toBeVisible();
    }
    fireEvent.click(screen.getAllByRole("tab")[1]);
    expect(screen.getByText(language === "en" ? "Saved scope and version" :
      language === "zh-CN" ? "已保存范围与版本" : "已儲存範圍與版本")).toBeInTheDocument();
    fireEvent.click(pdf);
    await waitFor(() => expect(fetcher.mock.calls.filter(([p]) => String(p).includes("/pdf?"))).toHaveLength(1));
    await waitFor(() => expect(click).toHaveBeenCalledOnce());
    expect(fetcher.mock.calls.filter(([p]) => String(p).endsWith("/strategy"))).toHaveLength(1);
    unmount();
  });

it.each([true, false])("exports a historical report with no analysis; capability closed=%s", async closed => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn(() => "blob:synthetic") });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
  const { pdf, header, container, fetcher } = await mount({ closed });
  await waitFor(() => expect(pdf).toBeEnabled());
  expect(header.querySelector(".gml-report-read-error")).toBeNull();
  expect(within(header).queryByRole("button", { name: "Retry" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
  expect(container).toHaveTextContent(closed ? "Strategic analysis is not enabled." : "This report has no saved strategic analysis.");
  fireEvent.click(pdf);
  await waitFor(() => expect(click).toHaveBeenCalledOnce());
  expect(fetcher.mock.calls.filter(([p]) => String(p).includes("/pdf?"))).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([p]) => String(p).endsWith("/strategy"))).toHaveLength(1);
});

it.each((["en", "zh-CN", "zh-TW"] as const).flatMap(language =>
  [false, true].flatMap(present => [false, true].map(legacy => ({ language, present, legacy })))))(
  "exports confirmed original in $language, preserving analysis=$present and legacy=$legacy", async ({ language, present, legacy }) => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn(() => "blob:legacy") });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    const { pdf, fetcher } = await mount({ legacy, originalFallback: true, language, present });
    await waitFor(() => expect(pdf).toBeEnabled());
    expect(pdf).toHaveTextContent(language === "en" ? "Download original PDF" :
      language === "zh-CN" ? "下载原文 PDF" : "下載原文 PDF");
    fireEvent.click(pdf);
    await waitFor(() => expect(click).toHaveBeenCalledOnce());
    const writes = fetcher.mock.calls.filter(([, init]) => init?.method === "POST");
    expect(writes.map(([path]) => String(path))).toEqual([
      "/api/v1/reports/" + id + "/presentation?read=saved", "/api/v1/reports/" + id + "/pdf?view=original"
    ]);
    expect(fetcher.mock.calls.filter(([p]) => String(p).endsWith("/strategy"))).toHaveLength(1);
  });

it.each([false, true])("does not use original fallback while language status is unreadable; legacy=%s", async legacy => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const { pdf, fetcher } = await mount({ legacy, originalFallback: true, languageRead: () => pending });
  await waitFor(() => expect(fetcher.mock.calls.some(([p]) => String(p).includes("/translation?"))).toBe(true));
  expect(pdf).toBeDisabled();
  await act(async () => {
    finish(new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }),
      { status: 503, headers: { "Content-Type": "application/json" } }));
    await pending;
  });
  expect(pdf).toBeDisabled();
  expect(fetcher.mock.calls.some(([p]) => String(p).includes("/pdf"))).toBe(false);
});

it.each(["network", "malformed"] as const)("shows %s failure in export, report and Evidence; retry is read-only and disappears", async kind => {
  let attempts = 0;
  const { pdf, header, container, fetcher } = await mount({ present: true, read: async () => {
    if (++attempts === 1) {
      if (kind === "network") throw new TypeError("Synthetic disconnect");
      return json({ invalid: true });
    }
    return json(strategy(true));
  } });
  const retry = await within(header).findByRole("button", { name: "Retry" });
  expect(pdf).toBeDisabled();
  expect(header).toHaveTextContent(kind === "network" ? "connection was interrupted" : "could not be validated");
  expect(screen.getByRole("tabpanel")).toHaveTextContent("Strategic sections and figures could not be confirmed");
  fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
  expect(screen.getByRole("tabpanel")).toHaveTextContent("Strategic evidence could not be confirmed");
  retry.focus(); fireEvent.click(retry);
  await waitFor(() => expect(pdf).toBeEnabled());
  expect(pdf).toHaveFocus();
  expect(container.querySelector(".gml-report-read-error")).toBeNull();
  expect(fetcher.mock.calls.filter(([p]) => String(p).endsWith("/strategy"))).toHaveLength(2);
  expect(fetcher.mock.calls.filter(([p, init]) => String(p).endsWith("/strategy") && init?.method !== "GET")).toHaveLength(0);
});

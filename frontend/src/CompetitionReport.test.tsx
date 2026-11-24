/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";

import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportResult } from "./JointReportResult";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { historyPage, testRetention } from "./test/pagedHistoryFixture";
import { isStrategyPresentation, strategyGuard, type StrategyData } from "./strategyWire";
import projection from "./test/competition-reader.json";
import original from "./test/competition-original.json";
import languages from "./test/competition-languages.json";

beforeEach(() => {
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
});

it.each(["en", "zh-CN", "zh-TW"] as const)("B %s reopens within the report and restores Evidence focus", async language => {
  if (!isStrategyPresentation(projection) || projection.version !== "strategy-reader-v2") throw new Error("Bad B fixture");
  const value = jointFixture({ ...original, reader_language: language, presentation: languages[language] });
  const detail = jointDetail(value), id = value.report.report_id;
  const data: StrategyData = { report_id: id, original_sha256: projection.scope.subjects[0].original_sha256,
    state: "completed", attempt_id: null, saved_attempt_id: "00000000-0000-0000-0000-000000000388",
    execution_available: false, analysis: projection, cost: null };
  expect(strategyGuard(id)(data)).toBe(true);
  const envelope = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
  let invalid = false;
  const fetcher = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(envelope({ authenticated: true,
      csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-10-08T00:00:00Z",
        last_seen_at: "2026-10-08T00:00:00Z", idle_expires_at: "2026-10-08T00:30:00Z",
        absolute_expires_at: "2026-10-08T04:00:00Z" } }));
    if (path === "/api/v1/reports/" + id + "/commercial") return Promise.resolve(envelope({
      report_id: id, original_sha256: detail.artifacts.json.sha256, commercial: null }));
    if (path === "/api/v1/reports/" + id + "/news") return Promise.resolve(envelope({
      report_id: id, original_sha256: detail.artifacts.json.sha256, news: null }));
    if (path === "/api/v1/reports/" + id + "/strategy") return Promise.resolve(envelope(invalid ?
      { ...data, analysis: { ...projection, version: "unknown" } } : data));
    if (path === "/api/v1/reports") return Promise.resolve(envelope(historyPage([detail])));
    if (path === "/api/v1/reports?view=capacity") return Promise.resolve(envelope({ active_count: 1, retention: testRetention }));
    if (path === "/api/v1/reports/" + id + "/presentation?read=saved") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    throw new Error("Unexpected IO: " + path);
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  try {
    await account.check();
    const figure = projection.history_figures[0], point = figure.points[0];
    const pin = "/reports/" + id + "#market-price/" + data.original_sha256 + "/" + data.saved_attempt_id + "/" + figure.snapshot_sha256;
    const view = (key: string, path: string) => <InterfaceLanguageProvider initialLanguage={language}><AccountSessionBoundary account={account}>
      <MemoryRouter key={key} initialEntries={[path]}><JointReportResult value={value} saved={detail} idPrefix="b" /></MemoryRouter>
    </AccountSessionBoundary></InterfaceLanguageProvider>;
    const rendered = render(view("first", pin + point.locator));
    await waitFor(() => expect(document.activeElement?.id).toBe("b-" + figure.figure_id + point.locator));
    expect(document.activeElement?.closest("details")).toHaveAttribute("open");
    const inspect = { en: "Inspect candidate decisions and source basis", "zh-CN": "查看候选去留与来源依据", "zh-TW": "查看候選去留與來源依據" }[language];
    const comparison = within(rendered.container.querySelector("#b-competitor_comparison") as HTMLElement);
    fireEvent.click(await comparison.findByRole("button", { name: inspect }));
    await waitFor(() => expect(document.activeElement?.id).toBe("b-strategy-competition-discovery"));
    const back = { en: "Return to comparison scope", "zh-CN": "返回比较范围", "zh-TW": "返回比較範圍" }[language];
    const evidence = within(rendered.container.querySelector("#b-strategy-competition-discovery") as HTMLElement);
    fireEvent.click(evidence.getAllByRole("button", { name: back })[0]);
    await waitFor(() => expect(document.activeElement?.id).toBe("b-competitor_comparison"));
    const pdf = rendered.container.querySelector<HTMLButtonElement>("#b-pdf")!;
    expect(pdf).toBeEnabled();
    expect(rendered.container.querySelector("form, textarea")).toBeNull();
    rendered.rerender(view("chart", pin + "/chart/" + figure.specification_sha256));
    await waitFor(() => expect(document.activeElement?.id).toBe("b-strategy-" + figure.evidence_id));
    const stale = pin.replace(data.saved_attempt_id!, "00000000-0000-0000-0000-000000000399");
    const missing = { en: "price evidence cited", "zh-CN": "比较时引用的价格证据", "zh-TW": "比較時引用的價格證據" }[language];
    rendered.rerender(view("stale", stale));
    await within(rendered.container).findByText(new RegExp(missing));
    expect(document.activeElement?.id).not.toBe("b-strategy-" + figure.evidence_id);
    invalid = true;
    rendered.rerender(view("unknown", pin));
    const notice = { en: "PDF is unavailable until this read succeeds", "zh-CN": "读取成功后可下载 PDF", "zh-TW": "讀取成功後可下載 PDF" }[language];
    await waitFor(() => expect(rendered.container.querySelector("header")).toHaveTextContent(new RegExp(notice)));
    expect(within(rendered.container).queryByText(new RegExp(missing))).toBeNull();
    expect(rendered.container.querySelector("#b-pdf")).toBeDisabled();

    expect(fetcher.mock.calls.every(([input]) => !String(input).includes("/execute"))).toBe(true);
    rendered.unmount();
  } finally { act(() => account.dispose()); }
});

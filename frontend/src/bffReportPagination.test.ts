/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { bffReportPageGuard, envelopeGuard, HISTORY_ERRORS, isBffReportCapacity, isReportCursor } from "./bffWire";
import { historyPage, ordinaryRetention, pagedDetail, pageTime, reportCursor, testRetention } from "./test/pagedHistoryFixture";

const details = Array.from({ length: 12 }, (_, i) => pagedDetail(i + 1));
afterEach(() => vi.unstubAllGlobals());
describe("bounded owner-report paging wire", () => {
  it("distinguishes metadata-only capacity from pages and preserves revoked overfull history", () => {
    for (const retention of [ordinaryRetention, testRetention]) {
      expect(isBffReportCapacity({ active_count: 12, retention })).toBe(true);
      expect(isBffReportCapacity(historyPage(details, 0, retention))).toBe(false);
      expect(bffReportPageGuard()(historyPage(details, 0, retention))).toBe(true);
      expect(bffReportPageGuard(reportCursor(details[4].summary.report_id))(historyPage(details, 5, retention))).toBe(true);
      expect(bffReportPageGuard(reportCursor(details[9].summary.report_id))(historyPage(details, 10, retention))).toBe(true);
    }
  });
  it.each([-1, 1.5, "12", null, Number.MAX_SAFE_INTEGER + 1])("rejects an invalid count %s", active_count => {
    expect(isBffReportCapacity({ active_count, retention: testRetention })).toBe(false);
    expect(bffReportPageGuard()({ ...historyPage(details), active_count })).toBe(false);
  });
  it("refuses incomplete first pages, duplicate/backward pages and mismatched end cursors", () => {
    const page = historyPage(details), after = page.next_cursor!;
    expect(bffReportPageGuard()({ ...page, reports: [] })).toBe(false);
    expect(bffReportPageGuard()({ ...page, next_cursor: null })).toBe(false);
    expect(bffReportPageGuard(after)(page)).toBe(false);
    expect(bffReportPageGuard(after)({ ...historyPage(details, 5), reports: [details[4].summary] })).toBe(false);
    expect(bffReportPageGuard()({ ...page, reports: [...page.reports, details[5].summary] })).toBe(false);
    expect(bffReportPageGuard()({ ...page, next_cursor: reportCursor(details[3].summary.report_id) })).toBe(false);
    expect(isBffReportCapacity({ active_count: 12, retention: { ...testRetention, retention_limit: 5 } })).toBe(false);
    expect(isBffReportCapacity({ active_count: 12, retention: { ...ordinaryRetention, retention_limit: null } })).toBe(false);
  });
  it.each([
    "", "../session", "https://other.test/", "x".repeat(81), "!!!", "YWJj=",
    btoa("2|" + pageTime + "|report-000000000005"),
    btoa("1|2026-09-11T00:00:00Z|report-000000000005"),
    btoa("1|" + pageTime + "|report-ZZZZZZZZZZZZ")
  ])("rejects noncanonical cursor before network %s", async id => {
    expect(isReportCursor(id)).toBe(false);
    const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher);
    const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
    await expect(transport.request("reportPage", envelopeGuard(bffReportPageGuard(id), HISTORY_ERRORS),
      { current: () => true }, { id })).rejects.toThrow();
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("uses the fixed same-origin page path with no body or CSRF mutation", async () => {
    const id = reportCursor(details[4].summary.report_id), page = historyPage(details, 5);
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ data: page, warnings: [], errors: [] }),
      { headers: { "Content-Type": "application/json" } }));
    vi.stubGlobal("fetch", fetcher);
    const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
    const reply = await transport.request("reportPage", envelopeGuard(bffReportPageGuard(id), HISTORY_ERRORS),
      { current: () => true }, { id });
    expect(reply).toEqual({ ok: true, data: page, warnings: [] });
    expect(fetcher).toHaveBeenCalledOnce();
    expect(fetcher.mock.calls[0][0]).toBe("/api/v1/reports?after=" + id);
    expect(fetcher.mock.calls[0][1]).toMatchObject({ method: "GET", credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(fetcher.mock.calls[0][1].body).toBeUndefined();
    expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("X-GMI-CSRF");
  });
});

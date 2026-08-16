import { afterEach, describe, expect, it, vi } from "vitest";

import {
  deleteAutomaticReportHistory,
  listAutomaticReportHistory,
  readAutomaticReportHistory
} from "./automaticReportHistoryApi";
import {
  createHistoryListData,
  createIgdbHistoryReadData
} from "./test/automaticReportHistoryFixture";

function response(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, warnings: [], errors: [] }), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("automatic-report history API client", () => {
  it("sends the exact bodyless list GET with no query or Content-Type", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response(createHistoryListData())));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const envelope = await listAutomaticReportHistory(controller.signal);
    expect(envelope.data?.reports).toHaveLength(2);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [path, init] = fetchMock.mock.calls[0];
    if (!init) throw new Error("Expected request initialization.");
    expect(path).toBe("/api/research-reports/history");
    expect(init.method).toBeUndefined();
    expect(init.body).toBeUndefined();
    expect(init.signal).toBe(controller.signal);
    expect(new Headers(init.headers).get("Content-Type")).toBeNull();
    expect(String(path)).not.toContain("?");
  });

  it("sends the exact encoded bodyless detail GET", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response(createIgdbHistoryReadData())));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    await readAutomaticReportHistory("report/a b", controller.signal);
    const [path, init] = fetchMock.mock.calls[0];
    if (!init) throw new Error("Expected request initialization.");
    expect(path).toBe("/api/research-reports/history/report%2Fa%20b");
    expect(init.method).toBeUndefined();
    expect(init.body).toBeUndefined();
    expect(init.signal).toBe(controller.signal);
    expect(new Headers(init.headers).get("Content-Type")).toBeNull();
  });

  it("sends the exact encoded bodyless DELETE once", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) => Promise.resolve(response({
      operation: "research_report_history_delete",
      report_id: "report-0123456789ab",
      deleted: true,
      cleanup_pending: false
    })));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    await deleteAutomaticReportHistory("report/a b", controller.signal);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [path, init] = fetchMock.mock.calls[0];
    if (!init) throw new Error("Expected request initialization.");
    expect(path).toBe("/api/research-reports/history/report%2Fa%20b");
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
    expect(init.signal).toBe(controller.signal);
    expect(new Headers(init.headers).get("Content-Type")).toBeNull();
  });

  it("fails malformed data closed and returns one safe network failure without retry", async () => {
    const malformed = vi.fn(() => Promise.resolve(response({
      ...createHistoryListData(),
      unexpected: true
    })));
    vi.stubGlobal("fetch", malformed);
    const invalid = await listAutomaticReportHistory();
    expect(invalid.data).toBeNull();
    expect(invalid.errors[0].category).toBe("invalid_backend_response");
    expect(malformed).toHaveBeenCalledTimes(1);

    const mismatchedRead = vi.fn(() => Promise.resolve(response(
      createIgdbHistoryReadData()
    )));
    vi.stubGlobal("fetch", mismatchedRead);
    const wrongRead = await readAutomaticReportHistory("report-ffffffffffff");
    expect(wrongRead.data).toBeNull();
    expect(wrongRead.errors[0].category).toBe("invalid_backend_response");
    expect(mismatchedRead).toHaveBeenCalledTimes(1);

    const mismatchedDelete = vi.fn(() => Promise.resolve(response({
      operation: "research_report_history_delete",
      report_id: "report-0123456789ab",
      deleted: true,
      cleanup_pending: false
    })));
    vi.stubGlobal("fetch", mismatchedDelete);
    const wrongDelete = await deleteAutomaticReportHistory("report-ffffffffffff");
    expect(wrongDelete.data).toBeNull();
    expect(wrongDelete.errors[0].category).toBe("invalid_backend_response");
    expect(mismatchedDelete).toHaveBeenCalledTimes(1);

    const network = vi.fn(() => Promise.reject(new TypeError("private network detail")));
    vi.stubGlobal("fetch", network);
    const failed = await listAutomaticReportHistory();
    expect(failed).toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "network_error",
        message: "The local backend is unavailable. Start the local backend and try again.",
        field: null
      }]
    });
    expect(network).toHaveBeenCalledTimes(1);
  });

  it("does not reference provider, Project Records, or a download endpoint", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response(createHistoryListData([]))));
    vi.stubGlobal("fetch", fetchMock);
    await listAutomaticReportHistory();
    const paths = fetchMock.mock.calls.map(([path]) => String(path));
    expect(paths.every((path) => path.startsWith("/api/research-reports/history"))).toBe(true);
    expect(paths.some((path) => /provider|projects|download/.test(path))).toBe(false);
  });
});

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { libraryTimeLabel } from "./presentation/format";
import type { AutomaticReportHistoryReadData } from "./automaticReportHistory";
import {
  createCombinedHistoryReadData,
  createHistoryListData,
  createIgdbHistoryReadData
} from "./test/automaticReportHistoryFixture";

function envelope(data: unknown, errors: unknown[] = []): Response {
  return new Response(JSON.stringify({ data, warnings: [], errors }), {
    headers: { "Content-Type": "application/json" },
    status: errors.length ? 503 : 200
  });
}

function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result)));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(blob);
  });
}

function installHistoryFetch(
  details: AutomaticReportHistoryReadData[],
  options: { cleanupPending?: boolean; deleteFailure?: boolean } = {}
) {
  let active = [...details];
  let listCalls = 0;
  const fetchMock = vi.fn((pathInput: RequestInfo | URL, init?: RequestInit) => {
    const path = String(pathInput);
    if (path === "/api/research-reports/history" && !init?.method) {
      listCalls += 1;
      const list = createHistoryListData(active);
      list.cleanup_pending = Boolean(options.cleanupPending);
      return Promise.resolve(envelope(list));
    }
    const reportId = decodeURIComponent(path.split("/").at(-1) ?? "");
    if (init?.method === "DELETE") {
      if (options.deleteFailure) return Promise.resolve(envelope(null, [{
        category: "report_history_record",
        message: "Safe record failure.",
        field: null
      }]));
      active = active.filter((detail) => detail.history.report_id !== reportId);
      return Promise.resolve(envelope({
        operation: "research_report_history_delete",
        report_id: reportId,
        deleted: true,
        cleanup_pending: Boolean(options.cleanupPending)
      }));
    }
    const detail = active.find((item) => item.history.report_id === reportId);
    return Promise.resolve(envelope(detail ?? null));
  });
  vi.stubGlobal("fetch", fetchMock);
  return {
    fetchMock,
    getListCalls: () => listCalls,
    setActive: (next: AutomaticReportHistoryReadData[]) => {
      active = [...next];
    }
  };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("RecentReportsWorkspace", () => {
  it("opens a report route with a single library return and no list introduction", async () => {
    const detail = createIgdbHistoryReadData();
    const { fetchMock } = installHistoryFetch([detail]);
    const back = vi.fn();
    const view = render(<RecentReportsWorkspace requestedReportId={detail.history.report_id} onReturnLibrary={back} />);
    expect(await screen.findByRole("heading", { name: detail.history.research_object.title + " — Saved automatic report" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Recent reports" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh" })).not.toBeInTheDocument();
    expect(screen.queryByText("1 of 5 active reports")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Back to research" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Return to report library" })).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Return to report library" }));
    expect(back).toHaveBeenCalledOnce();
    // Delayed router commit must not reread the report being left.
    await new Promise(resolve => setTimeout(resolve, 0));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    view.rerender(<RecentReportsWorkspace requestedReportId={null} onReturnLibrary={back} />);
    expect(await screen.findByRole("heading", { name: "Recent reports" })).toBeVisible();
    await waitFor(() => expect(screen.getByRole("button", { name: "Open saved report: " + detail.history.research_object.title })).toHaveFocus());
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith(detail.history.report_id))).toHaveLength(1);
    expect(fetchMock.mock.calls.every(([path, init]) => !init?.method &&
      String(path).startsWith("/api/research-reports/history"))).toBe(true);
  });

  it("keeps failed list reads visible on a report route and retries only the read", async () => {
    const detail = createIgdbHistoryReadData();
    const fetcher = vi.fn()
      .mockResolvedValueOnce(envelope(null, [{ category: "report_history_record", message: "Synthetic read failure.", field: null }]))
      .mockResolvedValueOnce(envelope(createHistoryListData([detail])))
      .mockResolvedValueOnce(envelope(detail));
    vi.stubGlobal("fetch", fetcher);
    render(<RecentReportsWorkspace requestedReportId={detail.history.report_id} />);
    expect(await screen.findByText("Automatic-report history could not be read safely.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { name: detail.history.research_object.title + " — Saved automatic report" })).toBeVisible();
    expect(screen.queryByText("Automatic-report history could not be read safely.")).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it("offers research from an empty library without repeating the normal list navigation", async () => {
    installHistoryFetch([]);
    const start = vi.fn();
    render(<RecentReportsWorkspace requestedReportId={null} onStartResearch={start} />);
    fireEvent.click(await screen.findByRole("button", { name: "Start research" }));
    expect(start).toHaveBeenCalledOnce();
    expect(screen.queryByRole("button", { name: "Back to research" })).not.toBeInTheDocument();
  });

  it("deletes from the management row without reading the report and restores focus on cancellation", async () => {
    const detail = createIgdbHistoryReadData();
    const { fetchMock, getListCalls } = installHistoryFetch([detail]);
    render(<RecentReportsWorkspace active managing requestedReportId={null} />);
    const remove = await screen.findByRole("button", { name: /^Delete saved report:/ });
    fireEvent.click(remove);
    expect(screen.getByRole("dialog")).toHaveTextContent(detail.history.report_id);
    const saved = screen.getByRole("dialog").querySelector("time")!;
    expect(saved).toHaveAttribute("datetime", detail.history.saved_at);
    expect(saved).toHaveAttribute("title", detail.history.saved_at);
    expect(saved).toHaveTextContent(libraryTimeLabel(detail.history.saved_at, "en", true));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(remove).toHaveFocus());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    fireEvent.click(remove);
    const confirm = screen.getByRole("button", { name: "Confirm delete" });
    fireEvent.click(confirm); fireEvent.click(confirm);
    await screen.findByText("No recent reports have been saved yet.");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Recent reports" })).toHaveFocus());
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
    expect(getListCalls()).toBe(2);
    expect(fetchMock.mock.calls.every(([path, init]) =>
      String(path) === "/api/research-reports/history" || init?.method === "DELETE")).toBe(true);
  });
  it("loads the exact backend order once and opens an ordinary report read-only", async () => {
    const first = createIgdbHistoryReadData();
    const second = createCombinedHistoryReadData();
    const { fetchMock } = installHistoryFetch([first, second]);
    render(<RecentReportsWorkspace active />);

    expect(await screen.findByText("2 of 5 active reports")).toBeInTheDocument();
    const cards = screen.getAllByRole("article");
    expect(cards[0]).toHaveTextContent(first.history.report_id);
    expect(cards[1]).toHaveTextContent(second.history.report_id);
    expect(cards[0].querySelector('time[datetime="2026-08-16T03:00:00Z"]')).toHaveAttribute("title", "2026-08-16T03:00:00Z");
    expect(fetchMock.mock.calls.map(([path]) => String(path)))
      .toEqual(["/api/research-reports/history"]);

    fireEvent.click(screen.getByRole("button", {
      name: `Open saved report: ${first.history.research_object.title}`
    }));
    const savedHeading = await screen.findByRole("heading", {
      name: `${first.history.research_object.title} — Saved automatic report`
    });
    await waitFor(() => expect(savedHeading).toHaveFocus());
    expect(screen.getByText(/reopened from immutable local history/)).toBeInTheDocument();
    expect(screen.getByText("Read-only history metadata")).toBeInTheDocument();
    expect(screen.getAllByRole("tab").map((tab) => tab.textContent))
      .toEqual(["Report", "Evidence", "Markdown", "JSON"]);
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/research-reports/history",
      `/api/research-reports/history/${first.history.report_id}`
    ]);
    expect(fetchMock.mock.calls.some(([path]) =>
      /provider|projects|openai|run/.test(String(path)))).toBe(false);
  });

  it("renders combined outer JSON and downloads exact ordinary and combined stored bytes", { timeout: 15_000 }, async () => {
    const ordinary = createIgdbHistoryReadData();
    const combined = createCombinedHistoryReadData();
    installHistoryFetch([ordinary, combined]);
    const createObjectURL = vi.fn()
      .mockReturnValueOnce("blob:ordinary-markdown")
      .mockReturnValueOnce("blob:ordinary-json")
      .mockReturnValueOnce("blob:combined-markdown")
      .mockReturnValueOnce("blob:combined-json");
    const revokeObjectURL = vi.fn();
    const NativeUrl = URL;
    class DownloadUrl extends NativeUrl {}
    Object.assign(DownloadUrl, { createObjectURL, revokeObjectURL });
    vi.stubGlobal("URL", DownloadUrl);
    const downloads: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement
    ) {
      downloads.push(this.download);
    });
    render(<RecentReportsWorkspace active />);
    await screen.findByText("2 of 5 active reports");

    for (const detail of [ordinary, combined]) {
      fireEvent.click(screen.getByRole("button", {
        name: `Open saved report: ${detail.history.research_object.title}`
      }));
      await screen.findByRole("heading", {
        name: `${detail.history.research_object.title} — Saved automatic report`
      });
      fireEvent.click(screen.getByRole("button", {
        name: "Download automatic report Markdown"
      }));
      fireEvent.click(screen.getByRole("button", {
        name: "Download automatic report JSON"
      }));
    }
    const blobs = createObjectURL.mock.calls.map(([blob]) => blob as Blob);
    await expect(readBlob(blobs[0])).resolves.toBe(ordinary.rendered_markdown);
    await expect(readBlob(blobs[1])).resolves.toBe(
      `${JSON.stringify(ordinary.json_export, null, 2)}\n`
    );
    await expect(readBlob(blobs[2])).resolves.toBe(combined.rendered_markdown);
    await expect(readBlob(blobs[3])).resolves.toBe(
      `${JSON.stringify(combined.json_export, null, 2)}\n`
    );
    expect(blobs.map((blob) => blob.type)).toEqual([
      "text/markdown;charset=utf-8", "application/json;charset=utf-8",
      "text/markdown;charset=utf-8", "application/json;charset=utf-8"
    ]);
    expect(downloads).toEqual([
      `synthetic-quest-${ordinary.history.report_id}-saved-report.md`,
      `synthetic-quest-${ordinary.history.report_id}-saved-report.json`,
      `synthetic-lantern-${combined.history.report_id}-saved-report.md`,
      `synthetic-lantern-${combined.history.report_id}-saved-report.json`
    ]);
    expect(revokeObjectURL).toHaveBeenCalledTimes(4);
  });

  it("cancels delete without a request, then confirms exactly once and refreshes once", async () => {
    const detail = createIgdbHistoryReadData();
    const { fetchMock, getListCalls } = installHistoryFetch([detail]);
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    await screen.findByText("Read-only history metadata");
    const deleteButton = screen.getByRole("button", { name: "Delete saved report" });
    fireEvent.click(deleteButton);
    const dialog = screen.getByRole("dialog", { name: "Delete saved report?" });
    expect(dialog).toHaveTextContent(detail.history.report_id);
    expect(dialog).toHaveTextContent(/parent and child records do not cascade/);
    expect(dialog).toHaveTextContent(/not secure erase/);
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(deleteButton).toHaveFocus());
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE"))
      .toHaveLength(0);

    fireEvent.click(deleteButton);
    const confirmationDialog = screen.getByRole("dialog", { name: "Delete saved report?" });
    const confirm = within(confirmationDialog).getByRole("button", { name: "Confirm delete" });
    fireEvent.click(confirm);
    expect(confirm).toBeDisabled();
    await screen.findByText(/was deleted from active automatic-report history/);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE"))
      .toHaveLength(1);
    await waitFor(() => expect(getListCalls()).toBe(2));
    const historyHeading = screen.getByText("Recent reports", { selector: "h2" });
    expect(historyHeading).toHaveAccessibleName("Recent reports");
    await waitFor(() => expect(historyHeading).toHaveFocus());
    expect(await screen.findByText("No recent reports have been saved yet.")).toBeInTheDocument();
  });

  it("keeps detail and delete available after a safe deletion failure", async () => {
    const detail = createIgdbHistoryReadData();
    installHistoryFetch([detail], { deleteFailure: true });
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    await screen.findByText("Read-only history metadata");
    fireEvent.click(screen.getByRole("button", { name: "Delete saved report" }));
    const dialog = screen.getByRole("dialog", { name: "Delete saved report?" });
    const confirm = within(dialog).getByRole("button", { name: "Confirm delete" });
    fireEvent.click(confirm);
    expect(await screen.findByText(
      "Automatic-report history could not be read safely."
    )).toBeInTheDocument();
    expect(confirm).toBeInTheDocument();
    expect(confirm).toBeEnabled();
    expect(screen.getByText("Read-only history metadata")).toBeInTheDocument();
  });

  it("keeps cleanup-pending deletion committed without restoring the record", async () => {
    const detail = createIgdbHistoryReadData();
    const history = installHistoryFetch([detail], { cleanupPending: true });
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    await screen.findByText("Read-only history metadata");
    fireEvent.click(screen.getByRole("button", { name: "Delete saved report" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm delete" }));
    await waitFor(() => expect(history.getListCalls()).toBe(2));
    expect(screen.getByText("No recent reports have been saved yet."))
      .toBeInTheDocument();
    expect(screen.getByText(/filesystem cleanup remains pending/)).toBeInTheDocument();
    expect(screen.queryByText("Read-only history metadata")).not.toBeInTheDocument();
  });

  it("shows configured-empty, root-unset, corruption, and cleanup-pending states safely", async () => {
    const empty = installHistoryFetch([]);
    const view = render(<RecentReportsWorkspace active />);
    expect(await screen.findByText("No recent reports have been saved yet.")).toBeInTheDocument();
    expect(screen.getByText(/Checked-in demos and Custom Analysis records remain separate/))
      .toBeInTheDocument();
    view.unmount();
    vi.unstubAllGlobals();

    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(envelope(null, [{
      category: "report_history_root",
      message: "Internal root detail that must not render.",
      field: null
    }]))));
    const root = render(<RecentReportsWorkspace active />);
    expect(await screen.findByText("Automatic report history is not configured."))
      .toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("Internal root detail");
    root.unmount();
    vi.unstubAllGlobals();

    const detail = createIgdbHistoryReadData();
    detail.cleanup_pending = true;
    installHistoryFetch([detail], { cleanupPending: true });
    render(<RecentReportsWorkspace active />);
    expect(await screen.findByText(/filesystem cleanup remains pending/)).toBeInTheDocument();
    expect(empty.fetchMock).toHaveBeenCalledTimes(1);
  });

  it("refreshes on re-entry, preserves lawful detail state, and aborts active requests when inactive", async () => {
    const detail = createIgdbHistoryReadData();
    const { getListCalls } = installHistoryFetch([detail]);
    const view = render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    await screen.findByText("Read-only history metadata");
    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    view.rerender(<RecentReportsWorkspace active={false} />);
    view.rerender(<RecentReportsWorkspace active />);
    await waitFor(() => expect(getListCalls()).toBe(2));
    expect(screen.getByRole("tab", { name: "JSON" })).toHaveAttribute(
      "aria-selected", "true"
    );

    const requestSignals: AbortSignal[] = [];
    vi.stubGlobal("fetch", vi.fn((_path: RequestInfo | URL, init?: RequestInit) => {
      if (init?.signal) requestSignals.push(init.signal);
      return new Promise<Response>(() => undefined);
    }));
    const pending = render(<RecentReportsWorkspace active />);
    await waitFor(() => expect(requestSignals).toHaveLength(1));
    pending.rerender(<RecentReportsWorkspace active={false} />);
    expect(requestSignals[0].aborted).toBe(true);
  });

  it("runs one explicit refresh and clears an evicted detail without requesting every report", async () => {
    const detail = createIgdbHistoryReadData();
    const history = installHistoryFetch([detail]);
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    await screen.findByText("Read-only history metadata");
    history.setActive([]);
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await screen.findByText(
      "The previously opened report is no longer in the active latest five."
    );
    expect(screen.queryByText("Read-only history metadata")).not.toBeInTheDocument();
    expect(screen.getByText("No recent reports have been saved yet.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("heading", { name: "Recent reports" }))
      .toHaveFocus());
    expect(history.getListCalls()).toBe(2);
    expect(history.fetchMock).toHaveBeenCalledTimes(3);
  });

  it("ignores a late report A response after report B is selected", async () => {
    const first = createIgdbHistoryReadData();
    const second = createCombinedHistoryReadData();
    let resolveFirst: (response: Response) => void = () => undefined;
    let resolveSecond: (response: Response) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn((pathInput: RequestInfo | URL) => {
      const path = String(pathInput);
      if (path === "/api/research-reports/history") {
        return Promise.resolve(envelope(createHistoryListData([first, second])));
      }
      if (path.endsWith(first.history.report_id)) {
        return new Promise<Response>((resolve) => { resolveFirst = resolve; });
      }
      return new Promise<Response>((resolve) => { resolveSecond = resolve; });
    }));
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${first.history.research_object.title}`
    }));
    fireEvent.click(screen.getByRole("button", {
      name: `Open saved report: ${second.history.research_object.title}`
    }));
    resolveSecond(envelope(second));
    expect(await screen.findByText("Stored combined publication")).toBeInTheDocument();
    resolveFirst(envelope(first));
    await waitFor(() => expect(screen.getByText("Stored combined publication"))
      .toBeInTheDocument());
    expect(screen.queryByRole("heading", {
      name: `${first.history.research_object.title} — Saved automatic report`
    })).not.toBeInTheDocument();
  });

  it("fails a malformed detail closed without partial report rendering", async () => {
    const malformed = createIgdbHistoryReadData();
    malformed.rendered_markdown = `${malformed.rendered_markdown}changed\n`;
    installHistoryFetch([malformed]);
    render(<RecentReportsWorkspace active />);
    fireEvent.click(await screen.findByRole("button", {
      name: `Open saved report: ${malformed.history.research_object.title}`
    }));
    expect(await screen.findByText("The local backend returned an unreadable response."))
      .toBeInTheDocument();
    expect(screen.queryByText("Read-only history metadata")).not.toBeInTheDocument();
    expect(screen.queryByRole("tablist", { name: "Automatic report views" }))
      .not.toBeInTheDocument();
  });
});

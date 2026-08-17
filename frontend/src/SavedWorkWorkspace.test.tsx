import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SavedWorkWorkspace } from "./SavedWorkWorkspace";
import { createHistoryListData } from "./test/automaticReportHistoryFixture";

function response(data: unknown): Response {
  return new Response(JSON.stringify({ data, warnings: [], errors: [] }), {
    headers: { "Content-Type": "application/json" },
    status: 200
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("SavedWorkWorkspace", () => {
  it("keeps exactly two available branches and sends no overview request", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<SavedWorkWorkspace
      active
      focusRequest={null}
      onBackToResearch={() => undefined}
      onNavigationAnnouncement={() => undefined}
      onRequestContextHandoff={() => undefined}
      overviewRevision={1}
    />);
    const overview = document.getElementById("saved-work-overview");
    expect(overview).not.toBeNull();
    expect(within(overview!).getAllByRole("article")).toHaveLength(2);
    expect(within(overview!).getAllByText("Available")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Open Recent reports" }))
      .toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open Custom Analysis records" }))
      .toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("loads Recent reports only after its explicit click and preserves leaf state", { timeout: 30_000 }, async () => {
    const fetchMock = vi.fn((pathInput: RequestInfo | URL) => {
      const path = String(pathInput);
      if (path === "/api/research-reports/history") {
        return Promise.resolve(response(createHistoryListData([])));
      }
      if (path === "/api/projects") {
        return Promise.resolve(response({ operation: "project_list", projects: [] }));
      }
      return Promise.resolve(response(null));
    });
    vi.stubGlobal("fetch", fetchMock);
    const view = render(<SavedWorkWorkspace
      active
      focusRequest={null}
      onBackToResearch={() => undefined}
      onNavigationAnnouncement={() => undefined}
      onRequestContextHandoff={() => undefined}
      overviewRevision={1}
    />);
    const recentOpener = screen.getByRole("button", { name: "Open Recent reports" });
    fireEvent.click(recentOpener);
    const recentHeading = await screen.findByRole(
      "heading",
      { name: "Recent reports" },
      { timeout: 15_000 }
    );
    await waitFor(() => expect(recentHeading).toHaveFocus());
    expect(await screen.findByText(
      "No recent reports have been saved yet.",
      {},
      { timeout: 15_000 }
    ))
      .toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([path]) => String(path)))
      .toEqual(["/api/research-reports/history"]);
    expect(screen.queryByRole("heading", { name: "Custom Analysis records" }))
      .not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Back to Saved work" }));
    expect(recentOpener).toHaveFocus();
    fireEvent.click(recentOpener);
    await waitFor(() => expect(fetchMock.mock.calls.filter(([path]) =>
      String(path) === "/api/research-reports/history")).toHaveLength(2));
    expect(screen.getByText("No recent reports have been saved yet."))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Back to Saved work" }));
    const recordsOpener = screen.getByRole("button", {
      name: "Open Custom Analysis records"
    });
    fireEvent.click(recordsOpener);
    const recordsHeading = await screen.findByRole(
      "heading",
      { name: "Custom Analysis records" },
      { timeout: 15_000 }
    );
    await waitFor(() => expect(recordsHeading).toHaveFocus());
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/projects"))
      .toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([path]) =>
      String(path) === "/api/research-reports/history")).toHaveLength(2);
  });

  it("returns to overview on top-level re-entry without unmounting visited leaves", async () => {
    const fetchMock = vi.fn(() => Promise.resolve(response(createHistoryListData([]))));
    vi.stubGlobal("fetch", fetchMock);
    const view = render(<SavedWorkWorkspace
      active
      focusRequest={null}
      onBackToResearch={() => undefined}
      onNavigationAnnouncement={() => undefined}
      onRequestContextHandoff={() => undefined}
      overviewRevision={1}
    />);
    fireEvent.click(screen.getByRole("button", { name: "Open Recent reports" }));
    await screen.findByText("No recent reports have been saved yet.");
    view.rerender(<SavedWorkWorkspace
      active={false}
      focusRequest={null}
      onBackToResearch={() => undefined}
      onNavigationAnnouncement={() => undefined}
      onRequestContextHandoff={() => undefined}
      overviewRevision={1}
    />);
    view.rerender(<SavedWorkWorkspace
      active
      focusRequest={null}
      onBackToResearch={() => undefined}
      onNavigationAnnouncement={() => undefined}
      onRequestContextHandoff={() => undefined}
      overviewRevision={2}
    />);
    expect(screen.getByRole("heading", { name: "Saved work" })).toBeVisible();
    expect(document.querySelector('[data-lazy-workspace="recent-reports"]'))
      .toHaveAttribute("hidden");
  });

  it("keeps history and Project Records behind separate nested lazy owners", () => {
    const source = readFileSync(resolve(process.cwd(), "src/SavedWorkWorkspace.tsx"), "utf8");
    expect(source).toContain('lazy(() => import("./lazy/RecentReportsEntry"))');
    expect(source).toContain('lazy(() => import("./lazy/ProjectRecordsEntry"))');
    expect(source).not.toContain('from "./RecentReportsWorkspace"');
    expect(source).not.toContain('from "./automaticReportHistoryApi"');
    expect(source).not.toContain('from "./ProjectRecordsWorkspace"');
  });
});

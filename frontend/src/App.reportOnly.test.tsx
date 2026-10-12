import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { createSelectedIgdbWikidataResearchReportRunData } from "./test/automaticResearchReportFixture";
import { createHistoryListData, createIgdbHistoryReadData } from "./test/automaticReportHistoryFixture";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, warnings: [], errors: [] }), {
    headers: { "Content-Type": "application/json" }
  });
}

function installFetch() {
  const saved = createIgdbHistoryReadData();
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url === "/api/health") return Promise.resolve(envelope({
      status: "ok", runtime: "local-only", capabilities: ["game_identity_match_resolve"]
    }));
    if (url === "/api/game-identities/matches/resolve") {
      const matches = createGameIdentityMatchResolveData();
      matches.requested_language = "en";
      return Promise.resolve(envelope(matches));
    }
    if (url === "/api/research-reports/igdb-wikidata-game-profile") {
      return Promise.resolve(envelope(createSelectedIgdbWikidataResearchReportRunData()));
    }
    if (url === "/api/research-reports/history") {
      return Promise.resolve(envelope(createHistoryListData([saved])));
    }
    if (url === `/api/research-reports/history/${saved.history.report_id}`) {
      return Promise.resolve(envelope(saved));
    }
    throw new Error("Unexpected application request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, saved };
}

beforeEach(() => { window.history.replaceState(null, "", "/research"); });
afterEach(() => {
  window.history.replaceState(null, "", "/");
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("automatic-report default App", () => {
  it("starts with health only and never touches an existing synthetic draft", async () => {
    const draftKey = "gmi.manual-intake-draft";
    const draft = '{"synthetic":"retained legacy draft"}';
    localStorage.setItem(draftKey, draft);
    const storageSpies = ["getItem", "setItem", "removeItem", "clear"].map((name) =>
      vi.spyOn(Storage.prototype, name as "getItem"));
    const { fetchMock } = installFetch();
    render(<App />);
    await screen.findByText("Backend available");
    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/health"]);
    const destinations = screen.getByRole("navigation", { name: "Product destinations" });
    expect(within(destinations).getAllByRole("link").map((link) => link.textContent))
      .toEqual(["Research", "Library", "Methodology"]);
    const header = destinations.closest("header")!;
    expect(within(header).getByRole("link", { name: "Account" })).toHaveAttribute("href", "/account");
    expect(Array.from(header.querySelectorAll("a, select, button")).map(element => element.getAttribute("aria-label") ?? element.textContent?.trim()))
      .toEqual(["GameMarketLens home", "Research", "Library", "Methodology", "Interface language", "Theme", "Account", "Menu"]);
    expect(screen.queryByRole("button", {
      name: /Advanced tools|Manual research|Custom Analysis|shortlist|legacy|examples/i
    })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Recent reports" })).not.toBeInTheDocument();
    for (const spy of storageSpies) expect(spy).not.toHaveBeenCalled();
    storageSpies.forEach((spy) => spy.mockRestore());
    expect(localStorage.getItem(draftKey)).toBe(draft);
    localStorage.removeItem(draftKey);
  });

  it("does not reopen the retired workbench or read its draft at the old entry", async () => {
    window.history.replaceState(null, "", "/legacy.html");
    const storageRead = vi.spyOn(Storage.prototype, "getItem");
    const { fetchMock } = installFetch();
    render(<App />);
    expect(await screen.findByRole("heading", { name: "This page is not here." })).toBeVisible();
    await screen.findByText("Backend available");
    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/health"]);
    expect(storageRead).not.toHaveBeenCalled();
  });

  // Scoped queries still exceeded 5 s in the measured full parallel run.
  it("keeps selection and the current report mounted through lazy history and Back", { timeout: 15_000 }, async () => {
    const { fetchMock, saved } = installFetch();
    render(<App />);
    await screen.findByText("Backend available");
    await act(async () => { await vi.dynamicImportSettled(); });
    const gameName = screen.getByLabelText("Game name");
    const destinations = within(screen.getByRole("navigation", { name: "Product destinations" }));
    const recentReports = destinations.getByRole("link", { name: "Library" });
    fireEvent.change(gameName, { target: { value: "Synthetic Lantern" } });
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));
    const reportHeading = await screen.findByText("Combined IGDB + Wikidata conflict-aware report", {
      selector: "h3"
    });
    expect(reportHeading).toBeVisible();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/history"))).toBe(false);
    fireEvent.click(recentReports);
    await act(async () => { await vi.dynamicImportSettled(); });
    const historyHeading = await screen.findByText("Recent reports", { selector: "h2" });
    await waitFor(() => expect(historyHeading).toHaveFocus());
    expect(reportHeading).toBeInTheDocument();
    expect(reportHeading).not.toBeVisible();
    const historyList = screen.getByRole("region", { name: "Active latest five" });
    fireEvent.click(await within(historyList).findByRole("button", {
      name: `Open saved report: ${saved.history.research_object.title}`
    }));
    const savedHeading = await screen.findByText(
      `${saved.history.research_object.title} — Saved automatic report`, { selector: "h2" }
    );
    await waitFor(() => expect(savedHeading).toHaveFocus());
    fireEvent.click(destinations.getByRole("link", { name: "Research" }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Start with the right game." })).toHaveFocus());
    expect(reportHeading).toBeVisible();
    expect(gameName).toHaveValue("Synthetic Lantern");
    expect(screen.getByText("Selected game identity", { selector: "h3" })).toBeInTheDocument();
    expect(screen.getByText("Research a game is open."))
      .toHaveAttribute("aria-live", "polite");
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === "/api/research-reports/history"))
      .toHaveLength(1);
    fireEvent.click(recentReports);
    await waitFor(() => expect(historyHeading).toBeVisible());
    expect(window.location.pathname).toBe("/library");
    expect(savedHeading).not.toBeInTheDocument();
    // Library navigation returns to its list; the research draft remains mounted.
    expect(reportHeading).toBeInTheDocument();
    await waitFor(() => expect(fetchMock.mock.calls.filter(([url]) => String(url) === "/api/research-reports/history"))
      .toHaveLength(2));
    expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith("igdb-wikidata-game-profile")))
      .toHaveLength(1);
  });

  it("offers honest alternate-name hints without manual handoff", async () => {
    installFetch();
    render(<App />);
    await screen.findByText("Backend available");
    fireEvent.click(await screen.findByText("Can't find the right game?"));
    expect(screen.getByText(/Try the game's full name or a known alias/))
      .toBeVisible();
    expect(screen.queryByRole("button", { name: /Manual research/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Platform")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Region")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Release or edition")).not.toBeInTheDocument();
  });
});

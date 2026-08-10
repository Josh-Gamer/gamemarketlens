import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import type { ConfirmedGameIdentity, GameIdentityCandidate } from "./gameIdentity";
import { ProgressiveGameIdentityPanel } from "./ProgressiveGameIdentityPanel";
import type { WikidataIdentityCandidate } from "./wikidataIdentity";

const { resolveGameIdentityMock, resolveWikidataIdentityMock } = vi.hoisted(() => ({
  resolveGameIdentityMock: vi.fn(),
  resolveWikidataIdentityMock: vi.fn()
}));

vi.mock("./api", () => ({
  isAbortError: (error: unknown) => error instanceof DOMException &&
    error.name === "AbortError",
  resolveGameIdentity: resolveGameIdentityMock,
  resolveWikidataIdentity: resolveWikidataIdentityMock
}));

const wikidataCandidate: WikidataIdentityCandidate = {
  candidate_id: "wdc-0123456789ab",
  source: "wikidata",
  wikidata_id: "Q59756366",
  display_title: "Hades",
  description: "2020 video game",
  identity_provenance: {
    provider: "wikidata",
    wikidata_id: "Q59756366",
    entity_url: "https://www.wikidata.org/wiki/Q59756366"
  },
  requires_confirmation: true
};

const igdbCandidate: GameIdentityCandidate = {
  candidate_id: "idc-0123456789ab",
  source: "igdb",
  source_game_id: 114795,
  canonical_title: "Hades",
  alternative_titles: [],
  localized_titles: [],
  entity_class: "main/base game",
  entity_status: "released",
  version_or_parent_context: {
    version_title: null,
    version_parent: null,
    parent_game: null
  },
  developer_names: ["Supergiant Games"],
  publisher_names: ["Supergiant Games"],
  platforms: ["PC"],
  release_context: { first_release_date: null, releases: [] },
  external_ids: [],
  identity_provenance: {
    provider: "igdb",
    source_game_id: 114795,
    information_url: "https://www.igdb.com/",
    entity_url: "https://www.igdb.com/games/hades"
  },
  match_reasons: ["Returned by the provider name search."],
  ambiguity_notes: [],
  requires_confirmation: true
};

const wikidataEnvelope = {
  data: {
    operation: "wikidata_identity_resolve" as const,
    provider: "wikidata" as const,
    request_mode: "name" as const,
    requested_language: "en",
    candidates: [wikidataCandidate],
    attribution: {
      source: "Wikidata" as const,
      information_url: "https://www.wikidata.org/" as const,
      license: "CC0" as const
    }
  },
  warnings: [],
  errors: []
};

const igdbEnvelope = {
  data: {
    operation: "game_identity_resolve" as const,
    provider: "igdb" as const,
    request_mode: "name" as const,
    candidates: [igdbCandidate],
    attribution: {
      source: "IGDB" as const,
      information_url: "https://www.igdb.com/" as const
    }
  },
  warnings: [],
  errors: []
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((accept) => { resolve = accept; });
  return { promise, resolve };
}

function ControlledPanel({
  onOpenManualResearch,
  onSelectedAutomaticReportResearchObjectChange,
  resetRevision = 0
}: {
  onOpenManualResearch?: () => void;
  onSelectedAutomaticReportResearchObjectChange?: (
    value: SelectedAutomaticReportResearchObject | null
  ) => void;
  resetRevision?: number;
}) {
  const [identity, setIdentity] = useState<ConfirmedGameIdentity | null>(null);
  const [objective, setObjective] = useState("");
  return <ProgressiveGameIdentityPanel
    confirmedIdentity={identity}
    onConfirmedIdentityChange={setIdentity}
    onOpenManualResearch={onOpenManualResearch}
    onResearchObjectiveChange={setObjective}
    onSelectedAutomaticReportResearchObjectChange={
      onSelectedAutomaticReportResearchObjectChange
    }
    researchObjective={objective}
    resetRevision={resetRevision}
  />;
}

function SelectedObjectPanel({
  onOpenManualResearch,
  onOpen,
  onSelected
}: {
  onOpenManualResearch?: () => void;
  onOpen: () => void;
  onSelected: (value: SelectedAutomaticReportResearchObject | null) => void;
}) {
  const [identity, setIdentity] = useState<ConfirmedGameIdentity | null>(null);
  const [objective, setObjective] = useState("");
  const [selected, setSelected] =
    useState<SelectedAutomaticReportResearchObject | null>(null);
  return <ProgressiveGameIdentityPanel
    confirmedIdentity={identity}
    onConfirmedIdentityChange={setIdentity}
    onOpenAutomaticReport={onOpen}
    onOpenManualResearch={onOpenManualResearch}
    onResearchObjectiveChange={setObjective}
    onSelectedAutomaticReportResearchObjectChange={(value) => {
      setSelected(value);
      onSelected(value);
    }}
    researchObjective={objective}
    resetRevision={0}
    selectedAutomaticReportResearchObject={selected}
  />;
}

function enterHadesAndSearch() {
  fireEvent.change(screen.getByLabelText("Game name"), {
    target: { value: "Hades" }
  });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
}

beforeEach(() => {
  resolveGameIdentityMock.mockReset();
  resolveWikidataIdentityMock.mockReset();
});

describe("ProgressiveGameIdentityPanel", () => {
  it("shows one provider-neutral field, no radio modes, and never searches on mount or type", () => {
    render(<ControlledPanel />);

    expect(screen.getAllByLabelText("Game name")).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: "Search games" })).toHaveLength(1);
    const primaryActions = screen.getByRole("button", { name: "Search games" }).parentElement!;
    expect(within(primaryActions).queryByRole("button", { name: /manual research/i }))
      .not.toBeInTheDocument();
    expect(screen.getByText("Can't find the right game?").closest("details"))
      .not.toHaveAttribute("open");
    expect(screen.getAllByRole("link", { name: "About Wikidata" })).toHaveLength(1);
    expect(screen.getAllByRole("link", { name: "About IGDB" })).toHaveLength(1);
    expect(screen.queryByRole("link", { name: /Open .* on/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Can't find the right game?"));
    expect(screen.getByRole("button", {
      name: "Use entered title for manual research"
    })).toBeDisabled();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.queryByText("No game identity search has been run.")).not
      .toBeInTheDocument();
    expect(screen.getByText(/Searches Wikidata and configured IGDB/)).toBeInTheDocument();
    expect(screen.getByText("Advanced search options").closest("details")).not
      .toHaveAttribute("open");
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Hades" }
    });
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
  });

  it("publishes Wikidata first and appends later IGDB without merging duplicate titles", async () => {
    const wikidata = deferred<typeof wikidataEnvelope>();
    const igdb = deferred<typeof igdbEnvelope>();
    resolveWikidataIdentityMock.mockReturnValueOnce(wikidata.promise);
    resolveGameIdentityMock.mockReturnValueOnce(igdb.promise);
    render(<ControlledPanel />);

    enterHadesAndSearch();
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveWikidataIdentityMock.mock.invocationCallOrder[0]).toBeLessThan(
      resolveGameIdentityMock.mock.invocationCallOrder[0]!
    );

    wikidata.resolve(wikidataEnvelope);
    await screen.findByRole("button", { name: "Use Hades for manual research" });
    expect(screen.getByText("Searching", { selector: "span" })).toBeInTheDocument();

    igdb.resolve(igdbEnvelope);
    await screen.findByRole("button", { name: "Select Hades for report" });
    const results = screen.getByLabelText("Progressive identity results");
    expect(within(results).getAllByRole("heading", { level: 3 }).map((heading) =>
      heading.textContent)).toEqual(["Wikidata", "IGDB"]);
    expect(within(results).getAllByRole("heading", { level: 4 }).map((heading) =>
      heading.textContent)).toEqual(["Hades", "Hades"]);
    expect(within(results).getByText(/arrived first/)).toBeInTheDocument();
    expect(within(results).getByText(/arrived second/)).toBeInTheDocument();
    expect(within(results).getByRole("link", { name: "Open Q59756366 on Wikidata" }))
      .toHaveAttribute("href", "https://www.wikidata.org/wiki/Q59756366");
    expect(within(results).getByRole("link", { name: "Open Hades on IGDB" }))
      .toHaveAttribute("href", "https://www.igdb.com/games/hades");
    for (const link of within(results).getAllByRole("link")) {
      expect(link).toHaveAttribute("target", "_blank");
      expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
    expect(within(results).queryByRole("link", { name: "About IGDB" }))
      .not.toBeInTheDocument();
  });

  it("publishes IGDB first and isolates Wikidata failure", async () => {
    resolveGameIdentityMock.mockResolvedValueOnce(igdbEnvelope);
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{
        category: "identity_upstream",
        message: "Wikidata could not complete the lookup.",
        field: null
      }]
    });
    render(<ControlledPanel />);

    enterHadesAndSearch();
    await screen.findByRole("button", { name: "Select Hades for report" });
    expect(screen.getByText("Failed", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Wikidata could not complete the lookup.")).toBeInTheDocument();
    expect(screen.getByText(/arrived first/)).toBeInTheDocument();
  });

  it("keeps a null-link IGDB candidate selectable without a homepage substitute", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: {
        ...igdbEnvelope.data,
        candidates: [{
          ...igdbCandidate,
          identity_provenance: {
            ...igdbCandidate.identity_provenance,
            entity_url: null
          }
        }]
      }
    });
    render(<ControlledPanel />);

    enterHadesAndSearch();
    const action = await screen.findByRole("button", { name: "Select Hades for report" });
    const card = action.closest("article")!;
    expect(within(card).getByText("IGDB record link unavailable from this response."))
      .toBeInTheDocument();
    expect(within(card).queryByRole("link")).not.toBeInTheDocument();
    expect(action).toBeEnabled();
    expect(screen.getByRole("link", { name: "About IGDB" }))
      .toHaveAttribute("href", "https://www.igdb.com/");
  });

  it("disambiguates same-title IGDB candidates from existing response context only", async () => {
    const releasedStatusNote =
      "IGDB did not supply a recognized game-level status; a dated Full Release record at or before the resolve operation's frozen UTC evaluation instant supports released status.";
    const explicitConfirmationNote =
      "Explicit confirmation is required before using this identity.";
    const olderCandidate: GameIdentityCandidate = {
      ...igdbCandidate,
      candidate_id: "idc-111111111111",
      source_game_id: 111,
      canonical_title: "Synthetic Echo",
      developer_names: ["A long synthetic developer label that must wrap safely"],
      publisher_names: ["Synthetic Publisher"],
      platforms: ["PC", "Nintendo Switch"],
      release_context: { first_release_date: 1_514_764_800, releases: [] },
      match_reasons: ["Exact canonical-title match."],
      ambiguity_notes: [explicitConfirmationNote]
    };
    const newerCandidate: GameIdentityCandidate = {
      ...igdbCandidate,
      candidate_id: "idc-222222222222",
      source_game_id: 222,
      canonical_title: "Synthetic Echo",
      alternative_titles: ["Synthetic Echo Remastered", "Synthetic Echo Redux"],
      localized_titles: ["Écho synthétique", "合成回声"],
      entity_class: "remaster",
      version_or_parent_context: {
        version_title: "Remastered Edition",
        version_parent: { source_game_id: 111, name: "Synthetic Echo (2018)" },
        parent_game: { source_game_id: 110, name: "Synthetic Echo Original" }
      },
      release_context: { first_release_date: 1_704_067_200, releases: [] },
      match_reasons: [
        "Exact canonical-title match.",
        "Release or edition hint matches provider identity metadata."
      ],
      ambiguity_notes: [releasedStatusNote, explicitConfirmationNote]
    };
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: { ...igdbEnvelope.data, candidates: [olderCandidate, newerCandidate] }
    });
    const localStorageSet = vi.fn();
    const sessionStorageSet = vi.fn();
    const indexedDbOpen = vi.fn();
    vi.stubGlobal("localStorage", { setItem: localStorageSet });
    vi.stubGlobal("sessionStorage", { setItem: sessionStorageSet });
    vi.stubGlobal("indexedDB", { open: indexedDbOpen });
    const pushState = vi.spyOn(history, "pushState");
    const replaceState = vi.spyOn(history, "replaceState");
    const startingUrl = location.href;
    const startingHistoryLength = history.length;
    render(<ControlledPanel />);

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Synthetic Echo" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));

    const results = await screen.findByLabelText("Progressive identity results");
    const cards = within(results).getAllByRole("article");
    expect(cards).toHaveLength(2);
    const [olderCard, newerCard] = cards as [HTMLElement, HTMLElement];
    expect(within(olderCard).getByText("2018")).toBeInTheDocument();
    expect(within(olderCard).getByText("Version / parent context").parentElement)
      .toHaveTextContent("Version / parent contextNot supplied by IGDB.");
    expect(within(newerCard).getByText("2024")).toBeInTheDocument();
    expect(within(newerCard).getByText("Remastered Edition")).toBeInTheDocument();
    expect(within(newerCard).getByText("Synthetic Echo (2018)"))
      .toBeInTheDocument();
    expect(within(newerCard).getByText("Synthetic Echo Original"))
      .toBeInTheDocument();
    expect(within(results).getAllByRole("heading", { level: 4 })
      .map((heading) => heading.textContent)).toEqual([
        "Synthetic Echo", "Synthetic Echo"
      ]);

    const olderSummary = within(olderCard).getByText(
      "Review more IGDB context for Synthetic Echo, IGDB ID 111"
    );
    const newerSummary = within(newerCard).getByText(
      "Review more IGDB context for Synthetic Echo, IGDB ID 222"
    );
    expect(olderSummary.closest("details")).not.toHaveAttribute("open");
    expect(newerSummary.closest("details")).not.toHaveAttribute("open");
    fireEvent.click(newerSummary);
    expect(newerSummary.closest("details")).toHaveAttribute("open");
    const alternativeSection = within(newerCard).getByRole("heading", {
      level: 5,
      name: "Alternative titles"
    }).closest("section")!;
    const localizedSection = within(newerCard).getByRole("heading", {
      level: 5,
      name: "Localized titles"
    }).closest("section")!;
    const reasonsSection = within(newerCard).getByRole("heading", {
      level: 5,
      name: "Why this IGDB result appeared"
    }).closest("section")!;
    const limitationsSection = within(newerCard).getByRole("heading", {
      level: 5,
      name: "Ambiguity and limitations"
    }).closest("section")!;
    expect(within(alternativeSection).getAllByRole("listitem")
      .map((item) => item.textContent)).toEqual([
        "Synthetic Echo Remastered", "Synthetic Echo Redux"
      ]);
    expect(within(localizedSection).getAllByRole("listitem")
      .map((item) => item.textContent)).toEqual(["Écho synthétique", "合成回声"]);
    expect(within(reasonsSection).getAllByRole("listitem")
      .map((item) => item.textContent)).toEqual(newerCandidate.match_reasons);
    expect(within(limitationsSection).getAllByRole("listitem")
      .map((item) => item.textContent)).toEqual([
        releasedStatusNote, explicitConfirmationNote
      ]);
    expect(within(newerCard).getByText(/not independent verification/))
      .toHaveTextContent(/not independent verification, accepted evidence, or quality scoring/);

    fireEvent.click(newerSummary);
    expect(newerSummary.closest("details")).not.toHaveAttribute("open");
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);
    expect(localStorageSet).not.toHaveBeenCalled();
    expect(sessionStorageSet).not.toHaveBeenCalled();
    expect(indexedDbOpen).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(location.href).toBe(startingUrl);
    expect(history.length).toBe(startingHistoryLength);
    expect(within(olderCard).getByRole("button", {
      name: "Select Synthetic Echo for report"
    })).toBeEnabled();
    expect(within(newerCard).getByRole("button", {
      name: "Select Synthetic Echo for report"
    })).toBeEnabled();
  });

  it("maps IGDB configuration failure to unavailable while preserving Wikidata", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{
        category: "identity_configuration",
        message: "Provider configuration is absent.",
        field: null
      }]
    });
    render(<ControlledPanel />);

    enterHadesAndSearch();
    await screen.findByRole("button", { name: "Use Hades for manual research" });
    expect(screen.getByText("Unavailable", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("IGDB is not configured in this backend.")).toBeInTheDocument();
  });

  it("confirms a completed candidate, cancels pending work, and ignores its late result", async () => {
    const igdb = deferred<typeof igdbEnvelope>();
    const onOpenManualResearch = vi.fn();
    const onSelected = vi.fn();
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockReturnValueOnce(igdb.promise);
    render(<ControlledPanel
      onOpenManualResearch={onOpenManualResearch}
      onSelectedAutomaticReportResearchObjectChange={onSelected}
    />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Use Hades for manual research"
    }));
    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toHaveFocus();
    expect(screen.getByText("Canceled", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByLabelText("Research objective")).toHaveAttribute("maxlength", "500");
    expect(onOpenManualResearch).toHaveBeenCalledOnce();
    expect(onSelected).toHaveBeenLastCalledWith(null);

    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "  Compare player expectations.  " }
    });
    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toBeInTheDocument();
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);

    igdb.resolve(igdbEnvelope);
    await waitFor(() => expect(screen.queryByRole("button", {
      name: "Select Hades for report"
    })).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Use Hades for manual research" }))
      .toBeDisabled();
  });

  it("routes the secondary manual fallback once with zero provider requests", () => {
    const onOpenManualResearch = vi.fn();
    const onSelected = vi.fn();
    render(<ControlledPanel
      onOpenManualResearch={onOpenManualResearch}
      onSelectedAutomaticReportResearchObjectChange={onSelected}
    />);
    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "  Hades  " }
    });
    fireEvent.click(screen.getByText("Can't find the right game?"));
    expect(screen.getByText(
      "Use the entered title for Manual research and Custom Analysis. This does not enable the current automatic report."
    )).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Use “Hades” for manual research" }));

    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toBeInTheDocument();
    expect(screen.getByText("Analyst-confirmed — not externally verified"))
      .toBeInTheDocument();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
    expect(onOpenManualResearch).toHaveBeenCalledOnce();
    expect(onSelected).toHaveBeenLastCalledWith(null);
    expect(screen.queryByRole("button", { name: "Continue to profile report" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Change game" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Open Manual research" }));
    expect(onOpenManualResearch).toHaveBeenCalledTimes(2);
  });

  it("cancels both active searches and ignores late results from manual fallback", async () => {
    const wikidata = deferred<typeof wikidataEnvelope>();
    const igdb = deferred<typeof igdbEnvelope>();
    const onOpenManualResearch = vi.fn();
    resolveWikidataIdentityMock.mockReturnValueOnce(wikidata.promise);
    resolveGameIdentityMock.mockReturnValueOnce(igdb.promise);
    render(<ControlledPanel onOpenManualResearch={onOpenManualResearch} />);

    enterHadesAndSearch();
    fireEvent.click(screen.getByText("Can't find the right game?"));
    fireEvent.click(screen.getByRole("button", {
      name: "Use “Hades” for manual research"
    }));

    expect(screen.getAllByText("Canceled", { selector: "span" })).toHaveLength(2);
    expect(onOpenManualResearch).toHaveBeenCalledOnce();
    wikidata.resolve(wikidataEnvelope);
    igdb.resolve(igdbEnvelope);
    await Promise.all([wikidata.promise, igdb.promise]);
    await waitFor(() => expect(screen.queryByLabelText("Progressive identity results"))
      .not.toBeInTheDocument());
  });

  it("keeps exact IGDB ID inside Advanced and calls IGDB only", async () => {
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: { ...igdbEnvelope.data, request_mode: "igdb_id" as const }
    });
    render(<ControlledPanel />);

    fireEvent.click(screen.getByText("Advanced search options"));
    fireEvent.change(screen.getByLabelText("Exact IGDB ID"), {
      target: { value: "114795" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Resolve exact IGDB ID" }));

    await screen.findByRole("button", { name: "Select Hades for report" });
    expect(resolveGameIdentityMock).toHaveBeenCalledWith(
      { mode: "igdb_id", igdb_id: 114795 },
      expect.any(AbortSignal)
    );
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
  });

  it("submits the single form once per provider and isolates two empty results", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: { ...igdbEnvelope.data, candidates: [] }
    });
    render(<ControlledPanel />);

    const input = screen.getByLabelText("Game name");
    fireEvent.change(input, { target: { value: "Hades" } });
    fireEvent.submit(input.closest("form")!);

    await waitFor(() => expect(screen.getAllByText("No results", {
      selector: "span"
    })).toHaveLength(2));
    expect(resolveWikidataIdentityMock).toHaveBeenCalledWith(
      { game_name: "Hades", language: "en" },
      expect.any(AbortSignal)
    );
    expect(resolveGameIdentityMock).toHaveBeenCalledWith(
      { mode: "name", game_name: "Hades", language: "en" },
      expect.any(AbortSignal)
    );
    expect(screen.queryByLabelText("Progressive identity results"))
      .not.toBeInTheDocument();
  });

  it("isolates an empty Wikidata result from a successful IGDB group", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce(igdbEnvelope);
    render(<ControlledPanel />);

    enterHadesAndSearch();

    expect(await screen.findByRole("button", { name: "Select Hades for report" }))
      .toBeEnabled();
    expect(screen.getByText("No results", { selector: "span" })).toBeInTheDocument();
    expect(within(screen.getByLabelText("Progressive identity results"))
      .getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent))
      .toEqual(["IGDB"]);
  });

  it("isolates an empty IGDB result and renders a source partial warning", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      warnings: [{
        category: "identity_partial",
        message: "1 Wikidata search result row or field was omitted safely.",
        field: null
      }]
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: { ...igdbEnvelope.data, candidates: [] }
    });
    render(<ControlledPanel />);

    enterHadesAndSearch();

    expect(await screen.findByRole("button", {
      name: "Use Hades for manual research"
    })).toBeEnabled();
    expect(screen.getByText("No results", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText(
      "1 Wikidata search result row or field was omitted safely."
    )).toBeInTheDocument();
  });

  it("keeps both source failures local and creates no result group", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{
        category: "identity_upstream",
        message: "Wikidata failed safely.",
        field: null
      }]
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{
        category: "identity_upstream",
        message: "IGDB failed safely.",
        field: null
      }]
    });
    render(<ControlledPanel />);

    enterHadesAndSearch();

    await waitFor(() => expect(screen.getAllByText("Failed", {
      selector: "span"
    })).toHaveLength(2));
    expect(screen.getByText("Wikidata failed safely.")).toBeInTheDocument();
    expect(screen.getByText("IGDB failed safely.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Progressive identity results"))
      .not.toBeInTheDocument();
  });

  it("cancels pending work while preserving a completed group and Search focus", async () => {
    const igdb = deferred<typeof igdbEnvelope>();
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockReturnValueOnce(igdb.promise);
    render(<ControlledPanel />);

    enterHadesAndSearch();
    await screen.findByRole("button", { name: "Use Hades for manual research" });
    const igdbSignal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;
    fireEvent.click(screen.getByRole("button", { name: "Cancel search" }));

    await waitFor(() => expect(screen.getByRole("button", { name: "Search games" }))
      .toHaveFocus());
    expect(igdbSignal.aborted).toBe(true);
    expect(screen.getByRole("button", { name: "Use Hades for manual research" }))
      .toBeEnabled();
    expect(screen.getByText("Canceled", { selector: "span" })).toBeInTheDocument();

    igdb.resolve(igdbEnvelope);
    await waitFor(() => expect(screen.queryByRole("button", {
      name: "Select Hades for report"
    })).not.toBeInTheDocument());
  });

  it("aborts an old generation on edit and ignores both late responses", async () => {
    const firstWikidata = deferred<typeof wikidataEnvelope>();
    const firstIgdb = deferred<typeof igdbEnvelope>();
    resolveWikidataIdentityMock
      .mockReturnValueOnce(firstWikidata.promise)
      .mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock
      .mockReturnValueOnce(firstIgdb.promise)
      .mockResolvedValueOnce(igdbEnvelope);
    render(<ControlledPanel />);

    enterHadesAndSearch();
    const firstWikidataSignal = resolveWikidataIdentityMock.mock.calls[0]![1] as AbortSignal;
    const firstIgdbSignal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;
    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Hades II" }
    });
    expect(firstWikidataSignal.aborted).toBe(true);
    expect(firstIgdbSignal.aborted).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));

    await waitFor(() => expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(resolveGameIdentityMock).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole("button", {
      name: "Use Hades for manual research"
    })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Select Hades for report" }))
      .toBeEnabled();

    firstWikidata.resolve(wikidataEnvelope);
    firstIgdb.resolve(igdbEnvelope);
    await waitFor(() => expect(within(screen.getByLabelText("Progressive identity results"))
      .getAllByRole("heading", { level: 3 })).toHaveLength(2));
  });

  it("preserves query, objective, and groups on Change game then clears all setup", async () => {
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockResolvedValueOnce(igdbEnvelope);
    render(<ControlledPanel />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Use Hades for manual research"
    }));
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "Compare retention expectations." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));

    await waitFor(() => expect(screen.getByLabelText("Game name")).toHaveFocus());
    expect(screen.getByLabelText("Game name")).toHaveValue("Hades");
    expect(screen.getByLabelText("Progressive identity results")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Use Hades for manual research" }))
      .toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Use Hades for manual research" }));
    expect(screen.getByLabelText("Research objective"))
      .toHaveValue("Compare retention expectations.");

    fireEvent.click(screen.getByRole("button", { name: "Clear game setup" }));
    await waitFor(() => expect(screen.getByLabelText("Game name")).toHaveFocus());
    expect(screen.getByLabelText("Game name")).toHaveValue("");
    expect(screen.queryByLabelText("Progressive identity results"))
      .not.toBeInTheDocument();
    expect(screen.queryByLabelText("Research objective")).not.toBeInTheDocument();
    expect(screen.queryByText("Not searched", { selector: "span" }))
      .not.toBeInTheDocument();
  });

  it("publishes only the provider-specific title, kind, and revision", async () => {
    const onConfirmedIdentityChange = vi.fn();
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: { ...igdbEnvelope.data, candidates: [] }
    });
    render(<ProgressiveGameIdentityPanel
      confirmedIdentity={null}
      onConfirmedIdentityChange={onConfirmedIdentityChange}
      onResearchObjectiveChange={vi.fn()}
      researchObjective=""
      resetRevision={0}
    />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Use Hades for manual research"
    }));

    expect(onConfirmedIdentityChange).toHaveBeenLastCalledWith({
      title: "Hades",
      confirmationKind: "wikidata_candidate",
      revision: 1
    });
    expect(JSON.stringify(onConfirmedIdentityChange.mock.calls.at(-1)?.[0]))
      .not.toMatch(/Q59756366|wikidata_id|identity_provenance/);
  });

  it("publishes only title, kind, and revision from an enhanced IGDB card", async () => {
    const onConfirmedIdentityChange = vi.fn();
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce({
      ...igdbEnvelope,
      data: {
        ...igdbEnvelope.data,
        candidates: [{
          ...igdbCandidate,
          alternative_titles: ["Synthetic alternate title"],
          localized_titles: ["Titre synthétique"],
          version_or_parent_context: {
            version_title: "Collector Edition",
            version_parent: { source_game_id: 2, name: "Parent version" },
            parent_game: { source_game_id: 1, name: "Parent game" }
          },
          release_context: { first_release_date: 1_577_836_800, releases: [] },
          match_reasons: ["Exact canonical-title match."],
          ambiguity_notes: ["Exact backend ambiguity note."]
        }]
      }
    });
    render(<ProgressiveGameIdentityPanel
      confirmedIdentity={null}
      onConfirmedIdentityChange={onConfirmedIdentityChange}
      onResearchObjectiveChange={vi.fn()}
      researchObjective=""
      resetRevision={0}
    />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Select Hades for report"
    }));

    expect(onConfirmedIdentityChange).toHaveBeenLastCalledWith({
      title: "Hades",
      confirmationKind: "igdb_candidate",
      revision: 1
    });
    expect(JSON.stringify(onConfirmedIdentityChange.mock.calls.at(-1)?.[0]))
      .not.toMatch(/source_game_id|first_release|version|alternative|localized|match_reasons|ambiguity_notes/);
  });

  it("publishes an IGDB-only volatile report object and clears it without objective coupling", async () => {
    const onOpenManualResearch = vi.fn();
    const onOpen = vi.fn();
    const onSelected = vi.fn();
    resolveWikidataIdentityMock.mockResolvedValueOnce({
      ...wikidataEnvelope,
      data: { ...wikidataEnvelope.data, candidates: [] }
    });
    resolveGameIdentityMock.mockResolvedValueOnce(igdbEnvelope);
    const view = render(<SelectedObjectPanel
      onOpen={onOpen}
      onOpenManualResearch={onOpenManualResearch}
      onSelected={onSelected}
    />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Select Hades for report"
    }));
    expect(onSelected).toHaveBeenLastCalledWith({
      provider: "igdb",
      sourceGameId: igdbCandidate.source_game_id,
      title: "Hades",
      selectionRevision: 1
    });
    expect(onOpenManualResearch).not.toHaveBeenCalled();
    const open = screen.getByRole("button", { name: "Continue to profile report" });
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "Preserve this objective-only edit." }
    });
    expect(onSelected).toHaveBeenLastCalledWith(expect.objectContaining({
      selectionRevision: 1
    }));
    fireEvent.click(open);
    expect(onOpen).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
    expect(onSelected).toHaveBeenLastCalledWith(null);
    expect(screen.queryByRole("button", { name: "Continue to profile report" }))
      .not.toBeInTheDocument();
    view.unmount();
    expect(onSelected).toHaveBeenLastCalledWith(null);
  });

  it("enforces the 500-code-unit objective boundary without any request", () => {
    render(<ControlledPanel />);
    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Hades" }
    });
    fireEvent.click(screen.getByText("Can't find the right game?"));
    fireEvent.click(screen.getByRole("button", { name: "Use “Hades” for manual research" }));

    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "x".repeat(500) }
    });
    expect(screen.getByText("500 / 500")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "x".repeat(501) }
    });
    expect(screen.getByText("Use 500 characters or fewer.")).toBeInTheDocument();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
  });

  it("cancels active provider requests on inactive transition and unmount", async () => {
    const firstWikidata = deferred<typeof wikidataEnvelope>();
    const firstIgdb = deferred<typeof igdbEnvelope>();
    resolveWikidataIdentityMock.mockReturnValueOnce(firstWikidata.promise);
    resolveGameIdentityMock.mockReturnValueOnce(firstIgdb.promise);
    const onConfirmedIdentityChange = vi.fn();
    const onResearchObjectiveChange = vi.fn();
    const view = render(<ProgressiveGameIdentityPanel
      active
      confirmedIdentity={null}
      onConfirmedIdentityChange={onConfirmedIdentityChange}
      onResearchObjectiveChange={onResearchObjectiveChange}
      researchObjective=""
      resetRevision={0}
    />);

    enterHadesAndSearch();
    const firstWikidataSignal = resolveWikidataIdentityMock.mock.calls[0]![1] as AbortSignal;
    const firstIgdbSignal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;
    view.rerender(<ProgressiveGameIdentityPanel
      active={false}
      confirmedIdentity={null}
      onConfirmedIdentityChange={onConfirmedIdentityChange}
      onResearchObjectiveChange={onResearchObjectiveChange}
      researchObjective=""
      resetRevision={0}
    />);

    await waitFor(() => expect(screen.getAllByText("Canceled", {
      selector: "span"
    })).toHaveLength(2));
    expect(firstWikidataSignal.aborted).toBe(true);
    expect(firstIgdbSignal.aborted).toBe(true);
    view.unmount();
    expect(onConfirmedIdentityChange).toHaveBeenLastCalledWith(null);
    expect(onResearchObjectiveChange).toHaveBeenLastCalledWith("");

    firstWikidata.resolve(wikidataEnvelope);
    firstIgdb.resolve(igdbEnvelope);
  });
  it("omits the research objective from the primary identity surface", () => {
    render(<ProgressiveGameIdentityPanel
      active
      confirmedIdentity={null}
      onConfirmedIdentityChange={vi.fn()}
      onResearchObjectiveChange={vi.fn()}
      researchObjective="Advanced-only objective"
      resetRevision={0}
      showResearchObjective={false}
    />);

    expect(screen.getByRole("heading", { name: "Find and confirm game" }))
      .toBeInTheDocument();
    expect(screen.queryByLabelText("Research objective")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Game name"), { target: { value: "Hades" } });
    expect(screen.getByRole("button", { name: "Search games" })).toBeEnabled();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
  });
});

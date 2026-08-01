import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
    information_url: "https://www.igdb.com/"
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

function ControlledPanel({ resetRevision = 0 }: { resetRevision?: number }) {
  const [identity, setIdentity] = useState<ConfirmedGameIdentity | null>(null);
  const [objective, setObjective] = useState("");
  return <ProgressiveGameIdentityPanel
    confirmedIdentity={identity}
    onConfirmedIdentityChange={setIdentity}
    onResearchObjectiveChange={setObjective}
    researchObjective={objective}
    resetRevision={resetRevision}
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
    await screen.findByRole("button", { name: "Confirm Hades from Wikidata" });
    expect(screen.getByText("Searching", { selector: "span" })).toBeInTheDocument();

    igdb.resolve(igdbEnvelope);
    await screen.findByRole("button", { name: "Confirm Hades from IGDB" });
    const results = screen.getByLabelText("Progressive identity results");
    expect(within(results).getAllByRole("heading", { level: 3 }).map((heading) =>
      heading.textContent)).toEqual(["Wikidata", "IGDB"]);
    expect(within(results).getAllByRole("heading", { level: 4 }).map((heading) =>
      heading.textContent)).toEqual(["Hades", "Hades"]);
    expect(within(results).getByText(/arrived first/)).toBeInTheDocument();
    expect(within(results).getByText(/arrived second/)).toBeInTheDocument();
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
    await screen.findByRole("button", { name: "Confirm Hades from IGDB" });
    expect(screen.getByText("Failed", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Wikidata could not complete the lookup.")).toBeInTheDocument();
    expect(screen.getByText(/arrived first/)).toBeInTheDocument();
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
    await screen.findByRole("button", { name: "Confirm Hades from Wikidata" });
    expect(screen.getByText("Unavailable", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("IGDB is not configured in this backend.")).toBeInTheDocument();
  });

  it("confirms a completed candidate, cancels pending work, and ignores its late result", async () => {
    const igdb = deferred<typeof igdbEnvelope>();
    resolveWikidataIdentityMock.mockResolvedValueOnce(wikidataEnvelope);
    resolveGameIdentityMock.mockReturnValueOnce(igdb.promise);
    render(<ControlledPanel />);

    enterHadesAndSearch();
    fireEvent.click(await screen.findByRole("button", {
      name: "Confirm Hades from Wikidata"
    }));
    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toHaveFocus();
    expect(screen.getByText("Canceled", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByLabelText("Research objective")).toHaveAttribute("maxlength", "500");

    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "  Compare player expectations.  " }
    });
    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toBeInTheDocument();
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);

    igdb.resolve(igdbEnvelope);
    await waitFor(() => expect(screen.queryByRole("button", {
      name: "Confirm Hades from IGDB"
    })).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Confirm Hades from Wikidata" }))
      .toBeDisabled();
  });

  it("guarantees manual confirmation with zero provider requests", () => {
    render(<ControlledPanel />);
    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "  Hades  " }
    });
    fireEvent.click(screen.getByRole("button", { name: "Use “Hades” manually" }));

    expect(screen.getByRole("heading", { name: "Confirmed game: Hades" }))
      .toBeInTheDocument();
    expect(screen.getByText("Analyst-confirmed — not externally verified"))
      .toBeInTheDocument();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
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

    await screen.findByRole("button", { name: "Confirm Hades from IGDB" });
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

    expect(await screen.findByRole("button", { name: "Confirm Hades from IGDB" }))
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
      name: "Confirm Hades from Wikidata"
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
    await screen.findByRole("button", { name: "Confirm Hades from Wikidata" });
    const igdbSignal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;
    fireEvent.click(screen.getByRole("button", { name: "Cancel search" }));

    await waitFor(() => expect(screen.getByRole("button", { name: "Search games" }))
      .toHaveFocus());
    expect(igdbSignal.aborted).toBe(true);
    expect(screen.getByRole("button", { name: "Confirm Hades from Wikidata" }))
      .toBeEnabled();
    expect(screen.getByText("Canceled", { selector: "span" })).toBeInTheDocument();

    igdb.resolve(igdbEnvelope);
    await waitFor(() => expect(screen.queryByRole("button", {
      name: "Confirm Hades from IGDB"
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
      name: "Confirm Hades from Wikidata"
    })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Confirm Hades from IGDB" }))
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
      name: "Confirm Hades from Wikidata"
    }));
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "Compare retention expectations." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));

    await waitFor(() => expect(screen.getByLabelText("Game name")).toHaveFocus());
    expect(screen.getByLabelText("Game name")).toHaveValue("Hades");
    expect(screen.getByLabelText("Progressive identity results")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm Hades from Wikidata" }))
      .toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Confirm Hades from Wikidata" }));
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
      name: "Confirm Hades from Wikidata"
    }));

    expect(onConfirmedIdentityChange).toHaveBeenLastCalledWith({
      title: "Hades",
      confirmationKind: "wikidata_candidate",
      revision: 1
    });
    expect(JSON.stringify(onConfirmedIdentityChange.mock.calls.at(-1)?.[0]))
      .not.toMatch(/Q59756366|wikidata_id|identity_provenance/);
  });

  it("enforces the 500-code-unit objective boundary without any request", () => {
    render(<ControlledPanel />);
    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Hades" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Use “Hades” manually" }));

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
});

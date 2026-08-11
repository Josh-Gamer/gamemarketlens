import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import type { SelectedWikidataAutomaticResearchReportRunData } from "./automaticResearchReport";
import type { GameIdentityMatchResolveData } from "./gameIdentityMatches";
import { createAutomaticResearchReportRunData } from "./test/automaticResearchReportFixture";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

const { resolveGameIdentityMatchesMock, runWikidataGameProfileResearchReportMock } = vi.hoisted(() => ({
  resolveGameIdentityMatchesMock: vi.fn(),
  runWikidataGameProfileResearchReportMock: vi.fn()
}));

vi.mock("./api", () => ({
  isAbortError: (error: unknown) =>
    error instanceof DOMException && error.name === "AbortError",
  resolveGameIdentityMatches: resolveGameIdentityMatchesMock,
  runWikidataGameProfileResearchReport: runWikidataGameProfileResearchReportMock
}));

import { GameMatchTechnicalPreviewWorkspace } from "./GameMatchTechnicalPreviewWorkspace";

function envelope(data: GameIdentityMatchResolveData): ApiEnvelope<GameIdentityMatchResolveData> {
  return { data, warnings: [], errors: [] };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((resolvePromise) => { resolve = resolvePromise; });
  return { promise, resolve };
}

function wikidataReportData(): SelectedWikidataAutomaticResearchReportRunData {
  const base = createAutomaticResearchReportRunData();
  return {
    operation: "research_report_wikidata_game_profile_run",
    research_source: {
      provider: "wikidata",
      wikidata_qid: "Q101",
      title: "Synthetic Lantern",
      selected_match_id: "gim-ce910eef4171",
      aggregation_revision: "agr-cc47f7c25ddb",
      selection_revision: 1
    },
    rendered_markdown: base.rendered_markdown,
    json_export: base.json_export,
    run_metadata: base.run_metadata
  };
}

function igdbOnlyData(): GameIdentityMatchResolveData {
  const data = createGameIdentityMatchResolveData();
  const igdb = data.provider_records[1]!;
  data.provider_statuses[0] = {
    provider: "wikidata",
    status: "empty",
    record_count: 0,
    warning_categories: [],
    error_category: null,
    message: "Wikidata returned no bounded identity records."
  };
  data.provider_records = [igdb];
  data.matches[0] = {
    ...data.matches[0]!,
    match_classification: "single_source",
    member_record_ids: [igdb.record_id],
    match_reason_codes: ["single_provider_record"],
    match_explanations: ["No unique safe cross-provider edge grouped this record."],
    capabilities: {
      ...data.matches[0]!.capabilities,
      runtime_report_supported: true,
      runtime_report_reason_code: "current_igdb_profile_report_on_primary_route",
      runtime_report_explanation:
        "The current IGDB profile report exists on the primary Research a game route.",
      source_coverage_available: ["igdb"]
    }
  };
  return data;
}

function wikidataOnlyData(): GameIdentityMatchResolveData {
  const data = createGameIdentityMatchResolveData();
  const wikidata = data.provider_records[0]!;
  data.provider_statuses[1] = {
    provider: "igdb",
    status: "unavailable",
    record_count: 0,
    warning_categories: [],
    error_category: "identity_configuration",
    message: "IGDB identity lookup is not configured for this backend process."
  };
  data.provider_records = [wikidata];
  data.matches[0] = {
    ...data.matches[0]!,
    match_classification: "single_source",
    member_record_ids: [wikidata.record_id],
    match_reason_codes: ["single_provider_record"],
    match_explanations: ["No unique safe cross-provider edge grouped this record."],
    capabilities: {
      ...data.matches[0]!.capabilities,
      runtime_report_supported: true,
      runtime_report_reason_code: "current_wikidata_profile_report_in_technical_preview",
      runtime_report_explanation:
        "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection in this technical preview.",
      source_coverage_available: ["wikidata"]
    }
  };
  return data;
}

function unresolvedData(): GameIdentityMatchResolveData {
  const data = createGameIdentityMatchResolveData();
  const [wikidata, igdb] = data.provider_records;
  const base = data.matches[0]!;
  data.matches = [
    {
      ...base,
      match_id: "gim-111111111111",
      match_classification: "unresolved",
      presentation_group: "secondary",
      member_record_ids: [wikidata!.record_id],
      match_reason_codes: ["original_provider_record_retained"],
      match_explanations: ["The original provider record remains separate."],
      ambiguity_reason_codes: ["one_to_many_title_ambiguity"],
      ambiguity_notes: ["The exact title edge is ambiguous."],
      capabilities: {
        ...base.capabilities,
        identity_selectable: false,
        identity_selectability_reason_code: "unresolved_match_not_selectable",
        identity_selectability_explanation:
          "Resolve the deterministic conflict or ambiguity before selection.",
        runtime_report_supported: false,
        runtime_report_reason_code: "wikidata_report_not_implemented",
        runtime_report_explanation: "G11B Wikidata report support is not implemented.",
        source_coverage_available: ["wikidata"]
      }
    },
    {
      ...base,
      match_id: "gim-222222222222",
      match_classification: "unresolved",
      presentation_group: "secondary",
      member_record_ids: [igdb!.record_id],
      match_reason_codes: ["original_provider_record_retained"],
      match_explanations: ["The original provider record remains separate."],
      ambiguity_reason_codes: ["one_to_many_title_ambiguity"],
      ambiguity_notes: ["The exact title edge is ambiguous."],
      capabilities: {
        ...base.capabilities,
        identity_selectable: false,
        identity_selectability_reason_code: "unresolved_match_not_selectable",
        identity_selectability_explanation:
          "Resolve the deterministic conflict or ambiguity before selection.",
        runtime_report_supported: false,
        runtime_report_reason_code: "non_selectable_identity_has_no_report_support",
        runtime_report_explanation:
          "A non-selectable identity has no current report support.",
        source_coverage_available: ["igdb"]
      }
    }
  ];
  return data;
}

function enterRequiredInput(): void {
  fireEvent.change(screen.getByLabelText("Game name"), {
    target: { value: "Synthetic Lantern" }
  });
  fireEvent.change(screen.getByLabelText("Preferred language"), {
    target: { value: "en-US" }
  });
}

beforeEach(() => {
  resolveGameIdentityMatchesMock.mockReset();
  runWikidataGameProfileResearchReportMock.mockReset();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn()
  });
});

describe("GameMatchTechnicalPreviewWorkspace", () => {
  it("renders an isolated idle workspace and blocks invalid input without a request", async () => {
    render(<GameMatchTechnicalPreviewWorkspace active />);

    expect(screen.getByRole("heading", {
      name: "Provider-neutral game match technical preview"
    })).toBeInTheDocument();
    expect(screen.getByText("Match aggregation itself makes no agent, LLM, or report call."))
      .toBeInTheDocument();
    expect(screen.getByText(/Combined G11C reports are not implemented/))
      .toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /generate|continue/i }))
      .not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    expect(await screen.findByText(/Enter 1–120 safe Unicode characters/))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).not.toHaveBeenCalled();
  });

  it("shows provider progress, preserves original records, and owns volatile selection focus", async () => {
    const pending = deferred<ApiEnvelope<GameIdentityMatchResolveData>>();
    const nextPending = deferred<ApiEnvelope<GameIdentityMatchResolveData>>();
    resolveGameIdentityMatchesMock
      .mockReturnValueOnce(pending.promise)
      .mockReturnValueOnce(nextPending.promise);
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    expect(screen.getAllByText("Searching")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Cancel match search" }))
      .toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Resolve game matches" }))
      .toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1);
    expect(resolveGameIdentityMatchesMock.mock.calls[0]![0]).toEqual({
      game_name: "Synthetic Lantern",
      language: "en-US"
    });

    pending.resolve(envelope(createGameIdentityMatchResolveData()));
    const resultsHeading = await screen.findByRole("heading", {
      name: "Unified game identity matches"
    });
    await waitFor(() => expect(resultsHeading).toHaveFocus());
    expect(screen.getByText("strong match")).toBeInTheDocument();
    expect(screen.getByText("2 original records retained")).toBeInTheDocument();
    expect(screen.getAllByText("Identity-provider discovery material only; not accepted evidence, source-truth verification, or provider-wide quality validation."))
      .toHaveLength(2);
    expect(screen.getByText("G11C combined IGDB and Wikidata report support is not implemented."))
      .toBeInTheDocument();

    const select = screen.getByRole("button", { name: "Select Synthetic Lantern" });
    fireEvent.click(select);
    const selectedHeading = await screen.findByRole("heading", {
      name: "Selected game identity"
    });
    await waitFor(() => expect(selectedHeading).toHaveFocus());
    const selected = selectedHeading.closest("section")!;
    expect(within(selected).getByText("Wikidata Q101 · IGDB 101"))
      .toBeInTheDocument();
    expect(within(selected).getAllByText("No", { exact: true })).toHaveLength(2);

    fireEvent.click(within(selected).getByRole("button", { name: "Clear selected game" }));
    await waitFor(() => expect(select).toHaveFocus());
    expect(screen.queryByRole("heading", { name: "Selected game identity" }))
      .not.toBeInTheDocument();

    fireEvent.click(select);
    const selectedAgain = await screen.findByRole("heading", {
      name: "Selected game identity"
    });
    await waitFor(() => expect(selectedAgain).toHaveFocus());
    expect(within(selectedAgain.closest("section")!).getByText("2", { exact: true }))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    expect(screen.queryByRole("heading", { name: "Selected game identity" }))
      .not.toBeInTheDocument();
    expect(screen.getByText(/Previous completed result remains reviewable/))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByRole("button", { name: "Cancel match search" }));
  });

  it("preserves a prior result on cancellation and safe failure", async () => {
    const data = createGameIdentityMatchResolveData();
    const pending = deferred<ApiEnvelope<GameIdentityMatchResolveData>>();
    resolveGameIdentityMatchesMock
      .mockResolvedValueOnce(envelope(data))
      .mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce({
        data: null,
        warnings: [],
        errors: [{ category: "identity_busy", message: "Try again later.", field: null }]
      });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    const resolveButton = screen.getByRole("button", { name: "Resolve game matches" });

    fireEvent.click(resolveButton);
    expect(await screen.findByText("2 original records retained")).toBeInTheDocument();
    fireEvent.click(resolveButton);
    expect(screen.getByText(/Previous completed result remains reviewable/))
      .toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel match search" }));
    await waitFor(() => expect(resolveButton).toHaveFocus());
    expect(screen.getByText("2 original records retained")).toBeInTheDocument();
    expect(screen.getByText(/Match search canceled/)).toBeInTheDocument();
    const late = createGameIdentityMatchResolveData();
    late.matches[0]!.display_title = "Late response";
    pending.resolve(envelope(late));
    await Promise.resolve();
    expect(screen.queryByText("Late response")).not.toBeInTheDocument();

    fireEvent.click(resolveButton);
    expect(await screen.findByText("Try again later.")).toBeInTheDocument();
    expect(screen.getByText("2 original records retained")).toBeInTheDocument();
  });

  it("invalidates a completed result immediately when an input changes", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValueOnce(
      envelope(createGameIdentityMatchResolveData())
    );
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    expect(await screen.findByText("2 original records retained")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Changed title" }
    });
    expect(screen.queryByText("2 original records retained")).not.toBeInTheDocument();
    expect(screen.getByText(/Preview inputs changed/)).toBeInTheDocument();
  });

  it("renders possible, single-source, and unresolved capability truth without report actions", async () => {
    const possible = createGameIdentityMatchResolveData();
    possible.matches[0]!.match_classification = "possible_match";
    possible.matches[0]!.match_reason_codes = ["unique_exact_title_or_alias"];
    possible.matches[0]!.match_explanations = [
      "A unique one-to-one exact normalized title or alias edge links these records."
    ];
    resolveGameIdentityMatchesMock
      .mockResolvedValueOnce(envelope(possible))
      .mockResolvedValueOnce(envelope(igdbOnlyData()))
      .mockResolvedValueOnce(envelope(wikidataOnlyData()))
      .mockResolvedValueOnce(envelope(unresolvedData()));
    const rendered = render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    const resolveButton = screen.getByRole("button", { name: "Resolve game matches" });

    fireEvent.click(resolveButton);
    expect(await screen.findByText("possible match")).toBeInTheDocument();

    fireEvent.click(resolveButton);
    expect(await screen.findByText(
      "The current IGDB profile report exists on the primary Research a game route."
    )).toBeInTheDocument();
    expect(screen.getAllByText("single source")).not.toHaveLength(0);
    expect(screen.queryByRole("button", { name: /generate|continue/i }))
      .not.toBeInTheDocument();

    fireEvent.click(resolveButton);
    expect(await screen.findByText(
      "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection in this technical preview."
    ))
      .toBeInTheDocument();

    fireEvent.click(resolveButton);
    expect(await screen.findByText("No identity-selectable matches are available."))
      .toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Ambiguous and other results" }))
      .toBeInTheDocument();
    expect(screen.getAllByText("unresolved")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: /^Select / }))
      .not.toBeInTheDocument();
    expect(screen.getAllByText(/Original provider records retained/)).toHaveLength(2);
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(4);
    rendered.unmount();
  });

  it("requires explicit Wikidata-only selection before one report action", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValueOnce(envelope(wikidataOnlyData()));
    runWikidataGameProfileResearchReportMock.mockResolvedValueOnce({
      data: wikidataReportData(), warnings: [], errors: []
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    const select = await screen.findByRole("button", { name: "Select Synthetic Lantern" });
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Generate Wikidata-only report" }))
      .not.toBeInTheDocument();

    fireEvent.click(select);
    const generate = screen.getByRole("button", { name: "Generate Wikidata-only report" });
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    fireEvent.click(generate);

    expect(await screen.findByRole("heading", {
      name: "Synthetic Lantern — Wikidata-only automatic research report"
    })).toBeInTheDocument();
    expect(screen.getByRole("heading", {
      name: "Selected Wikidata game-profile report"
    })).toBeInTheDocument();
    expect(screen.getByText(
      "One live exact-QID Wikidata source was used. Wikidata is community-maintained data, not an official developer or publisher statement."
    )).toBeInTheDocument();
    expect(screen.queryByText(/One live exact-ID IGDB source was used/))
      .not.toBeInTheDocument();
    expect(runWikidataGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runWikidataGameProfileResearchReportMock.mock.calls[0]![0]).toEqual({
      wikidataQid: "Q101",
      selectedTitle: "Synthetic Lantern",
      selectedMatchId: "gim-ce910eef4171",
      aggregationRevision: "agr-cc47f7c25ddb",
      selectionRevision: 1,
      requestedLanguage: "en-US"
    });
    expect(screen.getByRole("tab", { name: "Report" }))
      .toHaveAttribute("aria-selected", "true");
    fireEvent.click(screen.getByRole("button", { name: "Clear selected game" }));
    expect(screen.queryByRole("heading", {
      name: "Synthetic Lantern — Wikidata-only automatic research report"
    })).not.toBeInTheDocument();
  });

  it("preserves only a genuinely compatible report after a safe rerun failure", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(wikidataOnlyData()));
    runWikidataGameProfileResearchReportMock
      .mockResolvedValueOnce({ data: wikidataReportData(), warnings: [], errors: [] })
      .mockResolvedValueOnce({
        data: null,
        warnings: [],
        errors: [{ category: "provider_execution", message: "Safe failure.", field: null }]
      });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    const generate = screen.getByRole("button", { name: "Generate Wikidata-only report" });
    fireEvent.click(generate);
    const resultHeading = await screen.findByRole("heading", {
      name: "Synthetic Lantern — Wikidata-only automatic research report"
    });
    fireEvent.click(screen.getAllByRole("button", {
      name: /^Inspect evidence for /
    })[0]!);
    expect(await screen.findByRole("region", {
      name: /^Evidence for /
    })).toBeInTheDocument();

    fireEvent.click(generate);
    expect(await screen.findByText(
      "The Wikidata-only report failed safely. A prior compatible report remains reviewable."
    )).toBeInTheDocument();
    expect(resultHeading).toBeInTheDocument();
    expect(screen.getByRole("region", {
      name: /^Evidence for /
    })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Report" }))
      .toHaveAttribute("aria-selected", "true");
  });

  it("does not claim a prior report exists after the first safe failure", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValueOnce(envelope(wikidataOnlyData()));
    runWikidataGameProfileResearchReportMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{ category: "source_identity_mismatch", message: "Safe mismatch.", field: null }]
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Resolve game matches" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate Wikidata-only report" }));

    expect(await screen.findByText(
      "The Wikidata-only report failed safely. No automatic report was published."
    )).toBeInTheDocument();
    expect(screen.queryByRole("heading", {
      name: "Synthetic Lantern — Wikidata-only automatic research report"
    })).not.toBeInTheDocument();
    expect(screen.queryByText(/prior compatible report/i)).not.toBeInTheDocument();
  });
});

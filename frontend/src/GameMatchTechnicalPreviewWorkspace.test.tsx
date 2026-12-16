import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import type { SelectedWikidataAutomaticResearchReportRunData } from "./automaticResearchReport";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import type { GameIdentityMatchResolveData } from "./gameIdentityMatches";
import {
  createAutomaticResearchReportRunData,
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData
} from "./test/automaticResearchReportFixture";
import { createGameIdentityMatchResolveData as createGameIdentityMatchResolveFixture } from "./test/gameIdentityMatchFixture";

const {
  resolveGameIdentityMatchesMock,
  runIgdbGameProfileResearchReportMock,
  runIgdbWikidataGameProfileResearchReportMock,
  runWikidataGameProfileResearchReportMock
} = vi.hoisted(() => ({
  resolveGameIdentityMatchesMock: vi.fn(),
  runIgdbGameProfileResearchReportMock: vi.fn(),
  runIgdbWikidataGameProfileResearchReportMock: vi.fn(),
  runWikidataGameProfileResearchReportMock: vi.fn()
}));

vi.mock("./api", () => ({
  isAbortError: (error: unknown) =>
    error instanceof DOMException && error.name === "AbortError",
  resolveGameIdentityMatches: resolveGameIdentityMatchesMock,
  runIgdbGameProfileResearchReport: runIgdbGameProfileResearchReportMock,
  runIgdbWikidataGameProfileResearchReport:
    runIgdbWikidataGameProfileResearchReportMock,
  runWikidataGameProfileResearchReport: runWikidataGameProfileResearchReportMock
}));

import {
  GameMatchTechnicalPreviewWorkspace,
  OriginalProviderRecord
} from "./GameMatchTechnicalPreviewWorkspace";

function envelope(data: GameIdentityMatchResolveData): ApiEnvelope<GameIdentityMatchResolveData> {
  return { data, warnings: [], errors: [] };
}

function createGameIdentityMatchResolveData(
  requestedLanguage: "en" | "zh-Hans" | "zh-Hant" = "en"
): GameIdentityMatchResolveData {
  const data = createGameIdentityMatchResolveFixture();
  data.requested_language = requestedLanguage;
  return data;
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
    run_metadata: base.run_metadata,
    history_capture: "not_configured"
  };
}

function igdbReportData() {
  const data = createSelectedIgdbResearchReportRunData();
  data.research_source = {
    provider: "igdb",
    source_game_id: 101,
    title: "Synthetic Lantern"
  };
  data.json_export.research_object = {
    ...data.json_export.research_object,
    title: "Synthetic Lantern",
    canonical_source_id: "101",
    canonical_url: "https://www.igdb.com/games/synthetic-lantern",
    revision: 1
  };
  data.json_export.source_records[0] = {
    ...data.json_export.source_records[0],
    provider_source_id: "101",
    canonical_url: "https://www.igdb.com/games/synthetic-lantern",
    source_label: "IGDB Synthetic Lantern",
    research_object_revision: 1
  };
  data.rendered_markdown = "# Synthetic Lantern automatic research report\n";
  data.json_export.markdown = data.rendered_markdown;
  return data;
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
      runtime_report_reason_code: "current_wikidata_profile_report_on_primary_route",
      runtime_report_explanation:
        "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route.",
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
        runtime_report_reason_code: "identity_not_selectable",
        runtime_report_explanation:
          "This identity is not selectable, so no report route is available.",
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
        runtime_report_reason_code: "identity_not_selectable",
        runtime_report_explanation:
          "This identity is not selectable, so no report route is available.",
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
}

beforeEach(() => {
  resolveGameIdentityMatchesMock.mockReset();
  runIgdbGameProfileResearchReportMock.mockReset();
  runIgdbWikidataGameProfileResearchReportMock.mockReset();
  runWikidataGameProfileResearchReportMock.mockReset();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn()
  });
});

describe("GameMatchTechnicalPreviewWorkspace", { timeout: 15_000 }, () => {
  it("keeps IME confirmation Enter local until an explicit completed search", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(createGameIdentityMatchResolveData()));
    render(<GameMatchTechnicalPreviewWorkspace active />);
    const input = screen.getByRole("textbox", { name: "Game name" });
    fireEvent.change(input, { target: { value: "合成灯笼" } });
    fireEvent.compositionStart(input);
    expect(fireEvent.keyDown(input, { key: "Enter", isComposing: true })).toBe(false);
    expect(fireEvent.keyDown(input, { key: "Enter", keyCode: 229 })).toBe(false);
    expect(resolveGameIdentityMatchesMock).not.toHaveBeenCalled();
    fireEvent.compositionEnd(input);
    expect(fireEvent.keyDown(input, { key: "Enter", isComposing: false, keyCode: 13 })).toBe(true);
    fireEvent.submit(screen.getByRole("form", { name: "Search provider-neutral game matches" }));
    await waitFor(() => expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1));
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
  });

  it("generates the selected IGDB profile through the single report action", async () => {
    const data = igdbOnlyData();
    data.requested_name = "Hades";
    data.matches[0]!.display_title = "Hades";
    data.provider_records.forEach((record) => { record.display_title = "Hades"; });
    const original = structuredClone(data);
    const report = igdbReportData();
    report.research_source.title = "Hades";
    report.json_export.research_object.title = "Hades";
    report.rendered_markdown = "# Hades automatic research report\n";
    report.json_export.markdown = report.rendered_markdown;
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(data));
    runIgdbGameProfileResearchReportMock.mockResolvedValue({
      data: report, warnings: [], errors: []
    });

    render(<GameMatchTechnicalPreviewWorkspace active />);
    fireEvent.change(screen.getByLabelText("Game name"), { target: { value: "Hades" } });
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    const select = await screen.findByRole("button", { name: "Select Hades" });
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
    fireEvent.click(select);
    const generate = screen.getByRole("button", { name: "Generate profile report" });
    expect(screen.getAllByRole("button", { name: /^Generate/ })).toHaveLength(1);
    expect(generate).toBeEnabled();
    generate.focus();
    expect(generate).toHaveFocus();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
    fireEvent.click(generate);
    const reportHeading = await screen.findByRole("heading", {
      name: "Hades automatic research report"
    });
    await waitFor(() => expect(reportHeading).toHaveFocus());
    expect(runIgdbGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbGameProfileResearchReportMock.mock.calls[0]![0]).toEqual({
      provider: "igdb", sourceGameId: 101, title: "Hades", selectionRevision: 1
    });
    expect(runIgdbWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(data).toEqual(original);
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
    expect(screen.queryByRole("heading", {
      name: "Hades automatic research report"
    })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {
      name: "Generate IGDB-only report"
    })).not.toBeInTheDocument();
  });

  it("renders provenance-backed Wikidata year and entity class", () => {
    const data = createGameIdentityMatchResolveData();
    const wikidata = data.provider_records[0]!;
    if (wikidata.provider !== "wikidata") throw new Error("Expected Wikidata fixture");
    wikidata.first_release_year = 2023;
    wikidata.entity_class = "video game";
    wikidata.provenance.projection_mode = "bounded_match_enrichment";

    render(<OriginalProviderRecord record={wikidata} />);

    expect(screen.getByText("First release year")).toBeInTheDocument();
    expect(screen.getByText("2023")).toBeInTheDocument();
    const entityClassRow = screen.getByText("Entity class").parentElement;
    expect(entityClassRow).not.toBeNull();
    expect(within(entityClassRow!).getByText("video game")).toBeInTheDocument();
  });

  it("distinguishes a normalized released status from evidence for this platform and edition", () => {
    const igdb = createGameIdentityMatchResolveData().provider_records[1]!;
    if (igdb.provider !== "igdb") throw Error("Expected IGDB fixture");
    const assessment = {
      version: "windows-release-v1", verdict: "insufficient", source: "none", kind: "Main Game", overall: null,
      checked: 14, retained: 14, coverage: "complete", windows_full: 0, conflicts: 0
    } as const;
    const { rerender } = render(<OriginalProviderRecord record={{ ...igdb, release_assessment: assessment }} />);
    const row = screen.getByRole("article");
    expect(row).toHaveTextContent("released");
    expect(row).toHaveTextContent("Windows base game · full release · Insufficient evidence");
    expect(row).toHaveTextContent("Overall IGDB status · Not reported");
    expect(row).toHaveTextContent("Summary only. Individual records are not shown.");
    rerender(<OriginalProviderRecord record={{ ...igdb, release_assessment: {
      ...assessment, verdict: "supported", source: "official", checked: 0, retained: 0, coverage: "missing"
    } }} />);
    expect(row).toHaveTextContent("Supported by evidence (Official evidence)");
    expect(row).toHaveTextContent("No IGDB release records received.");
    expect(row).not.toHaveTextContent("conflicting Windows records 0");
    rerender(<OriginalProviderRecord record={{ ...igdb, release_assessment: {
      ...assessment, verdict: "different-edition", kind: "DLC", windows_full: 1
    } }} />);
    expect(row).toHaveTextContent("Different edition");
    expect(row).not.toHaveTextContent("Supported by evidence");
    expect(resolveGameIdentityMatchesMock).not.toHaveBeenCalled();
  });

  it("renders an isolated idle workspace and blocks invalid input without a request", async () => {
    render(<GameMatchTechnicalPreviewWorkspace active />);

    expect(screen.getByRole("heading", {
      name: "Find and select one game"
    })).toBeInTheDocument();
    expect(screen.getByText(/Search and selection do not generate a report or call the model/))
      .toBeInTheDocument();
    expect(screen.getByText(/Your selection stays in this tab until you explicitly generate/))
      .toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /generate|continue/i }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.getByText(/The interface language does not restrict your search/))
      .toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Game name" }))
      .toHaveAttribute("aria-describedby", "game-match-name-helper");
    expect(screen.queryByText("Advanced search hints")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Platform")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Region")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Release or edition")).not.toBeInTheDocument();
    expect(screen.getAllByRole("textbox")).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    expect(await screen.findByText(/Enter 1–120 safe Unicode characters/))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).not.toHaveBeenCalled();
  });

  it("keeps the query, selection and report when only the interface language changes", async () => {
    resolveGameIdentityMatchesMock
      .mockResolvedValueOnce(envelope(createGameIdentityMatchResolveData("en")))
      .mockResolvedValueOnce(envelope(createGameIdentityMatchResolveData("zh-Hans")));
    runIgdbWikidataGameProfileResearchReportMock.mockResolvedValue({
      data: createSelectedIgdbWikidataResearchReportRunData(), warnings: [], errors: []
    });
    function ChangeLanguage() {
      const { setLanguage } = useInterfaceLanguage();
      return <button onClick={() => setLanguage("zh-CN")}>Switch UI</button>;
    }
    const sessionStorageSpy = vi.spyOn(window.sessionStorage, "setItem");
    const pushStateSpy = vi.spyOn(window.history, "pushState");
    const replaceStateSpy = vi.spyOn(window.history, "replaceState");
    const startingUrl = window.location.href;
    const startingHistoryLength = window.history.length;
    const { container } = render(<InterfaceLanguageProvider initialLanguage="en">
      <ChangeLanguage /><GameMatchTechnicalPreviewWorkspace active />
    </InterfaceLanguageProvider>);
    enterRequiredInput();
    const input = screen.getByLabelText("Game name");
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));
    const report = await screen.findByRole("heading", { name: "Combined IGDB + Wikidata conflict-aware report" });

    fireEvent.click(screen.getByRole("button", { name: "Switch UI" }));
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1);
    expect(runIgdbWikidataGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(input).toHaveValue("Synthetic Lantern");
    expect(report).toBeInTheDocument();
    expect(container.querySelector("#selected-game-identity-heading")).toBeInTheDocument();
    expect(window.location.href).toBe(startingUrl);
    expect(window.history.length).toBe(startingHistoryLength);
    expect(pushStateSpy).not.toHaveBeenCalled();
    expect(replaceStateSpy).not.toHaveBeenCalled();
    expect(sessionStorageSpy).not.toHaveBeenCalled();

    fireEvent.submit(container.querySelector("form")!);
    await waitFor(() => expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(2));
    expect(resolveGameIdentityMatchesMock.mock.calls[1]![0]).toEqual({
      game_name: "Synthetic Lantern", language: "zh-Hans"
    });
    expect(runIgdbWikidataGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });

  it.each((["en", "zh-CN", "zh-TW"] as InterfaceLanguage[]).flatMap(language =>
    ["Synthetic Lantern", "合成灯笼", "合成燈籠"].map(query => ({ language, query }))
  ))("searches $query from the $language interface without a language filter or model call", async ({ language, query }) => {
    const preferred = language === "zh-CN" ? "zh-Hans" : language === "zh-TW" ? "zh-Hant" : "en";
    const data = createGameIdentityMatchResolveData(preferred);
    data.requested_name = query;
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(data));
    const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
      <GameMatchTechnicalPreviewWorkspace active />
    </InterfaceLanguageProvider>);
    const input = container.querySelector("#game-match-name")!;
    fireEvent.change(input, { target: { value: query } });
    expect(resolveGameIdentityMatchesMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    fireEvent.submit(container.querySelector("form")!);
    await waitFor(() => expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1));
    expect(resolveGameIdentityMatchesMock.mock.calls[0]![0]).toEqual({
      game_name: query, language: preferred
    });
    await waitFor(() => expect(container.querySelector("#game-match-select-" + data.matches[0]!.match_id)).toBeInTheDocument());
    expect(input).toHaveValue(query);
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(runIgdbWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
  });

  it("shows provider progress, preserves original records, and owns volatile selection focus", async () => {
    const pending = deferred<ApiEnvelope<GameIdentityMatchResolveData>>();
    const nextPending = deferred<ApiEnvelope<GameIdentityMatchResolveData>>();
    resolveGameIdentityMatchesMock
      .mockReturnValueOnce(pending.promise)
      .mockReturnValueOnce(nextPending.promise);
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    expect(screen.getAllByText("Searching")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Cancel game search" }))
      .toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search games" }))
      .toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1);
    expect(resolveGameIdentityMatchesMock.mock.calls[0]![0]).toEqual({
      game_name: "Synthetic Lantern",
      language: "en"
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
    expect(screen.getByText(
      "The combined exact-ID IGDB and exact-QID Wikidata profile report is available after explicit combined selection on the primary Research a game route."
    ))
      .toBeInTheDocument();

    const select = screen.getByRole("button", { name: "Select Synthetic Lantern" });
    fireEvent.click(select);
    const selectedHeading = await screen.findByRole("heading", {
      name: "Selected game identity"
    });
    await waitFor(() => expect(selectedHeading).toHaveFocus());
    const selected = selectedHeading.closest("section")!;
    expect(within(selected).getByText("Wikidata + IGDB"))
      .toBeInTheDocument();
    expect(within(selected).getByText("Eligible after explicit binding"))
      .toBeInTheDocument();

    fireEvent.click(within(selected).getByRole("button", { name: "Change game" }));
    const restoredSelect = screen.getByRole("button", { name: "Select Synthetic Lantern" });
    await waitFor(() => expect(restoredSelect).toHaveFocus());
    expect(screen.queryByRole("heading", { name: "Selected game identity" }))
      .not.toBeInTheDocument();

    fireEvent.click(restoredSelect);
    const selectedAgain = await screen.findByRole("heading", {
      name: "Selected game identity"
    });
    await waitFor(() => expect(selectedAgain).toHaveFocus());
    expect(within(selectedAgain.closest("section")!).getByText("2", { exact: true }))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    expect(screen.queryByRole("heading", { name: "Selected game identity" }))
      .not.toBeInTheDocument();
    expect(screen.getByText(/Previous completed result remains reviewable/))
      .toBeInTheDocument();
    expect(resolveGameIdentityMatchesMock).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByRole("button", { name: "Cancel game search" }));
  });

  it("requires combined selection, posts the exact binding, and inspects one difference", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(
      envelope(createGameIdentityMatchResolveData())
    );
    const run = createSelectedIgdbWikidataResearchReportRunData();
    runIgdbWikidataGameProfileResearchReportMock.mockResolvedValue({
      data: run,
      warnings: [],
      errors: []
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    await screen.findByRole("heading", { name: "Unified game identity matches" });
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Select Synthetic Lantern" }));
    const generate = await screen.findByRole("button", { name: "Generate profile report" });
    const focusSpy = vi.spyOn(HTMLElement.prototype, "focus");
    fireEvent.click(generate);

    const reportHeading = await screen.findByRole("heading", {
      level: 2, name: "Synthetic Lantern — IGDB + Wikidata conflict-aware report"
    });
    expect(reportHeading).toHaveFocus();
    const [selection, signal] =
      runIgdbWikidataGameProfileResearchReportMock.mock.calls[0]!;
    expect(selection).toMatchObject({
      selectedMatchId: "gim-ce910eef4171",
      selectedTitle: "Synthetic Lantern",
      matchClassification: "strong_match",
      aggregationRevision: "agr-cc47f7c25ddb",
      selectionRevision: 1,
      memberSourceReferences: [
        {
          provider: "wikidata",
          recordId: "pir-66634e9aea43",
          providerRecordId: "Q101",
          selectedRecordTitle: "Synthetic Lantern"
        },
        {
          provider: "igdb",
          recordId: "pir-a1bfa815b160",
          providerRecordId: 101,
          selectedRecordTitle: "Synthetic Lantern"
        }
      ],
      requestedLanguage: "en"
    });
    expect(signal).toBeInstanceOf(AbortSignal);
    expect(screen.getByText("combined")).toBeInTheDocument();
    const inspect = screen.getByRole("button", {
      name: "Inspect release_date difference"
    });
    fireEvent.click(inspect);
    const inspector = await screen.findByRole("heading", {
      name: "release_date unresolved difference"
    });
    await waitFor(() => expect(inspector).toHaveFocus());
    expect(screen.getByText("json:igdb_game_profile_source_v1#/first_release_date"))
      .toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close difference inspector" }));
    await waitFor(() => expect(inspect).toHaveFocus());
    expect(focusSpy.mock.instances.filter((target) => target === reportHeading)).toHaveLength(1);
  });

  it("invalidates a combined selection on a first source identity mismatch", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(
      envelope(createGameIdentityMatchResolveData())
    );
    runIgdbWikidataGameProfileResearchReportMock.mockResolvedValue({
      data: null,
      warnings: [],
      errors: [{
        category: "source_identity_mismatch",
        message: "Provider-private first-attempt detail.",
        field: null
      }]
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    const resolveButton = screen.getByRole("button", { name: "Search games" });
    fireEvent.click(resolveButton);
    fireEvent.click(await screen.findByRole("button", {
      name: "Select Synthetic Lantern"
    }));
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));

    expect(await screen.findByText(
      "Fresh source identity no longer matches the selected game. Search and select again."
    )).toBeInTheDocument();
    await waitFor(() => expect(resolveButton).toHaveFocus());
    expect(screen.queryByRole("heading", { name: "Selected game identity" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Unified game identity matches" }))
      .not.toBeInTheDocument();
    expect(screen.queryByText("Provider-private first-attempt detail."))
      .not.toBeInTheDocument();
  });


  it.each(["member_source_references[1]", "fresh_cross_source_relation"])(
    "invalidates a combined selection for source identity mismatch at %s",
    async (field) => {
      resolveGameIdentityMatchesMock.mockResolvedValue(
        envelope(createGameIdentityMatchResolveData())
      );
      const run = createSelectedIgdbWikidataResearchReportRunData();
      runIgdbWikidataGameProfileResearchReportMock
        .mockResolvedValueOnce({ data: run, warnings: [], errors: [] })
        .mockResolvedValueOnce({
          data: null,
          warnings: [],
          errors: [{
            category: "source_identity_mismatch",
            message: "Provider-private mismatch detail.",
            field
          }]
        });
      render(<GameMatchTechnicalPreviewWorkspace active />);
      enterRequiredInput();
      const resolveButton = screen.getByRole("button", { name: "Search games" });

      fireEvent.click(resolveButton);
      fireEvent.click(await screen.findByRole("button", {
        name: "Select Synthetic Lantern"
      }));
      const generate = screen.getByRole("button", { name: "Generate profile report" });
      fireEvent.click(generate);
      const resultHeading = await screen.findByRole("heading", {
        name: "Combined IGDB + Wikidata conflict-aware report"
      });
      expect(resultHeading).toBeInTheDocument();
      const inspect = screen.getByRole("button", {
        name: "Inspect release_date difference"
      });
      fireEvent.click(inspect);
      expect(await screen.findByRole("heading", {
        name: "release_date unresolved difference"
      })).toBeInTheDocument();

      fireEvent.click(generate);
      expect(await screen.findByText(
        new RegExp(`Fresh source identity no longer matches ${field.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`)
      )).toBeInTheDocument();
      await waitFor(() => expect(resolveButton).toHaveFocus());
      expect(screen.getByLabelText("Game name")).toHaveValue("Synthetic Lantern");
      expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Selected game identity" }))
        .not.toBeInTheDocument();
      expect(screen.queryByRole("heading", {
        name: "Unified game identity matches"
      })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: /Generate .* report/ }))
        .not.toBeInTheDocument();
      expect(screen.queryByRole("heading", {
        name: "Combined IGDB + Wikidata conflict-aware report"
      })).not.toBeInTheDocument();
      expect(screen.queryByRole("heading", {
        name: "release_date unresolved difference"
      })).not.toBeInTheDocument();
      expect(screen.queryByText("Provider-private mismatch detail."))
        .not.toBeInTheDocument();
    }
  );

  it.each([
    "provider_execution",
    "source_upstream",
    "research_report_busy",
    "network_error",
    "invalid_backend_response"
  ])(
    "preserves a combined selection and compatible result for %s",
    async (category) => {
      resolveGameIdentityMatchesMock.mockResolvedValue(
        envelope(createGameIdentityMatchResolveData())
      );
      const run = createSelectedIgdbWikidataResearchReportRunData();
      runIgdbWikidataGameProfileResearchReportMock
        .mockResolvedValueOnce({ data: run, warnings: [], errors: [] })
        .mockResolvedValueOnce({
          data: null,
          warnings: [],
          errors: [{ category, message: "Safe ordinary failure.", field: null }]
        });
      render(<GameMatchTechnicalPreviewWorkspace active />);
      enterRequiredInput();
      const resolveButton = screen.getByRole("button", { name: "Search games" });
      fireEvent.click(resolveButton);
      fireEvent.click(await screen.findByRole("button", {
        name: "Select Synthetic Lantern"
      }));
      const generate = screen.getByRole("button", { name: "Generate profile report" });
      fireEvent.click(generate);
      const resultHeading = await screen.findByRole("heading", {
        name: "Combined IGDB + Wikidata conflict-aware report"
      });
      fireEvent.click(screen.getByRole("button", {
        name: "Inspect release_date difference"
      }));
      const inspector = await screen.findByRole("heading", {
        name: "release_date unresolved difference"
      });
      fireEvent.click(generate);

      expect(await screen.findByText(
        "The combined report failed safely. A prior compatible report remains reviewable."
      )).toBeInTheDocument();
      expect(resultHeading).toBeInTheDocument();
      expect(inspector).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Selected game identity" }))
        .toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Unified game identity matches" }))
        .toBeInTheDocument();
      expect(generate).toBeEnabled();
      expect(resolveButton).not.toHaveFocus();
    }
  );

  it("treats a one-source partial combined response as successful publication", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(
      envelope(createGameIdentityMatchResolveData())
    );
    const first = createSelectedIgdbWikidataResearchReportRunData();
    const partial = createSelectedIgdbWikidataResearchReportRunData();
    partial.json_export.source_coverage.publication_mode = "igdb_partial";
    partial.json_export.source_coverage.collected_source_count = 1;
    partial.json_export.source_coverage.sources[1] = {
      provider: "wikidata",
      status: "failed",
      source_id: null,
      source_error_code: "source_upstream",
      explanation: "Fresh exact-QID Wikidata profile was unavailable."
    };
    partial.json_export.selection_binding.fresh_cross_source_relation =
      "relation_unverified";
    partial.json_export.conflict_groups = [];
    runIgdbWikidataGameProfileResearchReportMock
      .mockResolvedValueOnce({ data: first, warnings: [], errors: [] })
      .mockResolvedValueOnce({
        data: partial,
        warnings: [{
          category: "source_partial",
          message: "One source was unavailable.",
          field: null
        }],
        errors: []
      });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Select Synthetic Lantern"
    }));
    const generate = screen.getByRole("button", { name: "Generate profile report" });
    fireEvent.click(generate);
    await screen.findByRole("heading", {
      name: "Combined IGDB + Wikidata conflict-aware report"
    });
    fireEvent.click(generate);

    expect(await screen.findByText("igdb_partial")).toBeInTheDocument();
    expect(screen.getByText("1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Selected game identity" }))
      .toBeInTheDocument();
    expect(generate).toBeEnabled();
    expect(screen.queryByText(/Search and select again/))
      .not.toBeInTheDocument();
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
    const resolveButton = screen.getByRole("button", { name: "Search games" });

    fireEvent.click(resolveButton);
    expect(await screen.findByText("2 original records retained")).toBeInTheDocument();
    fireEvent.click(resolveButton);
    expect(screen.getByText(/Previous completed result remains reviewable/))
      .toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel game search" }));
    await waitFor(() => expect(resolveButton).toHaveFocus());
    expect(screen.getByText("2 original records retained")).toBeInTheDocument();
    expect(screen.getByText(/Game search canceled/)).toBeInTheDocument();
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
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    expect(await screen.findByText("2 original records retained")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Changed title" }
    });
    expect(screen.queryByText("2 original records retained")).not.toBeInTheDocument();
    expect(screen.getByText(/Search inputs changed/)).toBeInTheDocument();
  });

  it.each([
    ["en", "Search games", "This result has unresolved identity or version conflicts and cannot be selected. Choose another verified game result."],
    ["zh-CN", "搜索游戏", "此结果的游戏身份或版本关系存在冲突，暂不可研究。请选择其他已核验的游戏结果。"],
    ["zh-TW", "搜尋遊戲", "此結果的遊戲身分或版本關係存在衝突，暫不可研究。請選擇其他已核驗的遊戲結果。"]
  ] as const)("explains blocked matches without an impossible resolution instruction in %s", async (language, search, explanation) => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(unresolvedData()));
    render(<InterfaceLanguageProvider initialLanguage={language}>
      <GameMatchTechnicalPreviewWorkspace active />
    </InterfaceLanguageProvider>);
    fireEvent.change(document.getElementById("game-match-name")!, { target: { value: "Synthetic Lantern" } });
    fireEvent.click(screen.getByRole("button", { name: search }));
    expect((await screen.findAllByText(explanation)).length).toBeGreaterThan(0);
    expect(screen.queryByText(/Resolve the deterministic/)).not.toBeInTheDocument();
    expect(document.querySelector('[id^="game-match-select-"]')).toBeNull();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
  });

  it("preserves possible, single-source, and unresolved capability truth without report actions", async () => {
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
    const resolveButton = screen.getByRole("button", { name: "Search games" });

    fireEvent.click(resolveButton);
    expect(await screen.findByText("possible match")).toBeInTheDocument();

    fireEvent.click(resolveButton);
    expect(await screen.findByText(
      "The current IGDB profile report exists on the primary Research a game route."
    )).toBeInTheDocument();
    expect(screen.getAllByText("single source")).not.toHaveLength(0);
    const igdbSelect = screen.getByRole("button", { name: "Select Synthetic Lantern" });
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();
    fireEvent.click(igdbSelect);
    expect(screen.getByRole("button", { name: "Generate profile report" }))
      .toBeInTheDocument();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();

    fireEvent.click(resolveButton);
    expect(await screen.findByText(
      "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route."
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

  it("reports a first IGDB-only failure truthfully and permits retry", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(igdbOnlyData()));
    runIgdbGameProfileResearchReportMock
      .mockResolvedValueOnce({
        data: null,
        warnings: [],
        errors: [{ category: "provider_execution", message: "Safe failure.", field: null }]
      })
      .mockResolvedValueOnce({ data: igdbReportData(), warnings: [], errors: [] });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    const generate = screen.getByRole("button", { name: "Generate profile report" });

    fireEvent.click(generate);
    expect(await screen.findByText(
      "The IGDB-only report failed safely. No automatic report was published."
    )).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /automatic research report result/ }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Selected game identity" }))
      .toBeInTheDocument();

    fireEvent.click(generate);
    expect(await screen.findByRole("heading", {
      name: "Synthetic Lantern automatic research report"
    })).toBeInTheDocument();
    expect(runIgdbGameProfileResearchReportMock).toHaveBeenCalledTimes(2);
  });

  it("keeps the primary-route report and safe history warning visible after capture failure", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(igdbOnlyData()));
    const data = igdbReportData();
    data.history_capture = "save_failed";
    runIgdbGameProfileResearchReportMock.mockResolvedValue({
      data,
      warnings: [{
        category: "report_history_capture",
        message: "The report was generated successfully, but it could not be saved to automatic-report history."
      }],
      errors: []
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));

    expect(await screen.findByText(
      "The report was generated successfully, but it could not be saved to automatic-report history."
    )).toBeInTheDocument();
    expect(screen.getByText("Current response available; history save failed"))
      .toBeInTheDocument();
    expect(screen.getByRole("region", { name: /automatic research report result/ }))
      .toBeInTheDocument();
  });

  it("reuses the existing G4 action for an explicit IGDB-only selection", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValue(envelope(igdbOnlyData()));
    const pending = deferred<ApiEnvelope<ReturnType<typeof igdbReportData>>>();
    runIgdbGameProfileResearchReportMock
      .mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce({
        data: null,
        warnings: [],
        errors: [{ category: "provider_execution", message: "Safe failure.", field: null }]
      });
    const createObjectURL = vi.fn()
      .mockReturnValueOnce("blob:igdb-markdown")
      .mockReturnValueOnce("blob:igdb-json");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const downloads: Array<{ filename: string; href: string }> = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(
      function (this: HTMLAnchorElement) {
        downloads.push({ filename: this.download, href: this.href });
      }
    );
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    const select = await screen.findByRole("button", { name: "Select Synthetic Lantern" });
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();

    fireEvent.click(select);
    const generate = screen.getByRole("button", { name: "Generate profile report" });
    fireEvent.click(generate);
    fireEvent.click(generate);
    expect(runIgdbGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbGameProfileResearchReportMock.mock.calls[0]![0]).toEqual({
      provider: "igdb",
      sourceGameId: 101,
      title: "Synthetic Lantern",
      selectionRevision: 1
    });
    expect(runIgdbGameProfileResearchReportMock.mock.calls[0]![1])
      .toBeInstanceOf(AbortSignal);

    pending.resolve({ data: igdbReportData(), warnings: [], errors: [] });
    const resultHeading = await screen.findByRole("heading", {
      name: "Synthetic Lantern automatic research report"
    });
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(screen.getByRole("heading", { name: "Selected IGDB game-profile report" }))
      .toBeInTheDocument();
    for (const tab of ["Report", "Evidence", "Markdown", "JSON"]) {
      expect(screen.getByRole("tab", { name: tab })).toBeInTheDocument();
    }
    fireEvent.click(screen.getByRole("button", {
      name: "Download automatic report Markdown"
    }));
    fireEvent.click(screen.getByRole("button", {
      name: "Download automatic report JSON"
    }));
    expect(downloads).toEqual([
      {
        filename: "synthetic-lantern-igdb-101-automatic-report.md",
        href: "blob:igdb-markdown"
      },
      {
        filename: "synthetic-lantern-igdb-101-automatic-report.json",
        href: "blob:igdb-json"
      }
    ]);
    expect(revokeObjectURL.mock.calls).toEqual([
      ["blob:igdb-markdown"], ["blob:igdb-json"]
    ]);

    fireEvent.click(generate);
    expect(await screen.findByText(
      "The IGDB-only report failed safely. A prior compatible report remains reviewable."
    )).toBeInTheDocument();
    expect(resultHeading).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    expect(screen.queryByRole("heading", {
      name: "Synthetic Lantern automatic research report"
    })).not.toBeInTheDocument();
  });

  it("requires explicit Wikidata-only selection before one report action", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValueOnce(envelope(wikidataOnlyData()));
    runWikidataGameProfileResearchReportMock.mockResolvedValueOnce({
      data: wikidataReportData(), warnings: [], errors: []
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    const select = await screen.findByRole("button", { name: "Select Synthetic Lantern" });
    expect(runWikidataGameProfileResearchReportMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();

    fireEvent.click(select);
    const generate = screen.getByRole("button", { name: "Generate profile report" });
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
      requestedLanguage: "en"
    });
    expect(screen.getByRole("tab", { name: "Report" }))
      .toHaveAttribute("aria-selected", "true");
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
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

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    const generate = screen.getByRole("button", { name: "Generate profile report" });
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
    expect(screen.queryByRole("tab", { name: "Report" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));

    fireEvent.click(generate);
    expect(await screen.findByText(
      "The Wikidata-only report failed safely. A prior compatible report remains reviewable."
    )).toBeInTheDocument();
    expect(resultHeading).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Report" }))
      .toHaveAttribute("aria-selected", "true");
    fireEvent.click(screen.getAllByRole("button", { name: /^Inspect evidence for / })[0]!);
    expect(await screen.findByRole("region", { name: /^Evidence for / })).toBeInTheDocument();
  });

  it("invalidates a Wikidata-only selection after a fresh identity mismatch", async () => {
    resolveGameIdentityMatchesMock.mockResolvedValueOnce(envelope(wikidataOnlyData()));
    runWikidataGameProfileResearchReportMock.mockResolvedValueOnce({
      data: null,
      warnings: [],
      errors: [{ category: "source_identity_mismatch", message: "Safe mismatch.", field: null }]
    });
    render(<GameMatchTechnicalPreviewWorkspace active />);
    enterRequiredInput();

    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));

    expect(await screen.findByText(
      "Fresh source identity no longer matches the selected game. Search and select again."
    )).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Selected game" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Unified game identity matches" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("heading", {
      name: "Synthetic Lantern — Wikidata-only automatic research report"
    })).not.toBeInTheDocument();
    expect(screen.queryByText("Safe mismatch.")).not.toBeInTheDocument();
  });
});

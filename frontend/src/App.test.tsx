import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import App from "./LegacyWorkbenchApp";
import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import { researchReportCatalogueData } from "./test/automaticResearchReportFixture";
import {
  createHistoryListData,
  createIgdbHistoryReadData
} from "./test/automaticReportHistoryFixture";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import type {
  ApiEnvelope,
  ExampleRunData,
  ExamplesData,
  HealthData,
  JsonObject,
  ProjectDecisionContextData,
  ProjectListData,
  ProjectShowData
} from "./types";

vi.mock("./ProgressiveGameIdentityPanel", () => ({
  ProgressiveGameIdentityPanel: ({
    onExploreExamples,
    onOpenAutomaticReport,
    onOpenManualResearch,
    onSelectedAutomaticReportResearchObjectChange,
    selectedAutomaticReportResearchObject
  }: {
    onExploreExamples?: () => void;
    onOpenAutomaticReport?: () => void;
    onOpenManualResearch?: () => void;
    onSelectedAutomaticReportResearchObjectChange?: (
      selected: SelectedAutomaticReportResearchObject | null
    ) => void;
    selectedAutomaticReportResearchObject?: SelectedAutomaticReportResearchObject | null;
  }) => <>
    <button onClick={onExploreExamples} type="button">Explore example analyses</button>
    <button onClick={() => onSelectedAutomaticReportResearchObjectChange?.({
      provider: "igdb",
      sourceGameId: 1942,
      title: "Synthetic Quest",
      selectionRevision: 7
    })} type="button">Confirm mock IGDB report object</button>
    {selectedAutomaticReportResearchObject ? <button
      onClick={onOpenAutomaticReport}
      type="button"
    >Continue to profile report</button> : null}
    <button onClick={() => onSelectedAutomaticReportResearchObjectChange?.(null)}
      type="button">Clear mock report object</button>
    <button onClick={onOpenManualResearch} type="button">Open mock Manual research</button>
  </>
}));

const healthEnvelope: ApiEnvelope<HealthData> = {
  data: {
    status: "ok",
    runtime: "local-only",
    capabilities: [
      "examples_catalogue", "example_run", "custom_preview", "custom_run",
      "research_report_examples_catalogue", "research_report_example_run",
      "research_report_igdb_game_profile_run"
    ]
  },
  warnings: [],
  errors: []
};

const examplesEnvelope: ApiEnvelope<ExamplesData> = {
  data: {
    examples: [
      {
        id: "hades",
        label: "Hades bundled sample",
        description: "Bundled offline sample.",
        service_path: "sample"
      },
      {
        id: "trails-first-chapter",
        label: "Trails in the Sky 1st Chapter offline example pack",
        description: "Checked-in illustrative offline CSV/TXT example pack.",
        service_path: "custom"
      }
    ]
  },
  warnings: [],
  errors: []
};

function structuredResultJson(): JsonObject {
  return {
    schema_version: "3c.3",
    normalized_inputs: {
      game: {
        name: "Project Aurora",
        genre: "Action roguelike",
        platforms: ["PC", "Nintendo Switch"],
        target_market: "North America",
        audience: "Players who value replayability",
        business_question: "Which supplied signals deserve follow-up?",
        source_label: "Analyst-supplied project scope"
      },
      competitors: [
        {
          name: "Rival One",
          genre: "Action roguelike",
          platforms: ["PC"],
          positioning: "Fast repeat runs",
          differentiators: ["Weapon variety"],
          source_label: "Competitor source one",
          source_url: "https://example.com/rival-one",
          source_type: "official page",
          evidence_id: "cmp-111111111111"
        }
      ],
      player_feedback: [
        {
          text: "Combat variety supports another run.",
          source_label: "Feedback one",
          source_url: null,
          source_type: null,
          evidence_id: "fb-222222222222"
        }
      ]
    },
    competitor_summary: {
      overview: "The supplied set emphasizes repeat-run combat.",
      claims: [
        {
          text: "Rival One emphasizes fast repeat runs.",
          evidence_ids: ["cmp-111111111111"]
        }
      ],
      provider: "mock",
      model: "deterministic-mock-v1",
      prompt_version: "mock-competitor-summary-v1"
    },
    player_feedback_themes: [
      {
        title: "Combat variety",
        sentiment: "positive",
        analysis: "The supplied feedback links variety with replay interest.",
        evidence_ids: ["fb-222222222222"],
        classification: "analysis_inference"
      }
    ],
    opportunities_and_risks: [
      {
        kind: "opportunity",
        title: "Validate combat variety",
        analysis: "Combat variety is a supported opportunity signal.",
        evidence_ids: ["fb-222222222222", "cmp-111111111111"],
        classification: "analysis_inference"
      },
      {
        kind: "risk",
        title: "Bounded evidence",
        analysis: "The supplied set is too small for representative claims.",
        evidence_ids: ["cmp-111111111111"],
        classification: "analysis_inference"
      }
    ],
    recommendation_candidates: [
      {
        title: "Research combat variety",
        classification: "analysis/inference",
        recommendation_type: "research_followup_candidate",
        rationale: "The supplied evidence supports further validation.",
        caveat: "This bounded dataset is not representative research.",
        supporting_evidence_ids: ["fb-222222222222", "cmp-111111111111"],
        derived_from: ["Validate combat variety", "Combat variety"]
      }
    ],
    executive_snapshot: {
      classification: "analysis/inference",
      items: [
        {
          label: "Primary opportunity signal",
          item_type: "opportunity_signal",
          summary: "Combat variety is the primary supplied opportunity signal.",
          evidence_ids: ["fb-222222222222", "cmp-111111111111"]
        }
      ],
      coverage_note: "The snapshot cites normalized current-run evidence IDs."
    },
    generated_at: "2026-07-19T00:00:00Z",
    provider_metadata: { provider: "mock" },
    evidence_audit: [],
    source_register: [],
    analysis_trace: {},
    markdown: "# Raw report"
  };
}

const jsonExport: JsonObject = structuredResultJson();

const runData: ExampleRunData = {
  example: examplesEnvelope.data!.examples[0],
  rendered_markdown: "# Hades report\n\nEvidence-backed summary.",
  json_export: jsonExport,
  run_metadata: {
    schema_version: "3c.3",
    generated_at: "2026-07-10T00:00:00Z",
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    provider_mode: "offline"
  },
  analysis_trace: {
    provider: "mock",
    model: "deterministic-mock-v1"
  },
  executive_snapshot: {
    classification: "analysis/inference"
  },
  evidence_audit: [
    {
      item: "summary",
      resolved_evidence_ids: ["cmp-hades"]
    }
  ],
  source_register: [
    {
      source_label: "sample",
      evidence_ids: ["cmp-hades"]
    }
  ]
};

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

function installFetchMock(
  runEnvelope: ApiEnvelope<ExampleRunData> = {
    data: runData,
    warnings: [],
    errors: []
  },
  health: ApiEnvelope<HealthData> = healthEnvelope,
  examples: ApiEnvelope<ExamplesData> = examplesEnvelope
): void {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);

      if (path === "/api/health") {
        return Promise.resolve(jsonResponse(health));
      }

      if (path === "/api/research-report-examples") {
        return Promise.resolve(jsonResponse({
          data: researchReportCatalogueData,
          warnings: [],
          errors: []
        }));
      }

      if (path === "/api/examples") {
        return Promise.resolve(jsonResponse(examples));
      }

      if (path === "/api/game-identities/matches/resolve") {
        const request = JSON.parse(String(init?.body)) as { language?: string };
        const data = createGameIdentityMatchResolveData();
        data.requested_language = request.language ?? "en";
        return Promise.resolve(jsonResponse({
          data,
          warnings: [],
          errors: []
        }));
      }

      if (path === "/api/examples/hades/run") {
        return Promise.resolve(
          jsonResponse(runEnvelope, runEnvelope.data ? 200 : 500)
        );
      }

      if (path === "/api/examples/trails-first-chapter/run") {
        const data = runEnvelope.data ? {
          ...runEnvelope.data,
          example: examplesEnvelope.data!.examples[1],
          rendered_markdown: "# Trails report\n\nEvidence-backed Trails summary."
        } : null;
        return Promise.resolve(
          jsonResponse({ ...runEnvelope, data }, data ? 200 : 500)
        );
      }

      return Promise.resolve(
        jsonResponse(
          {
            data: null,
            warnings: [],
            errors: [
              {
                category: "unknown_example_id",
                message: "Unknown example ID.",
                field: "example_id"
              }
            ]
          },
          404
        )
      );
    })
  );
}

const appProjects: ProjectListData = {
  operation: "project_list",
  projects: [{
    project_id: "project-alpha",
    title: "Project Alpha",
    created_at: "2026-07-12T09:00:00Z",
    updated_at: "2026-07-12T10:00:00Z",
    run_count: 1
  }]
};

function appProjectShow(): ProjectShowData {
  return {
    operation: "project_show",
    project: {
      project_id: "project-alpha",
      title: "Project Alpha",
      created_at: "2026-07-12T09:00:00Z",
      updated_at: "2026-07-12T10:00:00Z",
      context: {
        target_market: "North America",
        platforms: ["PC"],
        genre: "Action",
        audience: "Core players",
        business_question: "What should be reviewed?"
      },
      inputs: [],
      runs: [{
        run_id: "run-alpha",
        created_at: "2026-07-12T10:00:00Z",
        provider_mode: "offline",
        public_json_schema_version: "3c.3",
        provider: "mock",
        model: "deterministic-mock-v1",
        prompt_version: "mock-competitor-summary-v1",
        input_review_metadata: null,
        decision_continuity_available: true
      }]
    }
  };
}

function appDecisionContext(): ProjectDecisionContextData {
  const trace = {
    generated_at: "2026-07-12T10:00:00Z",
    provider: "mock" as const,
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    feedback_analyzer_version: "deterministic-keyword-rules-v1",
    opportunity_risk_analyzer_version: "deterministic-opportunity-risk-rules-v1",
    recommendation_candidate_analyzer_version: "deterministic-recommendation-candidate-rules-v1",
    executive_snapshot_analyzer_version: "deterministic-executive-snapshot-v1"
  };
  return {
    operation: "project_run_decision_context",
    project: { project_id: "project-alpha", title: "Project Alpha" },
    run: appProjectShow().project.runs[0],
    snapshot: {
      snapshot_version: 1,
      snapshot_id: "snapshot-alpha",
      project_id: "project-alpha",
      run_id: "run-alpha",
      projection_kind: "decision_context_v1",
      captured_at: "2026-07-12T10:05:00Z",
      analysis_generated_at: "2026-07-12T10:00:00Z",
      source_public_json_schema_version: "3c.3",
      safe_analysis_trace: trace,
      scope_summary: {
        project_name: "Project Alpha",
        target_market: "North America",
        platforms: ["PC"],
        genre: "Action",
        audience: "Core players",
        business_question: "What should be reviewed?",
        competitor_count: 1,
        feedback_count: 1,
        game_source_label: "Supplied brief"
      },
      opportunities: [{
        item_key: "opportunity:0",
        family: "opportunity",
        original_index: 0,
        title: "Historical app lifecycle item",
        analysis: "Historical app lifecycle analysis",
        evidence_ids: ["cmp-111111111111"]
      }],
      risks: [],
      recommendations: [],
      competitor_evidence: [{
        evidence_id: "cmp-111111111111",
        name: "Historical competitor",
        genre: "Action",
        platforms: ["PC"],
        positioning: "Fast runs",
        differentiators: ["Variety"],
        source_label: "Competitor CSV",
        source_url: "https://example.invalid/competitor",
        source_type: "store page"
      }],
      feedback_evidence: []
    },
    decision: {
      decision_version: 1,
      decision_id: "decision-alpha",
      snapshot_id: "snapshot-alpha",
      revision: 1,
      items: [{
        item_key: "opportunity:0",
        disposition: "advance",
        note: "Historical app lifecycle note"
      }]
    },
    retention: {
      storage_format: "plaintext_json",
      application_layer_encryption: false,
      sensitive_contents: ["analyst_notes", "referenced_normalized_evidence"],
      retained_until: "explicit_project_or_internal_run_deletion",
      automatic_ttl: false,
      backup_or_cloud_sync_outside_application_control: true,
      secure_erase_guaranteed: false,
      raw_upload_files_stored: false,
      full_report_exports_stored: false
    }
  };
}

function installProjectLifecycleFetchMock() {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/health") return Promise.resolve(jsonResponse(healthEnvelope));
    if (path === "/api/examples") return Promise.resolve(jsonResponse(examplesEnvelope));
    if (path === "/api/projects") {
      return Promise.resolve(jsonResponse({ data: appProjects, warnings: [], errors: [] }));
    }
    if (path === "/api/projects/project-alpha") {
      return Promise.resolve(jsonResponse({ data: appProjectShow(), warnings: [], errors: [] }));
    }
    if (path === "/api/projects/project-alpha/runs/run-alpha/decision-context") {
      return Promise.resolve(jsonResponse({ data: appDecisionContext(), warnings: [], errors: [] }));
    }
    return Promise.resolve(jsonResponse({ data: null, warnings: [], errors: [] }, 404));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function installSavedWorkLifecycleFetchMock() {
  const detail = createIgdbHistoryReadData();
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/health") return Promise.resolve(jsonResponse(healthEnvelope));
    if (path === "/api/research-reports/history") {
      return Promise.resolve(jsonResponse({
        data: createHistoryListData([detail]), warnings: [], errors: []
      }));
    }
    if (path === `/api/research-reports/history/${detail.history.report_id}`) {
      return Promise.resolve(jsonResponse({ data: detail, warnings: [], errors: [] }));
    }
    if (path === "/api/projects") {
      return Promise.resolve(jsonResponse({ data: appProjects, warnings: [], errors: [] }));
    }
    return Promise.resolve(jsonResponse({ data: null, warnings: [], errors: [] }, 404));
  });
  vi.stubGlobal("fetch", fetchMock);
  return { detail, fetchMock };
}

async function expectHeadingFocused(name: string, timeout = 5_000): Promise<HTMLElement> {
  await act(async () => { await vi.dynamicImportSettled(); });
  const heading = await screen.findByText(name, { selector: "h2" }, { timeout });
  expect(heading).toHaveAccessibleName(name);
  await waitFor(() => {
    expect(heading).toBeVisible();
    expect(heading).toHaveFocus();
  }, { timeout });
  return heading;
}

async function openAdvancedOverview(): Promise<void> {
  const destinations = screen.getByRole("navigation", { name: "Product destinations" });
  fireEvent.click(within(destinations).getByRole("button", { name: "Advanced tools" }));
  await expectHeadingFocused("Advanced tools");
}

async function openExamples(): Promise<void> {
  await openAdvancedOverview();
  fireEvent.click(screen.getByRole("button", { name: "Open Examples and technical demos" }));
  await expectHeadingFocused("Examples and technical demos");
  fireEvent.click(screen.getByRole("button", { name: "Analysis examples" }));
  expect(await screen.findByText("Hades bundled sample", {}, { timeout: 5_000 }))
    .toBeInTheDocument();
}

async function renderCompletedHadesExample(): Promise<void> {
  installFetchMock();
  render(<App />);
  await openExamples();
  fireEvent.click(
    screen.getByRole("button", { name: /run hades bundled sample/i })
  );
  expect(await screen.findAllByText("Completed")).not.toHaveLength(0);
}

// Focused runs stay well below this limit; the suite budget only absorbs observed
// Windows full-parallel worker and heavy-DOM scheduling delay without changing
// assertions, production behavior, or parallel configuration.
describe("App", { timeout: 15_000 }, () => {
  it("declares the canonical document identity and a safe SVG favicon", () => {
    const indexHtml = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
    const markSvg = readFileSync(resolve(process.cwd(), "public/gmi-mark.svg"), "utf8");

    expect(indexHtml).toContain("<title>GameMarketLens — Evidence-backed game research</title>");
    expect(indexHtml).toContain(
      '<link rel="icon" type="image/svg+xml" href="/gmi-mark.svg" />'
    );
    expect(markSvg).toContain('viewBox="0 0 48 48"');
    expect(markSvg).not.toMatch(/<script\b/i);
    expect(markSvg).not.toMatch(/<foreignObject\b/i);
    expect(markSvg).not.toMatch(/\b(?:href|xlink:href)\s*=/i);
    expect(markSvg).not.toMatch(/<image\b|data:image/i);
    expect(markSvg).not.toMatch(/<text\b/i);
    expect(markSvg).not.toMatch(/<(?:animate|animateMotion|animateTransform|set)\b/i);
  });

  it("keeps secondary feature owners behind explicit static lazy entry modules", () => {
    const appSource = readFileSync(resolve(process.cwd(), "src/LegacyWorkbenchApp.tsx"), "utf8");
    const savedWorkSource = readFileSync(
      resolve(process.cwd(), "src/SavedWorkWorkspace.tsx"),
      "utf8"
    );
    const advancedSource = readFileSync(
      resolve(process.cwd(), "src/AdvancedToolsWorkspace.tsx"),
      "utf8"
    );
    const primarySource = readFileSync(
      resolve(process.cwd(), "src/GameMatchTechnicalPreviewWorkspace.tsx"),
      "utf8"
    );
    const lazyBoundarySource = readFileSync(
      resolve(process.cwd(), "src/LazyWorkspaceBoundary.tsx"),
      "utf8"
    );
    const viteConfigSource = readFileSync(
      resolve(process.cwd(), "vite.config.ts"),
      "utf8"
    );

    expect(appSource).toContain('lazy(() => import("./lazy/SavedWorkEntry"))');
    expect(appSource).toContain('lazy(() => import("./lazy/AdvancedToolsEntry"))');
    expect(appSource).not.toContain('from "./SavedWorkWorkspace"');
    expect(appSource).not.toContain('from "./AdvancedToolsWorkspace"');
    expect(savedWorkSource).toContain('lazy(() => import("./lazy/ProjectRecordsEntry"))');
    expect(savedWorkSource).toContain('lazy(() => import("./lazy/RecentReportsEntry"))');
    expect(savedWorkSource).not.toContain('from "./ProjectRecordsWorkspace"');
    expect(savedWorkSource).not.toContain('from "./RecentReportsWorkspace"');
    expect(savedWorkSource).not.toContain("automaticReportHistoryApi");
    expect(savedWorkSource).not.toContain("automaticReportHistory");
    expect(advancedSource).toContain('import("./lazy/GameIdentityDiagnosticsEntry")');
    expect(advancedSource).toContain('import("./lazy/ManualResearchEntry")');
    expect(advancedSource).toContain('import("./lazy/CustomAnalysisEntry")');
    expect(advancedSource).not.toContain('from "./ManualIntakeWorkspace"');
    expect(advancedSource).not.toContain('from "./CustomAnalysisWorkspace"');
    expect(advancedSource).not.toContain('from "./ExactIgdbCompatibilityWorkspace"');
    expect(primarySource).not.toContain("function GameIdentityDiagnostics");
    expect(appSource).not.toMatch(/from\s+["'][^"']*recent[^"']*["']/i);
    expect(viteConfigSource).not.toContain("manualChunks");
    expect(viteConfigSource).not.toContain("chunkSizeWarningLimit");
    expect(`${lazyBoundarySource}\n${savedWorkSource}\n${advancedSource}`)
      .not.toMatch(/localStorage|sessionStorage|requestIdleCallback|setTimeout|setInterval/);
  });

  it("starts on the primary research route and loads secondary catalogues only from explicit leaves", async () => {
    installFetchMock();
    const getItemSpy = vi.spyOn(Storage.prototype, "getItem");
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
    const replaceStateSpy = vi.spyOn(history, "replaceState");
    const pushStateSpy = vi.spyOn(history, "pushState");

    const { container } = render(<App />);

    expect(await screen.findByText("Backend available")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Game Market Intelligence Agent" }))
      .toBeInTheDocument();
    const header = container.querySelector("header");
    const brandMark = header?.querySelector('img[src="/gmi-mark.svg"]');
    expect(header?.querySelectorAll("img")).toHaveLength(1);
    expect(brandMark).toHaveAttribute("alt", "");
    expect(brandMark).toHaveAttribute("aria-hidden", "true");
    expect(brandMark).toHaveAttribute("width", "48");
    expect(brandMark).toHaveAttribute("height", "48");
    expect(brandMark).toHaveAttribute("tabindex", "-1");
    expect(brandMark?.closest("a, button")).toBeNull();
    expect(screen.getByText(
      "Research one game through a traceable, current-response path."
    )).toBeInTheDocument();
    expect(screen.getByText(
      "Select one game, then generate its supported IGDB, Wikidata, or combined profile. Selections with an exact IGDB member may also bind Steam for a bounded English/Simplified-Chinese player-feedback report."
    )).toBeInTheDocument();
    expect(screen.queryByText(/generate the one-source profile/i))
      .not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Research a game" })).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    expect(screen.queryByText("Hades bundled sample")).not.toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.map(([path]) => String(path)))
      .toEqual(["/api/health"]);
    expect(getItemSpy.mock.calls.filter(([key]) => key === "gmi.manual-intake-draft"))
      .toHaveLength(0);

    const destinationNavigation = screen.getByRole("navigation", { name: "Product destinations" });
    expect(within(destinationNavigation).getAllByRole("button").map((button) => button.textContent))
      .toEqual(["Saved work", "Advanced tools"]);
    const savedWorkButton = within(destinationNavigation).getByRole("button", { name: "Saved work" });
    const startingUrl = location.href;
    const startingHistoryLength = history.length;
    fireEvent.click(savedWorkButton);
    await expectHeadingFocused("Saved work");
    expect(savedWorkButton).toHaveAttribute("aria-current", "page");
    const savedWorkOverview = document.getElementById("saved-work-overview");
    expect(savedWorkOverview).not.toBeNull();
    expect(within(savedWorkOverview!).getAllByRole("article")).toHaveLength(2);
    const recentReportsCard = screen.getByRole("heading", { name: "Recent reports" }).closest("article");
    expect(recentReportsCard).not.toBeNull();
    expect(within(recentReportsCard!).getByText("Available")).toBeInTheDocument();
    expect(within(recentReportsCard!).getByText(/Review up to five eligible automatic reports/))
      .toBeInTheDocument();
    expect(within(recentReportsCard!).getByRole("button", { name: "Open Recent reports" }))
      .toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Custom Analysis records" })).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.map(([path]) => String(path))).toEqual(["/api/health"]);
    expect(vi.mocked(fetch).mock.calls.some(([path]) => String(path).includes("history"))).toBe(false);
    expect(location.href).toBe(startingUrl);
    expect(history.length).toBe(startingHistoryLength);
    expect(setItemSpy).not.toHaveBeenCalled();
    expect(replaceStateSpy).not.toHaveBeenCalled();
    expect(pushStateSpy).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    expect(savedWorkButton).toHaveFocus();

    await openAdvancedOverview();
    expect(screen.getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent)).toEqual([
      "Game identity diagnostics",
      "Exact-ID IGDB compatibility",
      "Manual research",
      "Custom analysis",
      "Examples and technical demos"
    ]);
    expect(screen.getByText(/It does not refine the automatic profile report/)).toBeInTheDocument();
    expect(screen.queryByText("Saved analysis records")).not.toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Open Examples and technical demos" }));
    await expectHeadingFocused("Examples and technical demos");
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Analysis examples" }));
    expect(await screen.findByText("Hades bundled sample", {}, { timeout: 5_000 }))
      .toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/examples"))
      .toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Examples and technical demos" }));
    fireEvent.click(screen.getByRole("button", { name: "Automatic report technical demo" }));
    await expectHeadingFocused("Automatic report technical demo");
    expect(await screen.findByRole("heading", { name: "Synthetic automatic-report foundation" }))
      .toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/research-report-examples"))
      .toHaveLength(1);
    expect(vi.mocked(fetch).mock.calls.some(([path]) => String(path).endsWith("/synthetic-foundation/run")))
      .toBe(false);

    const requestCountBeforeDiagnostics = vi.mocked(fetch).mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Game identity diagnostics" }));
    const diagnosticsHeading = await screen.findByRole("heading", {
      name: "Game identity diagnostics"
    }, { timeout: 5_000 });
    await waitFor(() => expect(diagnosticsHeading).toHaveFocus(), { timeout: 5_000 });
    expect(screen.getByText(/sends no search or report request/))
      .toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCountBeforeDiagnostics);
    fireEvent.click(screen.getByRole("button", { name: "Back to Advanced tools" }));
    expect(await screen.findByRole("button", {
      name: "Open Game identity diagnostics"
    })).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Manual research" }));
    await expectHeadingFocused("Manual research", 15_000);
    expect(getItemSpy.mock.calls.filter(([key]) => key === "gmi.manual-intake-draft"))
      .toHaveLength(1);
    expect(setItemSpy).not.toHaveBeenCalled();
    expect(replaceStateSpy).not.toHaveBeenCalled();
    expect(pushStateSpy).not.toHaveBeenCalled();
    getItemSpy.mockRestore();
    setItemSpy.mockRestore();
    replaceStateSpy.mockRestore();
    pushStateSpy.mockRestore();
  }, 60_000); // Measured 25.64 s after scoped heading/focus queries under full parallel load.

  it("preserves the provider-neutral ordinary selection across Advanced diagnostic round trips", { timeout: 30_000 }, async () => {
    installFetchMock();
    render(<App />);
    await screen.findByText("Backend available");

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Synthetic Lantern" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    const selectMatch = await screen.findByRole("button", {
      name: "Select Synthetic Lantern"
    });
    fireEvent.click(selectMatch);
    const selectedHeading = await screen.findByText("Selected game identity", { selector: "h3" });
    expect(selectedHeading).toHaveAccessibleName("Selected game identity");
    await waitFor(() => expect(selectedHeading).toHaveFocus());

    const requestCount = vi.mocked(fetch).mock.calls.length;
    const destinations = screen.getByRole("navigation", { name: "Product destinations" });
    const savedWorkButton = within(destinations).getByRole("button", { name: "Saved work" });
    fireEvent.click(savedWorkButton);
    await expectHeadingFocused("Saved work");
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    expect(savedWorkButton).toHaveFocus();
    expect(screen.getByRole("heading", { name: "Selected game identity" })).toBeInTheDocument();

    await openAdvancedOverview();
    fireEvent.click(screen.getByRole("button", { name: "Open Game identity diagnostics" }));
    expect(await screen.findByRole("heading", { name: "Current selected identity" }))
      .toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    expect(screen.getByRole("heading", { name: "Selected game identity" })).toBeInTheDocument();
  });

  it("owns request-free Manual research routing and exact heading focus", async () => {
    const replaceStateSpy = vi.spyOn(history, "replaceState");
    const pushStateSpy = vi.spyOn(history, "pushState");
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
    installFetchMock();
    render(<App />);
    await screen.findByText("Backend available");
    const requestCount = vi.mocked(fetch).mock.calls.length;
    const startingUrl = location.href;
    const startingHistoryLength = history.length;

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Synthetic Lantern" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Use entered title for Manual research" }));

    await expectHeadingFocused("Manual research");
    expect(
      screen.getByText("Manual research opened.", { selector: '[role="status"]' }),
    ).toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    expect(location.href).toBe(startingUrl);
    expect(history.length).toBe(startingHistoryLength);
    expect(replaceStateSpy).not.toHaveBeenCalled();
    expect(pushStateSpy).not.toHaveBeenCalled();
    expect(setItemSpy).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    expect(screen.getByRole("button", { name: "Use entered title for Manual research" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Use entered title for Manual research" }));
    expect(screen.getByRole("heading", { name: "Manual research" })).toHaveFocus();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    replaceStateSpy.mockRestore();
    pushStateSpy.mockRestore();
    setItemSpy.mockRestore();
  });

  it("owns one monotonic IGDB plus Steam composite across clear and rebind", async () => {
    installFetchMock();
    render(<App />);
    await screen.findByText("Backend available");
    fireEvent.change(screen.getByLabelText("Game name"), { target: { value: "Synthetic Lantern" } });
    fireEvent.click(screen.getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));

    fireEvent.change(screen.getByLabelText("Steam AppID"), {
      target: { value: "1145360" }
    });
    fireEvent.change(screen.getByLabelText("Expected Steam display title"), {
      target: { value: "Synthetic Quest" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm binding" }));
    fireEvent.click(await screen.findByRole("button", { name: "Generate report" }));
    await screen.findByText("Unknown example ID.");

    const firstCall = vi.mocked(fetch).mock.calls.find(([path]) =>
      String(path) === "/api/research-reports/igdb-steam-store-player-feedback"
    );
    const firstBody = JSON.parse(String(firstCall?.[1]?.body));
    expect(firstBody).toMatchObject({
      igdb_id: 101,
      selected_title: "Synthetic Lantern",
      steam_app_id: 1145360,
      steam_expected_title: "Synthetic Quest"
    });
    expect(firstBody.research_object_revision).toEqual(expect.any(Number));

    fireEvent.click(screen.getByRole("button", { name: "Change binding" }));
    fireEvent.change(screen.getByLabelText("Steam AppID"), {
      target: { value: "1145361" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm binding" }));
    fireEvent.click(await screen.findByRole("button", { name: "Generate report" }));

    const calls = vi.mocked(fetch).mock.calls.filter(([path]) =>
      String(path) === "/api/research-reports/igdb-steam-store-player-feedback"
    );
    expect(calls).toHaveLength(2);
    const secondBody = JSON.parse(String(calls[1][1]?.body));
    expect(secondBody).toMatchObject({
      igdb_id: 101,
      selected_title: "Synthetic Lantern",
      steam_app_id: 1145361,
      steam_expected_title: "Synthetic Quest"
    });
    expect(secondBody.research_object_revision)
      .toBeGreaterThan(firstBody.research_object_revision);
    expect(vi.mocked(fetch).mock.calls.some(([path]) =>
      String(path) === "/api/research-reports/igdb-steam-store-profile"
    )).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Clear game research" }));
    expect(screen.queryByRole("button", { name: "Generate report" }))
      .not.toBeInTheDocument();
  });
  it("renders a safe backend health failure state", async () => {
    installFetchMock(
      { data: runData, warnings: [], errors: [] },
      {
        data: null,
        warnings: [],
        errors: [
          {
            category: "network_error",
            message: "The local backend is unavailable.",
            field: null
          }
        ]
      }
    );

    render(<App />);

    expect(
      await screen.findByText("The local backend is unavailable.")
    ).toBeInTheDocument();
    expect(screen.getByText("Backend unavailable")).toBeInTheDocument();
  });

  it("renders Review by default with all six result tabs and preserves the JSON export", async () => {
    await renderCompletedHadesExample();

    const metadata = screen.getByLabelText("Run metadata");
    expect(within(metadata).getByText("Schema")).toBeInTheDocument();
    expect(within(metadata).getByText("3c.3")).toBeInTheDocument();
    expect(within(metadata).getByText("mock")).toBeInTheDocument();

    const result = screen.getByRole("region", { name: "Hades bundled sample result" });
    const resultView = within(result);
    expect(resultView.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Review", "Markdown", "JSON", "Trace", "Audit", "Sources"
    ]);
    expect(resultView.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(resultView.getByRole("heading", { name: "Executive snapshot" })).toBeInTheDocument();
    const requestCount = vi.mocked(fetch).mock.calls.length;
    const evidenceTrigger = resultView.getAllByRole("button", {
      name: "View evidence cmp-111111111111"
    })[0];
    fireEvent.click(evidenceTrigger);
    const inspector = resultView.getByRole("region", { name: "Evidence detail" });
    expect(within(inspector).getByText("Rival One")).toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    fireEvent.click(within(inspector).getByRole("button", { name: "Close" }));
    expect(evidenceTrigger).toHaveFocus();

    fireEvent.click(resultView.getByRole("tab", { name: "JSON" }));
    expect(resultView.getByText(/"schema_version": "3c.3"/)).toBeInTheDocument();
  });

  it("keeps Example decision triage through ordinary Advanced-tool round trips without requests or export changes", { timeout: 30_000 }, async () => {
    await renderCompletedHadesExample();
    const result = screen.getByRole("region", { name: "Hades bundled sample result" });
    const resultView = within(result);
    const requestCount = vi.mocked(fetch).mock.calls.length;
    fireEvent.click(resultView.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    fireEvent.change(resultView.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "advance" }
    });
    fireEvent.change(resultView.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'), {
      target: { value: "Example triage stays local." }
    });
    expect(resultView.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);

    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Custom analysis" }));
    await act(async () => { await vi.dynamicImportSettled(); });
    expect(await screen.findByRole(
      "heading",
      { name: "Custom analysis" },
      { timeout: 5_000 }
    )).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Examples and technical demos" }));
    fireEvent.click(screen.getByRole("button", { name: "Analysis examples" }));
    const restored = within(await screen.findByRole("region", { name: "Hades bundled sample result" }));
    expect(restored.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(restored.getByLabelText('Disposition for opportunity 1 "Validate combat variety"')).toHaveValue("advance");
    expect(restored.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'))
      .toHaveValue("Example triage stays local.");
    expect(restored.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    fireEvent.click(restored.getByRole("tab", { name: "JSON" }));
    expect(restored.getByRole("tabpanel")).not.toHaveTextContent(/Analyst shortlist|Example triage stays local/);
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
  });

  it("renders successful example trace, audit, and sources", async () => {
    await renderCompletedHadesExample();

    fireEvent.click(screen.getByRole("tab", { name: "Trace" }));
    expect(screen.getByRole("heading", { name: "Analysis Trace" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Executive Snapshot" })).toBeInTheDocument();
    expect(screen.getByText(/"provider": "mock"/)).toBeInTheDocument();
    expect(screen.getByText(/"classification": "analysis\/inference"/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Audit" }));
    expect(screen.getByText(/"resolved_evidence_ids"/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Sources" }));
    expect(screen.getByText(/"source_label": "sample"/)).toBeInTheDocument();
  });

  it("renders warning envelopes from example runs", async () => {
    installFetchMock({
      data: runData,
      warnings: [
        {
          category: "review_note",
          message: "Check citation coverage."
        }
      ],
      errors: []
    });
    render(<App />);
    await openExamples();

    fireEvent.click(
      screen.getByRole("button", { name: /run hades bundled sample/i })
    );

    expect(await screen.findByText("review_note")).toBeInTheDocument();
    expect(screen.getByText("Check citation coverage.")).toBeInTheDocument();
  });

  it("runs the Trails example through the existing flow and defaults to Review", async () => {
    installFetchMock();
    render(<App />);
    await openExamples();
    fireEvent.click(screen.getByRole("button", {
      name: /run trails in the sky 1st chapter offline example pack/i
    }));
    const title = "Trails in the Sky 1st Chapter offline example pack";
    expect(await screen.findByRole("heading", { name: title })).toBeInTheDocument();
    const result = screen.getByRole("region", { name: `${title} result` });
    const resultView = within(result);
    expect(resultView.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(resultView.getByRole("heading", { name: "Executive snapshot" })).toBeInTheDocument();
    expect(resultView.queryByText(/Evidence-backed Trails summary/)).not.toBeInTheDocument();
    const requestCount = vi.mocked(fetch).mock.calls.length;
    fireEvent.click(resultView.getAllByRole("button", {
      name: "View evidence fb-222222222222"
    })[0]);
    const inspector = await resultView.findByRole("region", { name: "Evidence detail" });
    expect(within(inspector).getByText("Combat variety supports another run.")).toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(requestCount);
    fireEvent.click(resultView.getByRole("tab", { name: "Markdown" }));
    expect(resultView.getByText(/Evidence-backed Trails summary/)).toBeInTheDocument();
  });

  it("clears a completed Example result while a rerun is pending and resets success to Review", async () => {
    let runCount = 0;
    let resolveRerun!: (response: Response) => void;
    const rerun = new Promise<Response>((resolve) => { resolveRerun = resolve; });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/health") return Promise.resolve(jsonResponse(healthEnvelope));
      if (path === "/api/examples") return Promise.resolve(jsonResponse(examplesEnvelope));
      if (path === "/api/examples/hades/run") {
        runCount += 1;
        if (runCount === 1) {
          return Promise.resolve(jsonResponse({ data: runData, warnings: [], errors: [] }));
        }
        return rerun;
      }
      return Promise.resolve(jsonResponse({ data: null, warnings: [], errors: [] }, 404));
    }));
    render(<App />);
    await openExamples();
    const runButton = screen.getByRole("button", { name: /run hades bundled sample/i });
    fireEvent.click(runButton);
    const result = await screen.findByRole("region", { name: "Hades bundled sample result" });
    let resultView = within(result);
    expect(resultView.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    fireEvent.click(resultView.getByRole("tab", { name: "Markdown" }));
    expect(resultView.getByText(/Evidence-backed summary/)).toBeInTheDocument();

    fireEvent.click(runButton);
    expect(await screen.findByText("Running example")).toBeInTheDocument();
    expect(screen.queryByText(/Evidence-backed summary/)).not.toBeInTheDocument();
    await act(async () => {
      resolveRerun(jsonResponse({ data: runData, warnings: [], errors: [] }));
    });

    const rerunResult = await screen.findByRole("region", { name: "Hades bundled sample result" });
    resultView = within(rerunResult);
    expect(resultView.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(resultView.queryByText(/Evidence-backed summary/)).not.toBeInTheDocument();
    fireEvent.click(resultView.getByRole("tab", { name: "Markdown" }));
    expect(resultView.getByText(/Evidence-backed summary/)).toBeInTheDocument();
  });

  it("renders failed example envelopes without unsafe details", async () => {
    installFetchMock({
      data: null,
      warnings: [],
      errors: [
        {
          category: "analysis_failed",
          message: "The selected example could not be analyzed.",
          field: "example_id"
        }
      ]
    });
    render(<App />);
    await openExamples();

    fireEvent.click(
      screen.getByRole("button", { name: /run hades bundled sample/i })
    );

    expect(await screen.findAllByText("Failed")).not.toHaveLength(0);
    expect(
      screen.getByText("The selected example could not be analyzed.")
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Traceback");
    expect(document.body.textContent).not.toContain("OPENAI_API_KEY");
  });

  it("loads Custom Analysis records only from Saved work and preserves record state across shell round trips", async () => {
    const fetchMock = installProjectLifecycleFetchMock();
    render(<App />);
    await screen.findByText("Backend available");
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/health"]);
    fireEvent.click(screen.getByRole("button", { name: "Saved work" }));
    expect(await screen.findByRole("heading", { name: "Saved work" }, { timeout: 5_000 }))
      .toHaveFocus();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/projects")).toHaveLength(0);
    const recordsOpener = screen.getByRole("button", { name: "Open Custom Analysis records" });
    fireEvent.click(recordsOpener);
    await act(async () => { await vi.dynamicImportSettled(); });
    expect(await screen.findByRole("heading", { name: "Custom Analysis records" })).toHaveFocus();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/projects")).toHaveLength(1);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-alpha"
    }));
    const firstFind = await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    });
    fireEvent.change(firstFind, { target: { value: "Historical app lifecycle note" } });
    expect(firstFind).toHaveValue("Historical app lifecycle note");

    fireEvent.click(screen.getByRole("button", { name: "Back to Saved work" }));
    expect(recordsOpener).toHaveFocus();
    expect(screen.queryByRole("searchbox", { name: "Find within saved decision context" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    expect(screen.queryByText("Saved analysis records")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Saved work" }));
    fireEvent.click(screen.getByRole("button", { name: "Open Custom Analysis records" }));
    expect(await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    })).toHaveValue("Historical app lifecycle note");
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("/decision-context")))
      .toHaveLength(1);
    expect(fetchMock.mock.calls.some(([path]) => String(path).includes("history"))).toBe(false);
  });

  it("loads Recent reports only after its explicit Saved work leaf action", { timeout: 30_000 }, async () => {
    const { detail, fetchMock } = installSavedWorkLifecycleFetchMock();
    render(<App />);
    await screen.findByText("Backend available");
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/health"]);

    fireEvent.click(screen.getByRole("button", { name: "Saved work" }));
    const savedHeading = await screen.findByRole("heading", { name: "Saved work" });
    await waitFor(() => expect(savedHeading).toHaveFocus());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const recentOpener = screen.getByRole("button", { name: "Open Recent reports" });
    fireEvent.click(recentOpener);
    const recentHeading = await screen.findByRole(
      "heading", { name: "Recent reports" }, { timeout: 5_000 }
    );
    await waitFor(() => expect(recentHeading).toHaveFocus());
    expect(fetchMock.mock.calls.filter(([path]) =>
      String(path) === "/api/research-reports/history")).toHaveLength(1);
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/projects"))
      .toBe(false);

    fireEvent.click(screen.getByRole("button", {
      name: `Open saved report: ${detail.history.research_object.title}`
    }));
    expect(await screen.findByText("Read-only history metadata")).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("history")))
      .toHaveLength(2);
    expect(fetchMock.mock.calls.some(([path]) =>
      /provider|openai|run/.test(String(path)))).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Back to Saved work" }));
    await waitFor(() => expect(recentOpener).toHaveFocus());
    fireEvent.click(screen.getByRole("button", { name: "Open Custom Analysis records" }));
    expect(await screen.findByRole(
      "heading", { name: "Custom Analysis records" }, { timeout: 5_000 }
    )).toHaveFocus();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/projects"))
      .toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("history")))
      .toHaveLength(2);
  });

  it("provides focus-managed Advanced navigation without the old five-peer shell", async () => {
    installFetchMock();
    render(<App />);
    await screen.findByText("Backend available");

    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    const advancedButton = screen.getByRole("button", { name: "Advanced tools" });
    fireEvent.click(advancedButton);
    expect(await screen.findByRole("heading", { name: "Advanced tools" }, { timeout: 5_000 }))
      .toHaveFocus();
    const customOpener = screen.getByRole("button", { name: "Open Custom analysis" });
    fireEvent.click(customOpener);
    expect(await screen.findByRole("heading", { name: "Custom analysis" }, { timeout: 5_000 }))
      .toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "Back to Advanced tools" }));
    expect(customOpener).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    expect(advancedButton).toHaveFocus();
    expect(screen.getByText(
      "Research a game is open. Current workspace state was preserved.",
      { selector: '[role="status"]' }
    )).toBeInTheDocument();
    expect(screen.queryByText(/save current run/i)).not.toBeInTheDocument();

    fireEvent.click(advancedButton);
    const staleOpener = screen.getByRole("button", { name: "Open Custom analysis" });
    fireEvent.click(staleOpener);
    staleOpener.remove();
    fireEvent.click(screen.getByRole("button", { name: "Back to Advanced tools" }));
    expect(screen.getByRole("heading", { name: "Advanced tools" })).toHaveFocus();
  });
});

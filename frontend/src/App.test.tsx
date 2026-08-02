import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import App from "./App";
import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import { researchReportCatalogueData } from "./test/automaticResearchReportFixture";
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
    onSelectedAutomaticReportResearchObjectChange,
    selectedAutomaticReportResearchObject
  }: {
    onExploreExamples?: () => void;
    onOpenAutomaticReport?: () => void;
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
    >Open Automatic Report</button> : null}
    <button onClick={() => onSelectedAutomaticReportResearchObjectChange?.(null)}
      type="button">Clear mock report object</button>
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
    vi.fn((input: RequestInfo | URL) => {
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

async function openExamples(): Promise<void> {
  fireEvent.click(screen.getByRole("tab", { name: "Examples" }));
  expect(await screen.findByText("Hades bundled sample")).toBeInTheDocument();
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
  it("starts in the search-first workspace and lazy-loads examples once", async () => {
    installFetchMock();

    render(<App />);

    expect(await screen.findByText("Backend available")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Game Market Intelligence" }))
      .toBeInTheDocument();
    expect(screen.getByText(
      "Start with a game. Build an evidence-backed brief."
    )).toBeInTheDocument();
    expect(screen.getByText(
      "Confirm the title first. Nothing becomes evidence without review."
    )).toBeInTheDocument();
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((tab) => tab.textContent)).toEqual([
      "Research Workspace", "Automatic Report", "Custom Analysis", "Project Records", "Examples"
    ]);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByText("Hades bundled sample")).not.toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.map(([path]) => String(path)))
      .toEqual(["/api/health"]);

    fireEvent.click(screen.getByRole("tab", { name: "Automatic Report" }));
    expect(await screen.findByRole("heading", { name: "Synthetic automatic-report foundation" })).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/research-report-examples"))
      .toHaveLength(1);
    expect(vi.mocked(fetch).mock.calls.some(([path]) => String(path).endsWith("/synthetic-foundation/run")))
      .toBe(false);
    fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
    fireEvent.click(screen.getByRole("tab", { name: "Automatic Report" }));
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/research-report-examples"))
      .toHaveLength(1);

    fireEvent.click(screen.getByRole("tab", { name: "Research Workspace" }));
    fireEvent.click(screen.getByRole("button", { name: "Explore example analyses" }));
    expect(await screen.findByText("Hades bundled sample")).toBeInTheDocument();
    expect(screen.getByText(
      "examples_catalogue, example_run, custom_preview, custom_run, research_report_examples_catalogue, research_report_example_run, research_report_igdb_game_profile_run"
    )).toBeInTheDocument();
    expect(
      screen.getByText("Trails in the Sky 1st Chapter offline example pack")
    ).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/examples"))
      .toHaveLength(1);
    fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
    fireEvent.click(screen.getByRole("tab", { name: "Examples" }));
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path) === "/api/examples"))
      .toHaveLength(1);
  });

  it("owns the volatile selected IGDB report object across mode round trips", async () => {
    installFetchMock();
    render(<App />);
    await screen.findByText("Backend available");

    fireEvent.click(screen.getByRole("button", {
      name: "Confirm mock IGDB report object"
    }));
    fireEvent.click(screen.getByRole("button", { name: "Open Automatic Report" }));
    expect(screen.getByRole("tab", { name: "Automatic Report" }))
      .toHaveAttribute("aria-selected", "true");
    expect(await screen.findByText("IGDB ID 1942 · selection revision 7"))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
    fireEvent.click(screen.getByRole("tab", { name: "Automatic Report" }));
    expect(screen.getByText("IGDB ID 1942 · selection revision 7"))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Research Workspace" }));
    fireEvent.click(screen.getByRole("button", { name: "Clear mock report object" }));
    fireEvent.click(screen.getByRole("tab", { name: "Automatic Report" }));
    expect(screen.getByText(/No IGDB game is selected/)).toBeInTheDocument();
    expect(screen.queryByText("IGDB ID 1942 · selection revision 7"))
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

  it("keeps Example decision triage through ordinary app mode switches without requests or export changes", async () => {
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

    fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
    expect(screen.getByRole("heading", { name: "Custom analysis" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Examples" }));
    const restored = within(screen.getByRole("region", { name: "Hades bundled sample result" }));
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

  it("clears historical find state after leaving and remounting Project Records", async () => {
    const fetchMock = installProjectLifecycleFetchMock();
    render(<App />);
    await screen.findByText("Backend available");
    fireEvent.click(screen.getByRole("tab", { name: "Project Records" }));
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-alpha"
    }));
    const firstFind = await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    });
    fireEvent.change(firstFind, { target: { value: "Historical app lifecycle note" } });
    expect(firstFind).toHaveValue("Historical app lifecycle note");

    fireEvent.click(screen.getByRole("tab", { name: "Examples" }));
    expect(screen.queryByRole("searchbox", { name: "Find within saved decision context" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Project Records" }));
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-alpha"
    }));
    expect(await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    })).toHaveValue("");
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("/decision-context")))
      .toHaveLength(2);
  });

  it("provides accessible five-mode keyboard navigation without unapproved controls", async () => {
    installFetchMock();

    render(<App />);

    await screen.findByText("Backend available");
    const researchTab = screen.getByRole("tab", { name: "Research Workspace" });
    const reportTab = screen.getByRole("tab", { name: "Automatic Report" });
    const customTab = screen.getByRole("tab", { name: "Custom Analysis" });
    const projectsTab = screen.getByRole("tab", { name: "Project Records" });
    const examplesTab = screen.getByRole("tab", { name: "Examples" });
    expect(researchTab).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(researchTab, { key: "End" });
    expect(examplesTab).toHaveAttribute("aria-selected", "true");
    expect(examplesTab).toHaveFocus();
    fireEvent.keyDown(examplesTab, { key: "ArrowLeft" });
    expect(projectsTab).toHaveAttribute("aria-selected", "true");
    expect(projectsTab).toHaveFocus();
    fireEvent.keyDown(projectsTab, { key: "ArrowLeft" });
    expect(customTab).toHaveAttribute("aria-selected", "true");
    expect(customTab).toHaveFocus();
    fireEvent.keyDown(customTab, { key: "ArrowLeft" });
    expect(reportTab).toHaveAttribute("aria-selected", "true");
    expect(reportTab).toHaveFocus();
    fireEvent.keyDown(reportTab, { key: "Home" });
    expect(researchTab).toHaveAttribute("aria-selected", "true");
    expect(researchTab).toHaveFocus();
    expect(screen.queryByText(/run history/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/snapshot retention/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/save current run/i)).not.toBeInTheDocument();
  });
});

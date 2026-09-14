import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it, vi } from "vitest";
import App from "./LegacyWorkbenchApp";
import { CustomAnalysisWorkspace } from "./CustomAnalysisWorkspace";
import "./styles.css";
import type {
  ApiEnvelope, CustomPreviewData, CustomRunData, ExamplesData, HealthData,
  JsonObject, ManualIntakeFileHandoff, ProjectListData, ProjectShowData
} from "./types";

vi.mock("./ProgressiveGameIdentityPanel", () => ({
  ProgressiveGameIdentityPanel: () => null
}));

const health: ApiEnvelope<HealthData> = {
  data: { status: "ok", runtime: "local-only", capabilities: ["examples_catalogue", "example_run", "custom_preview", "custom_run"] },
  warnings: [], errors: []
};
const examples: ApiEnvelope<ExamplesData> = {
  data: { examples: [{ id: "hades", label: "Hades bundled sample", description: "Offline sample.", service_path: "sample" }] },
  warnings: [], errors: []
};
const previewData: CustomPreviewData = {
  operation: "custom_preview",
  input_review: {
    project_title: "Custom test",
    competitor: {
      display_label: "competitors.csv", input_kind: "CSV", record_count: 2,
      required_columns: { present: ["name", "genre"], missing: [] },
      source_label_coverage: { present_count: 2, total_count: 2 },
      source_metadata: { source_type_column_present: true, source_type_values_present: true, status: "Present" }
    },
    feedback: {
      display_label: "feedback.txt", input_kind: "TXT", record_count: 3,
      source_label_coverage: { present_count: 3, total_count: 3 },
      source_metadata: { columns_recognized: [], values_present: false, status: "Not applicable for TXT input" }
    },
    context: {
      fields: [{ label: "Target market", value: "North America", supplied: true }],
      supplied_fields: ["Target market"], missing_fields: ["Genre", "Audience"]
    }
  },
  metadata: { upload_lifecycle: "request_scoped", analysis_executed: false, provider_called: false, persistence: "none" }
};
function structuredResultJson(): JsonObject {
  return {
    schema_version: "3c.3",
    normalized_inputs: {
      game: {
        name: "Custom test",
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
      model: "mock",
      prompt_version: "v1"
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
    generated_at: "2026-07-11T00:00:00Z",
    provider_metadata: { provider: "mock", model: "mock", prompt_version: "v1", mode: "offline" },
    evidence_audit: [],
    source_register: [],
    analysis_trace: {
      generated_at: "2026-07-11T00:00:00Z", provider: "mock", model: "mock", prompt_version: "v1",
      feedback_analyzer_version: "feedback-v1", opportunity_risk_analyzer_version: "opportunity-risk-v1",
      recommendation_candidate_analyzer_version: "recommendation-v1",
      executive_snapshot_analyzer_version: "executive-snapshot-v1"
    },
    markdown: "# Raw report"
  };
}
const runData: CustomRunData = {
  operation: "custom_run", rendered_markdown: "# Custom completed\n\nSERVER_RETURNED_SENTINEL",
  json_export: structuredResultJson(),
  run_metadata: { schema_version: "3c.3", generated_at: "2026-07-11T00:00:00Z", provider: "mock", model: "mock", prompt_version: "v1", provider_mode: "offline" },
  analysis_trace: {
    generated_at: "2026-07-11T00:00:00Z", provider: "mock", model: "mock", prompt_version: "v1",
    feedback_analyzer_version: "feedback-v1", opportunity_risk_analyzer_version: "opportunity-risk-v1",
    recommendation_candidate_analyzer_version: "recommendation-v1",
    executive_snapshot_analyzer_version: "executive-snapshot-v1"
  }, executive_snapshot: { classification: "analysis/inference" },
  evidence_audit: [], source_register: []
};
const projectList: ProjectListData = {
  operation: "project_list",
  projects: [
    { project_id: "project-alpha", title: "Saved Alpha", created_at: "2026-07-12T09:00:00Z", updated_at: "2026-07-13T10:00:00Z", run_count: 1 },
    { project_id: "project-beta", title: "Saved Beta", created_at: "2026-07-11T09:00:00Z", updated_at: "2026-07-13T11:00:00Z", run_count: 2 }
  ]
};
const savedReview = {
  competitor_input_kind: "CSV" as const, feedback_input_kind: "TXT" as const,
  competitor_record_count: 2, feedback_record_count: 3,
  required_competitor_columns_present: ["name"], required_competitor_columns_missing: [],
  competitor_source_type_status: "not_supplied", competitor_source_label_coverage: { present_count: 2, total_count: 2 },
  feedback_source_metadata_columns_present: [], feedback_source_metadata_status: "not_applicable_for_txt",
  feedback_source_label_coverage: { present_count: 3, total_count: 3 },
  supplied_project_context_fields: ["Target market", "Platforms"], missing_project_context_fields: ["Audience"]
};
function projectShow(projectId = "project-alpha"): ProjectShowData {
  const beta = projectId === "project-beta";
  return { operation: "project_show", project: {
    project_id: projectId, title: beta ? "Saved Beta" : "Saved Alpha",
    created_at: "2026-07-12T09:00:00Z", updated_at: "2026-07-13T10:00:00Z",
    context: beta ? {
      target_market: "Not supplied by custom upload", platforms: ["Not supplied by project persistence service"],
      genre: "JRPG", audience: "Core players", business_question: "What should change?"
    } : {
      target_market: "Europe", platforms: ["PC", "Nintendo Switch"], genre: "Action RPG",
      audience: "Core players", business_question: "What should we build?"
    },
    inputs: [{ reference_id: "not-copied", kind: "competitor_csv", display_label: "Historical CSV", last_known_safe_metadata: { extension: ".csv" } }],
    runs: beta ? [
      { run_id: "beta-older", created_at: "2026-07-12T10:00:00Z", provider_mode: "offline", public_json_schema_version: "3c.3", provider: "mock", model: "mock", prompt_version: "v1", decision_continuity_available: false, input_review_metadata: savedReview },
      { run_id: "beta-newest", created_at: "2026-07-13T10:00:00Z", provider_mode: "offline", public_json_schema_version: "3c.3", provider: "mock", model: "mock", prompt_version: "v1", decision_continuity_available: false, input_review_metadata: null }
    ] : [
      { run_id: "alpha-current", created_at: "2026-07-13T10:00:00Z", provider_mode: "offline", public_json_schema_version: "3c.3", provider: "mock", model: "mock", prompt_version: "v1", decision_continuity_available: false, input_review_metadata: savedReview }
    ]
  }};
}
function response(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}
type FetchHandler = (init: RequestInit) => Promise<Response>;
interface FetchHandlers { preview?: FetchHandler; run?: FetchHandler; save?: FetchHandler; projectAlpha?: FetchHandler }
function installFetch(
  preview: ApiEnvelope<CustomPreviewData> = { data: previewData, warnings: [], errors: [] },
  run: ApiEnvelope<CustomRunData> = { data: runData, warnings: [], errors: [] },
  handlers: FetchHandlers = {}
) {
  const mock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/health") return Promise.resolve(response(health));
    if (path === "/api/examples") return Promise.resolve(response(examples));
    if (path === "/api/custom/preview") {
      return handlers.preview?.(init ?? {}) ?? Promise.resolve(response(preview, preview.data ? 200 : 400));
    }
    if (path === "/api/custom/run") {
      return handlers.run?.(init ?? {}) ?? Promise.resolve(response(run, run.data ? 200 : 500));
    }
    if (path === "/api/projects" && init?.method === "POST") {
      return handlers.save?.(init) ?? Promise.resolve(response({
        data: {
          operation: "project_create",
          project: { project_id: "project-new", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
          created: true, idempotent_replay: false, retention: "metadata_only"
        }, warnings: [], errors: []
      }));
    }
    if (path === "/api/projects") return Promise.resolve(response({ data: projectList, warnings: [], errors: [] }));
    if (path === "/api/projects/project-alpha" && init?.method === "DELETE") return Promise.resolve(response({
      data: { operation: "project_delete", project_id: "project-alpha", deleted: true, deleted_scope: "storage_owned_project_run_and_decision_context_records" },
      warnings: [], errors: []
    }));
    if (path === "/api/projects/project-alpha") return handlers.projectAlpha?.(init ?? {}) ?? Promise.resolve(response({ data: projectShow(), warnings: [], errors: [] }));
    if (path === "/api/projects/project-beta") return Promise.resolve(response({ data: projectShow("project-beta"), warnings: [], errors: [] }));
    return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}
function textButton(label: string | RegExp): HTMLElement {
  return screen.getByText(label, { selector: "button" });
}
function buttonById(id: string): HTMLButtonElement {
  const button = document.getElementById(id);
  if (!(button instanceof HTMLButtonElement)) {
    throw new Error(`Expected button #${id}.`);
  }
  return button;
}
async function tabButton(label: string): Promise<HTMLElement> {
  if (label === "Custom Analysis records") {
    fireEvent.click(buttonById("saved-work-button"));
    await screen.findByRole("heading", { name: "Saved work" }, { timeout: 5_000 });
    return screen.findByRole(
      "button",
      { name: "Open Custom Analysis records" },
      { timeout: 5_000 }
    );
  }
  fireEvent.click(buttonById("advanced-tools-button"));
  await screen.findByRole("heading", { name: "Advanced tools" }, { timeout: 5_000 });
  if (label === "Manual Intake") {
    return screen.findByRole(
      "button",
      { name: "Open Manual research" },
      { timeout: 5_000 }
    );
  }
  if (label === "Custom Analysis") {
    return screen.findByRole(
      "button",
      { name: "Open Custom analysis" },
      { timeout: 5_000 }
    );
  }
  if (label === "Examples") {
    fireEvent.click(await screen.findByRole("button", {
      name: "Open Examples and technical demos"
    }, { timeout: 5_000 }));
    await screen.findByRole(
      "heading",
      { name: "Examples and technical demos" },
      { timeout: 5_000 }
    );
    return screen.findByRole("button", { name: "Analysis examples" }, { timeout: 5_000 });
  }
  throw new Error("Unknown G7 navigation target: " + label);
}
function openManualResearchTools(): void {
  const trigger = document.querySelector<HTMLButtonElement>(
    'button[aria-controls="manual-tools-content manual-tools-continuation"]'
  );
  if (trigger === null) throw new Error("Manual research tools disclosure is unavailable.");
  fireEvent.click(trigger);
}
function chooseManualReviewState(label: string): void {
  fireEvent.mouseDown(screen.getByLabelText(label));
  fireEvent.click(screen.getByRole("option", { name: "Approved for mapping" }));
}
function fillApprovedManualPair(): void {
  fireEvent.change(screen.getByLabelText("Competitor batch"), { target: { value: [
    "Synthetic Rival", "Action roguelike", "PC", "Fast runs", "Route variety",
    "Synthetic source", "https://example.com/rival", "store page"
  ].join("\t") } });
  fireEvent.click(textButton("Create competitor candidates"));
  chooseManualReviewState("Competitor candidate 1 review state");
  fireEvent.change(screen.getByLabelText("Feedback batch"), {
    target: { value: "Synthetic feedback source\tCombat feels responsive and varied." }
  });
  fireEvent.click(textButton("Create feedback candidates"));
  chooseManualReviewState("Feedback candidate 1 review state");
}
async function openCustom() {
  await screen.findByText("Backend available");
  fireEvent.click(await tabButton("Custom Analysis"));
  await screen.findByRole("heading", { name: "Custom analysis" }, { timeout: 5_000 });
}
async function openProject(projectName = "Saved Alpha") {
  await screen.findByText("Backend available");
  fireEvent.click(await tabButton("Custom Analysis records"));
  await act(async () => { await vi.dynamicImportSettled(); });
  const records = await screen.findByRole("region", { name: "Custom Analysis records" });
  fireEvent.click(await within(records).findByRole("button", { name: new RegExp(projectName) }));
  await screen.findByRole("heading", { name: projectName });
}
function files(raw = "BROWSER_RAW_SENTINEL") {
  const competitors = new File([raw], "competitors.csv");
  const feedback = new File([raw], "feedback.txt");
  fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [competitors] } });
  fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [feedback] } });
  return { competitors, feedback };
}

function fillRequired(): void {
  fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
  files();
}
function fillAllFields(): void {
  fillRequired();
  for (const [label, value] of [
    ["Target market", "North America"], ["Platforms", "PC"], ["Genre", "Action"],
    ["Audience", "Core"], ["Business question", "Should we launch?"]
  ]) fireEvent.change(screen.getByLabelText(label), { target: { value } });
}
async function renderCustomDraftWithFiles() {
  const fetchMock = installFetch();
  render(<App />);
  await openCustom();
  fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
  fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "North America" } });
  const selected = files();
  return { fetchMock, selected };
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((onResolve, onReject) => {
    resolve = onResolve; reject = onReject;
  });
  return { promise, resolve, reject };
}
async function expectReviewSelected(): Promise<void> {
  const reviewTab = await screen.findByRole("tab", { name: "Review" });
  expect(reviewTab).toHaveAttribute("aria-selected", "true");
  expect(await screen.findByRole("heading", { name: "Executive snapshot" })).toBeInTheDocument();
}
async function openMarkdownAndFind(sentinel: RegExp): Promise<void> {
  await expectReviewSelected();
  fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
  expect(await screen.findByText(sentinel)).toBeInTheDocument();
}
async function completeCustomRun(): Promise<void> {
  await openCustom(); fillRequired();
  fireEvent.click(textButton("Review inputs"));
  await screen.findByText("Current preview");
  fireEvent.click(textButton("Run analysis"));
  await openMarkdownAndFind(/SERVER_RETURNED_SENTINEL/);
}
async function completeCustomReviewRun(): Promise<void> {
  await openCustom(); fillRequired();
  fireEvent.click(textButton("Review inputs"));
  await screen.findByText("Current preview");
  fireEvent.click(textButton("Run analysis"));
  await expectReviewSelected();
}

function renderDirectCustomWorkspace(): void {
  render(<CustomAnalysisWorkspace
    savedContextHandoff={null}
    manualIntakeHandoff={null}
    onHandoffApplied={vi.fn()}
    onManualIntakeHandoffApplied={vi.fn()}
    onStateDescriptorChange={vi.fn()}
  />);
}

async function completeDirectCustomRun(): Promise<void> {
  fillRequired();
  fireEvent.click(textButton("Review inputs"));
  await screen.findByText("Current preview");
  fireEvent.click(textButton("Run analysis"));
  await expectReviewSelected();
}
// Focused runs stay well below this limit; the suite budget only absorbs observed
// Windows full-parallel worker and heavy-DOM scheduling delay without changing
// assertions, production behavior, or parallel configuration.
describe("Custom Analysis workflow", { timeout: 15_000 }, () => {
  it("preserves draft state across workspace navigation without exposing raw File contents", async () => {
    await renderCustomDraftWithFiles();

    fireEvent.click(buttonById("saved-work-button"));
    await act(async () => { await vi.dynamicImportSettled(); });
    const savedWorkHeading = await screen.findByText("Saved work", { selector: "h2" });
    expect(savedWorkHeading).toHaveAccessibleName("Saved work");
    await waitFor(() => {
      expect(savedWorkHeading).toBeVisible();
      expect(savedWorkHeading).toHaveFocus();
    });
    fireEvent.click(await tabButton("Custom Analysis"));

    expect(screen.getByLabelText("Title")).toHaveValue("Custom test");
    expect(document.body.textContent).not.toContain("BROWSER_RAW_SENTINEL");
  });

  it("applies only setup title and business question from a Manual Intake handoff", async () => {
    const fetchMock = installFetch();
    const onManualIntakeHandoffApplied = vi.fn();
    const onStateDescriptorChange = vi.fn();
    const competitorFile = new File(["synthetic competitor"], "competitors.csv");
    const feedbackFile = new File(["synthetic feedback"], "player_feedback.csv");
    const handoff: ManualIntakeFileHandoff = {
      handoffId: 51,
      competitorFile,
      feedbackFile,
      competitorCount: 3,
      feedbackCount: 4,
      title: "Synthetic Setup",
      businessQuestion: "Compare supplied cohort signals."
    };
    expect(Object.keys(handoff).sort()).toEqual([
      "businessQuestion", "competitorCount", "competitorFile", "feedbackCount",
      "feedbackFile", "handoffId", "title"
    ]);
    const view = render(<CustomAnalysisWorkspace
      savedContextHandoff={null}
      manualIntakeHandoff={null}
      onHandoffApplied={vi.fn()}
      onManualIntakeHandoffApplied={onManualIntakeHandoffApplied}
      onStateDescriptorChange={onStateDescriptorChange}
    />);
    fillAllFields();
    view.rerender(<CustomAnalysisWorkspace
      savedContextHandoff={null}
      manualIntakeHandoff={handoff}
      onHandoffApplied={vi.fn()}
      onManualIntakeHandoffApplied={onManualIntakeHandoffApplied}
      onStateDescriptorChange={onStateDescriptorChange}
    />);

    await waitFor(() => expect(onManualIntakeHandoffApplied).toHaveBeenCalledWith(51));
    expect(screen.getByLabelText("Title")).toHaveValue("Synthetic Setup");
    expect(screen.getByLabelText("Business question"))
      .toHaveValue("Compare supplied cohort signals.");
    for (const label of ["Target market", "Platforms", "Genre", "Audience"]) {
      expect(screen.getByLabelText(label)).toHaveValue("");
    }
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
    expect(screen.getByText(/3 competitor and 4 feedback mappings/)).toBeInTheDocument();
    expect(screen.getByText(/copied title and research objective are user-supplied scope/i))
      .toHaveTextContent("not evidence or external verification");

    fireEvent.click(textButton("Review inputs"));
    await screen.findByText("Current preview");
    const previewCall = fetchMock.mock.calls.find(([path]) => String(path) === "/api/custom/preview");
    const form = previewCall?.[1]?.body as FormData;
    expect([...form.keys()]).toEqual([
      "title", "competitors", "feedback", "business_question"
    ]);
    expect(form.get("competitors")).toBe(competitorFile);
    expect(form.get("feedback")).toBe(feedbackFile);
    fireEvent.change(screen.getByLabelText("Business question"), {
      target: { value: "Changed objective" }
    });
    expect(screen.getByText("Inputs changed — review again")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
  });

  it("keeps custom form controls shrinkable within the bounded grid track", async () => {

    installFetch();
    render(<App />);
    await openCustom();

    const formGrid = document.querySelector<HTMLElement>(".form-grid");
    expect(formGrid).not.toBeNull();
    expect(getComputedStyle(formGrid!).gridTemplateColumns).toBe("minmax(0, 1fr)");

    for (const selector of [".field-group", ".file-field"]) {
      const element = document.querySelector<HTMLElement>(selector);
      expect(element).not.toBeNull();
      expect(getComputedStyle(element!).minWidth).toMatch(/^0(?:px)?$/);
    }

    const fileInput = screen.getByLabelText("Competitor CSV");
    const fileInputStyle = getComputedStyle(fileInput);
    expect(fileInputStyle.boxSizing).toBe("border-box");
    expect(fileInputStyle.maxWidth).toBe("100%");
    expect(fileInputStyle.minWidth).toMatch(/^0(?:px)?$/);
    expect(fileInputStyle.width).toBe("100%");

    files();
    const summaryText = document.querySelector<HTMLElement>(".file-summary > span");
    expect(summaryText).not.toBeNull();
    expect(getComputedStyle(summaryText!).overflowWrap).toBe("anywhere");
  });

  it("sends only declared preview FormData with exact Files", async () => {
    const { fetchMock, selected } = await renderCustomDraftWithFiles();

    fireEvent.click(textButton("Review inputs"));
    expect(await screen.findByText("Current preview")).toBeInTheDocument();
    expect(screen.getByText(/factual input recognition only/i)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([path]) => String(path) === "/api/custom/preview");
    const init = call?.[1] as RequestInit; const form = init.body as FormData;
    expect([...form.keys()]).toEqual(["title", "competitors", "feedback", "target_market"]);
    expect(form.get("competitors")).toBe(selected.competitors);
    expect(form.get("feedback")).toBe(selected.feedback);
    expect(new Headers(init.headers).has("Content-Type")).toBe(false);
  });
  it("keeps an edit then revert stale until a new review", async () => {
    installFetch(); render(<App />); await openCustom();
    const title = screen.getByLabelText("Title");
    fireEvent.change(title, { target: { value: "Custom test" } }); files();
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.change(title, { target: { value: "Changed" } });
    fireEvent.change(title, { target: { value: "Custom test" } });
    expect(screen.getByText("Inputs changed — review again")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
    fireEvent.click(textButton("Review inputs again")); await screen.findByText("Current preview");
    expect(textButton("Run analysis")).toBeEnabled();
  });

  it("preserves completed decision triage during input edits and clears it on reset", async () => {
    installFetch();
    render(<CustomAnalysisWorkspace
      savedContextHandoff={null}
      manualIntakeHandoff={null}
      onHandoffApplied={vi.fn()}
      onManualIntakeHandoffApplied={vi.fn()}
      onStateDescriptorChange={vi.fn()}
    />);
    fillRequired();
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.click(textButton("Run analysis")); await expectReviewSelected();
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    fireEvent.change(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "hold" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'), {
      target: { value: "Keep through ordinary input edits." }
    });
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    const briefAction = screen.getByRole("button", { name: "Download analyst decision brief" });
    await waitFor(() => expect(briefAction).toBeEnabled());
    const title = screen.getByLabelText("Title");
    fireEvent.change(title, { target: { value: "New draft" } });
    expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument();
    expect(briefAction).toBeEnabled();
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"')).toHaveValue("hold");
    expect(screen.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'))
      .toHaveValue("Keep through ordinary input edits.");
    fireEvent.click(textButton("Start new analysis"));
    expect(title).toHaveValue("");
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Analyst shortlist" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Download analyst decision brief" })).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("Keep through ordinary input edits.")).not.toBeInTheDocument();
    expect(screen.queryByText("SERVER_RETURNED_SENTINEL")).not.toBeInTheDocument();
  });

  it("retains the completed Markdown tab while a rerun is pending and resets a second success to Review", async () => {
    const pending = deferred<Response>();
    let runCalls = 0;
    const secondRun: CustomRunData = {
      ...runData,
      rendered_markdown: "# Custom completed again\n\nSECOND_RUN_SENTINEL"
    };
    installFetch(undefined, undefined, { run: async () => {
      runCalls += 1;
      return runCalls === 1
        ? response({ data: runData, warnings: [], errors: [] })
        : pending.promise;
    }});
    render(<App />);
    await completeCustomRun();

    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    expect(await screen.findByText("Preview: current. Run: running.")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Markdown" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();

    await act(async () => {
      pending.resolve(response({ data: secondRun, warnings: [], errors: [] }));
    });
    await expectReviewSelected();
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL|SECOND_RUN_SENTINEL/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
    expect(await screen.findByText(/SECOND_RUN_SENTINEL/)).toBeInTheDocument();
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL/)).not.toBeInTheDocument();
  });

  it("keeps decision triage during a pending rerun and clears it for the next completed response", async () => {
    const pending = deferred<Response>();
    let runCalls = 0;
    const secondRun: CustomRunData = {
      ...runData,
      rendered_markdown: "# Custom completed again\n\nSECOND_INSPECTOR_RUN",
      json_export: structuredResultJson()
    };
    installFetch(undefined, undefined, { run: async () => {
      runCalls += 1;
      return runCalls === 1
        ? response({ data: runData, warnings: [], errors: [] })
        : pending.promise;
    }});
    render(<CustomAnalysisWorkspace
      savedContextHandoff={null}
      manualIntakeHandoff={null}
      onHandoffApplied={vi.fn()}
      onManualIntakeHandoffApplied={vi.fn()}
      onStateDescriptorChange={vi.fn()}
    />);
    fillRequired();
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.click(textButton("Run analysis")); await expectReviewSelected();
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    fireEvent.change(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "advance" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'), {
      target: { value: "Keep only until the next success." }
    });
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    const briefAction = screen.getByRole("button", { name: "Download analyst decision brief" });
    await waitFor(() => expect(briefAction).toBeEnabled());

    fireEvent.click(textButton("Run analysis"));
    expect(await screen.findByText("Preview: current. Run: running.")).toBeInTheDocument();
    expect(briefAction).toBeEnabled();
    expect(screen.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"')).toHaveValue("advance");
    expect(screen.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'))
      .toHaveValue("Keep only until the next success.");
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    await act(async () => {
      pending.resolve(response({ data: secondRun, warnings: [], errors: [] }));
    });
    await expectReviewSelected();
    await waitFor(() => expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument());
    await waitFor(() => expect(within(screen.getByRole("region", { name: "Analyst shortlist" }))
      .getByText("0 selected, 0 assessed, 0 not assessed")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByRole("button", {
      name: "Download analyst decision brief"
    })).toBeDisabled());
    expect(screen.queryByDisplayValue("Keep only until the next success.")).not.toBeInTheDocument();
    for (const button of screen.getAllByRole("button", { name: /View evidence/ })) {
      expect(button).toHaveAttribute("aria-expanded", "false");
    }
  });

  it("blocks destructive races and saved-context replacement while a metadata save is pending", { timeout: 25_000 }, async () => {
    const pending = deferred<Response>(); const bodies: string[] = [];
    installFetch(undefined, undefined, { save: async (init) => {
      bodies.push(String(init.body)); return pending.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.click(textButton("Run analysis")); await expectReviewSelected();

    const saveButton = textButton("Save metadata record");
    fireEvent.click(saveButton); fireEvent.click(saveButton);
    expect(await screen.findByText("Metadata save in progress. Editing, reset, and saved-context replacement are temporarily unavailable.")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toBeDisabled();
    expect(textButton("Start new analysis")).toBeDisabled();
    expect(textButton("Download Markdown")).toBeEnabled();
    expect(bodies).toHaveLength(1);

    await openProject();
    const handoffButton = textButton("Use context in Custom Analysis");
    expect(handoffButton).toBeDisabled();
    expect(screen.getByText(/Finish the in-progress metadata save/)).toBeInTheDocument();

    await act(async () => { pending.resolve(response({
      data: {
        operation: "project_create",
        project: { project_id: "project-new", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
        created: true, idempotent_replay: false, retention: "metadata_only"
      }, warnings: [], errors: []
    })); });
    await waitFor(() => expect(handoffButton).toBeEnabled());
  });

  it("saves one frozen metadata payload without including current decision triage", async () => {
    const pending = deferred<Response>(); const bodies: string[] = [];
    installFetch(undefined, undefined, { save: async (init) => {
      bodies.push(String(init.body)); return pending.promise;
    }});
    render(<CustomAnalysisWorkspace
      savedContextHandoff={null}
      manualIntakeHandoff={null}
      onHandoffApplied={vi.fn()}
      onManualIntakeHandoffApplied={vi.fn()}
      onStateDescriptorChange={vi.fn()}
    />);
    fillRequired();
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.click(textButton("Run analysis")); await expectReviewSelected();
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    }));
    fireEvent.change(screen.getByLabelText('Disposition for recommendation candidate 1 "Research combat variety"'), {
      target: { value: "no_current_follow_up" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for recommendation candidate 1 "Research combat variety" (optional)'), {
      target: { value: "Metadata-excluded triage." }
    });
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Later draft title" } });
    expect(screen.getByText(/display-safe input labels, input-review facts/)).toBeInTheDocument();

    const saveButton = textButton("Save metadata record");
    fireEvent.click(saveButton); fireEvent.click(saveButton);
    expect(screen.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(await screen.findByText("Metadata save in progress. Editing, reset, and saved-context replacement are temporarily unavailable.")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toBeDisabled();
    expect(textButton("Start new analysis")).toBeDisabled();
    expect(textButton("Download Markdown")).toBeEnabled();
    expect(bodies).toHaveLength(1);
    expect(screen.getByRole("checkbox", {
      name: 'Remove recommendation candidate 1 "Research combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(screen.getByLabelText('Disposition for recommendation candidate 1 "Research combat variety"'))
      .toHaveValue("no_current_follow_up");
    expect(screen.getByLabelText('Analyst note for recommendation candidate 1 "Research combat variety" (optional)'))
      .toHaveValue("Metadata-excluded triage.");
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    await act(async () => { pending.resolve(response({
      data: {
        operation: "project_create",
        project: { project_id: "project-new", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
        created: true, idempotent_replay: false, retention: "metadata_only"
      }, warnings: [], errors: []
    })); });
    expect(await screen.findByText(/Project ID:/)).toHaveTextContent("project-new");
    expect(screen.getByText("Files not retained.")).toBeInTheDocument();
    expect(screen.getByText("Generated outputs not retained.")).toBeInTheDocument();
    expect(screen.getByText("Refresh Project Records to inspect this record.")).toBeInTheDocument();
    expect(textButton("Metadata saved")).toBeDisabled();
    expect(screen.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", {
      name: 'Remove recommendation candidate 1 "Research combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(screen.getByLabelText('Disposition for recommendation candidate 1 "Research combat variety"'))
      .toHaveValue("no_current_follow_up");
    expect(screen.getByLabelText('Analyst note for recommendation candidate 1 "Research combat variety" (optional)'))
      .toHaveValue("Metadata-excluded triage.");
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(textButton("Download JSON")).toBeEnabled();
    fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
    expect(screen.getByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();

    const body = JSON.parse(bodies[0]) as Record<string, unknown>;
    expect(Object.keys(body)).toEqual([
      "capture_id", "title", "context", "competitor_display_label", "feedback_display_label",
      "feedback_kind", "input_review_metadata", "run_metadata"
    ]);
    expect(body.title).toBe("Custom test");
    expect(screen.getByLabelText("Title")).toHaveValue("Later draft title");
    expect(String(body.capture_id)).toMatch(/^[0-9a-f-]{36}$/i);
    const serialized = JSON.stringify(body);
    expect(serialized).not.toMatch(/SERVER_RETURNED_SENTINEL|BROWSER_RAW_SENTINEL|rendered_markdown|json_export|shortlist|Metadata-excluded triage|disposition|analyst_note/i);
    fireEvent.click(textButton("Metadata saved"));
    expect(bodies).toHaveLength(1);
  });

  it("keeps the completed run after a safe save failure and retries the same capture", async () => {
    const bodies: string[] = []; let calls = 0;
    installFetch(undefined, undefined, { save: async (init) => {
      bodies.push(String(init.body)); calls += 1;
      if (calls === 1) return response({
        data: null, warnings: [], errors: [{ category: "project_capture_conflict", message: "This completed-run capture conflicts with saved metadata.", field: "capture_id" }]
      }, 409);
      return response({
        data: {
          operation: "project_create",
          project: { project_id: "project-retry", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
          created: false, idempotent_replay: true, retention: "metadata_only"
        }, warnings: [], errors: []
      });
    }});
    render(<App />); await completeCustomRun();
    fireEvent.click(screen.getByRole("tab", { name: "Review" }));
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence fb-222222222222" })[0]);
    fireEvent.click(textButton("Save metadata record"));
    expect(await screen.findByText("This completed-run capture conflicts with saved metadata.")).toBeInTheDocument();
    expect(screen.getByText(/completed result and downloads remain available/)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(textButton("Download Markdown")).toBeEnabled();
    expect(screen.getByLabelText("Title")).toBeEnabled();
    fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
    expect(screen.getByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();
    fireEvent.click(textButton("Retry metadata save"));
    expect(await screen.findByText(/project-retry/)).toBeInTheDocument();
    expect(bodies).toHaveLength(2);
    expect(bodies[1]).toBe(bodies[0]);
  });

  it("keeps inconsistent completed metadata unsavable and recovers with a later valid run", async () => {
    let runCalls = 0;
    const inconsistentRun: CustomRunData = {
      ...runData,
      rendered_markdown: "# Custom completed\n\nINCONSISTENT_RUN_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Custom completed\n\nINCONSISTENT_RUN_SENTINEL" },
      run_metadata: { ...runData.run_metadata, provider: "openai", provider_mode: "offline" },
      analysis_trace: { ...runData.analysis_trace, provider: "openai" }
    };
    const recoveredAt = "2026-07-12T00:00:00Z";
    const recoveredRun: CustomRunData = {
      ...runData,
      rendered_markdown: "# Custom completed\n\nRECOVERED_RUN_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Custom completed\n\nRECOVERED_RUN_SENTINEL" },
      run_metadata: { ...runData.run_metadata, generated_at: recoveredAt },
      analysis_trace: { ...runData.analysis_trace, generated_at: recoveredAt }
    };
    const fetchMock = installFetch(undefined, undefined, {
      run: async () => {
        runCalls += 1;
        return response({ data: runCalls === 1 ? inconsistentRun : recoveredRun, warnings: [], errors: [] });
      }
    });
    renderDirectCustomWorkspace();
    await completeDirectCustomRun();

    await openMarkdownAndFind(/INCONSISTENT_RUN_SENTINEL/);
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeEnabled();
    expect(screen.getByText(
      "Metadata cannot be saved because the completed run returned inconsistent safe metadata. The completed result and downloads remain available."
    )).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Metadata unavailable" })).toBeDisabled();
    expect(fetchMock.mock.calls.filter(([path, init]) =>
      String(path) === "/api/projects" && init?.method === "POST"
    )).toHaveLength(0);

    fireEvent.click(screen.getByRole("button", { name: "Review inputs again" }));
    await waitFor(() => expect(fetchMock.mock.calls.filter(([path]) =>
      String(path) === "/api/custom/preview"
    )).toHaveLength(2));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run analysis" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));

    await openMarkdownAndFind(/RECOVERED_RUN_SENTINEL/);
    expect(screen.queryByText(/INCONSISTENT_RUN_SENTINEL/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save metadata record" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Save metadata record" }));
    expect(await screen.findByText(/Project ID:/)).toHaveTextContent("project-new");

    const saveCalls = fetchMock.mock.calls.filter(([path, init]) =>
      String(path) === "/api/projects" && init?.method === "POST"
    );
    expect(saveCalls).toHaveLength(1);
    expect(runCalls).toBe(2);
    const saved = JSON.parse(String(saveCalls[0][1]?.body)) as {
      run_metadata: { provider_mode: string; safe_analysis_trace: { provider: string; generated_at: string } };
    };
    expect(saved.run_metadata.provider_mode).toBe("offline");
    expect(saved.run_metadata.safe_analysis_trace).toEqual(
      expect.objectContaining({ provider: "mock", generated_at: recoveredAt })
    );
    expect(screen.getByText(/RECOVERED_RUN_SENTINEL/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeEnabled();
  });

  it("does not offer metadata save before a successful Custom run or for Examples", async () => {
    installFetch(); render(<App />);
    expect(screen.queryByRole("button", { name: "Save metadata record" })).not.toBeInTheDocument();
    await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Current preview");
    expect(screen.queryByRole("button", { name: "Save metadata record" })).not.toBeInTheDocument();
  });

  it("aborts an unmounted metadata save and ignores its late completion", async () => {
    const pending = deferred<Response>(); let saveSignal: AbortSignal | null = null;
    installFetch(undefined, undefined, { save: async (init) => {
      saveSignal = init.signal ?? null; return pending.promise;
    }});
    const view = render(<App />); await completeCustomRun();
    fireEvent.click(screen.getByRole("button", { name: "Save metadata record" }));
    await screen.findByText(/Metadata save in progress/);
    view.unmount();
    expect(saveSignal).not.toBeNull(); expect(saveSignal!.aborted).toBe(true);
    await act(async () => { pending.resolve(response({
      data: {
        operation: "project_create",
        project: { project_id: "project-late", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
        created: true, idempotent_replay: false, retention: "metadata_only"
      }, warnings: [], errors: []
    })); });
  });

  it("supports feedback CSV field errors and metadata-only local limits", async () => {
    installFetch({ data: null, warnings: [], errors: [{ category: "input_validation", message: "Feedback structure is invalid.", field: "feedback" }] });
    render(<App />); await openCustom();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
    fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "x".repeat(501) } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File([], "empty.csv")] } });
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [new File(["x"], "feedback.csv")] } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(screen.getByText("501/500")).toHaveClass("over");
    expect(screen.getByText("Use 500 characters or fewer.")).toBeInTheDocument();
    expect(screen.getByText("The selected file is empty.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "North America" } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File(["x"], "competitors.csv")] } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    const fieldAlert = await screen.findByRole("alert");
    expect(fieldAlert).toHaveTextContent("Feedback structure is invalid.");
    expect(screen.getByText("input_validation")).toBeInTheDocument();
  });
  it("shows missing required metadata errors without creating a preview request", async () => {
    const fetchMock = installFetch(); render(<App />); await openCustom();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    const title = screen.getByRole("textbox", { name: "Title" });
    const titleError = screen.getByText("Title is required.");
    expect(titleError).toBeInTheDocument();
    expect(title).toHaveAttribute("aria-invalid", "true");
    expect(title).toHaveAccessibleDescription("Title is required.");
    expect(screen.getByText("Choose a competitor CSV.")).toBeInTheDocument();
    expect(screen.getByText("Choose a feedback TXT or CSV.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/custom/preview")).toBe(false);
  });

  const staleEdits: Array<[string, () => void]> = [
    ["title", () => fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Changed" } })],
    ["target_market", () => fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "Europe" } })],
    ["platforms", () => fireEvent.change(screen.getByLabelText("Platforms"), { target: { value: "Switch" } })],
    ["genre", () => fireEvent.change(screen.getByLabelText("Genre"), { target: { value: "RPG" } })],
    ["audience", () => fireEvent.change(screen.getByLabelText("Audience"), { target: { value: "Broad" } })],
    ["business_question", () => fireEvent.change(screen.getByLabelText("Business question"), { target: { value: "How?" } })],
    ["competitor replacement", () => fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File(["new"], "replacement.csv")] } })],
    ["feedback replacement", () => fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [new File(["new"], "replacement.txt")] } })],
    ["competitor removal", () => fireEvent.click(screen.getByRole("button", { name: "Remove competitor file" }))],
    ["feedback removal", () => fireEvent.click(screen.getByRole("button", { name: "Remove feedback file" }))]
  ];

  it.each(staleEdits)("invalidates the current preview after %s", async (_name, mutate) => {
    installFetch(); render(<App />); await openCustom(); fillAllFields();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Current preview");
    mutate();
    expect(screen.getByText("Inputs changed — review again")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a replaced preview and restores readiness only from the newer preview", async () => {
    const first = deferred<Response>();
    const second = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { preview: async () => {
      calls += 1; return calls === 1 ? first.promise : second.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Newer title" } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await act(async () => { second.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(await screen.findByText("Current preview")).toBeInTheDocument();
    await act(async () => { first.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(screen.getByText("Current preview")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeEnabled();
  });

  it("ignores a late preview after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a late preview backend error envelope after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({
      data: null,
      warnings: [{ category: "stale_preview_warning", message: "Old preview warning." }],
      errors: [
        { category: "input_validation", message: "Old preview title error.", field: "title" },
        { category: "preview_failed", message: "Old preview operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old preview|stale_preview_warning|preview_failed/)).not.toBeInTheDocument();
    expect(screen.queryByText(/network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a late ordinary preview exception after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.reject(new Error("Old preview network failure.")); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old preview|network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("cancels a pending review without surfacing its intentional abort", async () => {
    const pending = deferred<Response>();
    let signal: AbortSignal | undefined;
    installFetch(undefined, undefined, { preview: async (init) => {
      signal = init.signal as AbortSignal; return pending.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel review" }));
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.reject(new DOMException("cancelled", "AbortError")); });
    expect(screen.queryByText(/network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Custom test");
    expect(screen.getByText(/competitors\.csv —/)).toBeInTheDocument();
    expect(screen.getByText(/feedback\.txt —/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Review inputs" })).toBeEnabled();
  });

  it("keeps run B active when run A abort arrives late and prevents double submit", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    const fetchMock = installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.reject(new DOMException("cancelled", "AbortError")); });
    const running = screen.getByRole("button", { name: "Running…" });
    expect(running).toBeDisabled();
    fireEvent.click(running);
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/run")).toHaveLength(2);
    await act(async () => { runB.resolve(response({ data: runData, warnings: [], errors: [] })); });
    await openMarkdownAndFind(/SERVER_RETURNED_SENTINEL/);
  });

  it("keeps run B authoritative when run A succeeds late", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    const staleA = {
      ...runData,
      rendered_markdown: "# Stale A\n\nRUN_A_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Stale A\n\nRUN_A_SENTINEL" }
    };
    const currentB = {
      ...runData,
      rendered_markdown: "# Current B\n\nRUN_B_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Current B\n\nRUN_B_SENTINEL" }
    };
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.resolve(response({
      data: staleA,
      warnings: [{ category: "stale_run_warning", message: "Old run warning." }],
      errors: []
    })); });
    expect(screen.queryByText(/RUN_A_SENTINEL|Old run warning|stale_run_warning/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    expect(screen.getByLabelText("Title")).toBeDisabled();
    await act(async () => { runB.resolve(response({ data: currentB, warnings: [], errors: [] })); });
    await openMarkdownAndFind(/RUN_B_SENTINEL/);
    expect(screen.queryByText(/RUN_A_SENTINEL|Old run warning/)).not.toBeInTheDocument();
  });

  it("keeps run B authoritative when run A returns a backend error late", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    const currentB = {
      ...runData,
      rendered_markdown: "# Current B\n\nRUN_B_ERROR_CASE_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Current B\n\nRUN_B_ERROR_CASE_SENTINEL" }
    };
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.resolve(response({
      data: null,
      warnings: [{ category: "stale_run_warning", message: "Old run warning." }],
      errors: [
        { category: "input_validation", message: "Old run title error.", field: "title" },
        { category: "run_failed", message: "Old run operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.queryByText(/Old run|stale_run_warning|run_failed/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    expect(screen.getByText("Preview: current. Run: running.")).toBeInTheDocument();
    await act(async () => { runB.resolve(response({ data: currentB, warnings: [], errors: [] })); });
    await openMarkdownAndFind(/RUN_B_ERROR_CASE_SENTINEL/);
    expect(screen.queryByText(/Old run title error|Old run operation error/)).not.toBeInTheDocument();
  });

  it.each(["success", "error"])("ignores late run %s after reset", async (outcome) => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { run: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => {
      if (outcome === "success") pending.resolve(response({ data: runData, warnings: [], errors: [] }));
      else pending.reject(new Error("raw path C:\\secret"));
    });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL/)).not.toBeInTheDocument();
    expect(screen.queryByText(/network_error|C:\\secret/)).not.toBeInTheDocument();
  });

  it("ignores a late run backend error envelope after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { run: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({
      data: null,
      warnings: [{ category: "stale_run_warning", message: "Old reset run warning." }],
      errors: [
        { category: "input_validation", message: "Old reset title error.", field: "title" },
        { category: "run_failed", message: "Old reset operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old reset|stale_run_warning|run_failed/)).not.toBeInTheDocument();
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL|Current preview/)).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it.each(["preview", "run"])("aborts pending %s on unmount without rendering an error", async (kind) => {
    const pending = deferred<Response>();
    let signal: AbortSignal | undefined;
    const handler: FetchHandler = async (init) => {
      signal = init.signal as AbortSignal; return pending.promise;
    };
    installFetch(undefined, undefined, kind === "preview" ? { preview: handler } : { run: handler });
    const view = render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    if (kind === "run") {
      await screen.findByText("Current preview");
      fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    }
    view.unmount();
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.reject(new DOMException("cancelled", "AbortError")); });
    expect(document.body).toHaveTextContent("");
  });

  it("clears old preview field errors when the file changes", async () => {
    installFetch({ data: null, warnings: [], errors: [
      { category: "input_validation", message: "Old feedback error.", field: "feedback" }
    ] });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    const previewAlert = await screen.findByRole("alert");
    expect(previewAlert).toHaveTextContent("Old feedback error.");
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), {
      target: { files: [new File(["new"], "replacement.txt")] }
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("preserves completed decision triage through a failed rerun, edit, and re-preview", { timeout: 30_000 }, async () => {
    let calls = 0;
    const completedWarning = { category: "review_note", message: "Completed warning." };
    const failure = { data: null, warnings: [], errors: [
      { category: "input_validation", message: "Old run title error.", field: "title" }
    ] };
    installFetch(undefined, undefined, { run: async () => {
      calls += 1;
      return calls === 1
        ? response({ data: runData, warnings: [completedWarning], errors: [] })
        : response(failure, 400);
    }});
    renderDirectCustomWorkspace();
    await completeDirectCustomRun();
    const evidence = screen.getAllByLabelText("View evidence cmp-111111111111")[0];
    expect(evidence).toHaveRole("button");
    expect(evidence).toHaveAccessibleName("View evidence cmp-111111111111");
    expect(evidence).toBeVisible();
    fireEvent.click(evidence);
    const risk = screen.getByLabelText('Add risk 1 "Bounded evidence" to Analyst shortlist');
    expect(risk).toHaveRole("checkbox");
    expect(risk).toBeVisible();
    fireEvent.click(risk);
    const disposition = screen.getByLabelText('Disposition for risk 1 "Bounded evidence"');
    const analystNote = screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)');
    fireEvent.change(disposition, { target: { value: "hold" } });
    fireEvent.change(analystNote, {
      target: { value: "Failure must not clear this note." }
    });
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    const runAlert = await screen.findByRole("alert");
    expect(runAlert).toHaveTextContent("Old run title error.");
    expect(screen.getByText("Completed warning.")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Review" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", {
      name: 'Remove risk 1 "Bounded evidence" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(screen.getByLabelText('Disposition for risk 1 "Bounded evidence"')).toHaveValue("hold");
    expect(screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)'))
      .toHaveValue("Failure must not clear this note.");
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download analyst decision brief" })).toBeEnabled();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Revised draft" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument();
    expect(screen.getByText("Completed warning.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs again" }));
    await screen.findByText("Current preview");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByLabelText('Disposition for risk 1 "Bounded evidence"')).toHaveValue("hold");
    expect(screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)'))
      .toHaveValue("Failure must not clear this note.");
  });

  it("renders an unknown Custom category safely", async () => {
    installFetch({ data: null, warnings: [], errors: [
      { category: "future_safe_category", message: "Safe future message.", field: null }
    ] });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(await screen.findByText("future_safe_category")).toBeInTheDocument();
    expect(screen.getByText("Safe future message.")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Traceback");
  });

  it("does not read File contents, write browser storage, or call unapproved endpoints", async () => {
    const fileReader = vi.fn(); vi.stubGlobal("FileReader", fileReader);
    const text = vi.fn(); const arrayBuffer = vi.fn();
    Object.defineProperty(File.prototype, "text", { configurable: true, value: text });
    Object.defineProperty(File.prototype, "arrayBuffer", { configurable: true, value: arrayBuffer });
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const indexedOpen = vi.fn(); vi.stubGlobal("indexedDB", { open: indexedOpen });
    const createObjectURL = vi.fn().mockReturnValue("blob:custom-decision-brief");
    const revokeObjectURL = vi.fn();
    class TestUrl extends URL {}
    Object.assign(TestUrl, { createObjectURL, revokeObjectURL });
    vi.stubGlobal("URL", TestUrl);
    const downloadClick = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const fetchMock = installFetch(); render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await openMarkdownAndFind(/SERVER_RETURNED_SENTINEL/);
    const requestCountBeforeReviewInteraction = fetchMock.mock.calls.length;
    fireEvent.click(screen.getByRole("tab", { name: "Review" }));
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence fb-222222222222" })[0]);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    for (const name of [
      'Add opportunity 1 "Validate combat variety" to Analyst shortlist',
      'Add risk 1 "Bounded evidence" to Analyst shortlist',
      'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    ]) fireEvent.click(screen.getByRole("checkbox", { name }));
    fireEvent.change(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "advance" }
    });
    fireEvent.change(screen.getByLabelText('Disposition for risk 1 "Bounded evidence"'), {
      target: { value: "hold" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)'), {
      target: { value: "  integration note\n" }
    });
    const briefAction = screen.getByRole("button", { name: "Download analyst decision brief" });
    await waitFor(() => expect(briefAction).toBeEnabled());
    fireEvent.click(briefAction);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(briefAction).toHaveFocus());
    expect(createObjectURL).not.toHaveBeenCalled();
    fireEvent.click(briefAction);
    fireEvent.click(screen.getByRole("button", { name: "Download brief" }));
    await waitFor(() => expect(briefAction).toHaveFocus());
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(downloadClick).toHaveBeenCalledTimes(1);
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:custom-decision-brief");
    const briefBlob = createObjectURL.mock.calls[0][0] as Blob;
    expect(briefBlob.type).toBe("text/markdown;charset=utf-8");
    expect((downloadClick.mock.instances[0] as HTMLAnchorElement).download)
      .toBe("analyst-decision-brief.md");
    expect(textButton("Save metadata record")).toBeEnabled();
    expect(screen.getByLabelText("Include current shortlist and decision context")).toBeEnabled();
    const jsonTab = screen.getByRole("tab", { name: "JSON" });
    fireEvent.click(jsonTab);
    expect(document.getElementById(jsonTab.getAttribute("aria-controls")!))
      .not.toHaveTextContent("integration note");
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeReviewInteraction);

    expect(fileReader).not.toHaveBeenCalled(); expect(text).not.toHaveBeenCalled(); expect(arrayBuffer).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled(); expect(storageRemove).not.toHaveBeenCalled(); expect(indexedOpen).not.toHaveBeenCalled();
    const allowed = new Set(["/api/health", "/api/custom/preview", "/api/custom/run"]);
    expect(fetchMock.mock.calls.every(([path]) => allowed.has(String(path)))).toBe(true);
    expect(screen.queryByRole("tablist", { name: "Analysis modes" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Advanced tools" })).toBeInTheDocument();
    for (const name of [/run history/i, /provider selector/i, /model selector/i, /api key/i, /connector/i]) {
      expect(screen.queryByText(name)).not.toBeInTheDocument();
    }
    await waitFor(() => expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument());
    delete (File.prototype as unknown as { text?: unknown }).text;
    delete (File.prototype as unknown as { arrayBuffer?: unknown }).arrayBuffer;
  }, 80_000);

  it("keeps Custom file selection unread while explicit Manual Intake Import reads once", { timeout: 30_000 }, async () => {
    const fetchMock = installFetch();
    render(<App />);
    await openCustom();
    const customFile = new File(["custom metadata only"], "custom.csv", { type: "text/csv" });
    const customArrayBuffer = vi.fn(async () => new ArrayBuffer(0));
    Object.defineProperty(customFile, "arrayBuffer", {
      configurable: true,
      value: customArrayBuffer
    });

    fireEvent.change(screen.getByLabelText("Competitor CSV"), {
      target: { files: [customFile] }
    });
    expect(customArrayBuffer).not.toHaveBeenCalled();
    const requestCountBeforeManualImport = fetchMock.mock.calls.length;

    const manual = await tabButton("Manual Intake");
    fireEvent.click(manual);
    await act(async () => { await vi.dynamicImportSettled(); });
    const manualHeading = await screen.findByText(
      "Manual research", { selector: "h2" }, { timeout: 5_000 }
    );
    expect(manualHeading).toHaveRole("heading");
    expect(manualHeading).toHaveAccessibleName("Manual research");
    expect(manualHeading).toBeVisible();
    openManualResearchTools();
    const payload = new TextEncoder().encode(
      "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type\r\n" +
      "Manual Rival,Action roguelike,PC,Fast runs,Responsive combat,Manual source,https://example.com/manual,official\r\n"
    );
    const buffer = payload.buffer.slice(
      payload.byteOffset,
      payload.byteOffset + payload.byteLength
    ) as ArrayBuffer;
    const manualFile = new File([buffer], "manual.csv", { type: "text/csv" });
    const manualArrayBuffer = vi.fn(async () => buffer.slice(0));
    Object.defineProperty(manualFile, "arrayBuffer", {
      configurable: true,
      value: manualArrayBuffer
    });
    fireEvent.change(screen.getByLabelText("Competitor CSV file"), {
      target: { files: [manualFile] }
    });
    expect(manualArrayBuffer).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await screen.findByDisplayValue("Manual Rival");
    expect(manualArrayBuffer).toHaveBeenCalledOnce();
    expect(customArrayBuffer).not.toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeManualImport);
  });

  it("dismisses replacement with Escape, restores focus, and preserves the draft", { timeout: 30_000 }, async () => {
    installFetch();
    render(<App />);
    await openCustom();
    const title = screen.getByRole("textbox", { name: "Title" });
    fireEvent.change(title, { target: { value: "Unsaved draft" } });

    await openProject();
    const handoffButton = screen.getByRole("button", { name: "Use context in Custom Analysis" });
    fireEvent.click(handoffButton);
    const dialog = screen.getByRole("alertdialog");
    const confirmButton = screen.getByRole("button", { name: "Confirm replacement" });
    expect(confirmButton).toHaveFocus();

    fireEvent.keyDown(confirmButton, { key: "Escape" });
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    await waitFor(() => expect(handoffButton).toHaveFocus());

    fireEvent.click(await tabButton("Custom Analysis"));
    expect(screen.getByRole("textbox", { name: "Title" })).toHaveValue("Unsaved draft");
  });

  it("cancels without loss, then atomically replaces a completed draft and requires a fresh preview", { timeout: 120_000 }, async () => {
    installFetch();
    render(<App />); await openCustom(); fillRequired();
    const competitorInput = screen.getByLabelText("Competitor CSV") as HTMLInputElement;
    const feedbackInput = screen.getByLabelText("Player feedback TXT or CSV") as HTMLInputElement;
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    fireEvent.click(textButton("Run analysis"));
    await expectReviewSelected();
    expect(textButton("Download Markdown")).toBeInTheDocument();
    const completed = within(screen.getByRole("region", { name: "Custom test result" }));
    fireEvent.click(completed.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    expect(completed.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    const evidenceHeading = completed.getByRole("heading", { name: "Evidence detail" });
    await waitFor(() => expect(evidenceHeading).toHaveFocus());
    fireEvent.click(completed.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    fireEvent.change(completed.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "advance" }
    });
    fireEvent.change(completed.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'), {
      target: { value: "Cancel preserves; confirm clears." }
    });
    expect(completed.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    await openProject();
    const handoffButton = textButton("Use context in Custom Analysis");
    handoffButton.focus();
    fireEvent.click(handoffButton);
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("Clear selected files, preview state, completed results, and current-response downloads.");
    expect(textButton("Confirm replacement")).toHaveFocus();
    fireEvent.click(textButton("Cancel"));
    await waitFor(() => expect(handoffButton).toHaveFocus());
    expect(screen.getByRole("heading", { name: "Saved Alpha" })).toBeInTheDocument();

    fireEvent.click(await tabButton("Custom Analysis"));
    expect(screen.getByLabelText("Title")).toHaveValue("Custom test");
    expect(competitorInput.files).toHaveLength(1); expect(feedbackInput.files).toHaveLength(1);
    expect(screen.getByText("Current preview")).toBeInTheDocument();
    expect(completed.getByRole("heading", { name: "Custom test" })).toBeInTheDocument();
    expect(completed.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(completed.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(completed.getByLabelText('Disposition for opportunity 1 "Validate combat variety"')).toHaveValue("advance");
    expect(completed.getByLabelText('Analyst note for opportunity 1 "Validate combat variety" (optional)'))
      .toHaveValue("Cancel preserves; confirm clears.");
    expect(completed.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    await openProject();
    fireEvent.click(textButton("Use context in Custom Analysis"));
    fireEvent.click(textButton("Confirm replacement"));
    const notice = await screen.findByRole("heading", { name: /Saved reference/ });
    expect(notice.parentElement).toHaveFocus();
    expect(screen.getByRole("heading", { name: "Custom analysis" })).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Saved Alpha");
    expect(screen.getByLabelText("Target market")).toHaveValue("Europe");
    expect(screen.getByLabelText("Platforms")).toHaveValue("PC; Nintendo Switch");
    expect(competitorInput).toHaveValue(""); expect(feedbackInput).toHaveValue("");
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL/)).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Analyst shortlist" })).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("Cancel preserves; confirm clears.")).not.toBeInTheDocument();
    expect(screen.queryByText("Download Markdown", { selector: "button" })).not.toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/not-copied|storage_internal_reference|BROWSER_RAW_SENTINEL/);
  });

  it("runs only after fresh files and preview following a saved-context handoff", async () => {
    const fetchMock = installFetch();
    render(<App />);
    await openProject();
    fireEvent.click(textButton("Use context in Custom Analysis"));
    await screen.findByRole("heading", { name: /Saved reference/ });
    expect(screen.getByRole("heading", { name: "Custom analysis" })).toBeInTheDocument();

    const fresh = files("FRESH_REQUEST_ONLY");
    fireEvent.click(textButton("Review inputs")); await screen.findByText("Current preview");
    expect(textButton("Run analysis")).toBeEnabled();
    const previewCall = fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/preview").at(-1);
    const form = previewCall?.[1]?.body as FormData;
    expect([...form.keys()]).toEqual(["title", "competitors", "feedback", "target_market", "platforms", "genre", "audience", "business_question"]);
    expect(form.get("competitors")).toBe(fresh.competitors); expect(form.get("feedback")).toBe(fresh.feedback);
    for (const forbidden of ["project_id", "handoff_id", "saved_context", "saved_review", "old_preview", "run_id"]) expect(form.has(forbidden)).toBe(false);
    fireEvent.click(textButton("Run analysis"));
    await openMarkdownAndFind(/SERVER_RETURNED_SENTINEL/);
    fireEvent.click(textButton("Start new analysis"));
    expect(screen.queryByRole("heading", { name: /Saved reference/ })).not.toBeInTheDocument();
  });

  it("clears completed decision triage after a confirmed Manual Intake handoff", { timeout: 90_000 }, async () => {
    const fetchMock = installFetch();
    render(<App />);
    await completeCustomReviewRun();
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    }));
    fireEvent.change(screen.getByLabelText('Disposition for recommendation candidate 1 "Research combat variety"'), {
      target: { value: "hold" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for recommendation candidate 1 "Research combat variety" (optional)'), {
      target: { value: "Manual handoff clears this triage." }
    });
    expect(screen.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    fireEvent.click(await tabButton("Manual Intake"));
    await screen.findByRole("heading", { name: "Manual research" }, { timeout: 5_000 });
    openManualResearchTools();
    fillApprovedManualPair();
    const requestCountBeforeHandoff = fetchMock.mock.calls.length;
    fireEvent.click(textButton("Use approved mappings in Custom Analysis"));
    expect(screen.getByRole("alertdialog")).toHaveTextContent(
      "Clear the current title and context, selected files, preview state, completed result, downloads, and metadata save state."
    );
    expect(screen.getByRole("alertdialog")).toHaveTextContent(
      "No confirmed game setup will be copied; the title must be entered manually."
    );
    fireEvent.click(textButton("Confirm replacement"));
    expect(await screen.findByRole("heading", { name: /Manual Intake files/ })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Analyst shortlist" })).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("Manual handoff clears this triage.")).not.toBeInTheDocument();
    expect(screen.queryByText("SERVER_RETURNED_SENTINEL")).not.toBeInTheDocument();
    expect(screen.queryByText("Download Markdown", { selector: "button" })).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeHandoff);
  });

  it("applies a handoff once in Strict Mode and uses the newest-run older-record fallback", { timeout: 30_000 }, async () => {
    installFetch();
    render(<StrictMode><App /></StrictMode>);
    await openProject("Saved Beta");
    fireEvent.click(screen.getByRole("button", { name: "Use context in Custom Analysis" }));
    expect(await screen.findByText("Input review metadata was not stored for the most recent run of this older record.")).toBeInTheDocument();
    expect(screen.getByText("Revision 1")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Saved Beta");
    expect(screen.getByLabelText("Target market")).toHaveValue("");
    expect(screen.getByLabelText("Platforms")).toHaveValue("");
    expect(screen.getAllByRole("heading", { name: /Saved reference/ })).toHaveLength(1);

    await openProject("Saved Alpha");
    fireEvent.click(screen.getByRole("button", { name: "Use context in Custom Analysis" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm replacement" }));
    expect(await screen.findByText("2 competitors; 3 feedback")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Saved Alpha");
    expect(screen.getByText("Revision 2")).toBeInTheDocument();
  });

  it("keeps an already copied draft after its source record is deleted", { timeout: 30_000 }, async () => {
    installFetch(); render(<App />);
    await openProject();
    const use = textButton("Use context in Custom Analysis");
    expect(use).toHaveRole("button"); expect(use).toHaveAccessibleName("Use context in Custom Analysis"); expect(use).toBeVisible();
    await act(async () => {
      fireEvent.click(use);
      await vi.dynamicImportSettled();
    });
    const reference = await screen.findByText(/Saved reference/, { selector: "h3" });
    expect(reference).toHaveRole("heading"); expect(reference).toBeVisible();
    await openProject();
    const confirmation = screen.getByLabelText(/Confirm deletion/);
    expect(confirmation).toHaveRole("checkbox"); expect(confirmation).toHaveAccessibleName(/Confirm deletion/); expect(confirmation).toBeVisible();
    fireEvent.click(confirmation);
    const remove = textButton("Delete Custom Analysis record");
    expect(remove).toHaveRole("button"); expect(remove).toHaveAccessibleName("Delete Custom Analysis record"); expect(remove).toBeVisible();
    await act(async () => { fireEvent.click(remove); });
    expect(screen.queryByRole("heading", { name: "Saved Alpha" })).not.toBeInTheDocument();
    fireEvent.click(await tabButton("Custom Analysis"));
    expect(screen.getByLabelText("Title")).toHaveValue("Saved Alpha");
    expect(screen.getByLabelText("Target market")).toHaveValue("Europe");
    const retained = screen.getByText(/Saved reference/, { selector: "h3" });
    expect(retained).toHaveRole("heading"); expect(retained).toBeInTheDocument(); expect(retained).toBeVisible();
  });

  it("aborts a pending record detail request while its Saved work leaf is inactive", async () => {
    const pending = deferred<Response>(); let signal: AbortSignal | undefined;
    installFetch(undefined, undefined, { projectAlpha: async (init) => { signal = init.signal as AbortSignal; return pending.promise; } });
    render(<App />); await screen.findByText("Backend available");
    fireEvent.click(await tabButton("Custom Analysis records"));
    fireEvent.click(await screen.findByRole("button", { name: /Saved Alpha/ }));
    await waitFor(() => expect(signal).toBeDefined());
    expect(screen.queryByRole("button", { name: "Use context in Custom Analysis" })).not.toBeInTheDocument();
    fireEvent.click(await tabButton("Custom Analysis"));
    expect(signal?.aborted).toBe(true);
    await act(async () => {
      pending.resolve(response({ data: projectShow(), warnings: [], errors: [] }));
    });
    fireEvent.click(await tabButton("Custom Analysis records"));
    expect(screen.queryByRole("heading", { name: "Saved Alpha" })).not.toBeInTheDocument();
    expect(screen.getByText("Select a Custom Analysis record to inspect it.")).toBeInTheDocument();
    expect(screen.queryByText(/network_error/)).not.toBeInTheDocument();
  });

  it("aborts handoff-obsolete preview and ignores its late response", { timeout: 30_000 }, async () => {
    const pending = deferred<Response>(); let signal: AbortSignal | undefined;
    installFetch(undefined, undefined, { preview: async (init) => { signal = init.signal as AbortSignal; return pending.promise; } });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Preview: previewing. Run: idle.");
    await openProject();
    const use = textButton("Use context in Custom Analysis");
    expect(use).toHaveRole("button");
    expect(use).toHaveAccessibleName("Use context in Custom Analysis");
    expect(use).toBeVisible();
    fireEvent.click(use);
    const confirm = within(screen.getByRole("alertdialog"))
      .getByRole("button", { name: "Confirm replacement" });
    await act(async () => {
      fireEvent.click(confirm);
      await vi.dynamicImportSettled();
    });
    const reference = screen.getByText(/Saved reference/, { selector: "h3" });
    expect(reference).toHaveRole("heading");
    expect(reference).toHaveAccessibleName(/Saved reference/);
    expect(reference).toBeVisible();
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.queryByText(/network_error/)).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
  });

  it.each(["success", "error"])("aborts handoff-obsolete run and ignores its late %s", { timeout: 30_000 }, async (outcome) => {
    const pending = deferred<Response>(); let signal: AbortSignal | undefined;
    installFetch(undefined, undefined, { run: async (init) => { signal = init.signal as AbortSignal; return pending.promise; } });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await screen.findByText("Preview: current. Run: running.");
    await openProject();
    const use = textButton("Use context in Custom Analysis");
    expect(use).toHaveRole("button");
    expect(use).toHaveAccessibleName("Use context in Custom Analysis");
    expect(use).toBeVisible();
    fireEvent.click(use);
    const confirm = within(screen.getByRole("alertdialog"))
      .getByRole("button", { name: "Confirm replacement" });
    await act(async () => {
      fireEvent.click(confirm);
      await vi.dynamicImportSettled();
    });
    const reference = screen.getByText(/Saved reference/, { selector: "h3" });
    expect(reference).toHaveRole("heading");
    expect(reference).toHaveAccessibleName(/Saved reference/);
    expect(reference).toBeVisible();
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.resolve(outcome === "success"
      ? response({ data: runData, warnings: [], errors: [] })
      : response({ data: null, warnings: [], errors: [{ category: "run_failed", message: "Obsolete run error.", field: null }] }, 500)); });
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL|Obsolete run error|run_failed|network_error/)).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("freezes one opt-in continuity payload across cancel, 409 retry, and success", async () => {
    const bodies: string[] = [];
    const firstPending = deferred<Response>();
    let saveCalls = 0;
    const fetchMock = installFetch(undefined, undefined, { save: async (init) => {
      bodies.push(String(init.body));
      saveCalls += 1;
      if (saveCalls === 1) return firstPending.promise;
      if (saveCalls === 2) return response({
        data: null,
        warnings: [],
        errors: [{ category: "project_record", message: "The capture ID conflicts with a different completed-project capture.", field: "capture_id" }]
      }, 409);
      return response({
        data: {
          operation: "project_create",
          project: { project_id: "project-continuity", title: "Custom test", created_at: "now", updated_at: "now", run_count: 1 },
          created: true,
          idempotent_replay: false,
          retention: "decision_context_plaintext_json"
        },
        warnings: [],
        errors: []
      });
    }});
    renderDirectCustomWorkspace();
    await completeDirectCustomRun();
    const include = screen.getByRole("checkbox", {
      name: "Include current shortlist and decision context"
    });
    expect(include).not.toBeChecked();
    expect(include).toBeDisabled();
    expect(screen.queryByText(/Plaintext local retention/)).not.toBeInTheDocument();

    for (const name of [
      'Add opportunity 1 "Validate combat variety" to Analyst shortlist',
      'Add risk 1 "Bounded evidence" to Analyst shortlist',
      'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    ]) fireEvent.click(screen.getByRole("checkbox", { name }));
    fireEvent.change(screen.getByLabelText('Disposition for opportunity 1 "Validate combat variety"'), {
      target: { value: "advance" }
    });
    fireEvent.change(screen.getByLabelText('Disposition for risk 1 "Bounded evidence"'), {
      target: { value: "hold" }
    });
    fireEvent.change(screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)'), {
      target: { value: "   " }
    });
    const longNote = "😀".repeat(250);
    fireEvent.change(screen.getByLabelText('Analyst note for recommendation candidate 1 "Research combat variety" (optional)'), {
      target: { value: longNote }
    });
    await waitFor(() => expect(include).toBeEnabled());
    fireEvent.click(include);
    expect(include).toBeChecked();
    expect(screen.getByText(/Saved decision context is stored as plaintext JSON/)).toBeInTheDocument();
    expect(screen.getByText(/no application-layer encryption/i)).toBeInTheDocument();
    expect(screen.getByText(/sensitive commercial judgment/i)).toBeInTheDocument();
    expect(screen.getByText(/no automatic TTL/i)).toBeInTheDocument();
    expect(screen.getByText(/secure erase is not guaranteed/i)).toBeInTheDocument();

    fireEvent.click(textButton("Save decision context"));
    expect(await screen.findByText(/Decision-context save in progress/)).toBeInTheDocument();
    expect(textButton("Cancel save")).toBeEnabled();
    fireEvent.click(textButton("Cancel save"));
    expect(await screen.findByText(/The decision-context save did not complete/)).toBeInTheDocument();
    expect(textButton("Retry decision context save")).toBeEnabled();
    expect(include).toBeDisabled();
    await act(async () => {
      firstPending.resolve(response({ data: null, warnings: [], errors: [] }));
    });
    expect(textButton("Retry decision context save")).toBeEnabled();
    fireEvent.click(include);
    expect(include).toBeChecked();
    fireEvent.click(textButton("Retry decision context save"));
    expect(await screen.findByText("The capture ID conflicts with a different completed-project capture.")).toBeInTheDocument();
    expect(textButton("Retry decision context save")).toBeEnabled();
    fireEvent.click(textButton("Retry decision context save"));
    expect(await screen.findByText("Decision context saved.", { selector: "strong" })).toBeInTheDocument();
    expect(textButton("Decision context saved")).toBeDisabled();

    expect(bodies).toHaveLength(3);
    expect(bodies[1]).toBe(bodies[0]);
    expect(bodies[2]).toBe(bodies[0]);
    const body = JSON.parse(bodies[0]) as Record<string, unknown>;
    expect(body.context).toEqual({ platforms: [] });
    const capture = body.decision_continuity_capture as {
      json_export: JsonObject;
      triage_items: Array<{ item_key: string; disposition: string; note: string }>;
    };
    expect(capture.json_export).toEqual(runData.json_export);
    expect(capture.triage_items).toEqual([
      { item_key: "opportunity:0", disposition: "advance", note: "" },
      { item_key: "risk:0", disposition: "hold", note: "   " },
      { item_key: "recommendation:0", disposition: "not_assessed", note: longNote }
    ]);
    expect(body).not.toHaveProperty("rendered_markdown");
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/preview"))
      .toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/run"))
      .toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([path, init]) =>
      String(path) === "/api/projects" && (init as RequestInit | undefined)?.method === "POST"))
      .toHaveLength(3);
    expect(screen.getByLabelText('Disposition for risk 1 "Bounded evidence"')).toHaveValue("hold");
    expect(screen.getByLabelText('Analyst note for risk 1 "Bounded evidence" (optional)'))
      .toHaveValue("   ");
  });
});

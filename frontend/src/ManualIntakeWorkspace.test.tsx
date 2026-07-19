import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it, vi } from "vitest";

import App from "./App";
import type { ManualIntakeReviewState } from "./manualIntake";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type {
  ApiEnvelope,
  CustomPreviewData,
  CustomRunData,
  ExamplesData,
  HealthData
} from "./types";

const health: ApiEnvelope<HealthData> = {
  data: {
    status: "ok",
    runtime: "local-only",
    capabilities: [
      "examples_catalogue",
      "example_run",
      "custom_preview",
      "custom_run",
      "project_create",
      "project_list",
      "project_show",
      "project_delete"
    ]
  },
  warnings: [],
  errors: []
};

const examples: ApiEnvelope<ExamplesData> = {
  data: { examples: [] },
  warnings: [],
  errors: []
};

const previewData: CustomPreviewData = {
  operation: "custom_preview",
  input_review: {
    project_title: "Manual mapping test",
    competitor: {
      display_label: "competitors.csv",
      input_kind: "CSV",
      record_count: 1,
      required_columns: {
        present: [
          "name",
          "genre",
          "platforms",
          "positioning",
          "differentiators",
          "source_label",
          "source_url"
        ],
        missing: []
      },
      source_label_coverage: { present_count: 1, total_count: 1 },
      source_metadata: {
        source_type_column_present: true,
        source_type_values_present: true,
        status: "Present"
      }
    },
    feedback: {
      display_label: "player_feedback.csv",
      input_kind: "CSV",
      record_count: 1,
      source_label_coverage: { present_count: 1, total_count: 1 },
      source_metadata: {
        columns_recognized: ["source_url", "source_type"],
        values_present: true,
        status: "Present"
      }
    },
    context: { fields: [], supplied_fields: [], missing_fields: [] }
  },
  metadata: {
    upload_lifecycle: "request_scoped",
    analysis_executed: false,
    provider_called: false,
    persistence: "none"
  }
};

const runData: CustomRunData = {
  operation: "custom_run",
  rendered_markdown: "# Manual mapping completed\n\nMANUAL_MAPPING_RESULT",
  json_export: {
    schema_version: "3c.3",
    markdown: "# Manual mapping completed\n\nMANUAL_MAPPING_RESULT"
  },
  run_metadata: {
    schema_version: "3c.3",
    generated_at: "2026-07-14T00:00:00Z",
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    provider_mode: "offline"
  },
  analysis_trace: {
    generated_at: "2026-07-14T00:00:00Z",
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    feedback_analyzer_version: "deterministic-keyword-rules-v1",
    opportunity_risk_analyzer_version: "deterministic-opportunity-risk-rules-v1",
    recommendation_candidate_analyzer_version: "deterministic-recommendation-candidate-rules-v1",
    executive_snapshot_analyzer_version: "deterministic-executive-snapshot-v1"
  },
  executive_snapshot: { classification: "analysis/inference" },
  evidence_audit: [],
  source_register: []
};

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

function installFetch() {
  const mock = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/health") return Promise.resolve(jsonResponse(health));
    if (path === "/api/examples") return Promise.resolve(jsonResponse(examples));
    if (path === "/api/custom/preview") {
      return Promise.resolve(jsonResponse({ data: previewData, warnings: [], errors: [] }));
    }
    if (path === "/api/custom/run") {
      return Promise.resolve(jsonResponse({ data: runData, warnings: [], errors: [] }));
    }
    return Promise.resolve(jsonResponse({
      data: null,
      warnings: [],
      errors: [{ category: "unexpected_request", message: "Unexpected request.", field: null }]
    }, 500));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

async function openMode(name: "Custom Analysis" | "Manual Intake"): Promise<void> {
  await screen.findByText("Backend ok");
  fireEvent.click(screen.getByText(name, { selector: 'button[role="tab"]' }));
}

const REVIEW_LABELS: Record<ManualIntakeReviewState, string> = {
  candidate: "Candidate",
  approved_for_mapping: "Approved for mapping",
  deferred: "Deferred",
  excluded: "Excluded"
};

function chooseReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  const trigger = screen.getByLabelText(accessibleName);
  fireEvent.mouseDown(trigger);
  fireEvent.click(screen.getByRole("option", { name: REVIEW_LABELS[state] }));
}

function expectReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  expect(screen.getByLabelText(accessibleName)).toHaveTextContent(REVIEW_LABELS[state]);
}

function addApprovedCompetitor(): void {
  submitCompetitorBatch([
    "Synthetic Rival",
    "Action roguelike",
    "PC; Nintendo Switch",
    "Fast runs with clear choices",
    "Responsive combat; Route variety",
    "Synthetic competitor source",
    "https://example.com/rival",
    "store page"
  ].join("\t"));
  chooseReviewState("Competitor candidate 1 review state", "approved_for_mapping");
}

function addApprovedFeedback(): void {
  fireEvent.change(screen.getByLabelText("Feedback batch"), {
    target: { value: "Synthetic feedback source\tCombat feels responsive and varied." }
  });
  fireEvent.click(textButton("Create feedback candidates"));
  chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");
}

function fillApprovedPair(): void {
  addApprovedCompetitor();
  addApprovedFeedback();
}

function textButton(label: string): HTMLElement {
  return screen.getByText(label, { selector: "button" });
}

function candidateFilterButton(label: string): HTMLElement {
  return screen.getByLabelText(label, { selector: "button" });
}


function competitorBatchRow(name: string, sourceType?: string): string {
  const cells = [
    name,
    "Action roguelike",
    "PC; Nintendo Switch",
    "Fast runs with clear choices",
    "Responsive combat; Route variety",
    `${name} source`,
    `https://example.com/${name.toLowerCase().replaceAll(" ", "-")}`
  ];
  return sourceType === undefined ? cells.join("\t") : [...cells, sourceType].join("\t");
}

function submitCompetitorBatch(text: string): void {
  fireEvent.change(screen.getByLabelText("Competitor batch"), { target: { value: text } });
  fireEvent.click(textButton("Create competitor candidates"));
}

describe("Manual Intake workspace", { timeout: 30_000 }, () => {
  it("renders empty workspace chrome with stable semantic relationships and perceptible reasons", () => {
    const { container } = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    const manualHeading = screen.getByRole("heading", { name: "Manual Intake", level: 2 });
    expect(manualHeading).toHaveAttribute("id", "manual-intake-heading");
    expect(manualHeading.closest("section")).toHaveAttribute(
      "aria-labelledby",
      "manual-intake-heading"
    );
    expect(screen.getByText("Memory only")).toBeInTheDocument();
    expect(screen.getByText("Candidates are not accepted evidence.").parentElement)
      .toHaveTextContent("cmp-*");
    expect(screen.getByText("Candidates are not accepted evidence.").parentElement)
      .toHaveTextContent("fb-*");

    for (const [heading, id] of [
      ["Candidate review view", "manual-intake-filter-heading"],
      ["Competitor mapping candidates", "competitor-candidates-heading"],
      ["Player-feedback mapping candidates", "feedback-candidates-heading"],
      ["Approved mapping handoff", "manual-handoff-heading"]
    ] as const) {
      const element = screen.getByRole("heading", { name: heading, level: 2 });
      expect(element).toHaveAttribute("id", id);
      expect(element.closest("section")).toHaveAttribute("aria-labelledby", id);
    }

    const filterSummary = screen.getByRole("status", {
      name: "Manual Intake filter summary"
    });
    expect(filterSummary).toHaveAttribute("aria-live", "polite");
    expect(filterSummary).toHaveAttribute("tabindex", "-1");
    expect(filterSummary).toHaveTextContent("Showing 0 of 0 candidates: All.");
    const workflowStatus = screen.getByRole("status", {
      name: "Manual Intake workflow status"
    });
    expect(workflowStatus).toHaveAttribute("aria-live", "polite");
    expect(workflowStatus).toHaveTextContent("No approved mappings have been prepared.");

    const handoff = screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    });
    expect(handoff).toHaveAttribute("id", "manual-intake-handoff-trigger");
    expect(handoff).toHaveAttribute("aria-describedby", "manual-intake-handoff-reason");
    expect(document.getElementById("manual-intake-handoff-reason")).toHaveTextContent(
      "Approve at least one competitor candidate and one feedback candidate for mapping."
    );
    expect(screen.getByLabelText("Approved mapping counts")).toHaveTextContent(
      "0 approved competitors"
    );
    expect(screen.getByLabelText("Approved mapping counts")).toHaveTextContent(
      "0 approved feedback"
    );

    for (const [name, reasonId, reason] of [
      [
        "Collapse visible competitor cards",
        "competitor-density-reason",
        "Add a competitor candidate to enable visible-card controls."
      ],
      [
        "Expand visible competitor cards",
        "competitor-density-reason",
        "Add a competitor candidate to enable visible-card controls."
      ],
      [
        "Collapse visible feedback cards",
        "feedback-density-reason",
        "Add a feedback candidate to enable visible-card controls."
      ],
      [
        "Expand visible feedback cards",
        "feedback-density-reason",
        "Add a feedback candidate to enable visible-card controls."
      ]
    ] as const) {
      const control = screen.getByRole("button", { name });
      expect(control).toBeDisabled();
      expect(control).toHaveAttribute("aria-describedby", reasonId);
      expect(document.getElementById(reasonId)).toHaveTextContent(reason);
    }

    const ids = [...container.querySelectorAll("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("renders symmetric accessible batch panels with stable relationships and bounded guidance", () => {
    const { container } = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const competitorBatch = screen.getByRole("textbox", { name: "Competitor batch" });
    const feedbackBatch = screen.getByRole("textbox", { name: "Feedback batch" });

    expect(competitorBatch).toHaveAttribute("id", "competitor-batch-text");
    expect(competitorBatch).toHaveAttribute("aria-describedby", "competitor-batch-help");
    expect(competitorBatch).not.toHaveAttribute("aria-errormessage");
    expect(feedbackBatch).toHaveAttribute("id", "feedback-batch-text");
    expect(feedbackBatch).toHaveAttribute("aria-describedby", "feedback-batch-help");
    expect(feedbackBatch).not.toHaveAttribute("aria-errormessage");
    expect(screen.getByText(/Copy 7 or 8 spreadsheet columns/)).toHaveTextContent(
      "Name, Genre, Platforms, Positioning, Differentiators, Source label, Source URL"
    );
    expect(screen.getByText(/Do not include a header row/)).toHaveTextContent(
      "Source URL is required text but is not fetched or validated"
    );
    expect(screen.getByText(/Do not include a header row/)).toHaveTextContent("Maximum 25 records");
    expect(screen.getByText(/Paste or enter one non-empty record per line/)).toHaveTextContent(
      "Maximum 50 records"
    );

    const createCompetitors = screen.getByRole("button", {
      name: "Create competitor candidates"
    });
    expect(createCompetitors).toBeDisabled();
    fireEvent.change(competitorBatch, { target: { value: "  \n\t  " } });
    expect(createCompetitors).toBeDisabled();

    const ids = [...container.querySelectorAll("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("appends ordered competitor Candidates and focuses the first created card", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    submitCompetitorBatch([
      competitorBatchRow("Batch Rival A"),
      competitorBatchRow("Batch Rival B", "store page")
    ].join("\n"));

    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Batch Rival A");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Batch Rival B");
    expect(screen.getByLabelText("Competitor batch")).toHaveValue("");
    expect(screen.getByText("Created 2 competitor candidates.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
  });

  it("preserves duplicate competitor batch rows as distinct Candidates", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    const duplicate = competitorBatchRow("Batch Rival A");
    submitCompetitorBatch([duplicate, duplicate].join("\n"));

    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Batch Rival A");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Batch Rival A");
  });

  it("applies competitor batch field parsing and Candidate defaults", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    submitCompetitorBatch([
      competitorBatchRow("Batch Rival A"),
      competitorBatchRow("Batch Rival B", "store page")
    ].join("\n"));

    expect(screen.getByLabelText("Competitor candidate 1 platforms")).toHaveValue(
      "PC\nNintendo Switch"
    );
    expect(screen.getByLabelText("Competitor candidate 1 differentiators")).toHaveValue(
      "Responsive combat\nRoute variety"
    );
    expect(screen.getByLabelText("Competitor candidate 1 source type")).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 2 source type")).toHaveValue("store page");
    for (const index of [1, 2]) {
      expectReviewState(`Competitor candidate ${index} review state`, "candidate");
      expect(screen.getByLabelText(`Competitor candidate ${index} provenance note`)).toHaveValue("");
      expect(screen.getByLabelText(`Competitor candidate ${index} boundary or reuse note`))
        .toHaveValue("");
      expect(screen.getByLabelText(`Competitor candidate ${index} review note`)).toHaveValue("");
      expect(screen.getByLabelText(`Competitor candidate ${index} deferral or exclusion reason`))
        .toHaveValue("");
      expect(screen.getByRole("button", { name: `Collapse competitor candidate ${index}` }))
        .toHaveAttribute("aria-expanded", "true");
    }
  });

  it("appends competitors without changing existing state or using external side effects", () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const indexedOpen = vi.fn();
    vi.stubGlobal("indexedDB", { open: indexedOpen });
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Existing competitor" }
    });
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Keep existing note" }
    });
    submitCompetitorBatch(competitorBatchRow("Batch Rival A"));

    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Existing competitor");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue(
      "Keep existing note"
    );
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Batch Rival A");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
    expect(onRequestHandoff).not.toHaveBeenCalled();
  });

  it("keeps invalid competitor batches atomic, accessible, and ID-stable", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Existing competitor" }
    });

    const invalidRow = ["", "", " ; ", "", "; ;", "", "", "optional"].join("\t");
    const invalidText = `too\tfew\n${invalidRow}`;
    fireEvent.change(screen.getByLabelText("Competitor batch"), {
      target: { value: invalidText }
    });
    fireEvent.click(textButton("Create competitor candidates"));

    const summary = await screen.findByRole("alert");
    await waitFor(() => expect(summary).toHaveFocus());
    expect(summary).toHaveTextContent("Competitor batch was not created");
    expect(summary).toHaveTextContent("Line 1: Expected 7 or 8 tab-separated fields but found 2");
    expect(summary).toHaveTextContent("Line 2: Name cannot be empty");
    expect(summary).toHaveTextContent("Line 2: Genre cannot be empty");
    expect(summary).toHaveTextContent("Line 2: Platforms must contain at least one value");
    expect(summary).toHaveTextContent("Line 2: Differentiators must contain at least one value");
    const batch = screen.getByLabelText("Competitor batch");
    expect(batch).toHaveValue(invalidText);
    expect(batch).toHaveAttribute("aria-invalid", "true");
    expect(batch).toHaveAttribute(
      "aria-describedby",
      "competitor-batch-help competitor-batch-errors"
    );
    expect(batch).toHaveAttribute("aria-errormessage", "competitor-batch-errors");
    expect(screen.queryByLabelText("Competitor candidate 2 name")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Existing competitor");

    submitCompetitorBatch(competitorBatchRow("After Failure"));
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("After Failure");
    expect(screen.getByLabelText("Collapse competitor candidate 2", { selector: "button" }))
      .toHaveAttribute("aria-controls", "competitor-2-details");
  });

  it("keeps a hidden Candidate batch under the active filter and focuses the stable summary", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(candidateFilterButton("Deferred"));
    submitCompetitorBatch([
      competitorBatchRow("Hidden Rival A"),
      competitorBatchRow("Hidden Rival B", "store page")
    ].join("\n"));

    const summary = screen.getByText(
      "Showing 0 of 2 candidates: Deferred. Created 2 competitor candidates. The current Deferred filter hides the new Candidate rows."
    );
    await waitFor(() => expect(summary).toHaveFocus());
    expect(candidateFilterButton("Deferred")).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(screen.getByText("Created 2 competitor candidates.")).toBeInTheDocument();

    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByText("Showing 2 of 2 candidates: Candidate.")).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Hidden Rival A");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Hidden Rival B");
  });

  // Ordered batch creation is exercised above. manualIntake.test.ts directly covers
  // semicolon serialization and Candidate exclusion; handoff integration stays below.

  it("keeps an individually added competitor expanded with accessible controls", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));

    const competitorToggle = screen.getByRole("button", {
      name: "Collapse competitor candidate 1"
    });
    expect(competitorToggle).toHaveAttribute("type", "button");
    expect(competitorToggle).toHaveAttribute("aria-expanded", "true");
    expect(competitorToggle).toHaveAttribute("aria-controls", "competitor-1-details");
  });

  it("keeps individually added and batched feedback cards expanded", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Batch A\tFirst batch row.\nBatch B\tSecond batch row." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));

    const feedbackToggle = screen.getByRole("button", {
      name: "Collapse feedback candidate 1"
    });
    expect(feedbackToggle).toHaveAttribute("aria-expanded", "true");
    expect(feedbackToggle).toHaveAttribute("aria-controls", "feedback-1-details");
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 2" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 3" }))
      .toHaveAttribute("aria-expanded", "true");
  });

  it("preserves exact competitor state through an accessible individual toggle", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    addApprovedCompetitor();
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "ANALYST_ONLY_REVIEW" }
    });

    const competitorToggle = screen.getByRole("button", {
      name: "Collapse competitor candidate 1"
    });
    competitorToggle.focus();
    fireEvent.click(competitorToggle);
    const competitorExpand = screen.getByRole("button", {
      name: "Expand competitor candidate 1"
    });
    expect(competitorExpand).toHaveFocus();
    expect(competitorExpand).toHaveAttribute("aria-expanded", "false");
    expect(competitorExpand).toHaveAttribute("aria-controls", "competitor-1-details");
    expect(document.getElementById("competitor-1-details")).not.toBeVisible();
    const competitorSummary = screen.getByRole("group", {
      name: "Competitor candidate 1 summary"
    });
    expect(competitorSummary).toHaveTextContent("Synthetic Rival");
    expect(competitorSummary).toHaveTextContent("Original card: Competitor candidate 1");
    expect(competitorSummary).toHaveTextContent("Candidate type: Competitor");
    expect(competitorSummary).toHaveTextContent("Review state: Approved for mapping");
    expect(competitorSummary).toHaveTextContent("Mapping readiness: Approved for mapping");
    expect(competitorSummary).toHaveTextContent("ready for handoff");

    fireEvent.click(competitorExpand);
    expect(document.getElementById("competitor-1-details")).toBeVisible();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Synthetic Rival");
    expect(screen.getByLabelText("Competitor candidate 1 review note"))
      .toHaveValue("ANALYST_ONLY_REVIEW");
    expectReviewState("Competitor candidate 1 review state", "approved_for_mapping");
  });

  it("preserves exact incomplete feedback state through an accessible individual toggle", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    addApprovedFeedback();
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "" }
    });

    const feedbackToggle = screen.getByRole("button", {
      name: "Collapse feedback candidate 1"
    });
    feedbackToggle.focus();
    fireEvent.click(feedbackToggle);
    const feedbackExpand = screen.getByRole("button", {
      name: "Expand feedback candidate 1"
    });
    const feedbackSummary = screen.getByRole("group", {
      name: "Feedback candidate 1 summary"
    });
    expect(feedbackExpand).toHaveFocus();
    expect(document.getElementById("feedback-1-details")).not.toBeVisible();
    expect(feedbackSummary).toHaveTextContent("Synthetic feedback source");
    expect(feedbackSummary).toHaveTextContent("Original card: Feedback candidate 1");
    expect(feedbackSummary).toHaveTextContent("Candidate type: Feedback");
    expect(feedbackSummary).toHaveTextContent("Review state: Approved for mapping");
    expect(feedbackSummary).toHaveTextContent("missing: Feedback");
    expect(within(feedbackSummary).queryByText("Approved with blockers")).not.toBeInTheDocument();

    fireEvent.click(feedbackExpand);
    expect(document.getElementById("feedback-1-details")).toBeVisible();
    expect(screen.getByLabelText("Feedback candidate 1 source label"))
      .toHaveValue("Synthetic feedback source");
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("");
    expectReviewState("Feedback candidate 1 review state", "approved_for_mapping");
    const feedbackReview = screen.getByRole("combobox", {
      name: "Feedback candidate 1 review state"
    });
    fireEvent.mouseDown(feedbackReview);
    expect(screen.queryByRole("option", { name: "Approved with blockers" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("option", { name: "Approved for mapping" }));
  });

  it("summarizes newly added unnamed cards after individual collapse", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.click(textButton("Add feedback candidate"));

    fireEvent.click(screen.getByLabelText("Collapse competitor candidate 1", { selector: "button" }));
    fireEvent.click(screen.getByLabelText("Collapse feedback candidate 1", { selector: "button" }));
    expect(screen.getByRole("group", { name: "Competitor candidate 1 summary" }))
      .toHaveTextContent("Unnamed competitor");
    expect(screen.getByRole("group", { name: "Feedback candidate 1 summary" }))
      .toHaveTextContent("Unnamed feedback source");
  });

  it("collapses the visible competitor card while preserving hidden expansion", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch([
      competitorBatchRow("Deferred one"),
      competitorBatchRow("Candidate two")
    ].join("\n"));
    chooseReviewState("Competitor candidate 1 review state", "deferred");

    fireEvent.click(candidateFilterButton("Deferred"));
    const collapseCompetitors = screen.getByLabelText(
      "Collapse visible competitor cards",
      { selector: "button" }
    );
    collapseCompetitors.focus();
    fireEvent.click(collapseCompetitors);
    expect(collapseCompetitors).toHaveFocus();
    expect(candidateFilterButton("Deferred")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Showing 1 of 2 candidates: Deferred.")).toBeInTheDocument();
    expect(screen.getByLabelText("Expand competitor candidate 1", { selector: "button" }))
      .toHaveAttribute("aria-expanded", "false");

    fireEvent.click(candidateFilterButton("All"));
    expect(screen.getByLabelText("Collapse competitor candidate 2", { selector: "button" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Expand competitor candidate 1", { selector: "button" }))
      .toHaveAttribute("aria-controls", "competitor-1-details");
  });

  it("limits Candidate density actions and preserves deferred values and notes", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch([
      competitorBatchRow("Deferred one"),
      competitorBatchRow("Candidate two")
    ].join("\n"));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "PRESERVED_SECTION_NOTE" }
    });
    chooseReviewState("Competitor candidate 1 review state", "deferred");

    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 2" }))
      .toHaveAttribute("aria-expanded", "true");
    fireEvent.click(screen.getByRole("button", { name: "Collapse visible competitor cards" }));
    expect(screen.getByRole("button", { name: "Expand competitor candidate 2" }))
      .toHaveAttribute("aria-expanded", "false");
    fireEvent.click(screen.getByRole("button", { name: "Expand visible competitor cards" }));
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 2" }))
      .toHaveAttribute("aria-expanded", "true");

    fireEvent.click(candidateFilterButton("Deferred"));
    fireEvent.click(screen.getByRole("button", { name: "Collapse visible competitor cards" }));
    fireEvent.click(candidateFilterButton("All"));
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "false");
    fireEvent.click(screen.getByRole("button", { name: "Expand competitor candidate 1" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Deferred one");
    expect(screen.getByLabelText("Competitor candidate 1 review note"))
      .toHaveValue("PRESERVED_SECTION_NOTE");
    expectReviewState("Competitor candidate 1 review state", "deferred");
  });

  it("keeps competitor and feedback density independent and disables empty filtered actions", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch(competitorBatchRow("Candidate one"));
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Source one\tFeedback one.\nSource two\tFeedback two." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));

    fireEvent.click(screen.getByRole("button", { name: "Collapse visible feedback cards" }));
    expect(screen.getByRole("button", { name: "Expand feedback candidate 1" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Expand feedback candidate 2" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "true");

    fireEvent.click(candidateFilterButton("Excluded"));
    expect(screen.getByRole("button", { name: "Collapse visible competitor cards" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Expand visible competitor cards" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Collapse visible feedback cards" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Expand visible feedback cards" })).toBeDisabled();
  });

  it("keys density state by candidate ID and cleans it on remove and reset without changing numbering", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 2" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove competitor candidate 1" }));

    const renumberedToggle = screen.getByRole("button", { name: "Expand competitor candidate 1" });
    expect(renumberedToggle).toHaveAttribute("aria-controls", "competitor-2-details");
    expect(screen.queryByRole("button", { name: "Expand competitor candidate 2" }))
      .not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 2" }))
      .toHaveAttribute("aria-controls", "competitor-3-details");
    expect(renumberedToggle).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.getByText(
      "Manual Intake workspace reset. Volatile candidates, both batch surfaces, notes, and card density state were discarded."
    )).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toHaveAttribute("aria-controls", "competitor-1-details");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "true");

    fireEvent.click(candidateFilterButton("Deferred"));
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Reset batch A\tFirst.\nReset batch B\tSecond." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    expect(screen.getByText(
      "Showing 0 of 4 candidates: Deferred. Created 2 feedback candidates. The current Deferred filter hides the new Candidate rows."
    )).toBeInTheDocument();
    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 1" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 2" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 3" }))
      .toHaveAttribute("aria-expanded", "true");
  });

  it("does not announce filter departure for collapse and preserves C15 focus recovery for real edits", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    chooseReviewState("Competitor candidate 1 review state", "deferred");
    fireEvent.click(candidateFilterButton("Deferred"));

    const collapse = screen.getByRole("button", { name: "Collapse competitor candidate 1" });
    collapse.focus();
    fireEvent.click(collapse);
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" })).toHaveFocus();
    expect(screen.getByText("Showing 1 of 1 candidates: Deferred.")).toBeInTheDocument();
    expect(screen.queryByText(/no longer matches/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Expand competitor candidate 1" }));
    const reviewState = screen.getByRole("combobox", {
      name: "Competitor candidate 1 review state"
    });
    reviewState.focus();
    chooseReviewState("Competitor candidate 1 review state", "excluded");
    const summary = screen.getByText(
      "Showing 0 of 1 candidates: Deferred. Competitor candidate 1 no longer matches the Deferred filter."
    );
    await waitFor(() => expect(summary).toHaveFocus());
  });

  it("keeps approved counts, blockers, and readiness unchanged while cards are collapsed", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fillApprovedPair();

    fireEvent.click(screen.getByLabelText("Collapse competitor candidate 1", { selector: "button" }));
    fireEvent.click(screen.getByLabelText("Collapse feedback candidate 1", { selector: "button" }));
    const approvedCounts = screen.getByLabelText("Approved mapping counts");
    expect(approvedCounts).toHaveTextContent("1 approved competitor");
    expect(approvedCounts).toHaveTextContent("1 approved feedback");
    expect(screen.queryByLabelText("Approved candidate mapping blockers")).not.toBeInTheDocument();
    expect(screen.getByText("Approved mappings are ready for a new Custom Analysis draft."))
      .toBeInTheDocument();
    expect(textButton("Use approved mappings in Custom Analysis")).toBeEnabled();
  });

  it("renders one accessible shared filter with stable empty-state semantics", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    const group = screen.getByRole("group", { name: "Manual Intake candidate filters" });
    const buttons = within(group).getAllByRole("button");
    expect(buttons).toHaveLength(6);
    buttons.forEach((button) => expect(button).toHaveAttribute("type", "button"));
    expect(group.querySelector('[role="tab"]')).toBeNull();
    expect(candidateFilterButton("All")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(
      "Approved with blockers is a focused view of incomplete Approved for mapping rows. It is not a review state."
    )).toBeInTheDocument();
    expect(screen.getByText("Showing 0 of 0 candidates: All.")).toHaveAttribute("tabindex", "-1");
    expect(screen.queryByText("No competitor candidates match the current filter.")).not.toBeInTheDocument();
    expect(screen.queryByText("No player-feedback candidates match the current filter.")).not.toBeInTheDocument();
  });

  it("reports combined Candidate and blocked Approved counts across both sections", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.click(textButton("Add feedback candidate"));
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");

    for (const [label, count] of [
      ["All", "2"],
      ["Candidate", "1"],
      ["Approved for mapping", "1"],
      ["Approved with blockers", "1"]
    ] as const) {
      const button = candidateFilterButton(label);
      expect(button).toHaveAttribute("aria-label", label);
      expect(within(button).getByText(count, { exact: true })).toHaveAttribute(
        "aria-hidden",
        "true"
      );
    }
  });

  it("reports combined Deferred and Excluded counts across both sections", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.click(textButton("Add feedback candidate"));
    chooseReviewState("Competitor candidate 1 review state", "deferred");
    chooseReviewState("Feedback candidate 1 review state", "excluded");

    for (const [label, count] of [
      ["All", "2"],
      ["Deferred", "1"],
      ["Excluded", "1"]
    ] as const) {
      const button = candidateFilterButton(label);
      expect(button).toHaveAttribute("aria-label", label);
      expect(within(button).getByText(count, { exact: true })).toHaveAttribute(
        "aria-hidden",
        "true"
      );
    }
  });

  it("filters both candidate sections with stable summaries and original card numbers", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");

    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByText("Showing 1 of 2 candidates: Candidate.")).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toBeInTheDocument();
    expect(screen.queryByLabelText("Feedback candidate 1 review state")).not.toBeInTheDocument();
    expect(screen.getByText("No player-feedback candidates match the current filter.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Competitor mapping candidates" }).parentElement)
      .toHaveTextContent("1 of 1");
    expect(screen.getByRole("heading", { name: "Player-feedback mapping candidates" }).parentElement)
      .toHaveTextContent("0 of 1");

    fireEvent.click(candidateFilterButton("All"));
    expect(screen.queryByText("No competitor candidates match the current filter.")).not.toBeInTheDocument();
    expect(screen.queryByText("No player-feedback candidates match the current filter.")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 review state")).toBeInTheDocument();

    fireEvent.click(candidateFilterButton("Approved with blockers"));
    expect(screen.getByText("Showing 1 of 2 candidates: Approved with blockers.")).toBeInTheDocument();
    expect(screen.getByText("No competitor candidates match the current filter.")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 review state")).toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 review state")).not.toBeInTheDocument();
  });

  it("enables handoff when complete approved competitor and feedback cards are ready", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fillApprovedPair();

    expect(screen.getAllByText("Approved for mapping — ready for handoff.")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeEnabled();
  });

  it("keeps an external handoff disablement perceptible beside the disabled action", () => {
    render(<ManualIntakeWorkspace
      handoffDisabled
      handoffDisabledReason="A metadata save is in progress; Manual Intake handoff is temporarily unavailable."
      onRequestHandoff={vi.fn()}
    />);
    fillApprovedPair();

    const handoff = screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    });
    expect(handoff).toBeDisabled();
    expect(handoff).toHaveAttribute("aria-describedby", "manual-intake-handoff-reason");
    expect(document.getElementById("manual-intake-handoff-reason")).toHaveTextContent(
      "A metadata save is in progress; Manual Intake handoff is temporarily unavailable."
    );
    expect(screen.getByText("Not ready for handoff")).toBeInTheDocument();
  });

  it("keeps exact competitor readiness and data through a Deferred transition", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    chooseReviewState("Competitor candidate 1 review state", "approved_for_mapping");

    expect(screen.getByText(
      "Approved for mapping — missing: Name, Genre, Platforms, Positioning, Differentiators, Source label, Source URL."
    )).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    for (const [label, value] of [
      ["Competitor candidate 1 name", "Synthetic Rival"],
      ["Competitor candidate 1 genre", "Action"],
      ["Competitor candidate 1 platforms", " PC \n Nintendo Switch "],
      ["Competitor candidate 1 positioning", "Fast runs"],
      ["Competitor candidate 1 differentiators", "Responsive combat\nRoute variety"],
      ["Competitor candidate 1 source label", "Synthetic source"],
      ["Competitor candidate 1 source URL", "https://example.com/rival"],
      ["Competitor candidate 1 deferral or exclusion reason", "Keep competitor reason"]
    ]) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    expect(screen.getByText("Approved for mapping — ready for handoff.")).toBeInTheDocument();

    chooseReviewState("Competitor candidate 1 review state", "deferred");
    expect(screen.getByText("Deferred — not included in handoff.")).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Synthetic Rival");
    expect(screen.getByLabelText("Competitor candidate 1 deferral or exclusion reason"))
      .toHaveValue("Keep competitor reason");
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeDisabled();
  });

  it("keeps exact feedback readiness and data through an Excluded transition", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");

    expect(screen.getByText(
      "Approved for mapping — missing: Source label, Feedback."
    )).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    for (const [label, value] of [
      ["Feedback candidate 1 source label", "Feedback source"],
      ["Feedback candidate 1 feedback", "Readable combat."],
      ["Feedback candidate 1 deferral or exclusion reason", "Keep feedback reason"]
    ]) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    expect(screen.getByText("Approved for mapping — ready for handoff.")).toBeInTheDocument();

    chooseReviewState("Feedback candidate 1 review state", "excluded");
    expect(screen.getByText("Excluded — not included in handoff.")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("Readable combat.");
    expect(screen.getByLabelText("Feedback candidate 1 deferral or exclusion reason"))
      .toHaveValue("Keep feedback reason");
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeDisabled();
  });

  it("focuses the stable summary when a review-state change makes a card leave the filter", async () => {
    render(<StrictMode><ManualIntakeWorkspace onRequestHandoff={vi.fn()} /></StrictMode>);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));

    chooseReviewState("Competitor candidate 1 review state", "deferred");
    fireEvent.click(candidateFilterButton("Deferred"));
    const reviewStateControl = screen.getByRole("combobox", {
      name: "Competitor candidate 1 review state"
    });
    reviewStateControl.focus();
    expect(reviewStateControl).toHaveFocus();
    chooseReviewState("Competitor candidate 1 review state", "excluded");

    const stateSummary = screen.getByText(
      "Showing 0 of 1 candidates: Deferred. Competitor candidate 1 no longer matches the Deferred filter."
    );
    await waitFor(() => expect(stateSummary).toHaveFocus());
    expect(screen.queryByLabelText("Competitor candidate 1 review state")).not.toBeInTheDocument();
  });

  it("focuses the stable summary when the final blocker makes a card leave the filter", async () => {
    render(<StrictMode><ManualIntakeWorkspace onRequestHandoff={vi.fn()} /></StrictMode>);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));

    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");
    fireEvent.click(candidateFilterButton("Approved with blockers"));
    const ordinaryEditControl = screen.getByLabelText("Feedback candidate 1 source label");
    ordinaryEditControl.focus();
    expect(ordinaryEditControl).toHaveFocus();
    fireEvent.change(ordinaryEditControl, { target: { value: "Synthetic feedback" } });
    expect(ordinaryEditControl).toHaveFocus();

    const finalBlockerControl = screen.getByLabelText("Feedback candidate 1 feedback");
    finalBlockerControl.focus();
    expect(finalBlockerControl).toHaveFocus();
    fireEvent.change(finalBlockerControl, { target: { value: "Complete feedback." } });

    const blockerSummary = screen.getByText(
      "Showing 0 of 1 candidates: Approved with blockers. Feedback candidate 1 no longer matches the Approved with blockers filter."
    );
    await waitFor(() => expect(blockerSummary).toHaveFocus());
    expect(screen.queryByLabelText("Feedback candidate 1 review state")).not.toBeInTheDocument();
    expect(candidateFilterButton("Approved with blockers")).toHaveAttribute("aria-pressed", "true");
  });

  it("lists competitor then feedback blockers in exact array order", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    addApprovedCompetitor();
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "" }
    });
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 source URL"), {
      target: { value: "" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");

    const blockers = screen.getByLabelText("Approved candidate mapping blockers");
    expect(Array.from(blockers.children).map((blocker) => blocker.textContent)).toEqual([
      "Competitor candidate 1: Name, Source URL",
      "Feedback candidate 1: Source label, Feedback"
    ]);
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeDisabled();
  });

  // manualIntake.test.ts directly covers original blocker numbers after Deferred
  // and Excluded rows; the UI transitions and stable second-card number are covered elsewhere.

  // The preceding ordered blocker test already covers cross-type UI aggregation.

  it("clears the final blocker and enables handoff when the approved row becomes complete", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fillApprovedPair();
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "" }
    });
    expect(screen.getByLabelText("Approved candidate mapping blockers").children).toHaveLength(1);

    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "Feedback restored." }
    });

    expect(screen.queryByLabelText("Approved candidate mapping blockers")).not.toBeInTheDocument();
    expect(screen.getAllByText("Approved for mapping — ready for handoff.")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeEnabled();
  });

  it("keeps a hidden incomplete Approved row in the exact blocker list", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fillApprovedPair();
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 source URL"), {
      target: { value: "" }
    });

    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByText("Showing 0 of 2 candidates: Candidate.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 review state")).not.toBeInTheDocument();

    const blockers = screen.getByLabelText("Approved candidate mapping blockers");
    expect(blockers).toHaveTextContent("Competitor candidate 1: Source URL");
    expect(blockers.children).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeDisabled();
  });

  it("renders an empty feedback batch panel with bounded guidance", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const batch = screen.getByLabelText("Feedback batch");
    const createBatch = screen.getByRole("button", { name: "Create feedback candidates" });
    expect(batch).toHaveValue("");
    expect(createBatch).toBeDisabled();
    expect(screen.getByText(/A real tab is required/)).toBeInTheDocument();
  });

  it("appends ordered Candidate feedback rows with duplicate preservation and defaults", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const batch = screen.getByLabelText("Feedback batch");
    fireEvent.change(batch, {
      target: {
        value: [
          "Source A\tFirst feedback.",
          "Source B\tFeedback with\ta retained tab.",
          "Source A\tFirst feedback."
        ].join("\n")
      }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));

    expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveValue("Source A");
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("First feedback.");
    expect(screen.getByLabelText("Feedback candidate 2 source label")).toHaveValue("Source B");
    expect(screen.getByLabelText("Feedback candidate 2 feedback")).toHaveValue("Feedback with\ta retained tab.");
    expect(screen.getByLabelText("Feedback candidate 3 source label")).toHaveValue("Source A");
    expect(screen.getByLabelText("Feedback candidate 3 feedback")).toHaveValue("First feedback.");
    for (const index of [1, 2, 3]) {
      expectReviewState(`Feedback candidate ${index} review state`, "candidate");
      expect(screen.getByLabelText(`Feedback candidate ${index} source URL`)).toHaveValue("");
      expect(screen.getByLabelText(`Feedback candidate ${index} source type`)).toHaveValue("");
      expect(screen.getByLabelText(`Feedback candidate ${index} provenance note`)).toHaveValue("");
      expect(screen.getByLabelText(`Feedback candidate ${index} boundary or reuse note`)).toHaveValue("");
      expect(screen.getByLabelText(`Feedback candidate ${index} review note`)).toHaveValue("");
      expect(screen.getByLabelText(`Feedback candidate ${index} deferral or exclusion reason`)).toHaveValue("");
    }
    expect(batch).toHaveValue("");
    expect(screen.getByText("Created 3 feedback candidates.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveFocus());
  });

  it("appends feedback without changing existing state or using external side effects", () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const indexedOpen = vi.fn();
    vi.stubGlobal("indexedDB", { open: indexedOpen });
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Existing competitor" }
    });
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Keep this competitor note" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Existing feedback source" }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "Existing feedback" }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 review note"), {
      target: { value: "Keep this feedback note" }
    });
    chooseReviewState("Feedback candidate 1 review state", "deferred");
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Source A\tFirst feedback." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));

    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Existing competitor");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue("Keep this competitor note");
    expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveValue("Existing feedback source");
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("Existing feedback");
    expect(screen.getByLabelText("Feedback candidate 1 review note")).toHaveValue("Keep this feedback note");
    expectReviewState("Feedback candidate 1 review state", "deferred");
    expect(screen.getByLabelText("Feedback candidate 2 source label")).toHaveValue("Source A");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
    expect(onRequestHandoff).not.toHaveBeenCalled();
  });

  it("preserves feedback edits through a sibling removal", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Source A\tFirst feedback.\nSource B\tFeedback with\ta retained tab." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "Edited after batch creation" }
    });
    chooseReviewState("Feedback candidate 1 review state", "excluded");
    fireEvent.click(screen.getByRole("button", { name: "Remove feedback candidate 2" }));
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("Edited after batch creation");
    expectReviewState("Feedback candidate 1 review state", "excluded");
    expect(screen.queryByText("Feedback with\ta retained tab.")).not.toBeInTheDocument();
  });

  it("keeps malformed and over-limit batches atomic and focuses every line-numbered error", async () => {
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Existing source" }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "Existing feedback" }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 review note"), {
      target: { value: "Existing note" }
    });

    const batch = screen.getByLabelText("Feedback batch");
    const malformed = "Missing tab\n\tFeedback without label\nLabel without feedback\t";
    fireEvent.change(batch, { target: { value: malformed } });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    const summary = await screen.findByRole("alert");
    await waitFor(() => expect(summary).toHaveFocus());
    expect(summary).toHaveTextContent("Line 1: Use one tab between the source label and feedback.");
    expect(summary).toHaveTextContent("Line 2: Source label cannot be empty.");
    expect(summary).toHaveTextContent("Line 3: Feedback cannot be empty.");
    expect(batch).toHaveValue(malformed);
    expect(batch).toHaveAttribute("aria-invalid", "true");
    expect(batch).toHaveAttribute("aria-describedby", "feedback-batch-help feedback-batch-errors");
    expect(batch).toHaveAttribute("aria-errormessage", "feedback-batch-errors");
    expect(screen.queryByLabelText("Feedback candidate 2 source label")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveValue("Existing source");
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("Existing feedback");
    expect(screen.getByLabelText("Feedback candidate 1 review note")).toHaveValue("Existing note");

    const overLimit = Array.from(
      { length: 51 },
      (_, index) => `Source ${index + 1}\tFeedback ${index + 1}.`
    ).join("\n");
    fireEvent.change(batch, { target: { value: overLimit } });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveFocus());
    expect(screen.getByRole("alert")).toHaveTextContent("Line 51: A feedback batch may contain at most 50 non-empty records.");
    expect(batch).toHaveValue(overLimit);
    expect(screen.queryByLabelText("Feedback candidate 2 source label")).not.toBeInTheDocument();
    expect(onRequestHandoff).not.toHaveBeenCalled();
  });

  it("keeps non-candidate filters active when new Candidate rows are created and resets back to All", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(candidateFilterButton("Deferred"));

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    const competitorSummary = screen.getByText(
      "Showing 0 of 1 candidates: Deferred. Created 1 competitor candidate. The current Deferred filter hides the new Candidate row."
    );
    await waitFor(() => expect(competitorSummary).toHaveFocus());
    expect(screen.queryByLabelText("Competitor candidate 1 review state")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    const feedbackSummary = screen.getByText(
      "Showing 0 of 2 candidates: Deferred. Created 1 feedback candidate. The current Deferred filter hides the new Candidate row."
    );
    await waitFor(() => expect(feedbackSummary).toHaveFocus());

    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Batch A\tFirst.\nBatch B\tSecond." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    const batchSummary = screen.getByText(
      "Showing 0 of 4 candidates: Deferred. Created 2 feedback candidates. The current Deferred filter hides the new Candidate rows."
    );
    await waitFor(() => expect(batchSummary).toHaveFocus());
    expect(candidateFilterButton("Deferred")).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByLabelText("Feedback candidate 1 review state")).not.toBeInTheDocument();

    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByText("Showing 4 of 4 candidates: Candidate.")).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 source label")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 2 source label")).toHaveValue("Batch A");
    expect(screen.getByLabelText("Feedback candidate 3 source label")).toHaveValue("Batch B");

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(candidateFilterButton("All")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Showing 0 of 0 candidates: All.")).toBeInTheDocument();
  });

  it("reset clears candidates, status, and analyst notes", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Volatile note" }
    });
    submitCompetitorBatch(competitorBatchRow("Batch competitor"));
    expect(await screen.findByText("Created 1 competitor candidate.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Feedback batch"), {
      target: { value: "Source\tFeedback." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    expect(await screen.findByText("Created 1 feedback candidate.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.queryByText(/Created 1 competitor candidate/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Created 1 feedback candidate/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 review note")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 2 name")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Feedback candidate 1 source label")).not.toBeInTheDocument();
    expect(screen.getByText("Manual Intake workspace reset. Volatile candidates, both batch surfaces, notes, and card density state were discarded.")).toBeInTheDocument();
  });

  it("reset clears both batch texts and their errors", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const competitorBatch = screen.getByLabelText("Competitor batch");
    submitCompetitorBatch("too\tfew");
    const feedbackBatch = screen.getByLabelText("Feedback batch");
    fireEvent.change(feedbackBatch, { target: { value: "Malformed line" } });
    fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
    expect(await screen.findAllByRole("alert")).toHaveLength(2);

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(competitorBatch).toHaveValue("");
    expect(feedbackBatch).toHaveValue("");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("hands off complete approved rows from the full array when the Candidate filter hides them", () => {
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fillApprovedPair();
    submitCompetitorBatch(competitorBatchRow("Candidate remains unapproved"));

    const handoff = textButton("Use approved mappings in Custom Analysis");
    expect(handoff).toBeEnabled();
    fireEvent.click(candidateFilterButton("Candidate"));
    expect(screen.getByText("Showing 1 of 3 candidates: Candidate.")).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 2 review state")).toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 review state")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Feedback candidate 1 review state")).not.toBeInTheDocument();
    expect(handoff).toBeEnabled();

    fireEvent.click(handoff);
    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const payload = onRequestHandoff.mock.calls[0][0];
    expect(payload.competitorCount).toBe(1);
    expect(payload.feedbackCount).toBe(1);
    expect(payload.competitorFile.name).toBe("competitors.csv");
    expect(payload.feedbackFile.name).toBe("player_feedback.csv");
  });

  // Candidate, Deferred, Excluded, and analyst-note serialization exclusions are
  // covered directly by manualIntake.test.ts; filter-handoff integration stays above.

  it("starts unapproved, gates handoff, performs no request, and uses no browser persistence", () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const indexedOpen = vi.fn();
    vi.stubGlobal("indexedDB", { open: indexedOpen });

    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    const handoff = screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" });
    expect(handoff).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expectReviewState("Competitor candidate 1 review state", "candidate");
    expect(handoff).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Remove competitor candidate 1" }));

    fillApprovedPair();
    expect(handoff).toBeEnabled();
    fireEvent.click(handoff);
    expect(onRequestHandoff).toHaveBeenCalledOnce();
    expect(onRequestHandoff.mock.calls[0][0]).toMatchObject({
      competitorCount: 1,
      feedbackCount: 1,
      competitorFile: expect.objectContaining({ name: "competitors.csv" }),
      feedbackFile: expect.objectContaining({ name: "player_feedback.csv" })
    });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
  });

  it("cancels overwrite without losing the existing draft or Manual Intake state", async () => {
    const fetchMock = installFetch();
    render(<App />);

    await openMode("Custom Analysis");
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Existing draft" } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), {
      target: { files: [new File(["old competitor"], "old-competitors.csv")] }
    });
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), {
      target: { files: [new File(["old feedback"], "old-feedback.txt")] }
    });

    await openMode("Manual Intake");
    fillApprovedPair();
    const handoff = textButton("Use approved mappings in Custom Analysis");
    const requestCountBeforeHandoff = fetchMock.mock.calls.length;
    handoff.focus();
    fireEvent.click(handoff);
    expect(textButton("Confirm replacement")).toHaveFocus();
    fireEvent.click(textButton("Cancel"));
    await waitFor(() => expect(handoff).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Synthetic Rival");
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeHandoff);

    await openMode("Custom Analysis");
    expect(screen.getByLabelText("Title")).toHaveValue("Existing draft");
    const competitorInput = screen.getByLabelText("Competitor CSV") as HTMLInputElement;
    const feedbackInput = screen.getByLabelText("Player feedback TXT or CSV") as HTMLInputElement;
    expect(competitorInput.files?.[0]?.name).toBe("old-competitors.csv");
    expect(feedbackInput.files?.[0]?.name).toBe("old-feedback.txt");
  });

  it("confirms atomic overwrite and replaces the existing draft with generated files", async () => {
    const fetchMock = installFetch();
    render(<App />);

    await openMode("Custom Analysis");
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Existing draft" } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), {
      target: { files: [new File(["old competitor"], "old-competitors.csv")] }
    });
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), {
      target: { files: [new File(["old feedback"], "old-feedback.txt")] }
    });

    await openMode("Manual Intake");
    fillApprovedPair();
    const requestCountBeforeHandoff = fetchMock.mock.calls.length;
    fireEvent.click(textButton("Use approved mappings in Custom Analysis"));
    fireEvent.click(textButton("Confirm replacement"));
    const noticeHeading = await screen.findByText(/Manual Intake files/, { selector: "h3" });
    expect(noticeHeading.parentElement).toHaveFocus();
    expect(screen.getByText("Custom Analysis", { selector: 'button[role="tab"]' }))
      .toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
    expect(screen.getAllByText(/competitors.csv/)).toHaveLength(2);
    expect(screen.getAllByText(/player_feedback.csv/)).toHaveLength(2);
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeHandoff);
  });

  it("requires a fresh preview before enabling Run for generated Manual Intake files", async () => {
    const fetchMock = installFetch();
    render(<App />);
    await openMode("Manual Intake");
    fillApprovedPair();
    fireEvent.click(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" }));
    await screen.findByRole("heading", { name: /Manual Intake files/ });

    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Manual mapping test" } });
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Current preview");
    const previewCall = fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/preview").at(-1);
    const form = previewCall?.[1]?.body as FormData;
    expect((form.get("competitors") as File).name).toBe("competitors.csv");
    expect((form.get("feedback") as File).name).toBe("player_feedback.csv");
    expect([...form.keys()]).toEqual(["title", "competitors", "feedback"]);

    await openMode("Manual Intake");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Synthetic Rival");
  });

  it("runs generated Manual Intake files only after a fresh preview", async () => {
    const fetchMock = installFetch();
    render(<App />);
    await openMode("Manual Intake");
    fillApprovedPair();
    fireEvent.click(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" }));
    await screen.findByRole("heading", { name: /Manual Intake files/ });

    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Manual mapping test" } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    const markdownTab = await screen.findByRole("tab", { name: "Markdown" });
    fireEvent.click(markdownTab);
    expect(await screen.findByText(/MANUAL_MAPPING_RESULT/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/projects")).toBe(false);
  });

  it("applies a generated-file handoff once in Strict Mode", async () => {
    installFetch();
    render(<StrictMode><App /></StrictMode>);
    await openMode("Manual Intake");
    fillApprovedPair();
    fireEvent.click(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" }));
    expect(await screen.findByText("Revision 1")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { name: /Manual Intake files/ })).toHaveLength(1);
    expect(screen.getByRole("heading", { name: /Manual Intake files/ }).parentElement).toHaveFocus();
  });

  it("loses volatile Manual Intake state on remount", async () => {
    installFetch();
    const view = render(<App />);
    await openMode("Manual Intake");
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toBeInTheDocument();

    view.unmount();
    installFetch();
    render(<App />);
    await openMode("Manual Intake");
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeDisabled();
  });
});

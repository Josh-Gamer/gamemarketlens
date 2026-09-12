import { fireEvent, render as testingLibraryRender, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./LegacyWorkbenchApp";
import {
  MANUAL_INTAKE_DRAFT_CONTRACT,
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  MANUAL_INTAKE_DRAFT_VERSION,
  createFirstManualIntakeDraft,
  parseManualIntakeDraft
} from "./manualIntakeDraft";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

vi.mock("./ProgressiveGameIdentityPanel", () => {
  return { ProgressiveGameIdentityPanel: () => null };
});

const sectionCache = new Map<string, HTMLElement>();

function render(...args: Parameters<typeof testingLibraryRender>): ReturnType<typeof testingLibraryRender> {
  sectionCache.clear();
  const result = testingLibraryRender(...args);
  const manualTrigger = screen.queryByRole("button", { name: "Open manual research tools" });
  if (manualTrigger !== null) fireEvent.click(manualTrigger);
  const draftTrigger = screen.queryByRole("button", { name: "Save or recover workspace" });
  if (draftTrigger !== null) fireEvent.click(draftTrigger);
  return result;
}

function sectionForHeading(name: string): HTMLElement {
  const cached = sectionCache.get(name);
  if (cached?.isConnected) return cached;
  const section = screen.getByRole("heading", { name }).closest("section");
  if (section === null) throw new Error(`Section ${name} is unavailable.`);
  sectionCache.set(name, section);
  return section;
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

function competitorRow(name: string): string {
  return [
    name,
    "Action roguelike",
    "PC; Nintendo Switch",
    "Fast runs with clear choices",
    "Responsive combat; Route variety",
    `${name} source`,
    `https://example.com/${name.toLowerCase().replaceAll(" ", "-")}`,
    "store page"
  ].join("\t");
}

function submitCompetitorBatch(rows: string[]): void {
  fireEvent.change(screen.getByLabelText("Competitor batch"), {
    target: { value: rows.join("\n") }
  });
  fireEvent.click(screen.getByRole("button", { name: "Create competitor candidates" }));
}

function submitFeedbackBatch(rows: Array<readonly [string, string]>): void {
  fireEvent.change(screen.getByLabelText("Feedback batch"), {
    target: { value: rows.map(([source, feedback]) => `${source}\t${feedback}`).join("\n") }
  });
  fireEvent.click(screen.getByRole("button", { name: "Create feedback candidates" }));
}

function findInput(): HTMLElement {
  return within(sectionForHeading("Candidate review view"))
    .getByRole("searchbox", { name: "Find candidates" });
}

function filterButton(name: string): HTMLElement {
  return within(sectionForHeading("Candidate review view"))
    .getByLabelText(name, { selector: "button" });
}

function filterSummary(): HTMLElement {
  return within(sectionForHeading("Candidate review view"))
    .getByRole("status", { name: "Manual Intake filter summary" });
}

async function saveInitialDraft(): Promise<string> {
  fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
  const dialog = screen.getByRole("alertdialog", { name: "Save a Manual Intake browser draft?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Save browser draft" }));
  await screen.findByText("Saved revision 1.");
  const raw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  if (raw === null) throw new Error("Expected saved Manual Intake draft");
  return raw;
}

function readFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result)));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(file);
  });
}

function installAppFetch() {
  const health = {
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
  const examples = { data: { examples: [] }, warnings: [], errors: [] };
  const mock = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    const payload = path === "/api/health" ? health : path === "/api/examples" ? examples : {
      data: null,
      warnings: [],
      errors: [{ category: "unexpected_request", message: path, field: null }]
    };
    return Promise.resolve(new Response(JSON.stringify(payload), {
      headers: { "Content-Type": "application/json" },
      status: path === "/api/health" || path === "/api/examples" ? 200 : 500
    }));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

async function openMode(name: "Custom Analysis" | "Manual Intake"): Promise<void> {
  await screen.findByText("Backend available");
  fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
  await screen.findByRole("heading", { name: "Advanced tools" });
  fireEvent.click(await screen.findByRole("button", {
    name: name === "Manual Intake" ? "Open Manual research" : "Open Custom analysis"
  }));
  if (name === "Manual Intake") {
    await screen.findByRole("heading", { name: "Manual research" }, { timeout: 5_000 });
    const manualToolsTrigger = screen.queryByRole("button", {
      name: "Open manual research tools"
    });
    if (manualToolsTrigger !== null) fireEvent.click(manualToolsTrigger);
  } else {
    await screen.findByRole("heading", { name: "Custom analysis" }, { timeout: 5_000 });
  }
}

describe("Manual Intake bounded candidate find", { timeout: 60_000 }, () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("renders a controlled accessible find after review becomes available", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    expect(screen.queryByRole("searchbox", { name: "Find candidates" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    const input = findInput();
    const clear = screen.getByRole("button", { name: "Clear find" });
    expect(input).toHaveAttribute("id", "manual-intake-find");
    expect(input).toHaveAttribute("aria-describedby", "manual-intake-find-help");
    expect(document.getElementById("manual-intake-find-help")).toHaveTextContent(
      "Find only changes the visible review cards"
    );
    expect(clear).toBeDisabled();
    expect(filterSummary()).toHaveTextContent("Showing 1 of 1 candidates: All.");

    input.focus();
    fireEvent.change(input, { target: { value: "   " } });
    expect(input).toHaveValue("   ");
    expect(filterSummary()).toHaveTextContent("Showing 1 of 1 candidates: All.");
    expect(input).toHaveFocus();
    expect(clear).toBeEnabled();

    fireEvent.click(clear);
    await waitFor(() => expect(input).toHaveFocus());
    expect(input).toHaveValue("");
    expect(clear).toBeDisabled();
  });

  function renderFindCandidateFixture(): void {
    const names = [
      "Needle Candidate",
      "Needle Deferred",
      "Needle Excluded",
      "Needle Approved",
      "Other Candidate"
    ];
    const competitors = names.map((name, index) => ({
      ...createCompetitorCandidate(`competitor-${index + 1}`),
      name,
      genre: "Action roguelike",
      platforms: "PC\nNintendo Switch",
      positioning: "Fast runs with clear choices",
      differentiators: "Responsive combat\nRoute variety",
      source_label: `${name} source`,
      source_url: `https://example.com/${name.toLowerCase().replaceAll(" ", "-")}`,
      source_type: "store page"
    }));
    const feedback = [
      {
        ...createFeedbackCandidate("feedback-1"),
        source_label: "Needle blocker",
        feedback: "Needle blocker feedback"
      },
      {
        ...createFeedbackCandidate("feedback-2"),
        source_label: "Needle feedback source",
        feedback: "Needle feedback text"
      }
    ];
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 6,
      next_feedback_sequence: 3,
      competitors,
      feedback
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174001",
      now: () => "2026-07-21T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Find candidate fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
  }

  function renderFindReviewFixture(scope: "full" | "approved" = "full"): void {
    const names = [
      "Needle Candidate",
      "Needle Deferred",
      "Needle Excluded",
      "Needle Approved",
      "Other Candidate"
    ];
    const reviewStates: readonly ManualIntakeReviewState[] = [
      "candidate",
      "deferred",
      "excluded",
      "approved_for_mapping",
      "candidate"
    ];
    const competitors = names.map((name, index) => ({
      ...createCompetitorCandidate(`competitor-${index + 1}`),
      review_state: reviewStates[index] ?? "candidate",
      name,
      genre: "Action roguelike",
      platforms: "PC\nNintendo Switch",
      positioning: "Fast runs with clear choices",
      differentiators: "Responsive combat\nRoute variety",
      source_label: `${name} source`,
      source_url: `https://example.com/${name.toLowerCase().replaceAll(" ", "-")}`,
      source_type: "store page"
    }));
    const feedback = [
      {
        ...createFeedbackCandidate("feedback-1"),
        review_state: "approved_for_mapping" as const,
        source_label: "Needle blocker"
      },
      {
        ...createFeedbackCandidate("feedback-2"),
        source_label: "Needle feedback source",
        feedback: "Needle feedback text"
      }
    ];
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 6,
      next_feedback_sequence: 3,
      competitors,
      feedback
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174000",
      now: () => "2026-07-21T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Find review fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    if (scope === "approved") {
      fireEvent.change(findInput(), { target: { value: "  NEEDLE  " } });
      fireEvent.click(filterButton("Approved for mapping"));
    }
  }

  it("normalizes find and reports All-view totals across competitor and feedback candidates", () => {
    renderFindCandidateFixture();

    fireEvent.change(findInput(), { target: { value: "  NEEDLE  " } });
    expect(filterSummary()).toHaveTextContent(
      "Find active: 6 matched under All; 7 match the review filter; 7 candidates in the workspace."
    );
    const competitorSection = screen.getByRole(
      "heading", { name: "Competitor mapping candidates" }
    ).closest("section") as HTMLElement | null;
    const feedbackSection = screen.getByRole(
      "heading", { name: "Player-feedback mapping candidates" }
    ).closest("section") as HTMLElement | null;
    if (!competitorSection || !feedbackSection) throw new Error("Expected candidate sections");
    expect(within(competitorSection).getByText("4 of 5", { exact: true })).toBeInTheDocument();
    expect(within(feedbackSection).getByText("2 of 2", { exact: true })).toBeInTheDocument();
    expect(screen.getByText("Competitor candidate 1", { selector: "legend" })).toBeInTheDocument();
    expect(screen.getByText("Competitor candidate 4", { selector: "legend" })).toBeInTheDocument();
    expect(screen.getByText("Feedback candidate 2", { selector: "legend" })).toBeInTheDocument();
  });

  it("preserves collapsed state, source order, and original card numbers while find is active", () => {
    renderFindCandidateFixture();
    fireEvent.click(screen.getByRole("button", { name: "Collapse visible competitor cards" }));

    fireEvent.change(findInput(), { target: { value: "  NEEDLE  " } });
    const competitorSection = screen.getByRole(
      "heading", { name: "Competitor mapping candidates" }
    ).closest("section") as HTMLElement | null;
    const feedbackSection = screen.getByRole(
      "heading", { name: "Player-feedback mapping candidates" }
    ).closest("section") as HTMLElement | null;
    if (!competitorSection || !feedbackSection) throw new Error("Expected candidate sections");
    expect([
      ...within(competitorSection).getAllByText(/^Competitor candidate \d+$/, { selector: "legend" }),
      ...within(feedbackSection).getAllByText(/^Feedback candidate \d+$/, { selector: "legend" })
    ].map((element) => element.textContent)).toEqual([
      "Competitor candidate 1",
      "Competitor candidate 2",
      "Competitor candidate 3",
      "Competitor candidate 4",
      "Feedback candidate 1",
      "Feedback candidate 2"
    ]);
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Expand competitor candidate 4" }))
      .toHaveAttribute("aria-expanded", "false");
  });

  it("keeps complete-workspace badge totals and composes find with the Candidate view", () => {
    renderFindReviewFixture();
    fireEvent.change(findInput(), { target: { value: "  NEEDLE  " } });

    for (const [name, count] of [
      ["All", "7"],
      ["Candidate", "3"],
      ["Approved for mapping", "2"],
      ["Approved with blockers", "1"],
      ["Deferred", "1"],
      ["Excluded", "1"]
    ] as const) {
      expect(within(filterButton(name)).getByText(count, { exact: true })).toBeInTheDocument();
    }

    fireEvent.click(filterButton("Candidate"));
    expect(filterSummary()).toHaveTextContent(
      "Find active: 2 matched under Candidate; 3 match the review filter; 7 candidates in the workspace."
    );
    expect(screen.getByText("Competitor candidate 1", { selector: "legend" })).toBeInTheDocument();
    expect(screen.getByText("Feedback candidate 2", { selector: "legend" })).toBeInTheDocument();
    expect(screen.queryByText("Competitor candidate 5", { selector: "legend" }))
      .not.toBeInTheDocument();
  });

  it("combines find with approved review views without repeating Candidate-view work", () => {
    renderFindReviewFixture("approved");

    expect(filterSummary()).toHaveTextContent(
      "Find active: 2 matched under Approved for mapping; 2 match the review filter; 7 candidates in the workspace."
    );
    expect(screen.getByText("Competitor candidate 4", { selector: "legend" })).toBeInTheDocument();
    expect(screen.getByText("Feedback candidate 1", { selector: "legend" })).toBeInTheDocument();

    fireEvent.click(filterButton("Approved with blockers"));
    expect(filterSummary()).toHaveTextContent(
      "Find active: 1 matched under Approved with blockers; 1 match the review filter; 7 candidates in the workspace."
    );
    expect(screen.getByText("Feedback candidate 1", { selector: "legend" })).toBeInTheDocument();
    expect(screen.queryByText("Competitor candidate 4", { selector: "legend" }))
      .not.toBeInTheDocument();
  });

  it("combines find with Deferred and Excluded while preserving original card numbers", () => {
    renderFindReviewFixture();
    fireEvent.change(findInput(), { target: { value: "  NEEDLE  " } });

    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));

    fireEvent.click(filterButton("Deferred"));
    expect(filterSummary()).toHaveTextContent(
      "Find active: 1 matched under Deferred; 1 match the review filter; 7 candidates in the workspace."
    );
    expect(competitorReview.getByText("Competitor candidate 2", { selector: "legend" }))
      .toBeInTheDocument();

    fireEvent.click(filterButton("Excluded"));
    expect(filterSummary()).toHaveTextContent(
      "Find active: 1 matched under Excluded; 1 match the review filter; 7 candidates in the workspace."
    );
    expect(competitorReview.getByText("Competitor candidate 3", { selector: "legend" }))
      .toBeInTheDocument();
    expect(competitorReview.queryByText("Competitor candidate 1", { selector: "legend" }))
      .not.toBeInTheDocument();
  });

  it("clears selection only when normalized find changes and keeps collapse state across hide/show", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch([competitorRow("Needle One"), competitorRow("Other Two")]);
    const input = findInput();
    fireEvent.change(input, { target: { value: "needle" } });
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    expect(screen.getByText("1 selected", { exact: true })).toBeInTheDocument();

    input.focus();
    fireEvent.change(input, { target: { value: "NEEDLE" } });
    expect(screen.getByText("1 selected", { exact: true })).toBeInTheDocument();
    expect(input).toHaveFocus();

    fireEvent.change(input, { target: { value: "other" } });
    expect(screen.getByText("0 selected", { exact: true })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Selected review action status" })).toHaveTextContent(
      "Selection cleared because the candidate find changed. No review states were changed."
    );
    expect(input).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "Clear find" }));
    await waitFor(() => expect(input).toHaveFocus());
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" })).toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toHaveTextContent("Candidate");

    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(filterButton("Deferred"));
    expect(screen.getByText("0 selected", { exact: true })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Selected review action status" })).toHaveTextContent(
      "Selection cleared because the filter changed to Deferred."
    );
  });

  it("recovers focus when a searchable edit leaves find without misclassifying notes or collapse", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch([competitorRow("Needle Editable")]);
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 source label"), {
      target: { value: "Source label" }
    });
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 source URL"), {
      target: { value: "https://example.com/source" }
    });
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 source type"), {
      target: { value: "store page" }
    });
    fireEvent.change(findInput(), { target: { value: "needle" } });

    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "This note does not match." }
    });
    expect(screen.getByLabelText("Competitor candidate 1 name")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    expect(screen.queryByText(/no longer matches the current find/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Expand competitor candidate 1" }));

    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    const name = screen.getByLabelText("Competitor candidate 1 name");
    name.focus();
    fireEvent.change(name, { target: { value: "Different editable" } });
    await waitFor(() => expect(filterSummary()).toHaveFocus());
    expect(filterSummary()).toHaveTextContent(
      "Competitor candidate 1 no longer matches the current find."
    );
    expect(screen.getByText("0 selected", { exact: true })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Selected review action status" })).toHaveTextContent(
      "Competitor candidate 1 left the current find"
    );

    fireEvent.click(screen.getByRole("button", { name: "Clear find" }));
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toHaveTextContent("Candidate");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue(
      "This note does not match."
    );
  });

  it("focuses matching batch rows and announces filter-only, find-only, and combined hiding", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Seed feedback" }
    });
    fireEvent.change(findInput(), { target: { value: "needle" } });

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(filterSummary()).toHaveTextContent(
      "Created 1 competitor candidate. The active find hides the new Candidate row."
    );
    await waitFor(() => expect(filterSummary()).toHaveFocus());

    submitCompetitorBatch([competitorRow("Other Batch"), competitorRow("Needle Batch")]);
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 3 name")).toHaveFocus());
    expect(filterSummary()).toHaveTextContent(
      "Created 2 competitor candidates. New Candidate rows: 1 visible; 1 hidden by the active find."
    );

    fireEvent.click(filterButton("Deferred"));
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    expect(filterSummary()).toHaveTextContent(
      "The current Deferred filter and active find both hide the new Candidate row."
    );
    await waitFor(() => expect(filterSummary()).toHaveFocus());

    fireEvent.click(filterButton("Candidate"));
    submitFeedbackBatch([
      ["Other feedback source", "Other feedback"],
      ["Needle feedback source", "Needle feedback"]
    ]);
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 4 source label")).toHaveFocus());
    expect(filterSummary()).toHaveTextContent(
      "Created 2 feedback candidates. New Candidate rows: 1 visible; 1 hidden by the active find."
    );
  });

  it("keeps find out of draft dirty state and storage while Reset and Restore clear it", async () => {
    const fetchMock = vi.fn();
    const indexedOpen = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("indexedDB", { open: indexedOpen });
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    submitCompetitorBatch([competitorRow("Saved Rival")]);
    fireEvent.change(findInput(), { target: { value: "query-only-token" } });
    const raw = await saveInitialDraft();
    expect(findInput()).toHaveValue("query-only-token");
    expect(storageSet).toHaveBeenCalledOnce();
    expect(localStorage.length).toBe(1);
    expect(localStorage.key(0)).toBe(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    expect(raw).not.toContain("query-only-token");
    const parsed = parseManualIntakeDraft(raw);
    expect(parsed.ok).toBe(true);
    if (!parsed.ok) throw new Error(parsed.code);
    expect(parsed.draft.draft_contract).toBe(MANUAL_INTAKE_DRAFT_CONTRACT);
    expect(parsed.draft.draft_version).toBe(MANUAL_INTAKE_DRAFT_VERSION);
    expect(Object.keys(JSON.parse(raw))).not.toContain("find_query");

    fireEvent.change(findInput(), { target: { value: "another-query-only-token" } });
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    expect(storageSet).toHaveBeenCalledOnce();
    window.dispatchEvent(new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: raw,
      storageArea: localStorage
    }));
    expect(findInput()).toHaveValue("another-query-only-token");

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.queryByRole("searchbox", { name: "Find candidates" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(findInput(), { target: { value: "restore-query" } });
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    const restoreDialog = screen.getByRole("alertdialog", { name: "Restore the saved browser draft?" });
    fireEvent.click(within(restoreDialog).getByRole("button", { name: "Restore saved draft" }));
    expect(findInput()).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Saved Rival");

    fireEvent.change(findInput(), { target: { value: "clear-keeps-query" } });
    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    const clearDialog = screen.getByRole("alertdialog", { name: "Clear the saved browser draft?" });
    fireEvent.click(within(clearDialog).getByRole("button", { name: "Clear saved draft" }));
    expect(findInput()).toHaveValue("clear-keeps-query");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
  });

  it("preserves process-memory find across App modes without additional requests", async () => {
    const fetchMock = installAppFetch();
    render(<App />);
    await openMode("Manual Intake");
    submitCompetitorBatch([competitorRow("Mode Needle")]);
    fireEvent.change(findInput(), { target: { value: "mode needle" } });
    const callsBeforeSwitch = fetchMock.mock.calls.length;

    await openMode("Custom Analysis");
    await openMode("Manual Intake");
    expect(findInput()).toHaveValue("mode needle");
    expect(fetchMock).toHaveBeenCalledTimes(callsBeforeSwitch);
  });

  it("keeps hidden approved rows and CSV order in the full-array handoff", async () => {
    const competitorNames = ["Needle Approved First", "Hidden Approved Second"];
    const competitors = competitorNames.map((name, index) => ({
      ...createCompetitorCandidate(`competitor-${index + 1}`),
      review_state: "approved_for_mapping" as const,
      name,
      genre: "Action roguelike",
      platforms: "PC",
      positioning: "Fast runs with clear choices",
      differentiators: "Responsive combat",
      source_label: `${name} source`,
      source_url: `https://example.com/handoff-${index + 1}`,
      source_type: "store page"
    }));
    const feedbackLabels = ["Needle feedback first", "Hidden feedback second"];
    const feedback = feedbackLabels.map((source_label, index) => ({
      ...createFeedbackCandidate(`feedback-${index + 1}`),
      review_state: "approved_for_mapping" as const,
      source_label,
      feedback: source_label
    }));
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 3,
      next_feedback_sequence: 3,
      competitors,
      feedback
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174009",
      now: () => "2026-07-22T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Find handoff fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 2 competitors and 2 feedback candidates.");

    fireEvent.change(findInput(), { target: { value: "needle" } });
    expect(filterSummary()).toHaveTextContent(
      "Find active: 2 matched under All; 4 match the review filter; 4 candidates in the workspace."
    );
    expect(screen.queryByLabelText("Competitor candidate 2 review state")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Feedback candidate 2 review state")).not.toBeInTheDocument();
    const handoff = screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" });
    expect(handoff).toBeEnabled();
    fireEvent.click(handoff);

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const payload = onRequestHandoff.mock.calls[0][0];
    expect(payload.competitorCount).toBe(2);
    expect(payload.feedbackCount).toBe(2);
    const competitorCsv = await readFile(payload.competitorFile);
    const feedbackCsv = await readFile(payload.feedbackFile);
    expect(competitorCsv.indexOf("Needle Approved First"))
      .toBeLessThan(competitorCsv.indexOf("Hidden Approved Second"));
    expect(feedbackCsv.indexOf("Needle feedback first"))
      .toBeLessThan(feedbackCsv.indexOf("Hidden feedback second"));
    expect(findInput()).toHaveValue("needle");
  });

  it("keeps hidden approved blockers authoritative instead of redefining readiness", { timeout: 90_000 }, () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch([competitorRow("Needle Complete Rival")]);
    chooseReviewState("Competitor candidate 1 review state", "approved_for_mapping");
    submitFeedbackBatch([["Needle complete feedback", "Needle complete feedback"]]);
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 2 source label"), {
      target: { value: "Hidden blocker source" }
    });
    chooseReviewState("Feedback candidate 2 review state", "approved_for_mapping");

    fireEvent.change(findInput(), { target: { value: "needle" } });
    expect(screen.queryByLabelText("Feedback candidate 2 review state")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Approved candidate mapping blockers")).toHaveTextContent(
      "Feedback candidate 2: Feedback"
    );
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" }))
      .toBeDisabled();
    expect(filterButton("Approved with blockers")).toHaveTextContent("1");
  });
});

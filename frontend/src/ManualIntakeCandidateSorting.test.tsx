import { fireEvent, render as testingLibraryRender, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./LegacyWorkbenchApp";
import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";
import {
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  createFirstManualIntakeDraft
} from "./manualIntakeDraft";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type { ManualIntakeFiles } from "./manualIntake";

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

function competitorBatchRow(name: string): string {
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

function submitCompetitorBatch(names: string[]): void {
  const entry = within(sectionForHeading("Competitor candidate entry"));
  fireEvent.change(entry.getByLabelText("Competitor batch"), {
    target: { value: names.map(competitorBatchRow).join("\n") }
  });
  fireEvent.click(entry.getByRole("button", { name: "Create competitor candidates" }));
}

function submitFeedbackBatch(labels: string[]): void {
  const entry = within(sectionForHeading("Feedback candidate entry"));
  fireEvent.change(entry.getByLabelText("Feedback batch"), {
    target: {
      value: labels.map((label) => `${label}\t${label} feedback text.`).join("\n")
    }
  });
  fireEvent.click(entry.getByRole("button", { name: "Create feedback candidates" }));
}

function chooseReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  const heading = accessibleName.startsWith("Competitor")
    ? "Competitor mapping candidates"
    : "Player-feedback mapping candidates";
  const trigger = within(sectionForHeading(heading)).getByLabelText(accessibleName);
  fireEvent.mouseDown(trigger);
  fireEvent.click(screen.getByRole("option", { name: REVIEW_LABELS[state] }));
}

function chooseSort(
  accessibleName: "Sort competitor candidates" | "Sort feedback candidates",
  value: "original" | "review_state" | "mapping_readiness" | "primary_label"
): HTMLSelectElement {
  const heading = accessibleName === "Sort competitor candidates"
    ? "Competitor mapping candidates"
    : "Player-feedback mapping candidates";
  const select = within(sectionForHeading(heading))
    .getByRole("combobox", { name: accessibleName }) as HTMLSelectElement;
  fireEvent.change(select, { target: { value } });
  return select;
}

function cardNumbers(type: "Competitor" | "Feedback"): number[] {
  const heading = type === "Competitor"
    ? "Competitor mapping candidates"
    : "Player-feedback mapping candidates";
  return within(sectionForHeading(heading)).queryAllByText(
    new RegExp(`^${type} candidate \\d+$`),
    { selector: "legend" }
  ).map((legend) => Number(legend.textContent?.match(/\d+$/)?.[0]));
}

function readableFile(value: string, name: string, type: string): File {
  const payload = new TextEncoder().encode(value);
  const buffer = payload.buffer.slice(
    payload.byteOffset,
    payload.byteOffset + payload.byteLength
  ) as ArrayBuffer;
  const file = new File([buffer], name, { type });
  Object.defineProperty(file, "arrayBuffer", {
    configurable: true,
    value: vi.fn(async () => buffer.slice(0))
  });
  return file;
}

function competitorCsvFile(names: string[], name = "competitors.csv"): File {
  const header =
    "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type";
  const rows = names.map((candidateName) => [
    candidateName,
    "Action roguelike",
    "PC; Nintendo Switch",
    "Fast runs with clear choices",
    "Responsive combat; Route variety",
    `${candidateName} source`,
    `https://example.com/${candidateName.toLowerCase().replaceAll(" ", "-")}`,
    "store page"
  ].map((value) => `"${value.replaceAll('"', '""')}"`).join(","));
  return readableFile(`${header}\r\n${rows.join("\r\n")}\r\n`, name, "text/csv");
}

function selectImportFile(label: string, file: File): void {
  const heading = label === "Competitor CSV file"
    ? "Competitor candidate file import"
    : "Feedback candidate file import";
  fireEvent.change(within(sectionForHeading(heading)).getByLabelText(label), {
    target: { files: [file] }
  });
}

function savedDraftFixture(
  competitorReviewStates?: ManualIntakeReviewState[],
  includeFeedback = true
): void {
  const competitorNames = competitorReviewStates
    ? competitorReviewStates.map((_, index) => `Review ${index + 1}`)
    : ["Saved Zulu", "Saved Alpha"];
  const competitors = competitorNames.map((name, index) => ({
    ...createCompetitorCandidate(`competitor-${index + 1}`),
    name,
    genre: "Action roguelike",
    platforms: "PC",
    positioning: "Fast runs",
    differentiators: "Responsive combat",
    source_label: `${name} source`,
    source_url: `https://example.com/saved-${index + 1}`,
    source_type: "store page",
    review_state: competitorReviewStates?.[index] ?? "candidate"
  }));
  const feedback = ["Saved Zulu source", "Saved Alpha source"]
    .slice(0, includeFeedback ? 2 : 0)
    .map((source_label, index) => ({
      ...createFeedbackCandidate(`feedback-${index + 1}`),
      source_label,
      feedback: `Saved feedback ${index + 1}.`
    }));
  const result = createFirstManualIntakeDraft({
    next_competitor_sequence: competitors.length + 1,
    next_feedback_sequence: 3,
    competitors,
    feedback
  }, {
    randomUUID: () => "123e4567-e89b-42d3-a456-426614174008",
    now: () => "2026-07-22T00:00:00.000Z"
  });
  if (!result.ok) throw new Error(`Sorting fixture failed: ${result.code}`);
  localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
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
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    const payload = path === "/api/health" ? health : examples;
    return Promise.resolve(new Response(JSON.stringify(payload), {
      headers: { "Content-Type": "application/json" }
    }));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Manual Intake candidate sorting integration", { timeout: 60_000 }, () => {
  it("renders independent accessible native selects with exact modes and side-effect-free focus", () => {
    const { container } = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    const competitor = screen.getByRole("combobox", {
      name: "Sort competitor candidates"
    }) as HTMLSelectElement;
    const feedback = screen.getByRole("combobox", {
      name: "Sort feedback candidates"
    }) as HTMLSelectElement;

    expect(competitor).toHaveAttribute("id", "manual-intake-competitor-sort");
    expect(feedback).toHaveAttribute("id", "manual-intake-feedback-sort");
    expect(competitor).toHaveAttribute("aria-describedby", "manual-intake-competitor-sort-help");
    expect(feedback).toHaveAttribute("aria-describedby", "manual-intake-feedback-sort-help");
    expect(within(competitor).getAllByRole("option").map((option) => option.textContent)).toEqual([
      "Original order",
      "Review state",
      "Mapping readiness",
      "Primary label A–Z"
    ]);
    expect(competitor).toHaveValue("original");
    expect(feedback).toHaveValue("original");

    competitor.focus();
    chooseSort("Sort competitor candidates", "review_state");
    expect(competitor).toHaveFocus();
    expect(feedback).toHaveValue("original");
    chooseSort("Sort feedback candidates", "primary_label");
    expect(competitor).toHaveValue("review_state");
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();

    const ids = [...container.querySelectorAll("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("applies exact competitor review ordering without renumbering", async () => {
    savedDraftFixture([
      "excluded",
      "approved_for_mapping",
      "deferred",
      "candidate",
      "candidate"
    ]);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 5 competitors and 2 feedback candidates.");

    chooseSort("Sort competitor candidates", "review_state");
    expect(cardNumbers("Competitor")).toEqual([4, 5, 2, 3, 1]);
  });

  it("applies exact competitor readiness ordering from existing missing-field rules", async () => {
    const completeFields = {
      genre: "Action roguelike",
      platforms: "PC",
      positioning: "Fast runs",
      differentiators: "Responsive combat",
      source_label: "Readiness source",
      source_url: "https://example.com/readiness",
      source_type: "store page"
    };
    const competitors = [
      { ...createCompetitorCandidate("competitor-1"), ...completeFields, name: "Partial first", genre: "" },
      createCompetitorCandidate("competitor-2"),
      { ...createCompetitorCandidate("competitor-3"), ...completeFields, name: "Complete third" }
    ];
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 4,
      next_feedback_sequence: 1,
      competitors,
      feedback: []
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174011",
      now: () => "2026-07-22T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Readiness fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 3 competitors and 0 feedback candidates.");

    chooseSort("Sort competitor candidates", "mapping_readiness");
    expect(cardNumbers("Competitor")).toEqual([3, 1, 2]);
  });

  // Existing section caches preserved the full five-card interaction at 63.75 s.
  it("applies competitor primary-label and Original ordering without renumbering", { timeout: 120_000 }, () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch(["Zulu", "alpha", "Beta", "ALPHA"]);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByLabelText("Competitor candidate 5 name")).toBeInTheDocument();

    const sort = chooseSort("Sort competitor candidates", "primary_label");
    expect(cardNumbers("Competitor")).toEqual([2, 4, 3, 1, 5]);
    expect(sort).toBeInTheDocument();
    expect(sort).toHaveAccessibleName("Sort competitor candidates");
    fireEvent.change(sort, { target: { value: "original" } });
    expect(cardNumbers("Competitor")).toEqual([1, 2, 3, 4, 5]);
  });

  it("composes feedback sorting after filter and find while counts and no-results semantics stay unchanged", async () => {
    const feedback = [
      {
        ...createFeedbackCandidate("feedback-1"),
        review_state: "deferred" as const,
        source_label: "Zulu Needle",
        feedback: "Zulu Needle feedback text."
      },
      {
        ...createFeedbackCandidate("feedback-2"),
        source_label: "alpha Needle",
        feedback: "alpha Needle feedback text."
      },
      { ...createFeedbackCandidate("feedback-3"), source_label: "Beta Other" },
      { ...createFeedbackCandidate("feedback-4"), source_label: "Partial source" },
      createFeedbackCandidate("feedback-5")
    ];
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 1,
      next_feedback_sequence: 6,
      competitors: [],
      feedback
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174012",
      now: () => "2026-07-22T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Feedback composition fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 0 competitors and 5 feedback candidates.");
    expect(screen.getByLabelText("Feedback candidate 4 source label")).toBeInTheDocument();

    chooseSort("Sort feedback candidates", "mapping_readiness");
    expect(cardNumbers("Feedback")).toEqual([1, 2, 3, 4, 5]);
    chooseSort("Sort feedback candidates", "primary_label");
    expect(cardNumbers("Feedback")).toEqual([2, 3, 4, 1, 5]);
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("original");

    fireEvent.click(screen.getByLabelText("Deferred", { selector: "button" }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Find candidates" }), {
      target: { value: "needle" }
    });
    expect(screen.getByRole("status", { name: "Manual Intake filter summary" }))
      .toHaveTextContent(
        "Find active: 1 matched under Deferred; 1 match the review filter; 5 candidates in the workspace."
      );
    expect(cardNumbers("Feedback")).toEqual([1]);

    fireEvent.change(screen.getByRole("searchbox", { name: "Find candidates" }), {
      target: { value: "absent" }
    });
    expect(screen.getByText("No player-feedback candidates match the current filter and find."))
      .toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("primary_label");
  });

  it("preserves ID-keyed selection, collapse, sorted-key focus, and selected review actions", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch(["Zulu", "Alpha"]);
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 2" }));

    const sort = screen.getByRole("combobox", {
      name: "Sort competitor candidates"
    }) as HTMLSelectElement;
    sort.focus();
    chooseSort("Sort competitor candidates", "primary_label");
    expect(sort).toHaveFocus();
    expect(cardNumbers("Competitor")).toEqual([2, 1]);
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();
    expect(screen.getByRole("button", { name: "Expand competitor candidate 2" }))
      .toBeInTheDocument();

    const name = screen.getByLabelText("Competitor candidate 1 name");
    name.focus();
    fireEvent.change(name, { target: { value: "Aardvark" } });
    expect(name).toHaveFocus();
    expect(name).toHaveAttribute("id", "competitor-1-name");
    expect(cardNumbers("Competitor")).toEqual([1, 2]);
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();

    fireEvent.change(screen.getByRole("combobox", { name: "Target review state" }), {
      target: { value: "deferred" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply selected review state" }));
    const dialog = screen.getByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm selected review state" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(screen.getByLabelText("Competitor candidate 1 review state"))
      .toHaveTextContent("Deferred");
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
  });

  it("preserves active competitor sort across add, batch, successful import, and atomic import failure", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const competitorEntry = within(sectionForHeading("Competitor candidate entry"));
    const competitorImport = within(sectionForHeading("Competitor candidate file import"));
    fireEvent.click(competitorEntry.getByRole("button", { name: "Add competitor candidate" }));
    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
    chooseSort("Sort competitor candidates", "primary_label");

    expect(competitorReview.getByLabelText("Competitor candidate 1 name")).toBeInTheDocument();
    submitCompetitorBatch(["Alpha batch"]);
    await waitFor(() => expect(
      competitorReview.getByLabelText("Competitor candidate 2 name")
    ).toHaveFocus());
    expect(cardNumbers("Competitor")).toEqual([2, 1]);

    const imported = competitorCsvFile(["Beta import"]);
    selectImportFile("Competitor CSV file", imported);
    fireEvent.click(competitorImport.getByRole("button", {
      name: "Import competitor candidates"
    }));
    await waitFor(() => expect(
      competitorReview.getByLabelText("Competitor candidate 3 name")
    ).toHaveFocus());
    expect(cardNumbers("Competitor")).toEqual([2, 3, 1]);

    const invalid = readableFile("name\r\nPRIVATE_INVALID_ROW\r\n", "invalid.csv", "text/csv");
    selectImportFile("Competitor CSV file", invalid);
    fireEvent.click(competitorImport.getByRole("button", {
      name: "Import competitor candidates"
    }));
    await within(sectionForHeading("Competitor candidate file import")).findByRole("alert");
    expect(cardNumbers("Competitor")).toEqual([2, 3, 1]);
    expect(competitorReview.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
  });

  it("preserves active feedback sort across TXT and CSV imports", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Seed feedback" }
    });
    chooseSort("Sort feedback candidates", "primary_label");

    const feedbackTxt = readableFile(
      "Zulu TXT\tZulu TXT feedback.\r\nAlpha TXT\tAlpha TXT feedback.\r\n",
      "feedback.txt",
      "text/plain"
    );
    selectImportFile("Feedback TXT or CSV file", feedbackTxt);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 2 source label")).toHaveFocus());
    expect(cardNumbers("Feedback")).toEqual([3, 1, 2]);

    const feedbackCsv = readableFile(
      "source_label,feedback\r\nBeta CSV,Beta CSV feedback.\r\n",
      "feedback.csv",
      "text/csv"
    );
    selectImportFile("Feedback TXT or CSV file", feedbackCsv);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 4 source label")).toHaveFocus());
    expect(cardNumbers("Feedback")).toEqual([3, 4, 1, 2]);
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("primary_label");
  });

  it("keeps sort out of draft dirty/storage semantics, preserves it on cancelled Restore, and resets it on successful Restore and Reset", async () => {
    savedDraftFixture();
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    chooseSort("Sort competitor candidates", "primary_label");
    chooseSort("Sort feedback candidates", "review_state");

    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    let dialog = screen.getByRole("alertdialog", { name: "Restore the saved browser draft?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("review_state");

    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    dialog = screen.getByRole("alertdialog", { name: "Restore the saved browser draft?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 2 competitors and 2 feedback candidates.");
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("original");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("original");

    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    chooseSort("Sort competitor candidates", "primary_label");
    chooseSort("Sort feedback candidates", "mapping_readiness");
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).not.toContain("sort");

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.queryByRole("combobox", { name: "Sort competitor candidates" }))
      .not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("original");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("original");
  });

  it("preserves sort through explicit Replace and Clear without serializing it", async () => {
    savedDraftFixture();
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    chooseSort("Sort competitor candidates", "primary_label");
    chooseSort("Sort feedback candidates", "review_state");

    fireEvent.click(screen.getByRole("button", { name: "Replace saved draft" }));
    let dialog = screen.getByRole("alertdialog", { name: "Replace the saved browser draft?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Replace saved draft" }));
    await screen.findByText("Saved revision 2.");
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("review_state");
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).not.toContain("sort");

    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    dialog = screen.getByRole("alertdialog", { name: "Clear the saved browser draft?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Clear saved draft" }));
    await screen.findByText("No saved draft. Current workspace is unsaved.");
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("review_state");
  });

  it("keeps generated Files in authoritative order and includes approved rows hidden by the view", async () => {
    const competitorNames = ["Zulu original first", "Alpha original second"];
    const competitors = competitorNames.map((name, index) => ({
      ...createCompetitorCandidate(`competitor-${index + 1}`),
      review_state: "approved_for_mapping" as const,
      name,
      genre: "Action roguelike",
      platforms: "PC",
      positioning: "Fast runs",
      differentiators: "Responsive combat",
      source_label: `${name} source`,
      source_url: `https://example.com/generated-${index + 1}`,
      source_type: "store page"
    }));
    const feedbackLabels = ["Zulu feedback first", "Alpha feedback second"];
    const feedback = feedbackLabels.map((source_label, index) => ({
      ...createFeedbackCandidate(`feedback-${index + 1}`),
      review_state: "approved_for_mapping" as const,
      source_label,
      feedback: `${source_label} feedback text.`
    }));
    const result = createFirstManualIntakeDraft({
      next_competitor_sequence: 3,
      next_feedback_sequence: 3,
      competitors,
      feedback
    }, {
      randomUUID: () => "123e4567-e89b-42d3-a456-426614174010",
      now: () => "2026-07-22T00:00:00.000Z"
    });
    if (!result.ok) throw new Error(`Sorting handoff fixture failed: ${result.code}`);
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
    const onRequestHandoff = vi.fn<(files: ManualIntakeFiles) => void>();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByText("Draft restored. Saved revision 1; 2 competitors and 2 feedback candidates.");
    chooseSort("Sort competitor candidates", "primary_label");
    chooseSort("Sort feedback candidates", "primary_label");
    expect(cardNumbers("Competitor")).toEqual([2, 1]);
    expect(cardNumbers("Feedback")).toEqual([2, 1]);

    fireEvent.click(screen.getByLabelText("Deferred", { selector: "button" }));
    expect(cardNumbers("Competitor")).toEqual([]);
    fireEvent.click(screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    }));
    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const files = onRequestHandoff.mock.calls[0][0];
    const competitorCsv = await readFile(files.competitorFile);
    const feedbackCsv = await readFile(files.feedbackFile);
    expect(competitorCsv.indexOf("Zulu original first"))
      .toBeLessThan(competitorCsv.indexOf("Alpha original second"));
    expect(feedbackCsv.indexOf("Zulu feedback first"))
      .toBeLessThan(feedbackCsv.indexOf("Alpha feedback second"));
    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("primary_label");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("primary_label");
  });

  it("preserves both sort modes across Advanced tool round trips without extra requests", async () => {
    const fetchMock = installAppFetch();
    render(<App />);
    await screen.findByText("Backend available", {}, { timeout: 5_000 });
    const initialRequestCount = fetchMock.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    await screen.findByRole("heading", { name: "Advanced tools" }, { timeout: 5_000 });
    fireEvent.click(await screen.findByRole(
      "button",
      { name: "Open Manual research" },
      { timeout: 5_000 }
    ));
    await screen.findByRole("heading", { name: "Manual research" }, { timeout: 5_000 });
    fireEvent.click(await screen.findByRole(
      "button",
      { name: "Open manual research tools" },
      { timeout: 5_000 }
    ));
    submitCompetitorBatch(["Mode rival"]);
    submitFeedbackBatch(["Mode feedback"]);
    chooseSort("Sort competitor candidates", "review_state");
    chooseSort("Sort feedback candidates", "mapping_readiness");
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    await screen.findByRole("heading", { name: "Advanced tools" }, { timeout: 5_000 });
    fireEvent.click(await screen.findByRole(
      "button",
      { name: "Open Custom analysis" },
      { timeout: 5_000 }
    ));
    await screen.findByRole(
      "heading",
      { name: "Custom analysis" },
      { timeout: 15_000 }
    );
    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    await screen.findByRole("heading", { name: "Advanced tools" }, { timeout: 5_000 });
    fireEvent.click(await screen.findByRole(
      "button",
      { name: "Open Manual research" },
      { timeout: 5_000 }
    ));
    await screen.findByRole("heading", { name: "Manual research" }, { timeout: 5_000 });

    expect(screen.getByRole("combobox", { name: "Sort competitor candidates" }))
      .toHaveValue("review_state");
    expect(screen.getByRole("combobox", { name: "Sort feedback candidates" }))
      .toHaveValue("mapping_readiness");
    expect(fetchMock).toHaveBeenCalledTimes(initialRequestCount);
  });
});

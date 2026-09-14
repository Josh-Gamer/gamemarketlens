import { fireEvent, render as testingLibraryRender, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  manualIntakeReadiness,
  planSelectedReviewAction,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeHandoffBlocker
} from "./manualIntake";
import {
  manualIntakeMappingControlId,
  resolveManualIntakeHandoffBlocker
} from "./manualIntakeBlockerNavigation";
import {
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  createFirstManualIntakeDraft
} from "./manualIntakeDraft";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";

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

const originalScrollIntoView = Object.getOwnPropertyDescriptor(
  HTMLElement.prototype,
  "scrollIntoView"
);

function completeCompetitor(
  id: string,
  name: string,
  reviewState: CompetitorMappingCandidate["review_state"] = "approved_for_mapping"
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    review_state: reviewState,
    name,
    genre: "Action roguelike",
    platforms: "PC\nNintendo Switch",
    positioning: "Fast runs with clear choices",
    differentiators: "Responsive combat\nRoute variety",
    source_label: `${name} source`,
    source_url: `https://example.com/${id}`,
    source_type: "store page"
  };
}

function completeFeedback(
  id: string,
  sourceLabel: string,
  reviewState: FeedbackMappingCandidate["review_state"] = "approved_for_mapping"
): FeedbackMappingCandidate {
  return {
    ...createFeedbackCandidate(id),
    review_state: reviewState,
    source_label: sourceLabel,
    source_url: `https://example.com/${id}`,
    source_type: "community post",
    feedback: `${sourceLabel} feedback text.`
  };
}

function navigationCollections(): {
  competitors: CompetitorMappingCandidate[];
  feedback: FeedbackMappingCandidate[];
} {
  return {
    competitors: [
      { ...completeCompetitor("competitor-1", "Target competitor"), name: "" },
      completeCompetitor("competitor-2", "Other competitor", "deferred")
    ],
    feedback: [
      { ...completeFeedback("feedback-1", "Target feedback source"), source_label: "" },
      completeFeedback("feedback-2", "Other feedback", "deferred")
    ]
  };
}

function storeDraft(
  competitors: CompetitorMappingCandidate[],
  feedback: FeedbackMappingCandidate[]
): void {
  const result = createFirstManualIntakeDraft({
    next_competitor_sequence: competitors.length + 1,
    next_feedback_sequence: feedback.length + 1,
    competitors,
    feedback
  }, {
    now: () => "2026-07-24T00:00:00.000Z",
    randomUUID: () => "11111111-1111-4111-8111-111111111111"
  });
  if (!result.ok) throw new Error(`Draft fixture failed: ${result.code}`);
  localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, result.serialized);
}

function renderNavigationWorkspace(onRequestHandoff = vi.fn()) {
  const collections = navigationCollections();
  storeDraft(collections.competitors, collections.feedback);
  render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
  fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
  return { ...collections, onRequestHandoff };
}

function filterButton(label: string): HTMLElement {
  return within(sectionForHeading("Candidate review view"))
    .getByLabelText(label, { selector: "button" });
}

function chooseSort(
  name: "Sort competitor candidates" | "Sort feedback candidates",
  value: "review_state" | "mapping_readiness" | "primary_label"
): HTMLSelectElement {
  const heading = name === "Sort competitor candidates"
    ? "Competitor mapping candidates"
    : "Player-feedback mapping candidates";
  const select = within(sectionForHeading(heading))
    .getByRole("combobox", { name }) as HTMLSelectElement;
  fireEvent.change(select, { target: { value } });
  return select;
}

function aggregateBlocker(type: "Competitor" | "Feedback", number: number): HTMLElement {
  return within(sectionForHeading("Send to analysis")).getByRole("button", {
    name: new RegExp(`^${type} candidate ${number}:`)
  });
}

function workflowStatus(): HTMLElement {
  return within(sectionForHeading("Send to analysis"))
    .getByRole("status", { name: "Manual Intake workflow status" });
}

function filterSummary(): HTMLElement {
  return within(sectionForHeading("Candidate review view"))
    .getByRole("status", { name: "Manual Intake filter summary" });
}

function readFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result)));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(file);
  });
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn(),
    writable: true
  });
});

afterEach(() => {
  if (originalScrollIntoView) {
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", originalScrollIntoView);
  } else {
    delete (HTMLElement.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  }
});

describe("Manual Intake handoff blocker resolution", () => {
  it("uses stable IDs and current source order while preserving the existing missing-field helpers", () => {
    const { competitors, feedback } = navigationCollections();
    const before = JSON.stringify({ competitors, feedback });
    const readiness = manualIntakeReadiness(competitors, feedback);

    expect(readiness.approvedMappingBlockers).toEqual([
      {
        candidateId: "competitor-1",
        candidateType: "Competitor",
        candidateNumber: 1,
        missingFields: ["Name"]
      },
      {
        candidateId: "feedback-1",
        candidateType: "Feedback",
        candidateNumber: 1,
        missingFields: ["Source label"]
      }
    ]);

    const staleDisplayBlocker: ManualIntakeHandoffBlocker = {
      candidateId: "competitor-1",
      candidateType: "Competitor",
      candidateNumber: 99,
      missingFields: ["Source URL"]
    };
    expect(resolveManualIntakeHandoffBlocker(staleDisplayBlocker, competitors, feedback)).toEqual({
      ok: true,
      target: {
        candidate: competitors[0],
        candidateId: "competitor-1",
        candidateNumber: 1,
        candidateType: "Competitor",
        firstMissingField: "Name",
        targetControlId: "competitor-1-name"
      }
    });
    expect(resolveManualIntakeHandoffBlocker(
      readiness.approvedMappingBlockers[1],
      competitors,
      feedback
    )).toMatchObject({
      ok: true,
      target: {
        candidateId: "feedback-1",
        candidateNumber: 1,
        firstMissingField: "Source label",
        targetControlId: "feedback-1-source-label"
      }
    });
    expect(JSON.stringify({ competitors, feedback })).toBe(before);
  });

  it("fails closed for stale identity, family, review state, completeness, and field targets", () => {
    const { competitors, feedback } = navigationCollections();
    const missing: ManualIntakeHandoffBlocker = {
      candidateId: "competitor-404",
      candidateType: "Competitor",
      candidateNumber: 1,
      missingFields: ["Name"]
    };
    expect(resolveManualIntakeHandoffBlocker(missing, competitors, feedback)).toEqual({
      ok: false,
      reason: "candidate_not_found"
    });
    expect(resolveManualIntakeHandoffBlocker(
      { ...missing, candidateId: "feedback-1" },
      competitors,
      feedback
    )).toEqual({ ok: false, reason: "wrong_candidate_type" });
    expect(resolveManualIntakeHandoffBlocker(
      { ...missing, candidateId: "competitor-2" },
      competitors,
      feedback
    )).toEqual({ ok: false, reason: "candidate_not_approved" });
    expect(resolveManualIntakeHandoffBlocker(
      { ...missing, candidateId: "competitor-3" },
      [...competitors, completeCompetitor("competitor-3", "Complete competitor")],
      feedback
    )).toEqual({ ok: false, reason: "candidate_complete" });
    expect(manualIntakeMappingControlId("Competitor", "competitor-1", "Unknown")).toBeNull();
    expect(manualIntakeMappingControlId("Feedback", "feedback-1", "Unknown")).toBeNull();
  });

  it("keeps selected-review blockers ID-free and separate from handoff navigation", () => {
    const { competitors, feedback } = navigationCollections();
    const result = planSelectedReviewAction(
      competitors,
      feedback,
      new Set(["competitor-1"]),
      "approved_for_mapping"
    );
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.blockers).toEqual([{
      candidateType: "Competitor",
      candidateNumber: 1,
      missingFields: ["Name"]
    }]);
    expect(result.blockers[0]).not.toHaveProperty("candidateId");
  });
});

describe("Manual Intake handoff blocker navigation", { timeout: 60_000 }, () => {
  it("keeps selected-review blockers plain text while aggregate blockers are native actions", () => {
    const { competitors } = navigationCollections();
    storeDraft([competitors[0]], []);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.change(screen.getByLabelText("Target review state"), {
      target: { value: "approved_for_mapping" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply selected review state" }));

    const selectedBlocker = screen.getByRole("alert", {
      name: "Selected candidates cannot be Approved for mapping"
    });
    expect(within(selectedBlocker).queryByRole("button")).not.toBeInTheDocument();
    expect(aggregateBlocker("Competitor", 1)).toBeInTheDocument();
  });

  it("preserves a visible view, selection, and filter announcement while expanding the target", () => {
    const { competitors, feedback } = navigationCollections();
    storeDraft(competitors, [feedback[0]]);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    const competitorSort = chooseSort("Sort competitor candidates", "review_state");
    const feedbackSort = chooseSort("Sort feedback candidates", "primary_label");
    fireEvent.click(filterButton("Approved with blockers"));
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Completed feedback source" }
    });
    const preservedAnnouncement =
      "Feedback candidate 1 no longer matches the Approved with blockers filter.";
    expect(filterSummary()).toHaveTextContent(preservedAnnouncement);
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    const target = screen.getByLabelText("Competitor candidate 1 name", {
      selector: "input"
    }) as HTMLInputElement;
    const focus = vi.spyOn(target, "focus");
    const scroll = vi.spyOn(target, "scrollIntoView");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const pushState = vi.spyOn(history, "pushState");
    const replaceState = vi.spyOn(history, "replaceState");
    const href = location.href;

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("Approved with blockers")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("");
    expect(filterSummary()).toHaveTextContent(
      `Showing 1 of 3 candidates: Approved with blockers. ${preservedAnnouncement}`
    );
    expect(competitorSort).toHaveValue("review_state");
    expect(feedbackSort).toHaveValue("primary_label");
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();
    expect(screen.getByText("1 selected", { exact: true })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toBeInTheDocument();
    expect(target).toHaveFocus();
    expect(scroll).toHaveBeenCalledOnce();
    expect(scroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
    expect(target).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 review state"))
      .toHaveTextContent("Approved for mapping");
    expect(workflowStatus()).toHaveTextContent(
      "Opened Competitor candidate 1 and focused Name. The review filter was preserved. " +
      "The candidate find was preserved. Selection was preserved. Both sort modes were preserved; " +
      "no review states or candidate fields were changed."
    );
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(location.href).toBe(href);
  });

  // Cached/scoped section queries still took 83.38 s in the full parallel run.
  it("clears a stale filter announcement when blocker navigation reconciles the view", { timeout: 120_000 }, () => {
    const { feedback } = navigationCollections();
    const competitors = [
      { ...completeCompetitor("competitor-1", "Target competitor", "candidate"), name: "" },
      completeCompetitor("competitor-2", "Other competitor", "candidate")
    ];
    storeDraft(competitors, feedback);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.click(screen.getByRole("button", { name: "Collapse feedback candidate 1" }));
    const competitorSort = chooseSort("Sort competitor candidates", "primary_label");
    const feedbackSort = chooseSort("Sort feedback candidates", "mapping_readiness");
    fireEvent.click(filterButton("Candidate"));
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 2"));
    fireEvent.mouseDown(screen.getByLabelText("Competitor candidate 1 review state"));
    fireEvent.click(screen.getByRole("option", { name: "Approved for mapping" }));
    const staleAnnouncement =
      "Competitor candidate 1 no longer matches the Candidate filter.";
    expect(filterSummary()).toHaveTextContent(
      `Showing 1 of 4 candidates: Candidate. ${staleAnnouncement}`
    );
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const pushState = vi.spyOn(history, "pushState");
    const replaceState = vi.spyOn(history, "replaceState");
    const href = location.href;

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("Approved with blockers")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("");
    const reconciledSummary = filterSummary();
    expect(reconciledSummary).toHaveTextContent(
      "Showing 2 of 4 candidates: Approved with blockers."
    );
    expect(reconciledSummary).not.toHaveTextContent(staleAnnouncement);
    expect(competitorSort).toHaveValue("primary_label");
    expect(feedbackSort).toHaveValue("mapping_readiness");
    expect(screen.getByText("0 selected", { exact: true })).toBeInTheDocument();
    expect(screen.queryByLabelText("Select Competitor candidate 2")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Expand feedback candidate 1" }))
      .toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 source label"))
      .toHaveValue("Target competitor source");
    expect(screen.getByLabelText("Competitor candidate 1 review state"))
      .toHaveTextContent("Approved for mapping");
    expect(workflowStatus()).toHaveTextContent(
      "Opened Competitor candidate 1 and focused Name. " +
      "The view changed to Approved with blockers. The candidate find was preserved. " +
      "Selection was cleared. Both sort modes were preserved; " +
      "no review states or candidate fields were changed."
    );
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(location.href).toBe(href);
  });

  it("switches a hiding filter, preserves find and sorts, clears selection once, and focuses the target", () => {
    renderNavigationWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    fireEvent.click(filterButton("Deferred"));
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 2"));
    const competitorSort = chooseSort("Sort competitor candidates", "primary_label");
    const feedbackSort = chooseSort("Sort feedback candidates", "mapping_readiness");

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("Approved with blockers")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("");
    expect(competitorSort).toHaveValue("primary_label");
    expect(feedbackSort).toHaveValue("mapping_readiness");
    expect(screen.queryByLabelText("Select Competitor candidate 2")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus();
    expect(workflowStatus()).toHaveTextContent(
      "The view changed to Approved with blockers. The candidate find was preserved. Selection was cleared."
    );
  });

  it("clears a hiding find while preserving the visible filter and both sorts", { timeout: 120_000 }, () => {
    renderNavigationWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    fireEvent.change(screen.getByLabelText("Find candidates"), { target: { value: "Other competitor" } });
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 2"));
    const competitorSort = chooseSort("Sort competitor candidates", "mapping_readiness");
    const feedbackSort = chooseSort("Sort feedback candidates", "review_state");

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("All")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("");
    expect(competitorSort).toHaveValue("mapping_readiness");
    expect(feedbackSort).toHaveValue("review_state");
    expect(screen.getByLabelText("Select Competitor candidate 2")).not.toBeChecked();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus();
    expect(workflowStatus()).toHaveTextContent(
      "The review filter was preserved. The candidate find was cleared. Selection was cleared."
    );
  });

  it("reconciles both filter and find atomically and reports when no selection needed clearing", () => {
    renderNavigationWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    fireEvent.click(filterButton("Deferred"));
    fireEvent.change(screen.getByLabelText("Find candidates"), { target: { value: "Other competitor" } });

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("Approved with blockers")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus();
    expect(workflowStatus()).toHaveTextContent(
      "The view changed to Approved with blockers. The candidate find was cleared. " +
      "No selection needed clearing."
    );
  });

  it("opens a feedback blocker at the canonical first missing feedback field", () => {
    renderNavigationWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Collapse feedback candidate 1" }));

    fireEvent.click(aggregateBlocker("Feedback", 1));

    expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveFocus();
    expect(screen.getByRole("button", { name: "Collapse feedback candidate 1" }))
      .toBeInTheDocument();
    expect(workflowStatus()).toHaveTextContent(
      "Opened Feedback candidate 1 and focused Source label."
    );
  });

  it("fails closed and restores the prior filter announcement with the complete view state", () => {
    const { competitors } = navigationCollections();
    const rollbackCompetitors = [
      competitors[0],
      {
        ...completeCompetitor("competitor-2", "Needle source", "candidate"),
        source_label: "Competitor 2 provenance"
      },
      {
        ...completeCompetitor("competitor-3", "Needle selected", "candidate"),
        source_label: "Competitor 3 provenance"
      }
    ];
    storeDraft(rollbackCompetitors, []);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
    const reviewView = within(sectionForHeading("Candidate review view"));
    const handoff = within(sectionForHeading("Send to analysis"));
    fireEvent.click(competitorReview.getByRole("button", {
      name: "Collapse competitor candidate 1"
    }));
    const competitorSort = chooseSort("Sort competitor candidates", "mapping_readiness");
    const feedbackSort = chooseSort("Sort feedback candidates", "review_state");
    fireEvent.change(reviewView.getByLabelText("Find candidates"), {
      target: { value: "Needle" }
    });
    fireEvent.change(competitorReview.getByLabelText("Competitor candidate 2 name"), {
      target: { value: "Announcement source" }
    });
    const previousAnnouncement =
      "Competitor candidate 2 no longer matches the current find.";
    const previousFilterSummary =
      `Find active: 1 matched under All; 3 match the review filter; ` +
      `3 candidates in the workspace. ${previousAnnouncement}`;
    expect(filterSummary()).toHaveTextContent(previousFilterSummary);
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 3"));
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const pushState = vi.spyOn(history, "pushState");
    const replaceState = vi.spyOn(history, "replaceState");
    const href = location.href;
    const originalGetElementById = document.getElementById.bind(document);
    vi.spyOn(document, "getElementById").mockImplementation((id) =>
      id === "competitor-1-name" ? null : originalGetElementById(id)
    );

    fireEvent.click(aggregateBlocker("Competitor", 1));

    expect(filterButton("All")).toHaveAttribute("aria-pressed", "true");
    expect(reviewView.getByLabelText("Find candidates")).toHaveValue("Needle");
    expect(filterSummary()).toHaveTextContent(previousFilterSummary);
    expect(filterSummary().textContent?.split(previousAnnouncement)).toHaveLength(2);
    expect(competitorReview.getByLabelText("Select Competitor candidate 3")).toBeChecked();
    expect(screen.getByText("1 selected", { exact: true })).toBeInTheDocument();
    expect(competitorSort).toHaveValue("mapping_readiness");
    expect(feedbackSort).toHaveValue("review_state");
    expect(handoff.getByRole("heading", { name: "Send to analysis" })).toHaveFocus();
    expect(workflowStatus()).toHaveTextContent(
      "Mapping blocker navigation stopped because the candidate or target field is no longer available. " +
      "No filter, find, sort, collapse, selection, candidate field, or review state was changed."
    );
    expect(competitorReview.getByLabelText("Competitor candidate 3 review state"))
      .toHaveTextContent("Candidate");
    expect(competitorReview.getByLabelText("Competitor candidate 3 name"))
      .toHaveValue("Needle selected");
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(location.href).toBe(href);

    fireEvent.change(reviewView.getByLabelText("Find candidates"), { target: { value: "" } });
    expect(competitorReview.getByRole("button", { name: "Expand competitor candidate 1" }))
      .toBeInTheDocument();
    expect(competitorReview.getByLabelText("Competitor candidate 1 name")).toHaveValue("");
    expect(competitorReview.getByLabelText("Competitor candidate 1 review state"))
      .toHaveTextContent("Approved for mapping");
    expect(competitorReview.getByLabelText("Competitor candidate 2 name"))
      .toHaveValue("Announcement source");
    expect(competitorReview.getByLabelText("Competitor candidate 2 review state"))
      .toHaveTextContent("Candidate");
  });

  it("clears blockers to readiness and keeps handoff serialization in original candidate order", async () => {
    const competitors = [
      completeCompetitor("competitor-1", "Zulu Rival"),
      { ...completeCompetitor("competitor-2", "Alpha Rival"), name: "" }
    ];
    const feedback = [
      completeFeedback("feedback-1", "Zulu feedback"),
      { ...completeFeedback("feedback-2", "Alpha feedback"), source_label: "" }
    ];
    storeDraft(competitors, feedback);
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));

    fireEvent.click(aggregateBlocker("Competitor", 2));
    fireEvent.change(screen.getByLabelText("Competitor candidate 2 name"), {
      target: { value: "Alpha Rival" }
    });
    expect(aggregateBlocker("Feedback", 2)).toBeInTheDocument();
    fireEvent.click(aggregateBlocker("Feedback", 2));
    fireEvent.change(screen.getByLabelText("Feedback candidate 2 source label"), {
      target: { value: "Alpha feedback" }
    });

    expect(screen.queryByRole("list", { name: "Approved candidate mapping blockers" }))
      .not.toBeInTheDocument();
    expect(screen.getByText("Ready for handoff")).toBeInTheDocument();
    chooseSort("Sort competitor candidates", "primary_label");
    chooseSort("Sort feedback candidates", "primary_label");
    fireEvent.click(screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    }));

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const files = onRequestHandoff.mock.calls[0][0];
    expect(files).toMatchObject({ competitorCount: 2, feedbackCount: 2 });
    const competitorCsv = await readFile(files.competitorFile);
    const feedbackCsv = await readFile(files.feedbackFile);
    expect(competitorCsv.indexOf("Zulu Rival")).toBeLessThan(competitorCsv.indexOf("Alpha Rival"));
    expect(feedbackCsv.indexOf("Zulu feedback")).toBeLessThan(feedbackCsv.indexOf("Alpha feedback"));
  });
});

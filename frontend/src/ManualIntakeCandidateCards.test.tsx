import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import {
  CompetitorCandidateCard,
  FeedbackCandidateCard
} from "./ManualIntakeCandidateCards";
import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";

const REVIEW_LABELS: Record<ManualIntakeReviewState, string> = {
  candidate: "Candidate",
  approved_for_mapping: "Approved for mapping",
  deferred: "Deferred",
  excluded: "Excluded"
};

function chooseReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  const trigger = screen.getByRole("combobox", { name: accessibleName });
  fireEvent.mouseDown(trigger);
  fireEvent.click(screen.getByRole("option", { name: REVIEW_LABELS[state] }));
}

function expectReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  expect(screen.getByRole("combobox", { name: accessibleName }))
    .toHaveTextContent(REVIEW_LABELS[state]);
}

function completeCompetitor(
  update: Partial<CompetitorMappingCandidate> = {}
): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate("competitor-7"),
    review_state: "approved_for_mapping",
    name: "Synthetic Rival",
    genre: "Action roguelike",
    platforms: "PC\nNintendo Switch",
    positioning: "Fast runs with clear choices",
    differentiators: "Responsive combat\nRoute variety",
    source_label: "Synthetic competitor source",
    source_url: "https://example.com/rival",
    source_type: "store page",
    provenance_note: "Provenance stays controlled.",
    boundary_reuse_note: "Boundary stays controlled.",
    review_note: "Review stays controlled.",
    decision_reason: "Reason stays controlled.",
    ...update
  };
}

function completeFeedback(
  update: Partial<FeedbackMappingCandidate> = {}
): FeedbackMappingCandidate {
  return {
    ...createFeedbackCandidate("feedback-4"),
    review_state: "approved_for_mapping",
    source_label: "Synthetic feedback source",
    source_url: "https://example.com/review",
    source_type: "store review",
    feedback: "Combat feels responsive and varied.",
    provenance_note: "Feedback provenance.",
    boundary_reuse_note: "Feedback boundary.",
    review_note: "Feedback review.",
    decision_reason: "Feedback reason.",
    ...update
  };
}

function CompetitorHarness({
  initialCandidate = createCompetitorCandidate("competitor-7"),
  index = 0,
  onRemove = vi.fn()
}: {
  initialCandidate?: CompetitorMappingCandidate;
  index?: number;
  onRemove?: () => void;
}) {
  const [candidate, setCandidate] = useState(initialCandidate);
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [selected, setSelected] = useState(false);
  return (
    <CompetitorCandidateCard
      candidate={candidate}
      index={index}
      isCollapsed={isCollapsed}
      onChange={(update) => setCandidate((current) => ({ ...current, ...update }))}
      onRemove={onRemove}
      onSelectionChange={setSelected}
      onToggle={() => setIsCollapsed((current) => !current)}
      selected={selected}
    />
  );
}

function FeedbackHarness({
  initialCandidate = createFeedbackCandidate("feedback-4"),
  index = 0,
  onRemove = vi.fn()
}: {
  initialCandidate?: FeedbackMappingCandidate;
  index?: number;
  onRemove?: () => void;
}) {
  const [candidate, setCandidate] = useState(initialCandidate);
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [selected, setSelected] = useState(false);
  return (
    <FeedbackCandidateCard
      candidate={candidate}
      index={index}
      isCollapsed={isCollapsed}
      onChange={(update) => setCandidate((current) => ({ ...current, ...update }))}
      onRemove={onRemove}
      onSelectionChange={setSelected}
      onToggle={() => setIsCollapsed((current) => !current)}
      selected={selected}
    />
  );
}

describe("Manual Intake candidate cards", () => {
  it("renders an accessible competitor fieldset with stable fields, labels, helpers, and Candidate state", () => {
    const { container } = render(<CompetitorHarness index={2} />);
    const card = screen.getByRole("group", { name: "Competitor candidate 3" });

    expect(within(card).getByText("Competitor candidate 3", { selector: "legend" }))
      .toBeInTheDocument();
    expect(within(card).getByRole("heading", { name: "Unnamed competitor", level: 3 }))
      .toBeInTheDocument();
    expect(within(card).getAllByText("Candidate")).toHaveLength(2);

    const expectedFields = [
      ["Competitor candidate 3 name", "competitor-7-name"],
      ["Competitor candidate 3 genre", "competitor-7-genre"],
      ["Competitor candidate 3 platforms", "competitor-7-platforms"],
      ["Competitor candidate 3 positioning", "competitor-7-positioning"],
      ["Competitor candidate 3 differentiators", "competitor-7-differentiators"],
      ["Competitor candidate 3 source label", "competitor-7-source-label"],
      ["Competitor candidate 3 source URL", "competitor-7-source-url"],
      ["Competitor candidate 3 source type", "competitor-7-source-type"],
      ["Competitor candidate 3 provenance note", "competitor-7-provenance-note"],
      ["Competitor candidate 3 boundary or reuse note", "competitor-7-boundary-reuse-note"],
      ["Competitor candidate 3 review note", "competitor-7-review-note"],
      ["Competitor candidate 3 deferral or exclusion reason", "competitor-7-decision-reason"]
    ];
    for (const [name, id] of expectedFields) {
      const field = screen.getByLabelText(name);
      expect(field).toHaveAttribute("id", id);
      expect(field).not.toHaveAttribute("aria-invalid", "true");
    }

    for (const [id, label] of [
      ["competitor-7-name", "Name (required)"],
      ["competitor-7-genre", "Genre (required)"],
      ["competitor-7-platforms", "Platforms (required; one value per line)"],
      ["competitor-7-positioning", "Positioning (required)"],
      ["competitor-7-differentiators", "Differentiators (required; one value per line)"],
      ["competitor-7-source-label", "Source label (required)"],
      ["competitor-7-source-url", "Source URL (required)"],
      ["competitor-7-source-type", "Source type (optional)"]
    ]) expect(container.querySelector(`label[for="${id}"]`)).toHaveTextContent(label);

    const sourceUrl = screen.getByLabelText("Competitor candidate 3 source URL");
    const sourceHelper = screen.getByText(
      "Required for competitor mapping metadata. The URL is not fetched or validated."
    );
    expect(sourceUrl).toHaveAttribute("aria-describedby", sourceHelper.id);

    const review = screen.getByRole("combobox", {
      name: "Competitor candidate 3 review state"
    });
    expect(review).toHaveAttribute("id", "competitor-7-review-state");
    const reviewHelper = screen.getByText(
      "Approved for mapping controls inclusion in the generated CSV only. It is not evidence acceptance."
    );
    expect(review).toHaveAttribute("aria-describedby", reviewHelper.id);
    expect(document.getElementById("competitor-7-review-state-label"))
      .toHaveTextContent("Review state");
    fireEvent.mouseDown(review);
    expect(screen.getAllByRole("option").map((option) => option.textContent)).toEqual([
      "Candidate",
      "Approved for mapping",
      "Deferred",
      "Excluded"
    ]);
    fireEvent.click(screen.getByRole("option", { name: "Candidate" }));

    const readiness = screen.getByText("Not selected for mapping.");
    expect(readiness.closest('[aria-live]')).toBeNull();
    expect(readiness.closest('[role="alert"]')).toBeNull();
    expect(screen.getByText(/Analyst-only notes are optional/)).toBeInTheDocument();

    const ids = [...container.querySelectorAll("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("renders feedback Candidate readiness and helper contracts", () => {
    const { container } = render(<FeedbackHarness />);
    expect(screen.getByText("Not selected for mapping.")).toBeInTheDocument();

    const review = screen.getByRole("combobox", {
      name: "Feedback candidate 1 review state"
    });
    const reviewHelper = screen.getByText(
      "Approved for mapping controls inclusion in the generated CSV only. It is not evidence acceptance."
    );
    expect(review).toHaveAttribute("aria-describedby", reviewHelper.id);
    expect(screen.getByText(/Analyst-only notes are optional/)).toBeInTheDocument();
    expect(container.querySelector('label[for="feedback-4-decision-reason"]')).toHaveTextContent(
      "Deferral / exclusion reason (optional; for Deferred or Excluded decisions only)"
    );
  });

  it("marks only incomplete Approved required fields invalid and returns focus to review state", async () => {
    render(<CompetitorHarness />);
    chooseReviewState(
      "Competitor candidate 1 review state",
      "approved_for_mapping"
    );

    for (const name of [
      "Competitor candidate 1 name",
      "Competitor candidate 1 genre",
      "Competitor candidate 1 platforms",
      "Competitor candidate 1 positioning",
      "Competitor candidate 1 differentiators",
      "Competitor candidate 1 source label",
      "Competitor candidate 1 source URL"
    ]) expect(screen.getByLabelText(name)).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Competitor candidate 1 source type"))
      .not.toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(
      "Approved for mapping — missing: Name, Genre, Platforms, Positioning, Differentiators, Source label, Source URL."
    )).toBeInTheDocument();
    expectReviewState("Competitor candidate 1 review state", "approved_for_mapping");
    await waitFor(() => expect(
      screen.getByRole("combobox", { name: "Competitor candidate 1 review state" })
    ).toHaveFocus());
  });

  it("clears Approved field errors when controlled candidate data becomes complete", () => {
    const commonProps = {
      index: 0,
      isCollapsed: false,
      selected: false,
      onChange: vi.fn(),
      onRemove: vi.fn(),
      onSelectionChange: vi.fn(),
      onToggle: vi.fn()
    };
    const view = render(
      <CompetitorCandidateCard
        {...commonProps}
        candidate={{
          ...createCompetitorCandidate("competitor-7"),
          review_state: "approved_for_mapping"
        }}
      />
    );
    expect(screen.getByLabelText("Competitor candidate 1 name"))
      .toHaveAttribute("aria-invalid", "true");

    view.rerender(
      <CompetitorCandidateCard {...commonProps} candidate={completeCompetitor()} />
    );

    expect(screen.getByText("Approved for mapping — ready for handoff.")).toBeInTheDocument();
    for (const name of [
      "Competitor candidate 1 name",
      "Competitor candidate 1 genre",
      "Competitor candidate 1 platforms",
      "Competitor candidate 1 positioning",
      "Competitor candidate 1 differentiators",
      "Competitor candidate 1 source label",
      "Competitor candidate 1 source URL"
    ]) expect(screen.getByLabelText(name)).not.toHaveAttribute("aria-invalid", "true");
    expectReviewState("Competitor candidate 1 review state", "approved_for_mapping");
  });

  it("preserves competitor values, notes, state, details, summary, and toggle focus across collapse", () => {
    render(<CompetitorHarness initialCandidate={completeCompetitor()} />);
    const toggle = screen.getByRole("button", {
      name: "Collapse competitor candidate 1"
    });
    toggle.focus();
    fireEvent.click(toggle);

    const expand = screen.getByRole("button", {
      name: "Expand competitor candidate 1"
    });
    expect(expand).toHaveFocus();
    expect(expand).toHaveAttribute("aria-expanded", "false");
    expect(expand).toHaveAttribute("aria-controls", "competitor-7-details");
    expect(document.getElementById("competitor-7-details")).not.toBeVisible();

    const summary = screen.getByRole("group", {
      name: "Competitor candidate 1 summary"
    });
    expect(summary).toHaveTextContent("Synthetic Rival");
    expect(summary).toHaveTextContent("Original card: Competitor candidate 1");
    expect(summary).toHaveTextContent("Candidate type: Competitor");
    expect(summary).toHaveTextContent("Review state: Approved for mapping");
    expect(summary).toHaveTextContent(
      "Mapping readiness: Approved for mapping — ready for handoff."
    );

    fireEvent.click(expand);
    expect(screen.getByLabelText("Competitor candidate 1 name"))
      .toHaveValue("Synthetic Rival");
    expect(screen.getByLabelText("Competitor candidate 1 review note"))
      .toHaveValue("Review stays controlled.");
    expectReviewState("Competitor candidate 1 review state", "approved_for_mapping");
  });

  it("renders the explicit feedback field body, exact readiness, and accessible remove callback", () => {
    const onRemove = vi.fn();
    const { container } = render(
      <FeedbackHarness
        index={1}
        initialCandidate={completeFeedback({
          source_label: "",
          feedback: "",
          review_state: "approved_for_mapping"
        })}
        onRemove={onRemove}
      />
    );

    const card = screen.getByRole("group", { name: "Feedback candidate 2" });
    expect(within(card).getByText("Feedback candidate 2", { selector: "legend" }))
      .toBeInTheDocument();
    expect(within(card).getByRole("heading", {
      name: "Unnamed feedback source",
      level: 3
    })).toBeInTheDocument();

    expect(screen.getByLabelText("Feedback candidate 2 source label"))
      .toHaveAttribute("id", "feedback-4-source-label");
    expect(screen.getByLabelText("Feedback candidate 2 source URL"))
      .toHaveAttribute("id", "feedback-4-source-url");
    expect(screen.getByLabelText("Feedback candidate 2 source type"))
      .toHaveAttribute("id", "feedback-4-source-type");
    expect(screen.getByLabelText("Feedback candidate 2 feedback"))
      .toHaveAttribute("id", "feedback-4-feedback");
    expect(screen.queryByLabelText("Feedback candidate 2 name")).not.toBeInTheDocument();
    expect(screen.queryByText("Platforms (required; one value per line)"))
      .not.toBeInTheDocument();
    for (const [id, label] of [
      ["feedback-4-source-label", "Source label (required)"],
      ["feedback-4-source-url", "Source URL (optional)"],
      ["feedback-4-source-type", "Source type (optional)"],
      ["feedback-4-feedback", "Feedback (required)"]
    ]) expect(container.querySelector(`label[for="${id}"]`)).toHaveTextContent(label);

    expect(screen.getByLabelText("Feedback candidate 2 source label"))
      .toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Feedback candidate 2 feedback"))
      .toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Feedback candidate 2 source URL"))
      .not.toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(
      "Approved for mapping — missing: Source label, Feedback."
    )).toBeInTheDocument();

    const remove = screen.getByRole("button", {
      name: "Remove feedback candidate 2"
    });
    expect(remove).toHaveTextContent("Remove feedback candidate 2");
    fireEvent.click(remove);
    expect(onRemove).toHaveBeenCalledOnce();
  });

  it("keeps complete Approved feedback valid and retains controlled notes through review changes", () => {
    render(<FeedbackHarness initialCandidate={completeFeedback()} />);
    for (const name of [
      "Feedback candidate 1 source label",
      "Feedback candidate 1 feedback"
    ]) expect(screen.getByLabelText(name)).not.toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Approved for mapping — ready for handoff.")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 provenance note"))
      .toHaveValue("Feedback provenance.");

    chooseReviewState("Feedback candidate 1 review state", "deferred");
    expectReviewState("Feedback candidate 1 review state", "deferred");
    expect(screen.getByText("Deferred — not included in handoff.")).toBeInTheDocument();
    expect(screen.getByLabelText("Feedback candidate 1 provenance note"))
      .toHaveValue("Feedback provenance.");
  });

  it("keeps the competitor selection checkbox controlled, unique, and independent of card actions", () => {
    const onRemove = vi.fn();
    render(<CompetitorHarness index={2} onRemove={onRemove} />);
    const checkbox = screen.getByRole("checkbox", {
      name: "Select Competitor candidate 3"
    });
    expect(checkbox).toHaveAttribute("id", "competitor-7-selected");
    expect(checkbox).not.toBeChecked();

    fireEvent.click(checkbox);
    expect(checkbox).toBeChecked();
    expectReviewState("Competitor candidate 3 review state", "candidate");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 3" }))
      .toBeInTheDocument();
    expect(onRemove).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", {
      name: "Collapse competitor candidate 3"
    }));
    expect(screen.getByRole("checkbox", {
      name: "Select Competitor candidate 3"
    })).toBeChecked();
    expect(screen.getByRole("button", { name: "Expand competitor candidate 3" }))
      .toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", {
      name: "Select Competitor candidate 3"
    }));
    expect(screen.getByRole("checkbox", {
      name: "Select Competitor candidate 3"
    })).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Expand competitor candidate 3" }))
      .toBeInTheDocument();
    expect(onRemove).not.toHaveBeenCalled();
  });

  it("exposes the feedback selection checkbox by type and original number in both densities", () => {
    const onRemove = vi.fn();
    render(<FeedbackHarness index={1} onRemove={onRemove} />);
    const checkbox = screen.getByRole("checkbox", {
      name: "Select Feedback candidate 2"
    });
    expect(checkbox).toHaveAttribute("id", "feedback-4-selected");
    expect(checkbox).not.toBeChecked();

    fireEvent.click(checkbox);
    expect(checkbox).toBeChecked();
    expectReviewState("Feedback candidate 2 review state", "candidate");
    fireEvent.click(screen.getByRole("button", {
      name: "Collapse feedback candidate 2"
    }));
    expect(screen.getByRole("checkbox", {
      name: "Select Feedback candidate 2"
    })).toBeChecked();
    expect(screen.getByRole("button", { name: "Expand feedback candidate 2" }))
      .toBeInTheDocument();
    expect(onRemove).not.toHaveBeenCalled();
  });
});

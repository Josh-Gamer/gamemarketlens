import { fireEvent, render as testingLibraryRender, screen, waitFor, within } from "@testing-library/react";
import type { ComponentPropsWithoutRef, ElementType } from "react";
import { describe, expect, it, vi } from "vitest";

type MockButtonProps = ComponentPropsWithoutRef<"button"> & {
  color?: string;
  fullWidth?: boolean;
  size?: string;
  variant?: string;
};

type MockSurfaceProps = ComponentPropsWithoutRef<"div"> & {
  component?: ElementType;
};

type MockTypographyProps = ComponentPropsWithoutRef<"p"> & {
  component?: ElementType;
  variant?: string;
};

type MockAlertProps = ComponentPropsWithoutRef<"div"> & {
  severity?: string;
  variant?: string;
};

type MockDialogProps = ComponentPropsWithoutRef<"div"> & {
  disableRestoreFocus?: boolean;
  onClose?: (event: object, reason: "escapeKeyDown") => void;
  open: boolean;
  slotProps?: unknown;
};

vi.mock("@mui/material/Button", async () => {
  const { forwardRef } = await import("react");
  return {
    default: forwardRef<HTMLButtonElement, MockButtonProps>(function MockButton({
      color: _color,
      fullWidth: _fullWidth,
      size: _size,
      variant: _variant,
      ...props
    }, ref) {
      return <button {...props} ref={ref} />;
    })
  };
});

vi.mock("@mui/material/Card", () => ({
  default: ({ component: Component = "div", ...props }: MockSurfaceProps) => (
    <Component {...props} />
  )
}));

vi.mock("@mui/material/CardContent", () => ({
  default: (props: ComponentPropsWithoutRef<"div">) => <div {...props} />
}));

vi.mock("@mui/material/Typography", async () => {
  const { createElement, forwardRef } = await import("react");
  return {
    default: forwardRef<HTMLElement, MockTypographyProps>(function MockTypography({
      component = "p",
      variant: _variant,
      ...props
    }, ref) {
      return createElement(component, { ...props, ref });
    })
  };
});

vi.mock("@mui/material/Alert", async () => {
  const { forwardRef } = await import("react");
  return {
    default: forwardRef<HTMLDivElement, MockAlertProps>(function MockAlert({
      severity: _severity,
      variant: _variant,
      ...props
    }, ref) {
      return <div {...props} ref={ref} />;
    })
  };
});

vi.mock("@mui/material/Dialog", async () => {
  const { forwardRef } = await import("react");
  return {
    default: forwardRef<HTMLDivElement, MockDialogProps>(function MockDialog({
      disableRestoreFocus: _disableRestoreFocus,
      onClose,
      onKeyDown,
      open,
      slotProps: _slotProps,
      ...props
    }, ref) {
      if (!open) return null;
      return <div
        {...props}
        onKeyDown={(event) => {
          onKeyDown?.(event);
          if (event.key === "Escape") onClose?.(event, "escapeKeyDown");
        }}
        ref={ref}
      />;
    })
  };
});

vi.mock("@mui/material/DialogActions", () => ({
  default: (props: ComponentPropsWithoutRef<"div">) => <div {...props} />
}));

vi.mock("@mui/material/DialogContent", () => ({
  default: (props: ComponentPropsWithoutRef<"div">) => <div {...props} />
}));

vi.mock("@mui/material/DialogContentText", () => ({
  default: (props: ComponentPropsWithoutRef<"p">) => <p {...props} />
}));

vi.mock("@mui/material/DialogTitle", () => ({
  default: ({ component: Component = "h2", ...props }: MockSurfaceProps) => (
    <Component {...props} />
  )
}));

vi.mock("./components/StatusChip", () => ({
  StatusChip: ({ label }: { label: string; tone?: string }) => <span>{label}</span>
}));

import type {
  CompetitorMappingCandidate,
  FeedbackMappingCandidate,
  ManualIntakeReviewState
} from "./manualIntake";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";

vi.mock("./ProgressiveGameIdentityPanel", () => {
  return { ProgressiveGameIdentityPanel: () => null };
});

function render(...args: Parameters<typeof testingLibraryRender>): ReturnType<typeof testingLibraryRender> {
  const result = testingLibraryRender(...args);
  const manualTrigger = document.querySelector<HTMLButtonElement>(
    'button[aria-controls="manual-tools-content manual-tools-continuation"]'
  );
  if (manualTrigger !== null) fireEvent.click(manualTrigger);
  const draftTrigger = document.querySelector<HTMLButtonElement>(
    'button[aria-controls="draft-recovery-content"]'
  );
  if (draftTrigger !== null) fireEvent.click(draftTrigger);
  return result;
}

vi.mock("./ManualIntakeCandidateCards", () => {
  function MockCandidateCard<T extends {
    review_note: string;
    review_state: ManualIntakeReviewState;
  }>({
    candidate,
    candidateType,
    index,
    selected,
    onChange,
    onRemove,
    onSelectionChange
  }: {
    candidate: T;
    candidateType: "Competitor" | "Feedback";
    index: number;
    selected: boolean;
    onChange: (update: Partial<T>) => void;
    onRemove: () => void;
    onSelectionChange: (selected: boolean) => void;
  }) {
    const prefix = `${candidateType} candidate ${index + 1}`;
    return (
      <fieldset>
        <legend>{prefix}</legend>
        <label>
          <input
            checked={selected}
            onChange={(event) => onSelectionChange(event.currentTarget.checked)}
            type="checkbox"
          />
          Select {prefix}
        </label>
        <label>
          Review state
          <select
            aria-label={`${prefix} review state`}
            onChange={(event) => onChange({
              review_state: event.currentTarget.value as ManualIntakeReviewState
            } as Partial<T>)}
            value={candidate.review_state}
          >
            <option value="candidate">Candidate</option>
            <option value="approved_for_mapping">Approved for mapping</option>
            <option value="deferred">Deferred</option>
            <option value="excluded">Excluded</option>
          </select>
        </label>
        <label>
          Review note
          <textarea
            aria-label={`${prefix} review note`}
            onChange={(event) => onChange({
              review_note: event.currentTarget.value
            } as Partial<T>)}
            value={candidate.review_note}
          />
        </label>
        <button
          aria-label={`Remove ${prefix.toLowerCase()}`}
          onClick={onRemove}
          type="button"
        >
          Remove
        </button>
      </fieldset>
    );
  }

  return {
    CompetitorCandidateCard: (props: {
      candidate: CompetitorMappingCandidate;
      index: number;
      selected: boolean;
      onChange: (update: Partial<CompetitorMappingCandidate>) => void;
      onRemove: () => void;
      onSelectionChange: (selected: boolean) => void;
    }) => <MockCandidateCard {...props} candidateType="Competitor" />,
    FeedbackCandidateCard: (props: {
      candidate: FeedbackMappingCandidate;
      index: number;
      selected: boolean;
      onChange: (update: Partial<FeedbackMappingCandidate>) => void;
      onRemove: () => void;
      onSelectionChange: (selected: boolean) => void;
    }) => <MockCandidateCard {...props} candidateType="Feedback" />
  };
});

vi.mock("./ManualIntakeBatchEntryPanels", () => ({
  CompetitorBatchEntryPanel: ({ text, onSubmit, onTextChange }: {
    text: string;
    onSubmit: () => void;
    onTextChange: (value: string) => void;
  }) => (
    <div>
      <label>
        Competitor batch
        <textarea
          onChange={(event) => onTextChange(event.currentTarget.value)}
          value={text}
        />
      </label>
      <button disabled={!text.trim()} onClick={onSubmit} type="button">
        Create competitor candidates
      </button>
    </div>
  ),
  FeedbackBatchEntryPanel: ({ text, onSubmit, onTextChange }: {
    text: string;
    onSubmit: () => void;
    onTextChange: (value: string) => void;
  }) => (
    <div>
      <label>
        Feedback batch
        <textarea
          onChange={(event) => onTextChange(event.currentTarget.value)}
          value={text}
        />
      </label>
      <button disabled={!text.trim()} onClick={onSubmit} type="button">
        Create feedback candidates
      </button>
    </div>
  )
}));

function textButton(label: string): HTMLElement {
  return screen.getByText(label, { selector: "button" });
}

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

function submitCompetitorBatch(...names: string[]): void {
  fireEvent.change(screen.getByLabelText("Competitor batch"), {
    target: { value: names.map(competitorBatchRow).join("\n") }
  });
  fireEvent.click(textButton("Create competitor candidates"));
}

function submitFeedbackBatch(...labels: string[]): void {
  fireEvent.change(screen.getByLabelText("Feedback batch"), {
    target: {
      value: labels.map((label) => `${label}\t${label} says combat is readable.`).join("\n")
    }
  });
  fireEvent.click(textButton("Create feedback candidates"));
}

function chooseCandidateReviewState(
  accessibleName: string,
  state: ManualIntakeReviewState
): void {
  fireEvent.change(screen.getByLabelText(accessibleName), {
    target: { value: state }
  });
}

function chooseSelectedReviewTarget(state: ManualIntakeReviewState): void {
  fireEvent.change(screen.getByLabelText("Target review state"), {
    target: { value: state }
  });
}

function expectCandidateReviewState(
  accessibleName: string,
  state: ManualIntakeReviewState
): void {
  expect(screen.getByLabelText(accessibleName)).toHaveValue(state);
}

function selectedReviewRegion(): HTMLElement {
  return screen.getByRole("region", { name: "Selected review actions" });
}

describe("Manual Intake selected review actions", { timeout: 10_000 }, () => {
  it("keeps review actions absent until mapping candidates exist", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    const reviewTrigger = screen.getByRole("button", { name: "Open review mappings" });
    expect(reviewTrigger).toBeDisabled();
    expect(reviewTrigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region", { name: "Selected review actions" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Target review state" }))
      .not.toBeInTheDocument();
    expect(screen.getByText("No mapping candidates yet. Add research inputs when you are ready."))
      .toBeInTheDocument();
  });

  it("counts competitor-only, feedback-only, and mixed explicit selection", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch("Rival One");
    submitFeedbackBatch("Feedback One");

    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    expect(screen.getByText("1 selected competitor")).toBeInTheDocument();
    expect(screen.getByText("0 selected feedback")).toBeInTheDocument();
    expect(textButton("Apply selected review state")).toBeDisabled();
    expect(screen.getByText(
      "Choose a target review state before applying the selected action."
    )).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByLabelText("Select Feedback candidate 1"));
    expect(screen.getByText("0 selected competitors")).toBeInTheDocument();
    expect(screen.getByText("1 selected feedback")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    expect(screen.getByText("1 selected competitor")).toBeInTheDocument();
    expect(screen.getByText("1 selected feedback")).toBeInTheDocument();
  });

  it("keeps selection visible-only and clears it on filter change", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch("Rival One", "Rival Two");
    submitFeedbackBatch("Feedback One");
    chooseCandidateReviewState("Competitor candidate 2 review state", "deferred");

    fireEvent.click(screen.getByLabelText("Candidate", { selector: "button" }));
    expect(screen.getByLabelText("Candidate", { selector: "button" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    fireEvent.click(textButton("Select all visible"));

    expect(screen.getByText("1 selected competitor")).toBeInTheDocument();
    expect(screen.getByText("1 selected feedback")).toBeInTheDocument();
    expect(screen.queryByLabelText("Select Competitor candidate 2")).not.toBeInTheDocument();

    fireEvent.click(textButton("Clear selection"));
    expect(screen.getByText("0 selected competitors")).toBeInTheDocument();
    expect(screen.getByText("0 selected feedback")).toBeInTheDocument();
    fireEvent.click(textButton("Select all visible"));
    fireEvent.click(screen.getByLabelText("All", { selector: "button" }));
    expect(screen.getByText("0 selected competitors")).toBeInTheDocument();
    expect(screen.getByText("0 selected feedback")).toBeInTheDocument();
    expect(screen.getByLabelText("Select Competitor candidate 1")).not.toBeChecked();
    expect(screen.getByLabelText("Select Feedback candidate 1")).not.toBeChecked();
    expect(screen.getByLabelText("All", { selector: "button" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByLabelText("Selected review action status")).toHaveTextContent(
      "Selection cleared because the filter changed to All."
    );
  });

  it("clears only selected cards that leave the active filter or are removed, then resets target state", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch("Rival One", "Rival Two");
    submitFeedbackBatch("Feedback One");
    fireEvent.click(screen.getByLabelText("Candidate", { selector: "button" }));
    fireEvent.click(textButton("Select all visible"));

    chooseCandidateReviewState("Competitor candidate 1 review state", "deferred");
    expect(screen.getByText("1 selected competitor")).toBeInTheDocument();
    expect(screen.getByText("1 selected feedback")).toBeInTheDocument();
    expect(screen.queryByLabelText("Select Competitor candidate 1")).not.toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Remove feedback candidate 1"));
    expect(screen.getByText("1 selected competitor")).toBeInTheDocument();
    expect(screen.getByText("0 selected feedback")).toBeInTheDocument();

    chooseSelectedReviewTarget("excluded");
    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.queryByRole("region", { name: "Selected review actions" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Target review state" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open review mappings" })).toBeDisabled();
    expect(screen.getByRole("status", { name: "Manual Intake workflow status" }))
      .toHaveTextContent("Manual Intake workspace reset.");
  });

  it("cancels with Escape and Cancel without mutation and returns focus to Apply", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    submitCompetitorBatch("Rival One");
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    chooseSelectedReviewTarget("deferred");
    fireEvent.click(textButton("Apply selected review state"));

    let dialog = screen.getByRole("alertdialog", { name: "Apply selected review state?" });
    expect(within(dialog).getByText("Selected competitors: 1")).toBeInTheDocument();
    expect(within(dialog).getByText("Selected feedback: 0")).toBeInTheDocument();
    expect(within(dialog).getByText("Target state: Deferred")).toBeInTheDocument();
    await waitFor(() => expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus());

    fireEvent.keyDown(within(dialog).getByRole("button", { name: "Cancel" }), { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    await waitFor(() => expect(textButton("Apply selected review state")).toHaveFocus());
    expectCandidateReviewState("Competitor candidate 1 review state", "candidate");
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();

    fireEvent.click(textButton("Apply selected review state"));
    dialog = screen.getByRole("alertdialog", { name: "Apply selected review state?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(textButton("Apply selected review state")).toHaveFocus());
    expectCandidateReviewState("Competitor candidate 1 review state", "candidate");
  });

  it.each([
    ["candidate", "Candidate"],
    ["deferred", "Deferred"],
    ["excluded", "Excluded"]
  ] as const)(
    "confirms a mixed atomic transition to %s and clears transient action state",
    async (targetState, targetLabel) => {
      render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
      submitCompetitorBatch("Rival One");
      submitFeedbackBatch("Feedback One");
      chooseCandidateReviewState("Competitor candidate 1 review state", "excluded");
      chooseCandidateReviewState("Feedback candidate 1 review state", "deferred");
      fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
      fireEvent.click(screen.getByLabelText("Select Feedback candidate 1"));
      chooseSelectedReviewTarget(targetState);
      fireEvent.click(textButton("Apply selected review state"));
      fireEvent.click(screen.getByRole("button", { name: "Confirm selected review state" }));

      expectCandidateReviewState("Competitor candidate 1 review state", targetState);
      expectCandidateReviewState("Feedback candidate 1 review state", targetState);
      expect(screen.getByText("0 selected competitors")).toBeInTheDocument();
      expect(screen.getByText("0 selected feedback")).toBeInTheDocument();
      expect(screen.getByRole("combobox", { name: "Target review state" })).toHaveValue("");
      const status = screen.getByLabelText("Selected review action status");
      expect(status).toHaveTextContent(`Applied ${targetLabel} to 2 selected candidates`);
      await waitFor(() => expect(status).toHaveFocus());
    }
  );

  it("fails mixed Approved selection closed with all exact blockers and no partial mutation", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(textButton("Add competitor candidate"));
    fireEvent.click(textButton("Add feedback candidate"));
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByLabelText("Select Feedback candidate 1"));
    chooseSelectedReviewTarget("approved_for_mapping");
    fireEvent.click(textButton("Apply selected review state"));

    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    const blocker = screen.getByRole("alert", {
      name: "Selected candidates cannot be Approved for mapping"
    });
    expect(within(blocker).getByText(
      "Competitor candidate 1: Name, Genre, Platforms, Positioning, Differentiators, Source label, Source URL"
    )).toBeInTheDocument();
    expect(within(blocker).getByText(
      "Feedback candidate 1: Source label, Feedback"
    )).toBeInTheDocument();
    await waitFor(() => expect(blocker).toHaveFocus());
    expectCandidateReviewState("Competitor candidate 1 review state", "candidate");
    expectCandidateReviewState("Feedback candidate 1 review state", "candidate");
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();
    expect(screen.getByLabelText("Select Feedback candidate 1")).toBeChecked();
  });

  it("approves complete mixed selection without side effects and derives readiness downstream", async () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const indexedOpen = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("indexedDB", { open: indexedOpen });
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    submitCompetitorBatch("Rival One");
    submitFeedbackBatch("Feedback One");
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Keep this analyst note." }
    });
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByLabelText("Select Feedback candidate 1"));
    chooseSelectedReviewTarget("approved_for_mapping");
    fireEvent.click(textButton("Apply selected review state"));
    fireEvent.click(screen.getByRole("button", { name: "Confirm selected review state" }));

    expectCandidateReviewState("Competitor candidate 1 review state", "approved_for_mapping");
    expectCandidateReviewState("Feedback candidate 1 review state", "approved_for_mapping");
    expect(screen.getByLabelText("Approved for mapping", { selector: "button" }))
      .toHaveTextContent("2");
    expect(screen.getByLabelText("Approved with blockers", { selector: "button" }))
      .toHaveTextContent("0");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue(
      "Keep this analyst note."
    );
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" })).toBeEnabled();
    expect(onRequestHandoff).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).toHaveBeenCalledOnce();
    expect(storageGet).toHaveBeenCalledWith("gmi.manual-intake-draft");
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(indexedOpen).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByLabelText("Selected review action status")).toHaveFocus());
  });
});

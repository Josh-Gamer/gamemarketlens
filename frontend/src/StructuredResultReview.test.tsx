import { useState } from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  createEmptyResultDecisionTriageState,
  isResultDecisionNoteValid,
  setResultDecisionDisposition,
  setResultDecisionNote,
  setResultDecisionTriageSelection,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import { StructuredResultReview } from "./StructuredResultReview";
import type { JsonObject } from "./types";

type MutableRecord = Record<string, unknown>;

const REVIEW_SECTIONS = [
  { key: "snapshot", label: "Executive snapshot" },
  { key: "scope", label: "Scope and dataset" },
  { key: "competitors", label: "Competitor summary" },
  { key: "themes", label: "Player feedback themes" },
  { key: "findings", label: "Opportunities and risks" },
  { key: "recommendations", label: "Recommendation candidates" }
] as const;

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

function nested(record: JsonObject | MutableRecord, key: string): MutableRecord {
  return record[key] as MutableRecord;
}

function renderReview(input: unknown = structuredResultJson()) {
  return render(<StructuredResultReview idPrefix="structured-test" input={input} />);
}

function ShortlistHarness({ input, onAvailabilityChange }: {
  input?: unknown;
  onAvailabilityChange?: (available: boolean) => void;
}) {
  const [defaultInput] = useState(structuredResultJson);
  const [decisionTriageState, setDecisionTriageState] = useState<ResultDecisionTriageState>(
    createEmptyResultDecisionTriageState
  );
  return <StructuredResultReview
    decisionTriageState={decisionTriageState}
    idPrefix="shortlist-test"
    input={input ?? defaultInput}
    onDecisionDispositionChange={(key, disposition) => setDecisionTriageState(
      (current) => setResultDecisionDisposition(current, key, disposition)
    )}
    onDecisionNoteChange={(key, note) => {
      if (!isResultDecisionNoteValid(note)) return false;
      setDecisionTriageState((current) => setResultDecisionNote(current, key, note));
      return true;
    }}
    onReviewAvailabilityChange={onAvailabilityChange}
    onShortlistClear={() => setDecisionTriageState(createEmptyResultDecisionTriageState())}
    onShortlistRemove={(key) => setDecisionTriageState(
      (current) => setResultDecisionTriageSelection(current, key, false)
    )}
    onShortlistToggle={(key, selected) => setDecisionTriageState(
      (current) => setResultDecisionTriageSelection(current, key, selected)
    )}
  />;
}

function installScrollSpy(element: HTMLElement) {
  const scrollIntoView = vi.fn();
  Object.defineProperty(element, "scrollIntoView", { configurable: true, value: scrollIntoView });
  return scrollIntoView;
}

describe("StructuredResultReview", () => {
  it("renders the fixed section order and consumed decision-review fields", () => {
    const { container } = renderReview();

    expect(container.querySelectorAll("section").length).toBeGreaterThanOrEqual(8);
    expect(container.querySelectorAll("article").length).toBeGreaterThanOrEqual(6);
    expect(container.querySelectorAll("dl").length).toBeGreaterThanOrEqual(3);
    expect(screen.getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent)).toEqual([
      "Analyst shortlist",
      "Executive snapshot",
      "Scope and dataset",
      "Competitor summary",
      "Player feedback themes",
      "Opportunities and risks",
      "Recommendation candidates"
    ]);
    expect(screen.getByText("Project Aurora")).toBeInTheDocument();
    expect(screen.getByText("North America")).toBeInTheDocument();
    expect(screen.getByText("PC, Nintendo Switch")).toBeInTheDocument();
    expect(screen.getByText("Action roguelike")).toBeInTheDocument();
    expect(screen.getByText("Players who value replayability")).toBeInTheDocument();
    expect(screen.getByText("Which supplied signals deserve follow-up?")).toBeInTheDocument();
    expect(screen.getByText("Analyst-supplied project scope")).toBeInTheDocument();
    expect(screen.getByText("The supplied set emphasizes repeat-run combat.")).toBeInTheDocument();
    expect(screen.getByText("deterministic-mock-v1")).toBeInTheDocument();
    expect(screen.getByText("mock-competitor-summary-v1")).toBeInTheDocument();
    expect(screen.getByText("Sentiment: positive")).toBeInTheDocument();
    expect(screen.getAllByText("Classification: analysis_inference")).toHaveLength(3);
    expect(screen.getAllByText("Classification: analysis/inference")).toHaveLength(2);
    expect(screen.getByText("Type: research_followup_candidate")).toBeInTheDocument();
    expect(screen.getByText("This bounded dataset is not representative research.")).toBeInTheDocument();
    expect(screen.getByText("Validate combat variety", { selector: "li" })).toBeInTheDocument();
    expect(screen.getAllByText("cmp-111111111111").length).toBeGreaterThan(0);
    expect(screen.getAllByText("fb-222222222222").length).toBeGreaterThan(0);
    expect(screen.getByText(/complete report limitation wording remains available in the raw Markdown view/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /cmp-|fb-/ })).not.toBeInTheDocument();
    const evidenceButtons = screen.getAllByRole("button", { name: /View evidence (cmp|fb)-/ });
    expect(evidenceButtons.length).toBeGreaterThan(6);
    for (const button of evidenceButtons) {
      expect(button).toHaveAttribute("aria-expanded", "false");
      expect(button).toHaveAttribute("aria-controls", "structured-test-evidence-inspector");
      expect(button.id).toMatch(/^structured-test-.+-evidence-[0-9]+$/);
    }
    expect(new Set(evidenceButtons.map((button) => button.id)).size).toBe(evidenceButtons.length);
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
  });

  it("renders exact zero-state counts and decision controls only for the three shortlisted families", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    render(<ShortlistHarness />);

    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const liveCount = within(summary).getByText("0 selected, 0 assessed, 0 not assessed");
    expect(liveCount).toHaveAttribute("aria-live", "polite");
    expect(within(summary).getByRole("button", { name: "Clear all" })).toBeDisabled();
    expect(within(summary).getByText(/analyst-owned triage for the current response only/i)).toHaveTextContent(
      "It is not saved, is not part of the analysis"
    );
    expect(within(summary).getByText(/does not create a durable queue/i)).toHaveTextContent(
      "a new successful response clears this state"
    );
    expect(within(summary).queryByRole("combobox")).not.toBeInTheDocument();
    expect(within(summary).queryByRole("textbox")).not.toBeInTheDocument();

    const opportunity = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    });
    const risk = screen.getByRole("checkbox", {
      name: 'Add risk 1 "Bounded evidence" to Analyst shortlist'
    });
    const recommendation = screen.getByRole("checkbox", {
      name: 'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    });
    expect(screen.getAllByRole("checkbox")).toHaveLength(3);
    expect(opportunity.id).toBe("shortlist-test-shortlist-toggle-opportunity-0");
    expect(risk.id).toBe("shortlist-test-shortlist-toggle-risk-0");
    expect(recommendation.id).toBe("shortlist-test-shortlist-toggle-recommendation-0");

    opportunity.focus();
    fireEvent.click(opportunity);
    expect(opportunity).toBeChecked();
    expect(opportunity).toHaveFocus();
    expect(within(summary).getByText("1 selected, 0 assessed, 1 not assessed")).toBeInTheDocument();
    const disposition = within(summary).getByRole("combobox", {
      name: 'Disposition for opportunity 1 "Validate combat variety"'
    });
    const note = within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    });
    expect(disposition).toHaveValue("not_assessed");
    expect(within(disposition).getAllByRole("option").map((option) => option.textContent)).toEqual([
      "Not assessed", "Advance for follow-up", "Hold for later review", "No current follow-up"
    ]);
    expect(note).toHaveValue("");
    expect(note).toHaveAttribute("maxlength", "500");
    expect(note.getAttribute("aria-describedby")?.split(" ")).toHaveLength(2);
    expect(within(summary).getByText("0 / 500")).toBeInTheDocument();
    expect(within(summary).getByText(
      "Current response only. Not saved. Not part of the analysis. Maximum 500 characters."
    )).toBeInTheDocument();
    expect(within(summary).getAllByRole("combobox")).toHaveLength(1);
    expect(within(summary).getAllByRole("textbox")).toHaveLength(1);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
  });

  it("updates disposition and note without moving focus, rejects over-limit text, and discards on uncheck", async () => {
    render(<ShortlistHarness />);
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const opportunity = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    });
    fireEvent.click(opportunity);
    const disposition = within(summary).getByRole("combobox", {
      name: 'Disposition for opportunity 1 "Validate combat variety"'
    });
    const note = within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    });

    disposition.focus();
    fireEvent.change(disposition, { target: { value: "hold" } });
    expect(disposition).toHaveFocus();
    expect(disposition).toHaveValue("hold");
    expect(within(summary).getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(within(summary).getByRole("button", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toHaveTextContent("Remove and discard decision");

    note.focus();
    fireEvent.change(note, { target: { value: "Investigate feasibility before action planning." } });
    expect(note).toHaveFocus();
    expect(note).toHaveValue("Investigate feasibility before action planning.");
    expect(within(summary).getByText("47 / 500")).toBeInTheDocument();

    fireEvent.change(note, { target: { value: "x".repeat(500) } });
    expect(note).toHaveValue("x".repeat(500));
    expect(within(summary).getByText("500 / 500")).toBeInTheDocument();
    fireEvent.change(note, { target: { value: "y".repeat(501) } });
    expect(note).toHaveValue("x".repeat(500));
    const error = within(summary).getByText(
      "Analyst note must be 500 characters or fewer; the previous valid note was kept."
    );
    expect(note).toHaveAttribute("aria-invalid", "true");
    expect(note.getAttribute("aria-describedby")).toContain(error.id);

    fireEvent.change(disposition, { target: { value: "not_assessed" } });
    fireEvent.change(note, { target: { value: "  \n " } });
    expect(note).toHaveValue("  \n ");
    expect(note).toHaveAttribute("aria-invalid", "false");
    expect(within(summary).getByRole("button", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist'
    })).toHaveTextContent("Remove");

    fireEvent.change(note, { target: { value: "Meaningful current-response rationale" } });
    const destructiveCheckbox = screen.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    });
    destructiveCheckbox.focus();
    fireEvent.click(destructiveCheckbox);
    await waitFor(() => expect(opportunity).toHaveFocus());
    expect(opportunity).not.toBeChecked();
    expect(within(summary).queryByRole("combobox")).not.toBeInTheDocument();
    expect(within(summary).queryByRole("textbox")).not.toBeInTheDocument();

    fireEvent.click(opportunity);
    expect(within(summary).getByRole("combobox")).toHaveValue("not_assessed");
    expect(within(summary).getByRole("textbox")).toHaveValue("");
  });

  it("returns focus after Remove and Clear all while destructive wording covers dispositions and notes", async () => {
    render(<ShortlistHarness />);
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const heading = within(summary).getByRole("heading", { name: "Analyst shortlist" });
    const opportunity = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    });
    fireEvent.click(opportunity);
    const removeOpportunity = within(summary).getByRole("button", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist'
    });
    fireEvent.click(removeOpportunity);
    await waitFor(() => expect(opportunity).toHaveFocus());
    expect(opportunity).not.toBeChecked();

    fireEvent.click(opportunity);
    const fallbackRemove = within(summary).getByRole("button", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist'
    });
    opportunity.remove();
    fireEvent.click(fallbackRemove);
    await waitFor(() => expect(heading).toHaveFocus());

    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add risk 1 "Bounded evidence" to Analyst shortlist'
    }));
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    }));
    fireEvent.change(within(summary).getByRole("combobox", {
      name: 'Disposition for risk 1 "Bounded evidence"'
    }), { target: { value: "no_current_follow_up" } });
    fireEvent.change(within(summary).getByRole("textbox", {
      name: 'Analyst note for recommendation candidate 1 "Research combat variety" (optional)'
    }), { target: { value: "Retain only in this mounted response." } });
    expect(within(summary).getByText("2 selected, 1 assessed, 1 not assessed")).toBeInTheDocument();
    const clear = within(summary).getByRole("button", {
      name: "Clear all shortlisted items and discard current-response dispositions and analyst notes"
    });
    expect(clear).toHaveTextContent("Clear all and discard decisions");
    fireEvent.click(clear);
    await waitFor(() => expect(heading).toHaveFocus());
    expect(within(summary).getByText("0 selected, 0 assessed, 0 not assessed")).toBeInTheDocument();
    for (const checkbox of screen.getAllByRole("checkbox")) expect(checkbox).not.toBeChecked();
  });

  it("keeps duplicate titles independent with ordinal names and unique decision-control IDs", () => {
    const payload = structuredResultJson();
    payload.opportunities_and_risks = [
      ...payload.opportunities_and_risks as JsonObject[],
      { ...((payload.opportunities_and_risks as JsonObject[])[0]) }
    ];
    const { container } = render(<ShortlistHarness input={payload} />);
    const first = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    });
    const second = screen.getByRole("checkbox", {
      name: 'Add opportunity 2 "Validate combat variety" to Analyst shortlist'
    });
    fireEvent.click(first);
    fireEvent.click(second);

    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const firstNote = within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    });
    const secondNote = within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 2 "Validate combat variety" (optional)'
    });
    fireEvent.change(firstNote, { target: { value: "First duplicate only" } });
    expect(firstNote).toHaveValue("First duplicate only");
    expect(secondNote).toHaveValue("");
    expect(firstNote.id).not.toBe(secondNote.id);
    expect(within(summary).getAllByRole("combobox").map((control) => control.id)).toEqual([
      "shortlist-test-decision-disposition-opportunity-0",
      "shortlist-test-decision-disposition-opportunity-1"
    ]);
    const ids = [...container.querySelectorAll<HTMLElement>("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("moves each shortlisted family to its exact source and back without changing triage or evidence state", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    const pushState = vi.spyOn(window.history, "pushState");
    const replaceState = vi.spyOn(window.history, "replaceState");
    const urlBefore = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    const historyLengthBefore = window.history.length;
    render(<ShortlistHarness />);

    expect(screen.queryByRole("button", { name: /^Back to shortlist decision for / })).not.toBeInTheDocument();
    for (const name of [
      'Add opportunity 1 "Validate combat variety" to Analyst shortlist',
      'Add risk 1 "Bounded evidence" to Analyst shortlist',
      'Add recommendation candidate 1 "Research combat variety" to Analyst shortlist'
    ]) {
      const choice = screen.getByLabelText(name);
      expect(choice).toHaveRole("checkbox");
      expect(choice).toHaveAccessibleName(name);
      expect(choice).toBeVisible();
      fireEvent.click(choice);
    }

    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const riskDisposition = within(summary).getByLabelText('Disposition for risk 1 "Bounded evidence"');
    const recommendationDisposition = within(summary).getByLabelText(
      'Disposition for recommendation candidate 1 "Research combat variety"'
    );
    const opportunityNote = within(summary).getByLabelText(
      'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    );
    for (const control of [riskDisposition, recommendationDisposition]) {
      expect(control).toHaveRole("combobox");
      expect(control).toBeVisible();
    }
    expect(opportunityNote).toHaveRole("textbox");
    expect(opportunityNote).toBeVisible();
    fireEvent.change(riskDisposition, { target: { value: "hold" } });
    fireEvent.change(recommendationDisposition, { target: { value: "advance" } });
    fireEvent.change(opportunityNote, { target: { value: "Preserve this current-response note." } });
    const countBefore = within(summary).getByText(/3 selected, 2 assessed, 1 not assessed/).textContent;

    const opportunityHeading = document.getElementById("shortlist-test-review-source-heading-opportunity-0")!;
    const opportunityCard = opportunityHeading.closest("article")!;
    fireEvent.click(within(opportunityCard).getByRole("button", { name: "View evidence fb-222222222222" }));
    const inspector = screen.getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());

    const cases = [
      { family: "opportunity", number: 1, title: "Validate combat variety", level: 5 },
      { family: "risk", number: 1, title: "Bounded evidence", level: 5 },
      { family: "recommendation candidate", idFamily: "recommendation", number: 1,
        title: "Research combat variety", level: 4 }
    ] as const;
    for (const item of cases) {
      const idFamily = "idFamily" in item ? item.idFamily : item.family;
      const context = `${item.family} ${item.number} "${item.title}"`;
      const action = within(summary).getByRole("button", { name: `Review source item for ${context}` });
      expect(action).toHaveAttribute("type", "button");
      expect(action.id).toBe(`shortlist-test-shortlist-source-action-${idFamily}-0`);
      const heading = document.getElementById(
        `shortlist-test-review-source-heading-${idFamily}-0`
      )!;
      expect(heading.tagName).toBe(item.level === 5 ? "H5" : "H4");
      expect(heading).toHaveAccessibleName(item.title);
      expect(heading).toHaveAttribute("tabindex", "-1");
      const headingScroll = installScrollSpy(heading);
      const headingFocus = vi.spyOn(heading, "focus");

      action.focus();
      fireEvent.click(action);
      expect(headingScroll).toHaveBeenCalledOnce();
      expect(headingScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
      expect(headingFocus).toHaveBeenCalledWith({ preventScroll: true });
      expect(heading).toHaveFocus();
      expect(screen.getByText(`Opened source item for ${context}.`, {
        selector: '[role="status"]'
      })).toBeVisible();

      const back = within(heading.closest("article")!).getByRole("button", {
        name: `Back to shortlist decision for ${context}`
      });
      expect(back).toHaveAttribute("type", "button");
      expect(back.id).toBe(`shortlist-test-review-source-back-${idFamily}-0`);
      const actionScroll = installScrollSpy(action);
      const actionFocus = vi.spyOn(action, "focus");
      back.focus();
      fireEvent.click(back);
      expect(actionScroll).toHaveBeenCalledOnce();
      expect(actionScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
      expect(actionFocus).toHaveBeenCalledWith({ preventScroll: true });
      expect(action).toHaveFocus();
      expect(screen.getByText(`Returned to shortlist decision for ${context}.`, {
        selector: '[role="status"]'
      })).toBeVisible();
      headingFocus.mockRestore();
      actionFocus.mockRestore();
    }

    expect(within(summary).getByText(countBefore!)).toBeInTheDocument();
    expect(within(summary).getByRole("combobox", {
      name: 'Disposition for risk 1 "Bounded evidence"'
    })).toHaveValue("hold");
    expect(within(summary).getByRole("combobox", {
      name: 'Disposition for recommendation candidate 1 "Research combat variety"'
    })).toHaveValue("advance");
    expect(within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    })).toHaveValue("Preserve this current-response note.");
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBe(inspector);
    expect(within(inspector).getByText("fb-222222222222")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageSet).not.toHaveBeenCalled();
    expect(storageRemove).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(`${window.location.pathname}${window.location.search}${window.location.hash}`).toBe(urlBefore);
    expect(window.history.length).toBe(historyLengthBefore);
  });

  it("uses family and authoritative index for duplicate long titles and unique navigation IDs", () => {
    const payload = structuredResultJson();
    const duplicateTitle = `<unsafe duplicate> ${"long-title-segment ".repeat(24)}`;
    const original = (payload.opportunities_and_risks as JsonObject[])[0];
    payload.opportunities_and_risks = [
      { ...original, title: duplicateTitle },
      { ...original, title: duplicateTitle },
      (payload.opportunities_and_risks as JsonObject[])[1]
    ];
    const { container } = render(<ShortlistHarness input={payload} />);
    const firstToggle = screen.getByRole("checkbox", {
      name: `Add opportunity 1 "${duplicateTitle}" to Analyst shortlist`
    });
    const secondToggle = screen.getByRole("checkbox", {
      name: `Add opportunity 2 "${duplicateTitle}" to Analyst shortlist`
    });
    fireEvent.click(firstToggle);
    fireEvent.click(secondToggle);

    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const firstAction = within(summary).getByRole("button", {
      name: `Review source item for opportunity 1 "${duplicateTitle}"`
    });
    const secondAction = within(summary).getByRole("button", {
      name: `Review source item for opportunity 2 "${duplicateTitle}"`
    });
    const firstHeading = document.getElementById("shortlist-test-review-source-heading-opportunity-0")!;
    const secondHeading = document.getElementById("shortlist-test-review-source-heading-opportunity-1")!;
    expect(firstAction.id).toBe("shortlist-test-shortlist-source-action-opportunity-0");
    expect(secondAction.id).toBe("shortlist-test-shortlist-source-action-opportunity-1");
    expect(firstHeading.textContent).toBe(duplicateTitle);
    expect(secondHeading.textContent).toBe(duplicateTitle);
    expect(firstHeading.id).not.toContain("unsafe");
    expect(secondHeading.id).not.toContain("long-title");

    const firstScroll = installScrollSpy(firstHeading);
    const secondScroll = installScrollSpy(secondHeading);
    fireEvent.click(firstAction);
    expect(firstHeading).toHaveFocus();
    expect(firstScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    const firstBack = within(firstHeading.closest("article")!).getByRole("button", {
      name: `Back to shortlist decision for opportunity 1 "${duplicateTitle}"`
    });
    const firstActionScroll = installScrollSpy(firstAction);
    fireEvent.click(firstBack);
    expect(firstAction).toHaveFocus();
    expect(firstActionScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });

    fireEvent.click(secondAction);
    expect(secondHeading).toHaveFocus();
    expect(secondScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    const secondBack = within(secondHeading.closest("article")!).getByRole("button", {
      name: `Back to shortlist decision for opportunity 2 "${duplicateTitle}"`
    });
    const secondActionScroll = installScrollSpy(secondAction);
    fireEvent.click(secondBack);
    expect(secondAction).toHaveFocus();
    expect(secondActionScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });

    const ids = [...container.querySelectorAll<HTMLElement>("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it.each([
    "missing",
    "disconnected",
    "hidden",
    "unfocusable",
    "scroll unavailable",
    "scroll failure",
    "focus failure",
    "focus verification failure"
  ] as const)("fails closed for a %s source target without partial triage mutation", (mode) => {
    render(<ShortlistHarness />);
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const action = within(summary).getByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    });
    const disposition = within(summary).getByRole("combobox", {
      name: 'Disposition for opportunity 1 "Validate combat variety"'
    });
    const note = within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate combat variety" (optional)'
    });
    fireEvent.change(disposition, { target: { value: "hold" } });
    fireEvent.change(note, { target: { value: "Keep this decision unchanged." } });
    const heading = document.getElementById("shortlist-test-review-source-heading-opportunity-0")!;

    if (mode === "missing") heading.id = "renamed-source-heading";
    else if (mode === "disconnected") heading.remove();
    else if (mode === "hidden") heading.closest("article")!.hidden = true;
    else if (mode === "unfocusable") heading.removeAttribute("tabindex");
    else if (mode === "scroll unavailable") {
      Object.defineProperty(heading, "scrollIntoView", { configurable: true, value: undefined });
    } else if (mode === "scroll failure") {
      Object.defineProperty(heading, "scrollIntoView", {
        configurable: true,
        value: vi.fn(() => { throw new Error("private scroll detail"); })
      });
    } else if (mode === "focus failure") {
      installScrollSpy(heading);
      Object.defineProperty(heading, "focus", {
        configurable: true,
        value: vi.fn(() => { throw new Error("private focus detail"); })
      });
    } else {
      installScrollSpy(heading);
      Object.defineProperty(heading, "focus", { configurable: true, value: vi.fn() });
    }

    action.focus();
    expect(() => fireEvent.click(action)).not.toThrow();
    expect(action).toHaveFocus();
    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveTextContent(
      "Navigation stopped. The requested source item is unavailable in the current Structured Review."
    );
    expect(disposition).toHaveValue("hold");
    expect(note).toHaveValue("Keep this decision unchanged.");
    expect(within(summary).getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(within(summary).getByRole("button", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("private scroll detail");
    expect(document.body).not.toHaveTextContent("private focus detail");
  });

  it("keeps Back focused when its exact shortlist action is missing and preserves the inspector", async () => {
    render(<ShortlistHarness />);
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const action = within(summary).getByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    });
    const heading = document.getElementById("shortlist-test-review-source-heading-opportunity-0")!;
    installScrollSpy(heading);
    fireEvent.click(action);
    const card = heading.closest("article")!;
    fireEvent.click(within(card).getByRole("button", { name: "View evidence fb-222222222222" }));
    const inspector = within(card).getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());
    const back = within(card).getByRole("button", {
      name: 'Back to shortlist decision for opportunity 1 "Validate combat variety"'
    });

    action.remove();
    back.focus();
    expect(() => fireEvent.click(back)).not.toThrow();
    expect(back).toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Navigation stopped. The matching shortlist decision is unavailable in the current Structured Review."
    );
    expect(within(card).getByRole("region", { name: "Evidence detail" })).toBe(inspector);
    expect(within(summary).getByText("1 selected, 0 assessed, 1 not assessed")).toBeInTheDocument();
  });

  it("uses the stable shortlist heading when the initiating action becomes unavailable", () => {
    render(<ShortlistHarness />);
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const summaryHeading = within(summary).getByRole("heading", { name: "Analyst shortlist" });
    const action = within(summary).getByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    }) as HTMLButtonElement;
    const heading = document.getElementById("shortlist-test-review-source-heading-opportunity-0")!;
    Object.defineProperty(heading, "scrollIntoView", {
      configurable: true,
      value: vi.fn(() => { action.disabled = true; })
    });
    Object.defineProperty(heading, "focus", {
      configurable: true,
      value: vi.fn(() => { throw new Error("private focus detail"); })
    });

    action.focus();
    fireEvent.click(action);
    expect(summaryHeading).toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent(/Navigation stopped/);
    expect(within(summary).getByText("1 selected, 0 assessed, 1 not assessed")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("private focus detail");
  });

  it("derives source Back controls directly from current shortlist membership", () => {
    render(<ShortlistHarness />);
    const toggle = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    });
    fireEvent.click(toggle);
    expect(screen.getByRole("button", {
      name: 'Back to shortlist decision for opportunity 1 "Validate combat variety"'
    })).toBeInTheDocument();
    expect(screen.getByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate combat variety" from Analyst shortlist'
    }));
    expect(screen.queryByRole("button", {
      name: 'Back to shortlist decision for opportunity 1 "Validate combat variety"'
    })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    })).not.toBeInTheDocument();
    expect(screen.getByText("0 selected, 0 assessed, 0 not assessed")).toBeInTheDocument();
  });

  it("fails closed when Review becomes unavailable and removes every triage control", async () => {
    const onAvailabilityChange = vi.fn();
    const { rerender } = render(<ShortlistHarness onAvailabilityChange={onAvailabilityChange} />);
    await waitFor(() => expect(onAvailabilityChange).toHaveBeenLastCalledWith(true));
    expect(screen.getByRole("region", { name: "Analyst shortlist" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate combat variety" to Analyst shortlist'
    }));
    const sourceAction = screen.getByRole("button", {
      name: 'Review source item for opportunity 1 "Validate combat variety"'
    });
    document.getElementById("shortlist-test-review-source-heading-opportunity-0")!.remove();
    fireEvent.click(sourceAction);
    expect(screen.getByRole("status")).toHaveTextContent(/Navigation stopped/);

    rerender(<ShortlistHarness input={{ schema_version: "3c.3" }}
      onAvailabilityChange={onAvailabilityChange} />);
    await waitFor(() => expect(onAvailabilityChange).toHaveBeenLastCalledWith(false));
    expect(screen.queryByRole("region", { name: "Analyst shortlist" })).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /Analyst shortlist/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Review source item for / })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Back to shortlist decision for / })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Structured review unavailable" })).toBeInTheDocument();
  });

  it("renders one semantic six-item index with matching focus targets and Back controls", () => {
    const { container } = renderReview();
    const navigation = screen.getByRole("navigation", { name: "Review sections" });
    const indexButtons = within(navigation).getAllByRole("button");

    expect(indexButtons.map((button) => button.textContent)).toEqual(
      REVIEW_SECTIONS.map((section) => section.label)
    );
    expect(indexButtons).toHaveLength(6);
    expect(navigation).not.toHaveAttribute("role", "tablist");
    expect(within(navigation).queryByRole("link")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /^Back to Review index from / })).toHaveLength(6);

    for (const [index, section] of REVIEW_SECTIONS.entries()) {
      const indexButton = indexButtons[index];
      expect(indexButton.tagName).toBe("BUTTON");
      expect(indexButton).toHaveAttribute("type", "button");
      expect(indexButton).toBeEnabled();
      expect(indexButton).toHaveAttribute("id", `structured-test-index-${section.key}`);

      const heading = screen.getByRole("heading", { level: 3, name: section.label });
      expect(heading).toHaveAttribute("id", `structured-test-${section.key}`);
      expect(heading).toHaveAttribute("tabindex", "-1");
      const sectionElement = heading.closest("section");
      expect(sectionElement).not.toBeNull();
      const back = within(sectionElement!).getByRole("button", {
        name: `Back to Review index from ${section.label}`
      });
      expect(back.tagName).toBe("BUTTON");
      expect(back).toHaveAttribute("type", "button");
      expect(back).toHaveTextContent("Back to Review index");
    }

    const ids = [...container.querySelectorAll<HTMLElement>("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(container.querySelector("[aria-current], [role='link']")).not.toBeInTheDocument();
  });

  it("jumps and returns focus with deterministic scroll and no URL, history, or network effect", () => {
    const originalUrl = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#review-origin`);
    const initialHistoryLength = window.history.length;
    const pushState = vi.spyOn(window.history, "pushState");
    const replaceState = vi.spyOn(window.history, "replaceState");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    renderReview();
    const navigation = screen.getByRole("navigation", { name: "Review sections" });

    for (const section of REVIEW_SECTIONS) {
      const indexButton = within(navigation).getByRole("button", { name: section.label });
      const heading = screen.getByRole("heading", { level: 3, name: section.label });
      const headingScroll = installScrollSpy(heading);
      const indexScroll = installScrollSpy(indexButton);

      fireEvent.click(indexButton);
      expect(heading).toHaveFocus();
      expect(headingScroll).toHaveBeenCalledOnce();
      expect(headingScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });

      const back = within(heading.closest("section")!).getByRole("button", {
        name: `Back to Review index from ${section.label}`
      });
      fireEvent.click(back);
      expect(indexButton).toHaveFocus();
      expect(indexScroll).toHaveBeenCalledOnce();
      expect(indexScroll).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    }

    expect(window.location.hash).toBe("#review-origin");
    expect(window.history.length).toBe(initialHistoryLength);
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    pushState.mockRestore();
    replaceState.mockRestore();
    window.history.replaceState(null, "", originalUrl);
  });

  it("renders independent empty states without hiding populated sibling sections", () => {
    const payload = structuredResultJson();
    payload.opportunities_and_risks = [
      {
        kind: "risk",
        title: "Only supplied risk",
        analysis: "A risk remains visible.",
        evidence_ids: ["cmp-111111111111"],
        classification: "analysis_inference"
      }
    ];
    payload.recommendation_candidates = [];
    nested(payload, "executive_snapshot").items = [];
    renderReview(payload);

    expect(screen.getByText("No executive snapshot items were returned for this completed result.")).toBeInTheDocument();
    expect(screen.getByText("No opportunities were returned for this completed result.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Only supplied risk" })).toBeInTheDocument();
    expect(screen.getByText("No recommendation candidates were returned for this completed result.")).toBeInTheDocument();
    const navigation = screen.getByRole("navigation", { name: "Review sections" });
    expect(within(navigation).getAllByRole("button")).toHaveLength(6);
    expect(screen.getAllByRole("button", { name: /^Back to Review index from / })).toHaveLength(6);
    for (const label of ["Executive snapshot", "Opportunities and risks", "Recommendation candidates"]) {
      fireEvent.click(within(navigation).getByRole("button", { name: label }));
      expect(screen.getByRole("heading", { level: 3, name: label })).toHaveFocus();
    }
  });

  it("opens exact competitor and feedback detail, switches one inspector, and returns focus on Close", async () => {
    renderReview();
    const competitorTrigger = screen.getAllByRole("button", {
      name: "View evidence cmp-111111111111"
    })[0];
    competitorTrigger.focus();
    fireEvent.click(competitorTrigger);

    let inspector = screen.getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());
    expect(competitorTrigger).toHaveAttribute("aria-expanded", "true");
    for (const value of [
      "cmp-111111111111", "Rival One", "Action roguelike", "PC", "Fast repeat runs",
      "Weapon variety", "Competitor source one", "https://example.com/rival-one", "official page"
    ]) expect(within(inspector).getByText(value)).toBeInTheDocument();
    expect(within(inspector).getByText(/accepted normalized current-run evidence/i)).toHaveTextContent(
      "Source metadata is supplied metadata, not validation, credibility scoring, ranking, or freshness assessment."
    );

    const feedbackTrigger = screen.getAllByRole("button", {
      name: "View evidence fb-222222222222"
    })[0];
    fireEvent.click(feedbackTrigger);
    inspector = screen.getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());
    expect(screen.getAllByRole("region", { name: "Evidence detail" })).toHaveLength(1);
    expect(competitorTrigger).toHaveAttribute("aria-expanded", "false");
    expect(feedbackTrigger).toHaveAttribute("aria-expanded", "true");
    expect(within(inspector).getByText("Combat variety supports another run.")).toBeInTheDocument();
    expect(within(inspector).getByText("Feedback one")).toBeInTheDocument();
    expect(within(inspector).getAllByText("Not supplied")).toHaveLength(2);

    fireEvent.click(within(inspector).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(feedbackTrigger).toHaveFocus();
    expect(feedbackTrigger).toHaveAttribute("aria-expanded", "false");
  });

  it("keeps the existing inspector in its origin through section jump and Back navigation", async () => {
    renderReview();
    const trigger = screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0];
    const origin = trigger.closest("article");
    expect(origin).not.toBeNull();
    fireEvent.click(trigger);
    const inspector = screen.getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());
    const inspectorId = inspector.id;
    const triggerId = trigger.id;
    const navigation = screen.getByRole("navigation", { name: "Review sections" });
    const themesButton = within(navigation).getByRole("button", { name: "Player feedback themes" });

    fireEvent.click(themesButton);
    const themesHeading = screen.getByRole("heading", { level: 3, name: "Player feedback themes" });
    expect(themesHeading).toHaveFocus();
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBe(inspector);
    expect(within(origin!).getByRole("region", { name: "Evidence detail" })).toBe(inspector);
    expect(screen.getAllByRole("region", { name: "Evidence detail" })).toHaveLength(1);
    expect(inspector).toHaveAttribute("id", inspectorId);
    expect(trigger).toHaveAttribute("id", triggerId);
    expect(trigger).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(within(themesHeading.closest("section")!).getByRole("button", {
      name: "Back to Review index from Player feedback themes"
    }));
    expect(themesButton).toHaveFocus();
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBe(inspector);

    fireEvent.click(within(navigation).getByRole("button", { name: "Executive snapshot" }));
    expect(screen.getByRole("heading", { level: 3, name: "Executive snapshot" })).toHaveFocus();
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBe(inspector);
    fireEvent.click(within(inspector).getByRole("button", { name: "Close" }));
    expect(trigger).toHaveFocus();
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
  });

  it("moves the inspector between repeated references to the same canonical evidence", () => {
    renderReview();
    const repeatedTriggers = screen.getAllByRole("button", {
      name: "View evidence cmp-111111111111"
    });
    const firstOrigin = repeatedTriggers[0].closest("article");
    const secondOrigin = repeatedTriggers[1].closest("article");
    expect(firstOrigin).not.toBeNull();
    expect(secondOrigin).not.toBeNull();

    fireEvent.click(repeatedTriggers[0]);
    expect(within(firstOrigin!).getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(within(secondOrigin!).queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();

    fireEvent.click(repeatedTriggers[1]);
    expect(within(firstOrigin!).queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(within(secondOrigin!).getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();
    expect(screen.getAllByRole("region", { name: "Evidence detail" })).toHaveLength(1);
  });

  it("isolates a malformed reference, switches one inspector, and returns focus for both states", async () => {
    const payload = structuredResultJson();
    (payload.opportunities_and_risks as MutableRecord[])[0].evidence_ids = [
      "fb-222222222222", "malformed<reference>"
    ];
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const { container } = renderReview(payload);
    const finding = screen.getByRole("heading", { name: "Validate combat variety" }).closest("article")!;
    const unresolvedTrigger = within(finding).getByRole("button", {
      name: "View evidence malformed<reference>"
    });
    const resolvedTrigger = within(finding).getByRole("button", {
      name: "View evidence fb-222222222222"
    });

    fireEvent.click(unresolvedTrigger);
    let inspector = screen.getByRole("region", { name: "Evidence detail" });
    await waitFor(() => expect(within(inspector).getByRole("heading", { name: "Evidence detail" })).toHaveFocus());
    expect(within(inspector).getByText(/did not resolve to normalized current-run evidence detail/i))
      .toHaveTextContent("Audit is citation coverage and Sources is supplied source-metadata grouping");
    expect(inspector).toHaveTextContent("neither is evidence-detail authority");
    expect(inspector).toHaveTextContent("validation, credibility, ranking, or freshness assessment");
    expect(within(inspector).queryByText(/This is accepted normalized current-run evidence/i))
      .not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Executive snapshot" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 3, name: "Recommendation candidates" })).toBeInTheDocument();
    expect(within(finding).getAllByRole("button", { name: /View evidence/ })).toHaveLength(2);

    fireEvent.click(resolvedTrigger);
    inspector = screen.getByRole("region", { name: "Evidence detail" });
    expect(screen.getAllByRole("region", { name: "Evidence detail" })).toHaveLength(1);
    expect(within(inspector).getByText("Combat variety supports another run.")).toBeInTheDocument();
    expect(within(inspector).getByText(/This is accepted normalized current-run evidence/i)).toBeInTheDocument();

    fireEvent.click(unresolvedTrigger);
    inspector = screen.getByRole("region", { name: "Evidence detail" });
    fireEvent.click(within(inspector).getByRole("button", { name: "Close" }));
    expect(unresolvedTrigger).toHaveFocus();
    fireEvent.click(resolvedTrigger);
    inspector = screen.getByRole("region", { name: "Evidence detail" });
    fireEvent.click(within(inspector).getByRole("button", { name: "Close" }));
    expect(resolvedTrigger).toHaveFocus();
    expect(container.querySelector("em, script, img, a")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("keeps one malformed normalized detail local to its reference", () => {
    const payload = structuredResultJson();
    const competitor = ((payload.normalized_inputs as MutableRecord).competitors as MutableRecord[])[0];
    competitor.source_url = "not-a-url";
    renderReview(payload);
    const finding = screen.getByRole("heading", { name: "Validate combat variety" }).closest("article")!;
    const competitorTrigger = within(finding).getByRole("button", {
      name: "View evidence cmp-111111111111"
    });
    const feedbackTrigger = within(finding).getByRole("button", {
      name: "View evidence fb-222222222222"
    });

    fireEvent.click(competitorTrigger);
    let inspector = screen.getByRole("region", { name: "Evidence detail" });
    expect(within(inspector).getByText(/did not resolve to normalized current-run evidence detail/i))
      .toBeInTheDocument();
    expect(within(inspector).queryByText(/This is accepted normalized current-run evidence/i))
      .not.toBeInTheDocument();
    expect(within(finding).getAllByRole("button", { name: /View evidence/ })).toHaveLength(2);
    expect(screen.getByRole("heading", { name: "Player feedback themes" })).toBeInTheDocument();

    fireEvent.click(feedbackTrigger);
    inspector = screen.getByRole("region", { name: "Evidence detail" });
    expect(screen.getAllByRole("region", { name: "Evidence detail" })).toHaveLength(1);
    expect(within(inspector).getByText("Combat variety supports another run.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Structured review unavailable" })).not.toBeInTheDocument();
  });

  it("closes safely when the originating trigger is no longer connected", () => {
    renderReview();
    const trigger = screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0];
    fireEvent.click(trigger);
    const inspector = screen.getByRole("region", { name: "Evidence detail" });
    trigger.remove();
    expect(() => fireEvent.click(within(inspector).getByRole("button", { name: "Close" }))).not.toThrow();
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
  });

  it("no-ops safely for hidden or disconnected jump and Back targets", () => {
    renderReview();
    const navigation = screen.getByRole("navigation", { name: "Review sections" });
    const scopeButton = within(navigation).getByRole("button", { name: "Scope and dataset" });
    const scopeHeading = screen.getByRole("heading", { level: 3, name: "Scope and dataset" });
    const scopeSection = scopeHeading.closest("section")!;
    const scopeScroll = installScrollSpy(scopeHeading);

    scopeButton.focus();
    scopeSection.hidden = true;
    expect(() => fireEvent.click(scopeButton)).not.toThrow();
    expect(scopeButton).toHaveFocus();
    expect(scopeScroll).not.toHaveBeenCalled();

    scopeSection.hidden = false;
    scopeHeading.remove();
    expect(document.getElementById("structured-test-scope")).toBeNull();
    expect(() => fireEvent.click(scopeButton)).not.toThrow();
    expect(scopeButton).toHaveFocus();

    const themesHeading = screen.getByRole("heading", { level: 3, name: "Player feedback themes" });
    const themesBack = within(themesHeading.closest("section")!).getByRole("button", {
      name: "Back to Review index from Player feedback themes"
    });
    within(navigation).getByRole("button", { name: "Player feedback themes" }).remove();
    themesBack.focus();
    expect(() => fireEvent.click(themesBack)).not.toThrow();
    expect(themesBack).toHaveFocus();
  });

  it("clears an open inspector when the completed-response input changes", async () => {
    const first = structuredResultJson();
    const { rerender } = render(<StructuredResultReview idPrefix="structured-test" input={first} />);
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0]);
    expect(screen.getByRole("region", { name: "Evidence detail" })).toBeInTheDocument();

    const second = structuredResultJson();
    (second.normalized_inputs as MutableRecord).game = {
      ...((second.normalized_inputs as MutableRecord).game as MutableRecord),
      name: "Replacement response"
    };
    rerender(<StructuredResultReview idPrefix="structured-test" input={second} />);
    await waitFor(() => expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument());
    expect(screen.getByText("Replacement response")).toBeInTheDocument();
    for (const button of screen.getAllByRole("button", { name: /View evidence/ })) {
      expect(button).toHaveAttribute("aria-expanded", "false");
    }
    const navigation = screen.getByRole("navigation", { name: "Review sections" });
    expect(within(navigation).getAllByRole("button")).toHaveLength(6);
    fireEvent.click(within(navigation).getByRole("button", { name: "Recommendation candidates" }));
    expect(screen.getByRole("heading", { level: 3, name: "Recommendation candidates" })).toHaveFocus();
  });

  it("renders HTML-like and long evidence only as text and performs no fetch or link navigation", () => {
    const payload = structuredResultJson();
    const htmlLikeText = '<img src="x" onerror="secret()"><script>secret()</script>';
    const longText = "Long normalized feedback content ".repeat(400);
    const feedback = ((payload.normalized_inputs as MutableRecord).player_feedback as MutableRecord[])[0];
    feedback.text = `${htmlLikeText} ${longText}`;
    feedback.source_url = `https://example.com/${"long-path-".repeat(80)}`;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const { container } = renderReview(payload);
    fireEvent.click(screen.getAllByRole("button", { name: "View evidence fb-222222222222" })[0]);
    const inspector = screen.getByRole("region", { name: "Evidence detail" });

    expect(inspector).toHaveTextContent(htmlLikeText);
    expect(inspector).toHaveTextContent(longText.trim());
    expect(container.querySelector("img, script")).not.toBeInTheDocument();
    expect(within(inspector).queryByRole("link")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    const evidenceList = screen.getAllByRole("list", { name: "Evidence IDs" })[0];
    expect(within(evidenceList).getAllByRole("listitem").length).toBeGreaterThan(0);
    expect(container.querySelector("[style]")).not.toBeInTheDocument();
  });

  it.each([
    ["wrong schema", { ...structuredResultJson(), schema_version: "4.0" }],
    ["missing subtree", (() => { const payload = structuredResultJson(); delete payload.competitor_summary; return payload; })()],
    ["empty source title", (() => {
      const payload = structuredResultJson();
      (payload.opportunities_and_risks as MutableRecord[])[0].title = "";
      return payload;
    })()],
    ["unexpected consumed key", (() => { const payload = structuredResultJson(); nested(payload, "executive_snapshot").unexpected = true; return payload; })()],
    ["throwing input", new Proxy({}, { get() { throw new Error("secret parser path"); } })]
  ])("fails closed for %s while preserving the completed-result escape hatch", (_label, input) => {
    renderReview(input);

    expect(screen.getByRole("heading", { name: "Structured review unavailable" })).toBeInTheDocument();
    expect(screen.getByText(/raw views and current-response downloads remain available/i)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Executive snapshot" })).not.toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Review sections" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Back to Review index from / })).not.toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("secret parser path");
  });
});

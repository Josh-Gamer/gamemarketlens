import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { StructuredResultReview } from "./StructuredResultReview";
import type { JsonObject } from "./types";

type MutableRecord = Record<string, unknown>;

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

describe("StructuredResultReview", () => {
  it("renders the fixed section order and consumed decision-review fields", () => {
    const { container } = renderReview();

    expect(container.querySelectorAll("section").length).toBeGreaterThanOrEqual(8);
    expect(container.querySelectorAll("article").length).toBeGreaterThanOrEqual(6);
    expect(container.querySelectorAll("dl").length).toBeGreaterThanOrEqual(3);
    expect(screen.getAllByRole("heading", { level: 3 }).map((heading) => heading.textContent)).toEqual([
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
    expect(screen.getByRole("heading", { name: "Recommendation candidates" })).toBeInTheDocument();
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
    ["unexpected consumed key", (() => { const payload = structuredResultJson(); nested(payload, "executive_snapshot").unexpected = true; return payload; })()],
    ["throwing input", new Proxy({}, { get() { throw new Error("secret parser path"); } })]
  ])("fails closed for %s while preserving the completed-result escape hatch", (_label, input) => {
    renderReview(input);

    expect(screen.getByRole("heading", { name: "Structured review unavailable" })).toBeInTheDocument();
    expect(screen.getByText(/raw views and current-response downloads remain available/i)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Executive snapshot" })).not.toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("secret parser path");
  });
});

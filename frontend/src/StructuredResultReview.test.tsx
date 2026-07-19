import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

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
    expect(screen.queryByRole("button", { name: /cmp-|fb-/ })).not.toBeInTheDocument();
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

  it("renders HTML-like and long strings only as visible text without interactive evidence behavior", () => {
    const payload = structuredResultJson();
    const htmlLikeText = '<img src="x" onerror="secret()"><script>secret()</script>';
    const longText = "Long structured review content ".repeat(400);
    (payload.player_feedback_themes as MutableRecord[])[0].analysis = `${htmlLikeText} ${longText}`;
    const { container } = renderReview(payload);

    expect(container).toHaveTextContent(htmlLikeText);
    expect(container).toHaveTextContent(longText.trim());
    expect(container.querySelector("img, script")).not.toBeInTheDocument();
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

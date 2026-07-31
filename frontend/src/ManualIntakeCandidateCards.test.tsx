import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { StrictMode, useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
import { GameIdentityPanel } from "./GameIdentityPanel";
import fixtureDocument from "./fixtures/igdbIdentityCases.json";
import {
  IDENTITY_INFORMATION_URL,
  gameIdentityCandidateId,
  isGameIdentityResolveData,
  rankGameIdentityCandidates,
  validateGameIdentityInput,
  type GameIdentityCandidate,
  type GameIdentityEntityClass,
  type GameIdentityEntityStatus,
  type GameIdentityResolveData,
  type NameGameIdentityRequest
} from "./gameIdentity";
import type {
  WikidataIdentityCandidate,
  WikidataIdentityResolveData
} from "./wikidataIdentity";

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

interface RawNamedValue {
  id?: number;
  name?: string;
  type?: string;
  status?: string;
  region?: string;
}

interface RawGame {
  id: number;
  name: string;
  alternative_names?: RawNamedValue[];
  game_localizations?: Array<{ name: string; region?: RawNamedValue }>;
  game_type?: RawNamedValue;
  game_status?: RawNamedValue;
  version_parent?: { id: number; name: string };
  version_title?: string;
  parent_game?: { id: number; name: string };
  platforms?: RawNamedValue[];
  release_dates?: Array<{
    human?: string;
    platform?: RawNamedValue;
    release_region?: RawNamedValue;
    status?: RawNamedValue;
  }>;
}

interface FixtureCase {
  case_id: string;
  category: string;
  request: NameGameIdentityRequest;
  games: RawGame[];
  expected_order: number[];
  intended_source_game_id: number;
}

interface FixtureDocument {
  schema: string;
  notice: string;
  category_counts: Record<string, number>;
  cases: FixtureCase[];
}

const fixture = fixtureDocument as FixtureDocument;
const MAIN_GAME_NOTE =
  "IGDB labels this record as Main Game, but product-semantic base-game status " +
  "is not independently established.";
const GAME_NOTE =
  "IGDB labels this record as Game, but product-semantic base-game status is not " +
  "independently established.";
const MAIN_GAME_CONFLICT_NOTE =
  "IGDB labels this record as Main Game, but provider-supplied version or parent " +
  "metadata conflicts with publishing it as a base game.";
const MISSING_GAME_TYPE_NOTE =
  "IGDB did not supply a game type; the product-facing class remains unknown.";
const UNRECOGNIZED_GAME_TYPE_NOTE =
  "IGDB returned a game type not recognized by the current product taxonomy; " +
  "no class was inferred.";
const UNSUPPORTED_GAME_TYPE_NOTE =
  "The provider game type is intentionally unsupported by the current product " +
  "taxonomy; the class remains unknown.";
const unsupportedGameTypes = new Set([
  "demo",
  "prologue",
  "playtest",
  "test server",
  "dedicated server",
  "tool",
  "soundtrack",
  "bonus content"
]);
const classMap: Record<string, GameIdentityEntityClass> = {
  "dlc addon": "DLC",
  dlc: "DLC",
  expansion: "expansion",
  "standalone expansion": "standalone expansion",
  bundle: "bundle",
  mod: "mod",
  episode: "episode",
  season: "season",
  remake: "remake",
  remaster: "remaster",
  "expanded game": "expanded game",
  port: "port",
  fork: "fork",
  pack: "pack",
  update: "update",
  edition: "version/edition",
  version: "version/edition"
};
const statusMap: Record<string, GameIdentityEntityStatus> = {
  released: "released",
  alpha: "alpha",
  beta: "beta",
  "early access": "Early Access",
  offline: "offline",
  cancelled: "cancelled",
  canceled: "cancelled",
  rumored: "rumored",
  delisted: "delisted"
};

function candidateFromRaw(
  request: NameGameIdentityRequest,
  game: RawGame
): GameIdentityCandidate {
  const providerType = game.game_type?.type?.trim().toLowerCase() ?? "";
  const relationConflict = Boolean(
    game.version_title || game.version_parent || game.parent_game
  );
  let gameClass: GameIdentityEntityClass = classMap[providerType] ?? "unknown";
  let taxonomyNote: string | null = null;
  if (!providerType) {
    taxonomyNote = MISSING_GAME_TYPE_NOTE;
  } else if (providerType === "main game") {
    gameClass = "unknown";
    taxonomyNote = relationConflict ? MAIN_GAME_CONFLICT_NOTE : MAIN_GAME_NOTE;
  } else if (providerType === "game") {
    gameClass = "unknown";
    taxonomyNote = GAME_NOTE;
  } else if (unsupportedGameTypes.has(providerType)) {
    gameClass = "unknown";
    taxonomyNote = UNSUPPORTED_GAME_TYPE_NOTE;
  } else if (!(providerType in classMap)) {
    taxonomyNote = UNRECOGNIZED_GAME_TYPE_NOTE;
  }
  const gameStatus = statusMap[game.game_status?.status?.toLowerCase() ?? ""] ?? "unknown";
  const ambiguityNotes = [
    ...(taxonomyNote ? [taxonomyNote] : []),
    "Explicit confirmation is required before using this identity."
  ];
  if (gameClass !== "main/base game" && gameClass !== "unknown") {
    ambiguityNotes.push(`Provider classifies this identity as ${gameClass}.`);
  }
  if (gameStatus === "unknown") {
    ambiguityNotes.push("Provider release status is missing or unrecognized.");
  }
  if (game.version_parent) {
    ambiguityNotes.push(
      "This identity is a version or edition with a provider-supplied parent."
    );
  }
  if (game.parent_game) {
    ambiguityNotes.push(
      "This identity has a provider-supplied parent-game relationship."
    );
  }
  return {
    candidate_id: gameIdentityCandidateId(request, game.id),
    source: "igdb",
    source_game_id: game.id,
    canonical_title: game.name,
    alternative_titles: game.alternative_names?.flatMap((item) => item.name ? [item.name] : []) ?? [],
    localized_titles: game.game_localizations?.map((item) => item.name) ?? [],
    entity_class: gameClass,
    entity_status: gameStatus,
    version_or_parent_context: {
      version_title: game.version_title ?? null,
      version_parent: game.version_parent ? {
        source_game_id: game.version_parent.id,
        name: game.version_parent.name
      } : null,
      parent_game: game.parent_game ? {
        source_game_id: game.parent_game.id,
        name: game.parent_game.name
      } : null
    },
    developer_names: [],
    publisher_names: [],
    platforms: game.platforms?.flatMap((item) => item.name ? [item.name] : []) ?? [],
    release_context: {
      first_release_date: null,
      releases: game.release_dates?.map((release) => ({
        date: null,
        human: release.human ?? null,
        platform: release.platform?.name ?? null,
        region: release.release_region?.region ?? null,
        status: release.status?.name ?? null
      })) ?? []
    },
    external_ids: [],
    identity_provenance: {
      provider: "igdb",
      source_game_id: game.id,
      information_url: IDENTITY_INFORMATION_URL
    },
    match_reasons: [],
    ambiguity_notes: ambiguityNotes,
    requires_confirmation: true
  };
}

function validData(candidate: GameIdentityCandidate) {
  return {
    operation: "game_identity_resolve",
    provider: "igdb",
    request_mode: "name",
    candidates: [candidate],
    attribution: { source: "IGDB", information_url: IDENTITY_INFORMATION_URL }
  };
}

describe("game identity cross-language contract", () => {
  it("freezes exactly 48 synthetic cases and the declared category counts", () => {
    expect(fixture.schema).toBe("synthetic_identity_ordering_v1");
    expect(fixture.notice).toContain("Fully synthetic");
    expect(fixture.cases).toHaveLength(48);
    const actualCounts = fixture.cases.reduce<Record<string, number>>((counts, item) => {
      counts[item.category] = (counts[item.category] ?? 0) + 1;
      return counts;
    }, {});
    expect(actualCounts).toEqual(fixture.category_counts);
    expect(Object.values(actualCounts).reduce((total, count) => total + count, 0)).toBe(48);
  });

  it("matches Python ordering semantics for every frozen case", () => {
    let topFiveSuccesses = 0;
    for (const item of fixture.cases) {
      const ranked = rankGameIdentityCandidates(
        item.request,
        item.games.map((game) => candidateFromRaw(item.request, game))
      );
      const order = ranked.map((candidate) => candidate.source_game_id);
      expect(order, item.case_id).toEqual(item.expected_order);
      expect(ranked.every((candidate) => candidate.requires_confirmation)).toBe(true);
      if (order.slice(0, 5).includes(item.intended_source_game_id)) topFiveSuccesses += 1;
    }
    expect(topFiveSuccesses / fixture.cases.length).toBeGreaterThanOrEqual(0.95);
  });

  it("shares the deterministic response-local candidate ID algorithm", () => {
    expect(gameIdentityCandidateId(
      { mode: "name", game_name: "Synthetic Identity 01" },
      10011
    )).toBe("idc-20e8a23d6bb2");
  });

  it("does not treat missing release metadata as an edition-hint match", () => {
    const request: NameGameIdentityRequest = {
      mode: "name",
      game_name: "Synthetic Quest",
      release_or_edition: "Deluxe"
    };
    const ordinary = candidateFromRaw(request, { id: 100, name: "Synthetic Quest" });
    const deluxe = candidateFromRaw(request, {
      id: 200,
      name: "Synthetic Quest",
      version_title: "Deluxe"
    });

    const ranked = rankGameIdentityCandidates(request, [ordinary, deluxe]);

    expect(ranked.map((item) => item.source_game_id)).toEqual([200, 100]);
    const releaseReason = "Release or edition hint matches provider identity metadata.";
    expect(ranked[0]!.match_reasons).toContain(releaseReason);
    expect(ranked[1]!.match_reasons).not.toContain(releaseReason);
  });

  it("preserves every backend ambiguity note exactly during local rerank", () => {
    const request: NameGameIdentityRequest = {
      mode: "name",
      game_name: "Synthetic Quest",
      platform: "PC"
    };
    const backendNotes = [
      MAIN_GAME_NOTE,
      "Synthetic backend note retained twice.",
      "Synthetic backend note retained twice."
    ];
    const inputCandidate: GameIdentityCandidate = {
      ...candidateFromRaw(request, {
        id: 77,
        name: "Synthetic Quest",
        game_type: { type: "Main Game" },
        platforms: [{ name: "PC" }]
      }),
      ambiguity_notes: backendNotes
    };
    const inputSnapshot = JSON.stringify(inputCandidate);

    expect(isGameIdentityResolveData(validData(inputCandidate))).toBe(true);
    const [reranked] = rankGameIdentityCandidates(request, [inputCandidate], 9);

    expect(reranked?.entity_class).toBe("unknown");
    expect(reranked?.ambiguity_notes).toEqual(backendNotes);
    expect(reranked?.ambiguity_notes).not.toBe(inputCandidate.ambiguity_notes);
    expect(reranked?.match_reasons).toEqual([
      "Exact canonical-title match.",
      "Platform hint matches provider identity metadata."
    ]);
    expect(reranked?.candidate_id).toBe(gameIdentityCandidateId(request, 77, 9));
    const [rerankedAgain] = rankGameIdentityCandidates(request, [reranked!], 10);
    expect(rerankedAgain?.ambiguity_notes).toEqual(backendNotes);
    expect(rerankedAgain?.candidate_id).toBe(gameIdentityCandidateId(request, 77, 10));
    expect(JSON.stringify(inputCandidate)).toBe(inputSnapshot);
  });

  it("uses only owned taxonomy notes for private provider-priority parity", () => {
    const request: NameGameIdentityRequest = {
      mode: "name",
      game_name: "Synthetic Tie"
    };
    const games: RawGame[] = [
      { id: 300, name: "Synthetic Tie", game_type: { type: "Main Game" } },
      { id: 200, name: "Synthetic Tie", game_type: { type: "Game" } },
      {
        id: 100,
        name: "Synthetic Tie",
        game_type: { type: "Main Game" },
        version_title: "Synthetic Conflict"
      },
      { id: 50, name: "Synthetic Tie", game_type: { type: "Remake" } },
      { id: 10, name: "Synthetic Tie", game_type: { type: "Synthetic Unknown" } }
    ];

    const ranked = rankGameIdentityCandidates(
      request,
      games.map((game) => candidateFromRaw(request, game))
    );

    expect(ranked.map((item) => item.source_game_id)).toEqual([100, 200, 300, 50, 10]);
    expect(ranked.every((item) => item.entity_class !== "main/base game")).toBe(true);
    expect(ranked[0]?.ambiguity_notes[0]).toBe(MAIN_GAME_CONFLICT_NOTE);
    expect(ranked[1]?.ambiguity_notes[0]).toBe(GAME_NOTE);
    expect(ranked[2]?.ambiguity_notes[0]).toBe(MAIN_GAME_NOTE);
  });

  it("does not infer provider priority from similar arbitrary prose", () => {
    const request: NameGameIdentityRequest = {
      mode: "name",
      game_name: "Synthetic Tie"
    };
    const proseOnly: GameIdentityCandidate = {
      ...candidateFromRaw(request, { id: 10, name: "Synthetic Tie" }),
      ambiguity_notes: [
        "IGDB labels this record as Main Game, but this is not an owned taxonomy note."
      ]
    };
    const recognized = candidateFromRaw(request, {
      id: 20,
      name: "Synthetic Tie",
      game_type: { type: "Remake" }
    });

    expect(rankGameIdentityCandidates(request, [proseOnly, recognized])
      .map((item) => item.source_game_id)).toEqual([20, 10]);
  });

  it("continues to freeze the corrected release status field", () => {
    const serialized = JSON.stringify(fixture);
    expect(serialized).toContain('"status":{"name":');
    expect(serialized).not.toContain('"status":{"status":');
  });
});

describe("game identity browser boundary", () => {
  const request: NameGameIdentityRequest = { mode: "name", game_name: "Synthetic Identity 01" };
  const candidate = candidateFromRaw(request, fixture.cases[0]!.games[0]!);

  it("accepts only the exact bounded attributed response contract", () => {
    expect(isGameIdentityResolveData(validData(candidate))).toBe(true);
    expect(isGameIdentityResolveData({
      ...validData(candidate),
      attribution: { source: "IGDB", information_url: "https://untrusted.test/" }
    })).toBe(false);
    expect(isGameIdentityResolveData({
      ...validData(candidate),
      candidates: [candidate, candidate]
    })).toBe(false);
    expect(isGameIdentityResolveData({ ...validData(candidate), extra: true })).toBe(false);
  });

  it("binds exact-ID response candidates and selection IDs to the request", () => {
    const exactRequest = {
      mode: "igdb_id",
      igdb_id: candidate.source_game_id
    } as const;
    const exactCandidate = {
      ...candidate,
      candidate_id: gameIdentityCandidateId(exactRequest, candidate.source_game_id)
    };
    const exactData = {
      ...validData(exactCandidate),
      request_mode: "igdb_id"
    };

    expect(isGameIdentityResolveData(exactData, exactRequest)).toBe(true);
    expect(isGameIdentityResolveData(exactData, {
      mode: "igdb_id",
      igdb_id: candidate.source_game_id + 1
    })).toBe(false);
    expect(isGameIdentityResolveData({
      ...exactData,
      candidates: [exactCandidate, {
        ...exactCandidate,
        source_game_id: candidate.source_game_id + 1,
        candidate_id: gameIdentityCandidateId(
          exactRequest,
          candidate.source_game_id + 1
        ),
        identity_provenance: {
          ...exactCandidate.identity_provenance,
          source_game_id: candidate.source_game_id + 1
        }
      }]
    }, exactRequest)).toBe(false);
  });

  it("rejects unsafe, overlong, coerced, or unexpectedly shaped response fields", () => {
    expect(isGameIdentityResolveData({
      ...validData(candidate),
      request_mode: 7
    })).toBe(false);
    expect(isGameIdentityResolveData(validData({
      ...candidate,
      canonical_title: "unsafe\u0000title"
    }))).toBe(false);
    expect(isGameIdentityResolveData(validData({
      ...candidate,
      canonical_title: "x".repeat(301)
    }))).toBe(false);
    expect(isGameIdentityResolveData(validData({
      ...candidate,
      version_or_parent_context: {
        ...candidate.version_or_parent_context,
        unexpected: true
      }
    } as unknown as GameIdentityCandidate))).toBe(false);
  });

  it("mirrors strict browser name normalization and positive exact ID validation", () => {
    expect(validateGameIdentityInput("name", {
      gameName: "  Cafe\u0301  ",
      igdbId: "",
      platform: " PC ",
      region: " EU ",
      language: "zh-hans-cn",
      releaseOrEdition: " Deluxe "
    })).toEqual({
      request: {
        mode: "name",
        game_name: "Café",
        platform: "PC",
        region: "EU",
        language: "zh-Hans-CN",
        release_or_edition: "Deluxe"
      },
      errors: {}
    });
    expect(validateGameIdentityInput("igdb_id", {
      gameName: "",
      igdbId: "true",
      platform: "",
      region: "",
      language: "",
      releaseOrEdition: ""
    }).request).toBeNull();
  });

  it("rejects unsafe controls and malformed language tags before fetch", () => {
    const result = validateGameIdentityInput("name", {
      gameName: "Unsafe\u0000title",
      igdbId: "",
      platform: "",
      region: "",
      language: "en--US",
      releaseOrEdition: ""
    });
    expect(result.request).toBeNull();
    expect(result.errors).toHaveProperty("gameName");
    expect(result.errors).toHaveProperty("language");
  });
});

const { resolveGameIdentityMock, resolveWikidataIdentityMock } = vi.hoisted(
  () => ({
    resolveGameIdentityMock: vi.fn(),
    resolveWikidataIdentityMock: vi.fn()
  })
);

vi.mock("./api", () => ({
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  resolveGameIdentity: resolveGameIdentityMock,
  resolveWikidataIdentity: resolveWikidataIdentityMock
}));

const candidate: GameIdentityCandidate = {
  candidate_id: "idc-20e8a23d6bb2",
  source: "igdb",
  source_game_id: 1942,
  canonical_title: "<script>Plain text identity</script>",
  alternative_titles: ["Synthetic Alias"],
  localized_titles: ["Synthetic Localized Title"],
  entity_class: "unknown",
  entity_status: "released",
  version_or_parent_context: {
    version_title: "Remake Edition",
    version_parent: { source_game_id: 100, name: "Synthetic Parent" },
    parent_game: null
  },
  developer_names: ["Synthetic Developer"],
  publisher_names: ["Synthetic Publisher"],
  platforms: ["PC"],
  release_context: {
    first_release_date: 1_700_000_000,
    releases: [{
      date: 1_700_000_000,
      human: "2026",
      platform: "PC",
      region: "Worldwide",
      status: "Full Release"
    }]
  },
  external_ids: [],
  identity_provenance: {
    provider: "igdb",
    source_game_id: 1942,
    information_url: "https://www.igdb.com/"
  },
  match_reasons: ["Exact canonical-title match."],
  ambiguity_notes: [
    MAIN_GAME_CONFLICT_NOTE,
    "Explicit confirmation is required before using this identity.",
    "This identity is a version or edition with a provider-supplied parent."
  ],
  requires_confirmation: true
};

const data: GameIdentityResolveData = {
  operation: "game_identity_resolve",
  provider: "igdb",
  request_mode: "name",
  candidates: [candidate],
  attribution: { source: "IGDB", information_url: "https://www.igdb.com/" }
};

const wikidataCandidate: WikidataIdentityCandidate = {
  candidate_id: "wdc-0123456789ab",
  source: "wikidata",
  wikidata_id: "Q777",
  canonical_title: "Synthetic Wikidata Quest",
  alternative_titles: ["Synthetic WD Alias"],
  description: "Community-maintained synthetic description",
  entity_class: "video_game",
  developer_names: ["Synthetic WD Studio"],
  publisher_names: ["Synthetic WD Publisher"],
  platforms: ["PC"],
  publication_dates: ["2026-07-31"],
  official_website: "https://example.invalid/synthetic-game",
  steam_app_ids: ["123456"],
  match_reasons: ["Exact canonical-title match"],
  ambiguity_notes: ["Explicit analyst confirmation is required."],
  identity_provenance: {
    provider: "wikidata",
    wikidata_id: "Q777",
    entity_url: "https://www.wikidata.org/wiki/Q777"
  },
  requires_confirmation: true
};

const wikidataData: WikidataIdentityResolveData = {
  operation: "wikidata_identity_resolve",
  provider: "wikidata",
  request_mode: "name",
  requested_language: "en",
  candidates: [wikidataCandidate],
  attribution: {
    source: "Wikidata",
    information_url: "https://www.wikidata.org/",
    license: "CC0"
  }
};

function successfulEnvelope() {
  return Promise.resolve({ data, warnings: [], errors: [] });
}

function enterNameAndSearch() {
  fireEvent.change(screen.getByLabelText(/Game name/), {
    target: { value: "<script>Plain text identity</script>" }
  });
  fireEvent.click(screen.getByRole("button", { name: "Search IGDB" }));
}

describe("GameIdentityPanel", () => {
  beforeEach(() => {
    resolveGameIdentityMock.mockReset();
    resolveWikidataIdentityMock.mockReset();
  });

  it("starts idle, exposes no browser credential fields, and never auto-fetches", () => {
    render(<GameIdentityPanel resetRevision={0} />);

    expect(screen.getByRole("heading", { name: "Game identity and research setup" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "IGDB name mode" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "Exact IGDB ID mode" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "Wikidata name mode" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "Analyst-confirmed mode" })).not.toBeChecked();
    expect(screen.getByRole("link", { name: "Optional source: IGDB" }))
      .toHaveAttribute("href", "https://www.igdb.com/");
    expect(screen.queryByLabelText(/client secret/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/token/i)).not.toBeInTheDocument();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(document.querySelectorAll("[aria-live]")).toHaveLength(1);
  });

  it("stays idle during the StrictMode development effect cycle", () => {
    render(
      <StrictMode>
        <GameIdentityPanel resetRevision={0} />
      </StrictMode>
    );

    expect(screen.getByText("No game identity lookup has been run.")).toBeInTheDocument();
    expect(screen.queryByText(/cleared with the Manual Intake workspace/i))
      .not.toBeInTheDocument();
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
  });

  it("blocks invalid input locally with zero requests", () => {
    render(<GameIdentityPanel resetRevision={0} />);

    fireEvent.click(screen.getByRole("button", { name: "Search IGDB" }));

    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(screen.getByText(/Enter 1–120 safe Unicode characters/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Game name/)).toHaveFocus();
  });

  it("validates analyst-confirmed title and objective locally with zero requests", () => {
    const onConfirmedSetupChange = vi.fn();
    render(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={0}
    />);
    fireEvent.click(screen.getByRole("radio", { name: "Analyst-confirmed mode" }));

    expect(screen.getByText("Analyst-confirmed — not externally verified")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Game title/), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    expect(screen.getByText(/Enter 1–120 safe Unicode characters/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Game title/)).toHaveFocus();

    fireEvent.change(screen.getByLabelText(/Game title/), {
      target: { value: "🎮".repeat(121) }
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    expect(screen.getByText(/Enter 1–120 safe Unicode characters/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Game title/), {
      target: { value: "Synthetic Analyst Quest" }
    });
    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "x".repeat(501) }
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    expect(screen.getByText("Use 500 characters or fewer.")).toBeInTheDocument();
    expect(screen.getByLabelText(/Research objective/)).toHaveFocus();
    expect(onConfirmedSetupChange).not.toHaveBeenCalledWith(expect.objectContaining({
      confirmationKind: "analyst_supplied"
    }));
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
  });

  it("publishes, invalidates, corrects, clears, and resets bounded analyst setup", async () => {
    const onConfirmedSetupChange = vi.fn();
    const view = render(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={0}
    />);
    fireEvent.click(screen.getByRole("radio", { name: "Analyst-confirmed mode" }));
    fireEvent.change(screen.getByLabelText(/Game title/), {
      target: { value: "  Synthetic Analyst Quest  " }
    });
    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "  Compare supplied retention signals.  " }
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));

    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith({
      title: "Synthetic Analyst Quest",
      businessQuestion: "Compare supplied retention signals.",
      confirmationKind: "analyst_supplied",
      revision: 1
    });
    const summary = screen.getByRole("heading", { name: "Confirmed game setup" });
    await waitFor(() => expect(summary).toHaveFocus());
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "Revised objective" }
    });
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    fireEvent.change(screen.getByLabelText(/Game title/), {
      target: { value: "Synthetic Analyst Quest Revised" }
    });
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);

    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    fireEvent.click(screen.getByRole("button", { name: "Correct setup" }));
    await waitFor(() => expect(screen.getByLabelText(/Game title/)).toHaveFocus());
    expect(screen.getByLabelText(/Game title/)).toHaveValue("Synthetic Analyst Quest Revised");
    expect(screen.getByLabelText(/Research objective/)).toHaveValue("Revised objective");

    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    fireEvent.click(screen.getByRole("button", { name: "Clear setup" }));
    expect(screen.getByLabelText(/Game title/)).toHaveValue("");
    expect(screen.getByLabelText(/Research objective/)).toHaveValue("");
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);

    fireEvent.change(screen.getByLabelText(/Game title/), { target: { value: "Reset Me" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm analyst-supplied setup" }));
    view.rerender(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={1}
    />);
    expect(screen.getByRole("radio", { name: "IGDB name mode" })).toBeChecked();
    expect(screen.getByLabelText(/Game name/)).toHaveValue("");
    expect(screen.getByLabelText(/Research objective/)).toHaveValue("");
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);
  });

  it("focuses the first invalid optional hint before making a request", () => {

    render(<GameIdentityPanel resetRevision={0} />);
    fireEvent.change(screen.getByLabelText(/Game name/), {
      target: { value: "Synthetic Quest" }
    });
    fireEvent.change(screen.getByLabelText(/Language hint/), {
      target: { value: "en--US" }
    });

    fireEvent.click(screen.getByRole("button", { name: "Search IGDB" }));

    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/Language hint/)).toHaveFocus();
  });

  it("shows fixed lifecycle labels without claiming live server telemetry and cancels", async () => {
    resolveGameIdentityMock.mockImplementation(() => new Promise(() => undefined));
    render(<GameIdentityPanel resetRevision={0} />);
    enterNameAndSearch();

    expect(await screen.findByText("Bounded request lifecycle")).toBeInTheDocument();
    for (const stage of ["Connecting", "Validating", "Searching", "Cleaning up"]) {
      expect(screen.getByText(stage)).toBeInTheDocument();
    }
    expect(screen.getByText(/not live per-stage telemetry/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search IGDB" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    const signal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;
    expect(signal.aborted).toBe(true);
    expect(screen.queryByText("Bounded request lifecycle")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Identity candidates" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search IGDB" })).toHaveFocus();
  });

  it("renders provider text literally and exposes only canonical setup after explicit confirmation", async () => {
    resolveGameIdentityMock.mockImplementation(successfulEnvelope);
    const onConfirmedSetupChange = vi.fn();
    const view = render(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={0}
    />);
    enterNameAndSearch();

    expect(await screen.findByRole("heading", {
      name: "<script>Plain text identity</script>"
    })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("heading", {
      name: "Identity candidates"
    })).toHaveFocus());
    expect(view.container.querySelector("script")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" })).not.toBeInTheDocument();
    expect(screen.getByText("Exact canonical-title match.")).toBeInTheDocument();
    expect(screen.getByText(MAIN_GAME_CONFLICT_NOTE)).toBeInTheDocument();
    expect(screen.getByText("unknown · released")).toBeInTheDocument();
    expect(screen.getByText(/Explicit confirmation is required/)).toBeInTheDocument();
    for (const link of screen.getAllByRole("link", {
      name: /Information source|Optional source: IGDB/
    })) {
      expect(link).toHaveAttribute("href", "https://www.igdb.com/");
    }

    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "  Compare the supplied evidence.  " }
    });
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("heading", { name: "Identity candidates" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {
      name: "Confirm identity: <script>Plain text identity</script>"
    }));
    const confirmedHeading = screen.getByRole("heading", { name: "Confirmed game setup" });
    await waitFor(() => expect(confirmedHeading).toHaveFocus());
    expect(screen.getByText("IGDB candidate confirmed by analyst")).toBeInTheDocument();
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith({
      title: "<script>Plain text identity</script>",
      businessQuestion: "Compare the supplied evidence.",
      confirmationKind: "igdb_candidate",
      revision: 1
    });
    const setupJson = JSON.stringify(onConfirmedSetupChange.mock.calls.at(-1)?.[0]);
    expect(setupJson).not.toMatch(/1942|source_game_id|information_url|ambiguity_notes/);

    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "Reconfirmed objective" }
    });
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);
    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("heading", { name: "Identity candidates" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {
      name: "Confirm identity: <script>Plain text identity</script>"
    }));
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(expect.objectContaining({
      businessQuestion: "Reconfirmed objective",
      revision: 2
    }));

    fireEvent.click(screen.getByRole("button", { name: "Correct setup" }));
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" })).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText(/Game name/)).toHaveFocus());
    expect(screen.getByRole("heading", { name: "Identity candidates" })).toBeInTheDocument();
  });

  it("reranks current candidates for hint revisions with zero additional requests", async () => {
    resolveGameIdentityMock.mockImplementation(successfulEnvelope);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const originalNotes = [...candidate.ambiguity_notes];
    render(<GameIdentityPanel resetRevision={0} />);
    enterNameAndSearch();
    const candidateHeading = await screen.findByRole("heading", {
      name: "<script>Plain text identity</script>"
    });
    const initialCard = candidateHeading.closest("[data-candidate-id]");
    const initialId = initialCard?.getAttribute("data-candidate-id");
    fireEvent.click(screen.getByRole("button", {
      name: "Confirm identity: <script>Plain text identity</script>"
    }));

    fireEvent.change(screen.getByLabelText(/Platform hint/), {
      target: { value: "PC" }
    });

    expect(resolveGameIdentityMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" }))
      .not.toBeInTheDocument();
    const rerankedCard = screen.getByRole("heading", {
      name: "<script>Plain text identity</script>"
    }).closest("[data-candidate-id]");
    expect(rerankedCard?.getAttribute("data-candidate-id")).not.toBe(initialId);
    expect(candidate.candidate_id).toBe("idc-20e8a23d6bb2");
    expect(candidate.ambiguity_notes).toEqual(originalNotes);
    expect(screen.getByText(MAIN_GAME_CONFLICT_NOTE)).toBeInTheDocument();
    expect(screen.getByText(/zero network requests/i)).toBeInTheDocument();
    expect(storageSet).not.toHaveBeenCalled();
    storageSet.mockRestore();
  });

  it("uses strict exact-ID mode and still requires confirmation", async () => {
    resolveGameIdentityMock.mockResolvedValue({
      data: { ...data, request_mode: "igdb_id" },
      warnings: [],
      errors: []
    });
    render(<GameIdentityPanel resetRevision={0} />);
    fireEvent.click(screen.getByRole("radio", { name: "Exact IGDB ID mode" }));
    fireEvent.change(screen.getByRole("textbox", { name: /Exact IGDB ID/ }), {
      target: { value: "1942" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search IGDB" }));

    await screen.findByRole("heading", { name: "Identity candidates" });
    expect(resolveGameIdentityMock).toHaveBeenCalledWith(
      { mode: "igdb_id", igdb_id: 1942 },
      expect.any(AbortSignal)
    );
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" }))
      .not.toBeInTheDocument();
  });

  it("clears volatile results and confirmation on a parent reset revision", async () => {
    resolveGameIdentityMock.mockImplementation(successfulEnvelope);
    const view = render(<GameIdentityPanel resetRevision={0} />);
    enterNameAndSearch();
    await screen.findByRole("heading", { name: "Identity candidates" });
    fireEvent.click(screen.getByRole("button", {
      name: "Confirm identity: <script>Plain text identity</script>"
    }));

    view.rerender(<GameIdentityPanel resetRevision={1} />);

    expect(screen.queryByRole("heading", { name: "Identity candidates" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" })).not.toBeInTheDocument();
    expect(screen.getByLabelText(/Game name/)).toHaveValue("");
    expect(screen.getByText(/cleared with the Manual Intake workspace/i)).toBeInTheDocument();
  });

  it("aborts the active request and clears parent setup on unmount", async () => {
    resolveGameIdentityMock.mockImplementation(() => new Promise(() => undefined));
    const onConfirmedSetupChange = vi.fn();
    const view = render(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={0}
    />);
    enterNameAndSearch();
    await screen.findByText("Bounded request lifecycle");
    const signal = resolveGameIdentityMock.mock.calls[0]![1] as AbortSignal;

    view.unmount();

    expect(signal.aborted).toBe(true);
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);
  });

  it("cancels an active Wikidata lookup when Manual Intake becomes inactive", async () => {
    let publishResponse: ((response: {
      data: WikidataIdentityResolveData;
      warnings: [];
      errors: [];
    }) => void) | undefined;
    resolveWikidataIdentityMock.mockImplementation(() => new Promise((resolve) => {
      publishResponse = resolve;
    }));
    const view = render(<GameIdentityPanel active resetRevision={0} />);
    fireEvent.click(screen.getByRole("radio", { name: "Wikidata name mode" }));
    fireEvent.change(screen.getByLabelText(/Game name/), {
      target: { value: "Synthetic delayed lookup" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search Wikidata" }));
    await screen.findByText("Bounded request lifecycle");
    const signal = resolveWikidataIdentityMock.mock.calls[0]![1] as AbortSignal;

    view.rerender(<GameIdentityPanel active={false} resetRevision={0} />);

    expect(signal.aborted).toBe(true);
    expect(screen.getByText(
      "Lookup canceled because Manual Intake is no longer active. No candidates were accepted."
    )).toBeInTheDocument();
    if (!publishResponse) throw new Error("Missing deferred Wikidata response.");
    publishResponse({ data: wikidataData, warnings: [], errors: [] });
    await waitFor(() => expect(screen.queryByRole("heading", {
      name: "Wikidata identity candidates"
    })).not.toBeInTheDocument());

    view.rerender(<GameIdentityPanel active resetRevision={0} />);
    expect(screen.queryByRole("heading", {
      name: "Wikidata identity candidates"
    })).not.toBeInTheDocument();
  });

  it("runs Wikidata only after its explicit action and renders dynamic fields as plain text", async () => {
    resolveWikidataIdentityMock.mockResolvedValue({
      data: wikidataData,
      warnings: [{ category: "identity_partial", message: "1 result was omitted safely." }],
      errors: []
    });
    render(<GameIdentityPanel resetRevision={0} />);

    fireEvent.click(screen.getByRole("radio", { name: "Wikidata name mode" }));
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
    expect(screen.queryByLabelText(/Platform hint/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Region hint/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Release or edition hint/)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Game name/), {
      target: { value: "Synthetic Wikidata Quest" }
    });
    fireEvent.change(screen.getByLabelText("Language"), {
      target: { value: "en" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search Wikidata" }));

    await screen.findByRole("heading", { name: "Wikidata identity candidates" });
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);
    expect(resolveWikidataIdentityMock).toHaveBeenCalledWith(
      { game_name: "Synthetic Wikidata Quest", language: "en" },
      expect.any(AbortSignal)
    );
    expect(screen.getByText("Community-maintained structured data · Confirmation required"))
      .toBeInTheDocument();
    expect(screen.getByText("https://example.invalid/synthetic-game").closest("a"))
      .toBeNull();
    expect(screen.getByText("123456").closest("a")).toBeNull();
    expect(screen.getByRole("link", { name: "Wikidata information source: Q777" }))
      .toHaveAttribute("href", "https://www.wikidata.org/wiki/Q777");
    expect(resolveGameIdentityMock).not.toHaveBeenCalled();
  });

  it("confirms only E1 setup fields and objective edits preserve Wikidata candidates", async () => {
    resolveWikidataIdentityMock.mockResolvedValue({
      data: wikidataData,
      warnings: [],
      errors: []
    });
    const onConfirmedSetupChange = vi.fn();
    render(<GameIdentityPanel
      onConfirmedSetupChange={onConfirmedSetupChange}
      resetRevision={0}
    />);
    fireEvent.click(screen.getByRole("radio", { name: "Wikidata name mode" }));
    fireEvent.change(screen.getByLabelText(/Game name/), {
      target: { value: "Synthetic Wikidata Quest" }
    });
    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "Understand synthetic positioning" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Search Wikidata" }));
    await screen.findByRole("heading", { name: "Wikidata identity candidates" });

    fireEvent.click(screen.getByRole("button", {
      name: "Confirm Wikidata identity: Synthetic Wikidata Quest"
    }));
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith({
      title: "Synthetic Wikidata Quest",
      businessQuestion: "Understand synthetic positioning",
      confirmationKind: "wikidata_candidate",
      revision: 1
    });
    expect(screen.getByText("Wikidata candidate confirmed by analyst"))
      .toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Research objective/), {
      target: { value: "Revised objective" }
    });
    expect(screen.queryByRole("heading", { name: "Confirmed game setup" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Wikidata identity candidates" }))
      .toBeInTheDocument();
    expect(resolveWikidataIdentityMock).toHaveBeenCalledTimes(1);
    expect(onConfirmedSetupChange).toHaveBeenLastCalledWith(null);
  });

  it("does not invoke Wikidata after an IGDB error", async () => {
    resolveGameIdentityMock.mockResolvedValue({
      data: null,
      warnings: [],
      errors: [{ category: "identity_upstream", message: "Safe IGDB error.", field: null }]
    });
    render(<GameIdentityPanel resetRevision={0} />);
    enterNameAndSearch();

    await screen.findByText("Safe IGDB error.");
    expect(screen.getByText(
      "Try Wikidata explicitly, confirm the title manually, revise the query, or use an exact IGDB ID."
    )).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "IGDB name mode" })).toBeChecked();
    expect(resolveWikidataIdentityMock).not.toHaveBeenCalled();
  });
});

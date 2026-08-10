import { fireEvent, render as testingLibraryRender, screen, waitFor, within } from "@testing-library/react";
import { StrictMode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";
import {
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  createFirstManualIntakeDraft,
  createUpdatedManualIntakeDraft,
  parseManualIntakeDraft,
  type ManualIntakeDraft
} from "./manualIntakeDraft";
import { gameIdentityCandidateId } from "./gameIdentity";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type {
  ApiEnvelope,
  CustomPreviewData,
  CustomRunData,
  ExamplesData,
  HealthData
} from "./types";

const { identityPanelTestState } = vi.hoisted(() => ({
  identityPanelTestState: { enabled: false }
}));

vi.mock("./ProgressiveGameIdentityPanel", async () => {
  const actual = await vi.importActual<
    typeof import("./ProgressiveGameIdentityPanel")
  >("./ProgressiveGameIdentityPanel");
  return {
    ProgressiveGameIdentityPanel: (
      props: Parameters<typeof actual.ProgressiveGameIdentityPanel>[0]
    ) => identityPanelTestState.enabled
      ? <actual.ProgressiveGameIdentityPanel {...props} />
      : null
  };
});

const sectionCache = new Map<string, HTMLElement>();

function render(...args: Parameters<typeof testingLibraryRender>): ReturnType<typeof testingLibraryRender> {
  sectionCache.clear();
  const result = testingLibraryRender(...args);
  const manualTrigger = screen.queryAllByRole("button", {
    name: "Open manual research tools"
  }).find((button) => button.getAttribute("aria-controls") === "manual-tools-content manual-tools-continuation");
  if (manualTrigger !== undefined) fireEvent.click(manualTrigger);
  const draftTrigger = screen.queryAllByRole("button", {
    name: "Save or recover workspace"
  }).find((button) => button.getAttribute("aria-controls") === "draft-recovery-content");
  if (draftTrigger !== undefined) fireEvent.click(draftTrigger);
  return result;
}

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

const identityRequest = {
  mode: "name",
  game_name: "Volatile Identity Only",
  language: "en"
} as const;
const identityCandidateId = gameIdentityCandidateId(identityRequest, 1942);

const identityEnvelope = {
  data: {
    operation: "game_identity_resolve",
    provider: "igdb",
    request_mode: "name",
    candidates: [{
      candidate_id: identityCandidateId,
      source: "igdb",
      source_game_id: 1942,
      canonical_title: "Volatile Identity Only",
      alternative_titles: [],
      localized_titles: [],
      entity_class: "main/base game",
      entity_status: "released",
      version_or_parent_context: {
        version_title: null,
        version_parent: null,
        parent_game: null
      },
      developer_names: ["Synthetic Developer"],
      publisher_names: ["Synthetic Publisher"],
      platforms: ["PC"],
      release_context: {
        first_release_date: 1_700_000_000,
        releases: []
      },
      external_ids: [],
      identity_provenance: {
        provider: "igdb",
        source_game_id: 1942,
        information_url: "https://www.igdb.com/",
        entity_url: "https://www.igdb.com/games/volatile-identity-only"
      },
      match_reasons: ["Exact canonical-title match."],
      ambiguity_notes: ["Explicit confirmation is required before using this identity."],
      requires_confirmation: true
    }],
    attribution: {
      source: "IGDB",
      information_url: "https://www.igdb.com/"
    }
  },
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

function installIdentityFetch() {
  const mock = vi.fn((input: RequestInfo | URL) => {
    if (String(input) === "/api/game-identities/wikidata/resolve") {
      return Promise.resolve(jsonResponse({
        data: {
          operation: "wikidata_identity_resolve",
          provider: "wikidata",
          request_mode: "name",
          requested_language: "en",
          candidates: [],
          attribution: {
            source: "Wikidata",
            information_url: "https://www.wikidata.org/",
            license: "CC0"
          }
        },
        warnings: [],
        errors: []
      }));
    }
    return Promise.resolve(jsonResponse(identityEnvelope));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

async function searchAndConfirmIdentity(): Promise<void> {
  const identity = within(sectionForHeading("Find and confirm game"));
  fireEvent.change(identity.getByLabelText(/Game name/), {
    target: { value: "Volatile Identity Only" }
  });
  fireEvent.click(identity.getByRole("button", { name: "Search games" }));
  fireEvent.click(await identity.findByRole("button", {
    name: "Select Volatile Identity Only for report"
  }));
  await identity.findByRole("heading", { name: "Confirmed game: Volatile Identity Only" });
  fireEvent.change(identity.getByLabelText(/Research objective/), {
    target: { value: "  Compare synthetic retention signals.  " }
  });
}

function confirmAnalystSetup(
  title = "Synthetic Analyst Setup",
  objective = "Compare synthetic cohort signals."
): void {
  confirmAnalystSetupWithin(sectionForHeading("Find and confirm game"), title, objective);
}

function confirmPrimarySetup(title: string): void {
  const scoped = within(sectionForHeading("Find and confirm game"));
  fireEvent.change(scoped.getByLabelText(/Game name/), { target: { value: title } });
  const fallback = scoped.getByText("Can't find the right game?").closest("details");
  if (!fallback?.hasAttribute("open")) {
    fireEvent.click(scoped.getByText("Can't find the right game?"));
  }
  fireEvent.click(scoped.getByRole("button", {
    name: `Use “${title.trim()}” for manual research`
  }));
}

function sectionForHeading(name: string): HTMLElement {
  const cached = sectionCache.get(name);
  if (cached?.isConnected) return cached;
  const section = screen.getByRole("heading", { name }).closest("section");
  if (section === null) throw new Error(`Section ${name} is unavailable.`);
  sectionCache.set(name, section);
  return section;
}

function confirmAnalystSetupWithin(
  section: HTMLElement,
  title: string,
  objective: string
): void {
  const scoped = within(section);
  fireEvent.change(scoped.getByLabelText(/Game name/), { target: { value: title } });
  const fallback = scoped.getByText("Can't find the right game?").closest("details");
  if (!fallback?.hasAttribute("open")) {
    fireEvent.click(scoped.getByText("Can't find the right game?"));
  }
  fireEvent.click(scoped.getByRole("button", {
    name: `Use “${title.trim()}” for manual research`
  }));
  fireEvent.change(scoped.getByLabelText(/Research objective/), {
    target: { value: objective }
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

function openManualResearchTools(): void {
  const trigger = screen.queryAllByRole("button", {
    name: "Open manual research tools"
  }).find((button) => button.getAttribute("aria-controls") ===
    "manual-tools-content manual-tools-continuation");
  if (trigger === undefined) {
    const expandedTrigger = screen.queryAllByRole("button", {
      name: "Hide manual research tools"
    }).find((button) => button.getAttribute("aria-controls") ===
      "manual-tools-content manual-tools-continuation");
    if (expandedTrigger !== undefined) return;
    throw new Error("Manual research tools disclosure is unavailable.");
  }
  fireEvent.click(trigger);
}

function openReviewMappings(): void {
  const trigger = screen.queryByRole("button", { name: "Open review mappings" });
  if (trigger !== null && !trigger.hasAttribute("disabled")) fireEvent.click(trigger);
}

function openDraftRecoveryTools(): void {
  const trigger = screen.queryByRole("button", { name: "Save or recover workspace" });
  if (trigger !== null) fireEvent.click(trigger);
}

async function openMode(name: "Custom Analysis" | "Manual Intake"): Promise<void> {
  await screen.findByText("Backend available");
  fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
  fireEvent.click(screen.getByRole("button", {
    name: name === "Manual Intake" ? "Open Manual research" : "Open Custom analysis"
  }));
}

const REVIEW_LABELS: Record<ManualIntakeReviewState, string> = {
  candidate: "Candidate",
  approved_for_mapping: "Approved for mapping",
  deferred: "Deferred",
  excluded: "Excluded"
};

function chooseReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  openReviewMappings();
  const trigger = screen.getByLabelText(accessibleName);
  fireEvent.mouseDown(trigger);
  fireEvent.click(screen.getByRole("option", { name: REVIEW_LABELS[state] }));
}

function expectReviewState(accessibleName: string, state: ManualIntakeReviewState): void {
  openReviewMappings();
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
  openManualResearchTools();
  fireEvent.change(screen.getByLabelText("Feedback batch"), {
    target: { value: "Synthetic feedback source\tCombat feels responsive and varied." }
  });
  fireEvent.click(textButton("Create feedback candidates"));
  openReviewMappings();
  chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");
}

function fillApprovedPair(): void {
  addApprovedCompetitor();
  addApprovedFeedback();
}

function fillApprovedPairWithin(): void {
  const competitorBatch = within(sectionForHeading("Create competitor candidates in a batch"));
  fireEvent.change(competitorBatch.getByLabelText("Competitor batch"), {
    target: { value: [
      "Synthetic Rival",
      "Action roguelike",
      "PC; Nintendo Switch",
      "Fast runs with clear choices",
      "Responsive combat; Route variety",
      "Synthetic competitor source",
      "https://example.com/rival",
      "store page"
    ].join("\t") }
  });
  fireEvent.click(competitorBatch.getByRole("button", { name: "Create competitor candidates" }));
  const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
  const competitorState = competitorReview.getByLabelText("Competitor candidate 1 review state");
  fireEvent.mouseDown(competitorState);
  fireEvent.click(screen.getByRole("option", { name: "Approved for mapping" }));

  const feedbackBatch = within(sectionForHeading("Create feedback candidates in a batch"));
  fireEvent.change(feedbackBatch.getByLabelText("Feedback batch"), {
    target: { value: "Synthetic feedback source\tCombat feels responsive and varied." }
  });
  fireEvent.click(feedbackBatch.getByRole("button", { name: "Create feedback candidates" }));
  const feedbackReview = within(sectionForHeading("Player-feedback mapping candidates"));
  const feedbackState = feedbackReview.getByLabelText("Feedback candidate 1 review state");
  fireEvent.mouseDown(feedbackState);
  fireEvent.click(screen.getByRole("option", { name: "Approved for mapping" }));
}

function textButton(label: string): HTMLElement {
  return screen.getByText(label, { selector: "button" });
}

function candidateFilterButton(label: string): HTMLElement {
  openReviewMappings();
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
  openManualResearchTools();
  fireEvent.change(screen.getByLabelText("Competitor batch"), { target: { value: text } });
  fireEvent.click(textButton("Create competitor candidates"));
  openReviewMappings();
}

function savedDraftFixture(
  competitorName = "Saved synthetic rival",
  feedbackText = "Saved synthetic feedback."
): { draft: ManualIntakeDraft; serialized: string } {
  const competitorCandidate = {
    ...createCompetitorCandidate("competitor-1"),
    name: competitorName,
    review_note: "Saved competitor note"
  };
  const feedbackCandidate = {
    ...createFeedbackCandidate("feedback-1"),
    source_label: "Saved feedback source",
    feedback: feedbackText,
    review_note: "Saved feedback note"
  };
  const result = createFirstManualIntakeDraft({
    next_competitor_sequence: 2,
    next_feedback_sequence: 2,
    competitors: [competitorCandidate],
    feedback: [feedbackCandidate]
  }, {
    randomUUID: () => "123e4567-e89b-42d3-a456-426614174000",
    now: () => "2026-07-20T01:02:03.000Z"
  });
  if (!result.ok) throw new Error(`Saved draft fixture failed: ${result.code}`);
  return { draft: result.draft, serialized: result.serialized };
}

async function confirmInitialBrowserDraftSave(): Promise<ManualIntakeDraft> {
  openDraftRecoveryTools();
  fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
  const dialog = screen.getByRole("alertdialog", { name: "Save a Manual Intake browser draft?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Save browser draft" }));
  await screen.findByText("Saved revision 1.");
  const raw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  if (raw === null) throw new Error("Expected a saved browser draft");
  const parsed = parseManualIntakeDraft(raw);
  if (!parsed.ok) throw new Error(`Saved browser draft is invalid: ${parsed.code}`);
  return parsed.draft;
}

const competitorImportHeader =
  "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type";

function encodedImportBytes(value: string): ArrayBuffer {
  const payload = new TextEncoder().encode(value);
  return payload.buffer.slice(
    payload.byteOffset,
    payload.byteOffset + payload.byteLength
  ) as ArrayBuffer;
}

function readableImportFile(
  value: string | Uint8Array,
  name: string,
  type = "application/octet-stream"
): File {
  const payload = typeof value === "string" ? new TextEncoder().encode(value) : value;
  const arrayBuffer = payload.buffer.slice(
    payload.byteOffset,
    payload.byteOffset + payload.byteLength
  ) as ArrayBuffer;
  const file = new File([arrayBuffer], name, { type });
  Object.defineProperty(file, "arrayBuffer", {
    configurable: true,
    value: vi.fn(async () => arrayBuffer.slice(0))
  });
  return file;
}

function deferredImportFile(name: string): {
  file: File;
  resolve: (value: string) => void;
} {
  let resolvePromise: ((value: ArrayBuffer) => void) | undefined;
  const arrayBuffer = vi.fn(() => new Promise<ArrayBuffer>((resolve) => {
    resolvePromise = resolve;
  }));
  const file = new File(["pending"], name, { type: "text/plain" });
  Object.defineProperty(file, "arrayBuffer", { configurable: true, value: arrayBuffer });
  return {
    file,
    resolve: (value: string) => {
      const payload = new TextEncoder().encode(value);
      const buffer = payload.buffer.slice(
        payload.byteOffset,
        payload.byteOffset + payload.byteLength
      ) as ArrayBuffer;
      resolvePromise?.(buffer);
    }
  };
}

function selectCandidateImportFile(label: string, file: File): HTMLInputElement {
  openManualResearchTools();
  const input = screen.getByLabelText(label) as HTMLInputElement;
  fireEvent.change(input, { target: { files: [file] } });
  return input;
}

function importCompetitorCsv(rows: string[], name = "competitors.csv"): File {
  return readableImportFile(`${competitorImportHeader}\r\n${rows.join("\r\n")}\r\n`, name, "text/csv");
}

function competitorImportRow(name: string, reviewMarker = "Candidate source"): string {
  return [
    name,
    "Action roguelike",
    "PC; Nintendo Switch",
    "Fast runs",
    "Responsive combat; Route variety",
    reviewMarker,
    `https://example.com/${name.toLowerCase().replaceAll(" ", "-")}`,
    "store page"
  ].join(",");
}

describe("Manual Intake workspace", { timeout: 60_000 }, () => {
  beforeEach(() => {
    identityPanelTestState.enabled = false;
    localStorage.clear();
  });

  it("excludes confirmed setup from the saved draft and clears it on Restore", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = installIdentityFetch();
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    await searchAndConfirmIdentity();
    const identity = within(sectionForHeading("Find and confirm game"));
    const competitorEntry = within(sectionForHeading("Competitor candidate entry"));
    const draftRecovery = within(sectionForHeading("Browser draft controls"));
    const handoff = within(sectionForHeading("Send to analysis"));
    fireEvent.click(competitorEntry.getByRole("button", { name: "Add competitor candidate" }));
    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
    expect(handoff.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are associated with Volatile Identity Only for this page session.");
    fireEvent.change(competitorReview.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Draft Mapping Rival" }
    });
    const savedDraft = await confirmInitialBrowserDraftSave();
    const savedJson = JSON.stringify(savedDraft);
    expect(savedJson).not.toContain("Volatile Identity Only");
    expect(savedJson).not.toContain("Compare synthetic retention signals.");
    expect(savedJson).not.toContain(identityCandidateId);
    expect(savedJson).not.toContain("source_game_id");
    expect(savedJson).not.toContain("confirmationEpoch");
    expect(savedJson).not.toContain("workspaceAssociation");
    expect(identity.getByRole("heading", {
      name: "Confirmed game: Volatile Identity Only"
    })).toBeInTheDocument();
    expect(draftRecovery.getByRole("button", { name: "Replace saved draft" })).toBeDisabled();

    fireEvent.change(competitorReview.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Unsaved Mapping Rival" }
    });
    fireEvent.click(draftRecovery.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Restore the saved browser draft?"
    })).getByRole("button", { name: "Restore saved draft" }));

    await waitFor(() => expect(identity.queryByRole("heading", {
      name: "Confirmed game: Volatile Identity Only"
    })).not.toBeInTheDocument());
    expect(handoff.getByText("No confirmed game setup will be copied.")).toBeInTheDocument();
    expect(handoff.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are not associated with a confirmed game.");
    expect(identity.queryByLabelText("Progressive identity results")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("clears confirmed setup on Manual Intake Reset", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = installIdentityFetch();
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    await searchAndConfirmIdentity();

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));

    await waitFor(() => expect(screen.queryByRole("heading", {
      name: "Confirmed game: Volatile Identity Only"
    })).not.toBeInTheDocument());
    expect(screen.getByText("No confirmed game setup will be copied.")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("No mapping candidates yet.");
    expect(screen.queryByLabelText("Progressive identity results")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("allowlists canonical setup and clears it only after the handoff is applied", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = installIdentityFetch();
    const onRequestHandoff = vi.fn();
    const view = render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    await searchAndConfirmIdentity();
    fillApprovedPairWithin();
    const identity = within(sectionForHeading("Find and confirm game"));
    const handoff = within(sectionForHeading("Send to analysis"));
    expect(handoff.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are associated with Volatile Identity Only for this page session.");

    const handoffSummary = handoff.getByLabelText("Confirmed game setup handoff summary");
    expect(handoffSummary).toHaveTextContent("Confirmed game setup will be copied:");
    expect(handoffSummary).toHaveTextContent("Volatile Identity Only");
    expect(handoffSummary).toHaveTextContent("Compare synthetic retention signals.");
    expect(handoff.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    })).toBeEnabled();
    fireEvent.click(handoff.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    }));

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const payload = onRequestHandoff.mock.calls[0]![0] as Record<string, unknown>;
    expect(Object.keys(payload).sort()).toEqual([
      "businessQuestion",
      "competitorCount",
      "competitorFile",
      "feedbackCount",
      "feedbackFile",
      "title"
    ]);
    expect(payload.title).toBe("Volatile Identity Only");
    expect(payload.businessQuestion).toBe("Compare synthetic retention signals.");
    expect(JSON.stringify(payload)).not.toMatch(/source_game_id|identity_provenance|confirmationKind|1942/);
    expect(identity.getByRole("heading", {
      name: "Confirmed game: Volatile Identity Only"
    })).toBeInTheDocument();

    view.rerender(<ManualIntakeWorkspace
      handoffAppliedRevision={1}
      onRequestHandoff={onRequestHandoff}
    />);
    await waitFor(() => expect(identity.queryByRole("heading", {
      name: "Confirmed game: Volatile Identity Only"
    })).not.toBeInTheDocument());
    expect(handoff.getByText("No confirmed game setup will be copied.")).toBeInTheDocument();
    expect(handoff.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings were associated with a previous confirmed game: Volatile Identity Only.");

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("requires a fresh association after applied handoff and same-title reconfirmation", () => {
    identityPanelTestState.enabled = true;
    const onRequestHandoff = vi.fn();
    const view = render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    confirmAnalystSetup("Applied Handoff Game", "Original objective.");
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    view.rerender(<ManualIntakeWorkspace
      handoffAppliedRevision={1}
      onRequestHandoff={onRequestHandoff}
    />);
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings were associated with a previous confirmed game: Applied Handoff Game.");

    confirmAnalystSetup("Applied Handoff Game", "Fresh objective after applied handoff.");
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Association review required for Applied Handoff Game.");
    expect(screen.getByRole("button", {
      name: "Associate current mappings with Applied Handoff Game"
    })).toBeEnabled();
  });

  it("does not hand off a preserved objective without a confirmed identity", () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    confirmAnalystSetup(
      "Synthetic Analyst Setup",
      "Objective preserved only inside the volatile identity workflow."
    );
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
    fillApprovedPair();

    expect(screen.getByText("No confirmed game setup will be copied.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    }));

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    expect(onRequestHandoff.mock.calls[0]![0]).toMatchObject({
      title: "",
      businessQuestion: ""
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("requires explicit same-title reassociation before title-bearing handoff", () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const identitySection = sectionForHeading("Find and confirm game");
    confirmAnalystSetupWithin(identitySection, "Scope Game", "Original objective.");
    fillApprovedPairWithin();

    fireEvent.click(within(identitySection).getByRole("button", { name: "Change game" }));
    confirmAnalystSetupWithin(identitySection, "Scope Game", "New confirmation objective.");

    const handoff = within(sectionForHeading("Send to analysis"));
    const scopeSummary = handoff.getByRole("status", { name: "Manual Intake workspace scope" });
    expect(scopeSummary).toHaveTextContent("Association review required for Scope Game.");
    expect(handoff.getByRole("button", { name: "Use approved mappings in Custom Analysis" }))
      .toBeDisabled();
    expect(handoff.getByRole("button", { name: "Continue file-only" })).toBeEnabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("returns focus on Cancel without changing same-title reassociation or side effects", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const identitySection = sectionForHeading("Find and confirm game");
    confirmAnalystSetupWithin(identitySection, "Scope Game", "Original objective.");
    const competitorEntry = within(sectionForHeading("Competitor candidate entry"));
    fireEvent.click(competitorEntry.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.click(within(identitySection).getByRole("button", { name: "Change game" }));
    confirmAnalystSetupWithin(identitySection, "Scope Game", "New confirmation objective.");

    const handoff = within(sectionForHeading("Send to analysis"));
    const scopeSummary = handoff.getByRole("status", { name: "Manual Intake workspace scope" });
    expect(scopeSummary).toHaveTextContent("Association review required for Scope Game.");
    const trigger = handoff.getByRole("button", {
      name: "Associate current mappings with Scope Game"
    });
    trigger.focus();
    fireEvent.click(trigger);
    const dialog = screen.getByRole("alertdialog", {
      name: "Associate current mappings with Scope Game?"
    });
    expect(dialog).toHaveTextContent("all current competitor and feedback candidates");
    expect(dialog).toHaveTextContent("does not verify the game, sources, or mappings");
    expect(dialog).toHaveTextContent("No network request or browser/backend storage write");
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(scopeSummary).toHaveTextContent("Association review required for Scope Game.");
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("associates without changing candidate fields, review, notes, IDs, or order", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const identitySection = sectionForHeading("Find and confirm game");
    confirmAnalystSetupWithin(identitySection, "Scope Game A", "Original objective.");
    fillApprovedPairWithin();

    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
    const feedbackReview = within(sectionForHeading("Player-feedback mapping candidates"));
    fireEvent.change(competitorReview.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Preserve this scope-review note." }
    });
    const competitorName = competitorReview.getByLabelText("Competitor candidate 1 name");
    const feedbackText = feedbackReview.getByLabelText("Feedback candidate 1 feedback");
    fireEvent.click(within(identitySection).getByRole("button", { name: "Change game" }));
    confirmAnalystSetupWithin(
      identitySection,
      "Scope Game B",
      "New objective without candidate changes."
    );

    const handoff = within(sectionForHeading("Send to analysis"));
    const scopeSummary = handoff.getByRole("status", { name: "Manual Intake workspace scope" });
    fireEvent.click(handoff.getByRole("button", {
      name: "Associate current mappings with Scope Game B"
    }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Associate current mappings with Scope Game B?"
    })).getByRole("button", { name: "Associate mappings" }));
    await waitFor(() => expect(scopeSummary).toHaveFocus());
    expect(competitorReview.getByLabelText("Competitor candidate 1 name")).toBe(competitorName);
    expect(competitorName).toHaveValue("Synthetic Rival");
    expect(competitorName).toHaveAttribute("id", "competitor-1-name");
    expect(feedbackReview.getByLabelText("Feedback candidate 1 feedback")).toBe(feedbackText);
    expect(feedbackText).toHaveValue("Combat feels responsive and varied.");
    expect(feedbackText).toHaveAttribute("id", "feedback-1-feedback");
    expect(competitorReview.getByLabelText("Competitor candidate 1 review note"))
      .toHaveValue("Preserve this scope-review note.");
    expect(competitorReview.getByLabelText("Competitor candidate 1 review state"))
      .toHaveTextContent("Approved for mapping");
    expect(feedbackReview.getByLabelText("Feedback candidate 1 review state"))
      .toHaveTextContent("Approved for mapping");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("associates without changing filter, find, sort, collapse, or selection", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const identitySection = sectionForHeading("Find and confirm game");
    const identity = within(identitySection);
    confirmAnalystSetupWithin(identitySection, "Presentation Scope Game A", "Original objective.");
    const competitorEntry = within(sectionForHeading("Competitor candidate entry"));
    const handoff = within(sectionForHeading("Send to analysis"));
    fireEvent.click(competitorEntry.getByRole("button", { name: "Add competitor candidate" }));
    const competitorReview = within(sectionForHeading("Competitor mapping candidates"));
    const reviewView = within(sectionForHeading("Candidate review view"));
    fireEvent.change(competitorReview.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Synthetic Presentation Rival" }
    });
    fireEvent.click(reviewView.getByLabelText("Candidate", { selector: "button" }));
    fireEvent.change(competitorReview.getByLabelText("Sort competitor candidates"), {
      target: { value: "primary_label" }
    });
    fireEvent.change(reviewView.getByLabelText("Find candidates"), {
      target: { value: "Synthetic" }
    });
    fireEvent.click(competitorReview.getByRole("button", {
      name: "Collapse competitor candidate 1"
    }));
    fireEvent.click(competitorReview.getByRole("checkbox", {
      name: "Select Competitor candidate 1"
    }));
    fireEvent.click(identity.getByRole("button", { name: "Change game" }));
    confirmAnalystSetupWithin(identitySection, "Presentation Scope Game B", "New objective.");

    const scopeSummary = handoff.getByRole("status", { name: "Manual Intake workspace scope" });
    fireEvent.click(handoff.getByRole("button", {
      name: "Associate current mappings with Presentation Scope Game B"
    }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Associate current mappings with Presentation Scope Game B?"
    })).getByRole("button", { name: "Associate mappings" }));
    await waitFor(() => expect(scopeSummary).toHaveFocus());
    expect(competitorReview.getByLabelText("Sort competitor candidates"))
      .toHaveValue("primary_label");
    expect(reviewView.getByLabelText("Find candidates")).toHaveValue("Synthetic");
    expect(reviewView.getByLabelText("Candidate", { selector: "button" }))
      .toHaveAttribute("aria-pressed", "true");
    expect(competitorReview.getByRole("button", {
      name: "Expand competitor candidate 1"
    })).toHaveAttribute("aria-expanded", "false");
    expect(competitorReview.getByRole("checkbox", {
      name: "Select Competitor candidate 1"
    })).toBeChecked();
    fireEvent.change(identity.getByLabelText("Research objective"), {
      target: { value: "Objective edits preserve the current association." }
    });
    expect(scopeSummary).toHaveTextContent(
      "Mappings are associated with Presentation Scope Game B for this page session."
    );
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("does not dirty or rewrite a saved draft when mappings are associated", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    confirmAnalystSetup("Saved Scope Game A", "Original objective.");
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    await confirmInitialBrowserDraftSave();
    const savedRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
    confirmAnalystSetup("Saved Scope Game B", "New objective.");
    fireEvent.click(screen.getByRole("button", {
      name: "Associate current mappings with Saved Scope Game B"
    }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Associate current mappings with Saved Scope Game B?"
    })).getByRole("button", { name: "Associate mappings" }));

    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are associated with Saved Scope Game B for this page session.");
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(savedRaw);
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    expect(storageSet).toHaveBeenCalledOnce();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("preserves the current association across Save, Replace, and Clear draft storage", async () => {
    identityPanelTestState.enabled = true;
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    confirmAnalystSetup("Storage Scope Game", "Storage lifecycle objective.");
    fillApprovedPair();
    const scopeSummary = screen.getByRole("status", { name: "Manual Intake workspace scope" });
    const currentScope = "Mappings are associated with Storage Scope Game for this page session.";
    expect(scopeSummary).toHaveTextContent(currentScope);

    await confirmInitialBrowserDraftSave();
    expect(scopeSummary).toHaveTextContent(currentScope);
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Ordinary revision save." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
    await screen.findByText("Saved revision 2.");
    expect(scopeSummary).toHaveTextContent(currentScope);

    const revisionTwoRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    if (revisionTwoRaw === null) throw new Error("Expected revision two draft");
    const revisionTwo = parseManualIntakeDraft(revisionTwoRaw);
    expect(revisionTwo.ok).toBe(true);
    if (!revisionTwo.ok) return;
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Current tab replacement." }
    });
    const external = createUpdatedManualIntakeDraft(revisionTwo.draft, {
      next_competitor_sequence: revisionTwo.draft.next_competitor_sequence,
      next_feedback_sequence: revisionTwo.draft.next_feedback_sequence,
      competitors: [{ ...revisionTwo.draft.competitors[0], review_note: "Other tab change." }],
      feedback: revisionTwo.draft.feedback
    });
    expect(external.ok).toBe(true);
    if (!external.ok) return;
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, external.serialized);
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: external.serialized,
      storageArea: localStorage
    }));
    fireEvent.click(screen.getByRole("button", { name: "Replace saved draft" }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Replace the saved browser draft?"
    })).getByRole("button", { name: "Replace saved draft" }));
    await screen.findByText("Saved revision 4.");
    expect(scopeSummary).toHaveTextContent(currentScope);

    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    fireEvent.click(within(screen.getByRole("alertdialog", {
      name: "Clear the saved browser draft?"
    })).getByRole("button", { name: "Clear saved draft" }));
    await screen.findByText("No saved draft");
    expect(scopeSummary).toHaveTextContent(currentScope);
  });

  it("blocks an unbound title handoff and continues explicitly with the exact file-only allowlist", () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const onRequestHandoff = vi.fn();
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fillApprovedPair();
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are not associated with a confirmed game.");

    confirmAnalystSetup("Unbound Scope Game", "This objective must stay behind the guard.");
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Association review required for Unbound Scope Game.");
    expect(screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" }))
      .toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Continue file-only" }));

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    const payload = onRequestHandoff.mock.calls[0]![0] as Record<string, unknown>;
    expect(Object.keys(payload).sort()).toEqual([
      "businessQuestion",
      "competitorCount",
      "competitorFile",
      "feedbackCount",
      "feedbackFile",
      "title"
    ]);
    expect(payload.title).toBe("");
    expect(payload.businessQuestion).toBe("");
    expect(screen.getByRole("heading", { name: "Confirmed game: Unbound Scope Game" }))
      .toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Association review required for Unbound Scope Game.");
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("preserves confirmed setup across ordinary candidate review controls", () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    testingLibraryRender(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    openManualResearchTools();
    confirmAnalystSetup();
    fillApprovedPair();

    fireEvent.click(candidateFilterButton("Approved for mapping"));
    fireEvent.change(screen.getByLabelText("Find candidates"), {
      target: { value: "Synthetic" }
    });
    fireEvent.change(screen.getByLabelText("Sort competitor candidates"), {
      target: { value: "primary_label" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Collapse visible competitor cards" }));

    const summary = screen.getByLabelText("Confirmed game setup handoff summary");
    expect(summary).toHaveTextContent("Synthetic Analyst Setup");
    expect(summary).toHaveTextContent("Compare synthetic cohort signals.");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("keeps the secondary tool stacks collapsed until visible disclosure actions", () => {
    const fetchMock = vi.fn();
    const onRequestHandoff = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    testingLibraryRender(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    expect(screen.getByRole("heading", { name: "Manual research", level: 2 }))
      .toHaveAttribute("id", "manual-intake-heading");
    const manualTrigger = screen.getByRole("button", { name: "Open manual research tools" });
    expect(manualTrigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("textbox", { name: "Competitor batch" }))
      .not.toBeInTheDocument();
    const reviewTrigger = screen.getByRole("button", { name: "Open review mappings" });
    expect(reviewTrigger).toBeDisabled();
    expect(reviewTrigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("No mapping candidates yet. Add research inputs when you are ready."))
      .toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Candidate review view" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save or recover workspace" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: "Save browser draft" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    })).toBeDisabled();

    fireEvent.click(manualTrigger);
    expect(screen.getByRole("textbox", { name: "Competitor batch" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Hide manual research tools" }));
    expect(screen.queryByRole("textbox", { name: "Competitor batch" }))
      .not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(localStorage).toHaveLength(0);
    expect(onRequestHandoff).not.toHaveBeenCalled();
  });

  it("opens real candidate review controls and preserves their presentation state", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    openManualResearchTools();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));

    const expandedReviewTrigger = screen.getByRole("button", {
      name: "Hide review mappings"
    });
    expect(expandedReviewTrigger).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(expandedReviewTrigger);

    const reviewTrigger = screen.getByRole("button", {
      name: "Open review mappings"
    });
    expect(reviewTrigger).toBeEnabled();
    expect(reviewTrigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("textbox", { name: "Competitor candidate 1 name" }))
      .not.toBeInTheDocument();
    fireEvent.click(reviewTrigger);
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Disclosure rival" }
    });
    fireEvent.change(screen.getByLabelText("Find candidates"), {
      target: { value: "Disclosure" }
    });
    fireEvent.change(screen.getByLabelText("Sort competitor candidates"), {
      target: { value: "primary_label" }
    });
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Hide review mappings" }));
    expect(screen.queryByRole("textbox", { name: "Competitor candidate 1 name" }))
      .not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Open review mappings" }));
    expect(screen.getByLabelText("Find candidates")).toHaveValue("Disclosure");
    expect(screen.getByLabelText("Sort competitor candidates")).toHaveValue("primary_label");
    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "false");
  });

  it("renders symmetric accessible batch panels with stable relationships and bounded guidance", () => {
    const { container } = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    openManualResearchTools();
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
    expect(storageGet).toHaveBeenCalled();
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
      "Manual Intake workspace reset. Current memory was discarded; saved browser draft state was not changed."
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

  it("keeps shared filters absent until review is available, then renders one accessible group", () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    expect(screen.queryByRole("group", { name: "Manual Intake candidate filters" }))
      .not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open review mappings" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));

    const group = screen.getByRole("group", { name: "Manual Intake candidate filters" });
    const buttons = within(group).getAllByRole("button");
    expect(buttons).toHaveLength(6);
    buttons.forEach((button) => expect(button).toHaveAttribute("type", "button"));
    expect(group.querySelector('[role="tab"]')).toBeNull();
    expect(candidateFilterButton("All")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(
      "Approved with blockers is a focused view of incomplete Approved for mapping rows. It is not a review state."
    )).toBeInTheDocument();
    expect(screen.getByText("Showing 1 of 1 candidates: All.")).toHaveAttribute("tabindex", "-1");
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
      "Competitor candidate 1: Name, Source URL. Go to first missing field: Name.",
      "Feedback candidate 1: Source label, Feedback. Go to first missing field: Source label."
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
    expect(storageGet).toHaveBeenCalled();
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
    expect(screen.getByText(
      "Manual Intake workspace reset. Current memory was discarded; saved browser draft state was not changed."
    )).toBeInTheDocument();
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

  it("starts unapproved, gates handoff, performs no request, and performs no implicit browser write", () => {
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
      feedbackFile: expect.objectContaining({ name: "player_feedback.csv" }),
      title: "",
      businessQuestion: ""
    });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(storageGet).toHaveBeenCalled();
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
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "  Compare synthetic cohort signals.  " }
    });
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

  it("preserves setup on overwrite cancel and applies only title and business question on confirm", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = installFetch();
    render(<App />);
    await screen.findByText("Backend available");
    confirmPrimarySetup("  Synthetic Analyst Setup  ");

    await openMode("Custom Analysis");
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Existing draft" } });
    for (const label of ["Target market", "Platforms", "Genre", "Audience", "Business question"]) {
      fireEvent.change(screen.getByLabelText(label), { target: { value: `Old ${label}` } });
    }
    fireEvent.change(screen.getByLabelText("Competitor CSV"), {
      target: { files: [new File(["old competitor"], "old-competitors.csv")] }
    });
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), {
      target: { files: [new File(["old feedback"], "old-feedback.txt")] }
    });

    await openMode("Manual Intake");
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "  Compare synthetic cohort signals.  " }
    });
    fillApprovedPair();
    const handoff = textButton("Use approved mappings in Custom Analysis");
    const requestCountBeforeHandoff = fetchMock.mock.calls.length;
    handoff.focus();
    fireEvent.click(handoff);
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("Clear the current title and context");
    expect(dialog).toHaveTextContent("Copy the confirmed game title and research objective");
    expect(dialog).toHaveTextContent("user-supplied scope, not evidence or external verification");
    expect(dialog).toHaveTextContent("Review Inputs must be run explicitly");
    fireEvent.click(textButton("Cancel"));
    await waitFor(() => expect(handoff).toHaveFocus());
    expect(screen.getByLabelText("Confirmed game setup handoff summary"))
      .toHaveTextContent("Synthetic Analyst Setup");

    fireEvent.click(handoff);
    fireEvent.click(textButton("Confirm replacement"));
    const noticeHeading = await screen.findByText(/Manual Intake files/, { selector: "h3" });
    expect(noticeHeading.parentElement).toHaveFocus();
    expect(screen.getByRole("heading", { name: "Custom analysis" })).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Synthetic Analyst Setup");
    expect(screen.getByLabelText("Business question"))
      .toHaveValue("Compare synthetic cohort signals.");
    for (const label of ["Target market", "Platforms", "Genre", "Audience"]) {
      expect(screen.getByLabelText(label)).toHaveValue("");
    }
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(textButton("Run analysis")).toBeDisabled();
    expect(screen.getAllByText(/competitors.csv/)).toHaveLength(2);
    expect(screen.getAllByText(/player_feedback.csv/)).toHaveLength(2);
    expect(screen.getByText(/Copied game title:/).parentElement).toHaveTextContent(
      "Synthetic Analyst Setup"
    );
    expect(screen.getByText(/Copied research objective:/).parentElement).toHaveTextContent(
      "Compare synthetic cohort signals."
    );
    expect(screen.getByText(/copied title and research objective are user-supplied scope/i))
      .toHaveTextContent("not evidence or external verification");
    expect(fetchMock).toHaveBeenCalledTimes(requestCountBeforeHandoff);

    await openMode("Manual Intake");
    expect(screen.getByText("No confirmed game setup will be copied.")).toBeInTheDocument();
  });

  it("routes explicit file-only continuation through overwrite and resets Custom to fresh review", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = installFetch();
    render(<App />);

    await openMode("Custom Analysis");
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Existing custom scope" } });
    fireEvent.change(screen.getByLabelText("Business question"), {
      target: { value: "Existing custom question" }
    });

    await openMode("Manual Intake");
    fillApprovedPair();
    fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
    confirmPrimarySetup("File-only Guard Game");
    await openMode("Manual Intake");
    fireEvent.change(screen.getByLabelText("Research objective"), {
      target: { value: "Do not copy this objective." }
    });
    const fileOnly = screen.getByRole("button", { name: "Continue file-only" });
    fileOnly.focus();
    fireEvent.click(fileOnly);
    const dialog = screen.getByRole("alertdialog", {
      name: "Replace the current Custom Analysis draft?"
    });
    expect(dialog).toHaveTextContent("No confirmed game setup will be copied");
    expect(dialog).toHaveTextContent("Review Inputs must be run explicitly");
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(fileOnly).toHaveFocus());
    expect(screen.getByText("Current game: File-only Guard Game"))
      .toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Association review required for File-only Guard Game.");

    fireEvent.click(fileOnly);
    fireEvent.click(screen.getByRole("button", { name: "Confirm replacement" }));
    await screen.findByRole("heading", { name: /Manual Intake files/ });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.getByLabelText("Business question")).toHaveValue("");
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
    expect(screen.getByText("Review inputs to unlock Run")).toBeInTheDocument();
    expect(screen.getAllByText(/competitors.csv/)).toHaveLength(2);
    expect(screen.getAllByText(/player_feedback.csv/)).toHaveLength(2);
    expect(fetchMock.mock.calls.filter(([path]) => String(path).startsWith("/api/custom/")))
      .toHaveLength(0);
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

  it("requires page-session retention consent, performs no autosave, and returns focus on cancel", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    fireEvent.click(screen.getByRole("button", { name: "Add feedback candidate" }));
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 source label"), {
      target: { value: "Synthetic saved source" }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 feedback"), {
      target: { value: "Synthetic raw feedback retained only after explicit consent." }
    });
    fireEvent.change(screen.getByLabelText("Feedback candidate 1 review note"), {
      target: { value: "Synthetic analyst note" }
    });
    expect(storageSet).not.toHaveBeenCalled();

    const saveTrigger = screen.getByRole("button", { name: "Save browser draft" });
    fireEvent.click(saveTrigger);
    const dialog = screen.getByRole("alertdialog", {
      name: "Save a Manual Intake browser draft?"
    });
    expect(dialog).toHaveTextContent("raw player-feedback text");
    expect(dialog).toHaveTextContent("does not encrypt, synchronize, or automatically expire");
    expect(dialog).toHaveTextContent("Do not save secrets, tokens, private source URLs");
    const cancel = within(dialog).getByRole("button", { name: "Cancel" });
    await waitFor(() => expect(cancel).toHaveFocus());
    fireEvent.click(cancel);
    await waitFor(() => expect(saveTrigger).toHaveFocus());
    expect(storageSet).not.toHaveBeenCalled();

    const saved = await confirmInitialBrowserDraftSave();
    expect(storageSet).toHaveBeenCalledOnce();
    expect(storageSet).toHaveBeenCalledWith(
      MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      expect.any(String)
    );
    expect(saved.feedback[0]).toMatchObject({
      id: "feedback-1",
      source_label: "Synthetic saved source",
      feedback: "Synthetic raw feedback retained only after explicit consent.",
      review_note: "Synthetic analyst note"
    });
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("increments revisions, preserves identity, leaves Save no-op current, and restores after reset", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Revision rival" }
    });
    const first = await confirmInitialBrowserDraftSave();
    const firstRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    expect(firstRaw).not.toBeNull();

    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Revision two note" }
    });
    const save = screen.getByRole("button", { name: "Save browser draft" });
    expect(save).toBeEnabled();
    fireEvent.click(save);
    await screen.findByText("Saved revision 2.");
    const secondRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    expect(secondRaw).not.toBe(firstRaw);
    if (secondRaw === null) throw new Error("Expected revision two");
    const second = parseManualIntakeDraft(secondRaw);
    expect(second.ok).toBe(true);
    if (!second.ok) return;
    expect(second.draft).toMatchObject({
      draft_id: first.draft_id,
      revision: 2,
      created_at: first.created_at
    });
    expect(second.draft.competitors[0].review_note).toBe("Revision two note");
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(secondRaw);
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Revision rival");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue(
      "Revision two note"
    );
    await waitFor(() => expect(screen.getByLabelText("Saved Manual Intake draft summary")).toHaveFocus());
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 2" }))
      .toHaveAttribute("aria-controls", "competitor-2-details");
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(secondRaw);
  });

  it("discovers without automatic restore and confirms replacement of non-empty current memory", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    expect(screen.getByText("Saved — not restored")).toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Continue without restoring" }));
    expect(screen.getByText(/Continuing without Restore/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Unsaved current rival" }
    });
    const restoreTrigger = screen.getByRole("button", { name: "Restore saved draft" });
    fireEvent.click(restoreTrigger);
    const dialog = screen.getByRole("alertdialog", { name: "Restore the saved browser draft?" });
    expect(dialog).toHaveTextContent("Current in-memory candidates and notes will be replaced");
    const cancel = within(dialog).getByRole("button", { name: "Cancel" });
    await waitFor(() => expect(cancel).toHaveFocus());
    fireEvent.click(cancel);
    await waitFor(() => expect(restoreTrigger).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Unsaved current rival"
    );

    fireEvent.click(restoreTrigger);
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", {
      name: "Restore saved draft"
    }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Saved synthetic rival"
    );
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue(
      "Saved synthetic feedback."
    );
    await waitFor(() => expect(screen.getByLabelText("Saved Manual Intake draft summary")).toHaveFocus());
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("keeps invalid saved data opaque and allows only explicit Clear while preserving current memory", async () => {
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, "PRIVATE_RAW_VALUE_DO_NOT_RENDER");
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    expect(screen.getByRole("alert")).toHaveTextContent("Saved draft unavailable");
    expect(document.body).not.toHaveTextContent("PRIVATE_RAW_VALUE_DO_NOT_RENDER");
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Restore saved draft" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Replace saved draft" })).toBeDisabled();
    const clearTrigger = screen.getByRole("button", { name: "Clear saved draft" });
    expect(clearTrigger).toBeEnabled();

    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Current memory survives Clear" }
    });
    fireEvent.click(clearTrigger);
    const clearDialog = screen.getByRole("alertdialog", { name: "Clear the saved browser draft?" });
    expect(clearDialog).not.toHaveTextContent("PRIVATE_RAW_VALUE_DO_NOT_RENDER");
    fireEvent.click(within(clearDialog).getByRole("button", { name: "Clear saved draft" }));
    expect(storageRemove).toHaveBeenCalledOnce();
    expect(storageRemove).toHaveBeenCalledWith(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBeNull();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Current memory survives Clear"
    );
    await waitFor(() => expect(screen.getByRole("heading", { name: "Saved browser draft" })).toHaveFocus());
  });

  it("blocks ordinary Save after another tab changes the target and supports explicit Replace", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Current tab replacement" }
    });

    const external = createUpdatedManualIntakeDraft(fixture.draft, {
      next_competitor_sequence: fixture.draft.next_competitor_sequence,
      next_feedback_sequence: fixture.draft.next_feedback_sequence,
      competitors: [{ ...fixture.draft.competitors[0], name: "Other tab rival" }],
      feedback: fixture.draft.feedback
    }, () => "2026-07-20T03:04:05.000Z");
    expect(external.ok).toBe(true);
    if (!external.ok) return;
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, external.serialized);
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: external.serialized,
      storageArea: localStorage
    }));
    expect(screen.getByRole("alert")).toHaveTextContent("Saved draft changed in another tab");
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();

    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    fireEvent.click(screen.getByRole("button", { name: "Replace saved draft" }));
    const dialog = screen.getByRole("alertdialog", { name: "Replace the saved browser draft?" });
    expect(dialog).toHaveTextContent("No revision history is retained");
    expect(dialog).toHaveTextContent("raw player-feedback text");
    fireEvent.click(within(dialog).getByRole("button", { name: "Replace saved draft" }));
    expect(storageSet).toHaveBeenCalledOnce();
    const raw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    if (raw === null) throw new Error("Expected replaced draft");
    const replaced = parseManualIntakeDraft(raw);
    expect(replaced.ok).toBe(true);
    if (!replaced.ok) return;
    expect(replaced.draft).toMatchObject({
      draft_id: fixture.draft.draft_id,
      created_at: fixture.draft.created_at,
      revision: 3
    });
    expect(replaced.draft.competitors[0].name).toBe("Current tab replacement");
    await waitFor(() => expect(screen.getByLabelText("Saved Manual Intake draft summary")).toHaveFocus());
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("offers Save as new only after another tab clears a loaded target", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Recreated current rival" }
    });
    localStorage.removeItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: null,
      storageArea: localStorage
    }));

    expect(screen.getByRole("alert")).toHaveTextContent("Saved draft was cleared in another tab");
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();
    const saveAsNew = screen.getByRole("button", { name: "Save as new browser draft" });
    fireEvent.click(saveAsNew);
    const dialog = screen.getByRole("alertdialog", { name: "Save a Manual Intake browser draft?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save browser draft" }));
    const raw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    if (raw === null) throw new Error("Expected recreated draft");
    const recreated = parseManualIntakeDraft(raw);
    expect(recreated.ok).toBe(true);
    if (!recreated.ok) return;
    expect(recreated.draft.revision).toBe(1);
    expect(recreated.draft.draft_id).not.toBe(fixture.draft.draft_id);
    expect(recreated.draft.competitors[0].name).toBe("Recreated current rival");
  });

  it("preserves current memory and page-session consent after a failed first write", async () => {
    const storageSet = vi.spyOn(Storage.prototype, "setItem")
      .mockImplementation(() => { throw new Error("quota"); });
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Write failure rival" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", {
      name: "Save browser draft"
    }));
    expect(screen.getByRole("alert")).toHaveTextContent("Draft was not saved");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Write failure rival");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Saved browser draft" })).toHaveFocus());

    storageSet.mockRestore();
    fireEvent.click(screen.getByRole("button", { name: "Retry browser storage" }));
    fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    await screen.findByText("Saved revision 1.");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Write failure rival");
  });

  it("filters storage events, re-reads instead of trusting newValue, and aborts a moved Replace target", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Current target-movement rival" }
    });
    storageGet.mockClear();

    fireEvent(window, new StorageEvent("storage", {
      key: "unrelated-key",
      newValue: "MALFORMED",
      storageArea: localStorage
    }));
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: "MALFORMED",
      storageArea: sessionStorage
    }));
    expect(storageGet).not.toHaveBeenCalled();
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: "MALFORMED",
      storageArea: localStorage
    }));
    expect(storageGet).toHaveBeenCalledOnce();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Current target-movement rival"
    );

    const revisionTwo = createUpdatedManualIntakeDraft(fixture.draft, {
      next_competitor_sequence: 2,
      next_feedback_sequence: 2,
      competitors: [{ ...fixture.draft.competitors[0], name: "Revision two rival" }],
      feedback: fixture.draft.feedback
    }, () => "2026-07-20T03:04:05.000Z");
    expect(revisionTwo.ok).toBe(true);
    if (!revisionTwo.ok) return;
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, revisionTwo.serialized);
    fireEvent(window, new StorageEvent("storage", {
      key: MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      newValue: "UNTRUSTED_EVENT_VALUE",
      storageArea: localStorage
    }));
    fireEvent.click(screen.getByRole("button", { name: "Replace saved draft" }));
    const replaceDialog = screen.getByRole("alertdialog", {
      name: "Replace the saved browser draft?"
    });

    const revisionThree = createUpdatedManualIntakeDraft(revisionTwo.draft, {
      next_competitor_sequence: 2,
      next_feedback_sequence: 2,
      competitors: [{ ...fixture.draft.competitors[0], name: "Revision three rival" }],
      feedback: fixture.draft.feedback
    }, () => "2026-07-20T04:05:06.000Z");
    expect(revisionThree.ok).toBe(true);
    if (!revisionThree.ok) return;
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, revisionThree.serialized);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    fireEvent.click(within(replaceDialog).getByRole("button", { name: "Replace saved draft" }));
    expect(storageSet).not.toHaveBeenCalled();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(revisionThree.serialized);
    expect(screen.getByRole("alert")).toHaveTextContent("Replace stopped because the saved target changed");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Current target-movement rival"
    );
    await waitFor(() => expect(screen.getByRole("button", { name: "Replace saved draft" })).toHaveFocus());
  });

  it("preserves the exact saved value and current memory when Clear removal fails", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    const storageRemove = vi.spyOn(Storage.prototype, "removeItem")
      .mockImplementation(() => { throw new Error("blocked"); });
    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", {
      name: "Clear saved draft"
    }));

    expect(storageRemove).toHaveBeenCalledOnce();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(fixture.serialized);
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue(
      "Saved synthetic rival"
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Saved draft was not cleared");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Saved browser draft" })).toHaveFocus());
  });

  it("keeps a loaded draft dirty and unchanged through approved-only handoff", async () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);
    fillApprovedPair();
    await confirmInitialBrowserDraftSave();
    const savedRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Unsaved handoff note" }
    });
    fireEvent.click(screen.getByRole("button", {
      name: "Use approved mappings in Custom Analysis"
    }));

    expect(onRequestHandoff).toHaveBeenCalledOnce();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(savedRaw);
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeEnabled();
    expect(screen.getByRole("status", { name: "Manual Intake workflow status" }))
      .toHaveTextContent("Handoff does not save current Manual Intake edits");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("degrades safely when storage is unavailable and recovers only after explicit Retry", () => {
    const storageGet = vi.spyOn(Storage.prototype, "getItem")
      .mockImplementation(() => { throw new Error("blocked"); });
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Browser draft storage unavailable");
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeDisabled();

    storageGet.mockRestore();
    fireEvent.click(screen.getByRole("button", { name: "Retry browser storage" }));
    expect(screen.getByText("No saved draft")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeEnabled();
  });

  it("discovers an App-level saved draft on remount without restoring and requires consent again", async () => {
    const firstFetch = installFetch();
    const firstView = render(<App />);
    await openMode("Manual Intake");
    openManualResearchTools();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Remount rival" }
    });
    const firstRequestCount = firstFetch.mock.calls.length;
    await confirmInitialBrowserDraftSave();
    expect(firstFetch).toHaveBeenCalledTimes(firstRequestCount);
    firstView.unmount();

    const secondFetch = installFetch();
    render(<App />);
    await openMode("Manual Intake");
    expect(screen.getByText("Saved — not restored")).toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    openDraftRecoveryTools();
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Remount rival");
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 review note"), {
      target: { value: "Consent must be renewed" }
    });
    const secondRequestCount = secondFetch.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
    expect(screen.getByRole("alertdialog", {
      name: "Save a Manual Intake browser draft?"
    })).toBeInTheDocument();
    expect(secondFetch).toHaveBeenCalledTimes(secondRequestCount);
  });

  it("renders bounded accessible file importers and keeps selection inert until explicit Import", async () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    const heading = screen.getByRole("heading", { name: "Candidate file import", level: 2 });
    expect(heading).toHaveAttribute("id", "manual-intake-file-import-heading");
    expect(heading.closest("section")).toHaveAttribute(
      "aria-labelledby",
      "manual-intake-file-import-heading"
    );
    expect(screen.getByRole("heading", {
      name: "Competitor candidate file import",
      level: 3
    })).toBeInTheDocument();
    expect(screen.getByRole("heading", {
      name: "Feedback candidate file import",
      level: 3
    })).toBeInTheDocument();

    const competitorInput = screen.getByLabelText("Competitor CSV file") as HTMLInputElement;
    const feedbackInput = screen.getByLabelText("Feedback TXT or CSV file") as HTMLInputElement;
    expect(competitorInput).toHaveAttribute("accept", ".csv");
    expect(feedbackInput).toHaveAttribute("accept", ".txt,.csv");
    expect(competitorInput).toHaveAttribute(
      "aria-describedby",
      "manual-intake-competitor-import-help manual-intake-import-privacy"
    );
    expect(screen.getByRole("button", { name: "Import competitor candidates" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Import feedback candidates" })).toBeDisabled();
    expect(screen.getByText("Import appends candidates. Duplicates are not removed."))
      .toBeInTheDocument();
    expect(document.getElementById("manual-intake-import-privacy")).toHaveTextContent(
      "The raw File, filename, and file snapshot are not autosaved or stored"
    );
    expect(document.getElementById("manual-intake-import-privacy")).toHaveTextContent(
      "localStorage is not a secure vault"
    );

    const selected = importCompetitorCsv(
      [competitorImportRow("Selected only")],
      "C:\\private\\rivals.csv"
    );
    selectCandidateImportFile("Competitor CSV file", selected);
    expect(screen.getByText("rivals.csv")).toBeInTheDocument();
    expect(screen.queryByText("C:\\private\\rivals.csv")).not.toBeInTheDocument();
    expect(selected.arrayBuffer).not.toHaveBeenCalled();
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(onRequestHandoff).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Remove selected competitor file" }));
    await waitFor(() => expect(competitorInput).toHaveFocus());
    expect(screen.queryByText("rivals.csv")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import competitor candidates" })).toBeDisabled();
  });

  it("imports competitor CSV plus feedback TXT and CSV independently with defaults and inert URLs", async () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    const competitorFile = importCompetitorCsv([
      competitorImportRow("Imported Rival", "Imported source"),
      competitorImportRow("Imported Rival", "Imported source")
    ]);
    const competitorInput = selectCandidateImportFile("Competitor CSV file", competitorFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));

    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Imported Rival");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Imported Rival");
    expect(screen.getByLabelText("Competitor candidate 1 platforms"))
      .toHaveValue("PC\nNintendo Switch");
    expect(screen.getByLabelText("Competitor candidate 1 differentiators"))
      .toHaveValue("Responsive combat\nRoute variety");
    expect(screen.getByLabelText("Competitor candidate 1 source URL"))
      .toHaveValue("https://example.com/imported-rival");
    expectReviewState("Competitor candidate 1 review state", "candidate");
    expect(screen.getByLabelText("Competitor candidate 1 review note")).toHaveValue("");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("status", { name: "Competitor candidate file import status" }))
      .toHaveTextContent("Imported 2 competitor candidates: 2 visible");
    expect(competitorInput).toHaveValue("");
    expect(screen.getByRole("button", { name: "Import competitor candidates" })).toBeDisabled();
    expect(competitorFile.arrayBuffer).toHaveBeenCalledOnce();

    const feedbackTxt = readableImportFile(
      "TXT source\tFeedback from TXT.\r\nTXT source\tFeedback from TXT.\r\n",
      "feedback.txt",
      "text/plain"
    );
    selectCandidateImportFile("Feedback TXT or CSV file", feedbackTxt);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 1 source label")).toHaveFocus());
    expect(screen.getByLabelText("Feedback candidate 1 feedback")).toHaveValue("Feedback from TXT.");
    expect(screen.getByLabelText("Feedback candidate 2 feedback")).toHaveValue("Feedback from TXT.");
    expect(screen.getByLabelText("Feedback candidate 1 source URL")).toHaveValue("");
    expectReviewState("Feedback candidate 1 review state", "candidate");

    const feedbackCsv = readableImportFile(
      "source_label,feedback,source_url,source_type\r\n" +
      "CSV source,\"Quoted, feedback\",https://example.com/thread,community\r\n",
      "feedback.csv",
      "text/csv"
    );
    selectCandidateImportFile("Feedback TXT or CSV file", feedbackCsv);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Feedback candidate 3 source label")).toHaveFocus());
    expect(screen.getByLabelText("Feedback candidate 3 feedback")).toHaveValue("Quoted, feedback");
    expect(screen.getByLabelText("Feedback candidate 3 source URL"))
      .toHaveValue("https://example.com/thread");
    expect(screen.getByLabelText("Feedback candidate 3 source type")).toHaveValue("community");
    expect(feedbackTxt.arrayBuffer).toHaveBeenCalledOnce();
    expect(feedbackCsv.arrayBuffer).toHaveBeenCalledOnce();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(onRequestHandoff).not.toHaveBeenCalled();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBeNull();
  });

  it("caps displayed errors, fails atomically without consuming an ID, and supports same-file retry", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const invalidRows = Array.from({ length: 25 }, () => "PRIVATE_ROW,,,,,,,").join("\r\n");
    const retryFile = new File(["placeholder"], "retry.csv", { type: "text/csv" });
    const arrayBuffer = vi.fn()
      .mockResolvedValueOnce(encodedImportBytes(`${competitorImportHeader}\r\n${invalidRows}\r\n`))
      .mockResolvedValueOnce(encodedImportBytes(
        `${competitorImportHeader}\r\n${competitorImportRow("Retry Rival")}\r\n`
      ));
    Object.defineProperty(retryFile, "arrayBuffer", { configurable: true, value: arrayBuffer });

    selectCandidateImportFile("Competitor CSV file", retryFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    const alert = await screen.findByRole("alert");
    await waitFor(() => expect(alert).toHaveFocus());
    expect(alert).toHaveTextContent("Competitor file import failed. No candidates were added.");
    expect(within(alert).getAllByRole("listitem")).toHaveLength(20);
    expect(alert).toHaveTextContent("130 more errors are not shown.");
    expect(alert).not.toHaveTextContent("PRIVATE_ROW");
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import competitor candidates" })).toBeDisabled();

    selectCandidateImportFile("Competitor CSV file", retryFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Retry Rival");
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveAttribute(
      "id",
      "competitor-1-name"
    );
    expect(arrayBuffer).toHaveBeenCalledTimes(2);
  });

  it("preserves active filter and find state and focuses the summary when imported rows stay hidden", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    chooseReviewState("Competitor candidate 1 review state", "deferred");
    fireEvent.click(candidateFilterButton("Deferred"));
    fireEvent.change(screen.getByLabelText("Find candidates"), { target: { value: "Needle" } });
    const file = importCompetitorCsv([
      competitorImportRow("Needle Rival"),
      competitorImportRow("Other Rival")
    ]);
    selectCandidateImportFile("Competitor CSV file", file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));

    const filterSummary = screen.getByRole("status", { name: "Manual Intake filter summary" });
    await waitFor(() => expect(filterSummary).toHaveFocus());
    expect(screen.getByRole("status", { name: "Competitor candidate file import status" }))
      .toHaveTextContent(
        "Imported 2 competitor candidates: 0 visible; 1 hidden by the Deferred filter; " +
        "0 hidden by the active find; 1 hidden by both."
      );
    expect(candidateFilterButton("Deferred")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("Needle");
    expect(screen.queryByLabelText("Competitor candidate 2 name")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 3 name")).not.toBeInTheDocument();
  });

  it("preserves existing selection and collapse state while imported Candidates start unselected and expanded", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    fireEvent.change(screen.getByLabelText("Competitor candidate 1 name"), {
      target: { value: "Existing Rival" }
    });
    fireEvent.click(screen.getByLabelText("Select Competitor candidate 1"));
    fireEvent.click(screen.getByRole("button", { name: "Collapse competitor candidate 1" }));

    const file = importCompetitorCsv([
      competitorImportRow("New Rival"),
      competitorImportRow("Second New Rival")
    ]);
    selectCandidateImportFile("Competitor CSV file", file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveFocus());

    expect(screen.getByLabelText("Select Competitor candidate 1")).toBeChecked();
    expect(screen.getByLabelText("Select Competitor candidate 2")).not.toBeChecked();
    expect(screen.getByLabelText("Select Competitor candidate 3")).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Expand competitor candidate 1" }))
      .toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 2" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Collapse competitor candidate 3" }))
      .toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("New Rival");
    expect(screen.getByLabelText("Competitor candidate 3 name")).toHaveValue("Second New Rival");
  });

  it("allows a further import after the per-file cap without introducing a global cap", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(candidateFilterButton("Deferred"));
    const cappedFile = importCompetitorCsv(
      Array.from({ length: 25 }, () => competitorImportRow("Repeated Rival")),
      "capped.csv"
    );
    selectCandidateImportFile("Competitor CSV file", cappedFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(screen.getByRole("status", {
      name: "Manual Intake filter summary"
    })).toHaveTextContent("Showing 0 of 25 candidates: Deferred."));

    const followupFile = importCompetitorCsv(
      [competitorImportRow("Repeated Rival")],
      "followup.csv"
    );
    selectCandidateImportFile("Competitor CSV file", followupFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(screen.getByRole("status", {
      name: "Manual Intake filter summary"
    })).toHaveTextContent("Showing 0 of 26 candidates: Deferred."));

    expect(screen.getByRole("status", { name: "Competitor candidate file import status" }))
      .toHaveTextContent(
        "Imported 1 competitor candidate: 0 visible; 1 hidden by the Deferred filter"
      );
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(cappedFile.arrayBuffer).toHaveBeenCalledOnce();
    expect(followupFile.arrayBuffer).toHaveBeenCalledOnce();
  });

  it("keeps imports out of storage until explicit Save, persists only mapped fields, and Clear preserves rows", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const competitorFile = importCompetitorCsv(
      [competitorImportRow("Draft Import Rival")],
      "private-competitors.csv"
    );
    const feedbackFile = readableImportFile(
      "Draft source\tDraft imported feedback.\r\n",
      "private-feedback.txt"
    );
    selectCandidateImportFile("Competitor CSV file", competitorFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await screen.findByLabelText("Competitor candidate 1 name");
    selectCandidateImportFile("Feedback TXT or CSV file", feedbackFile);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await screen.findByLabelText("Feedback candidate 1 feedback");

    expect(storageSet).not.toHaveBeenCalled();
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBeNull();
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeEnabled();
    const draft = await confirmInitialBrowserDraftSave();
    expect(draft.revision).toBe(1);
    expect(draft.competitors).toHaveLength(1);
    expect(draft.competitors[0]?.name).toBe("Draft Import Rival");
    expect(draft.feedback).toHaveLength(1);
    expect(draft.feedback[0]?.feedback).toBe("Draft imported feedback.");
    const savedRaw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
    expect(savedRaw).not.toContain("private-competitors.csv");
    expect(savedRaw).not.toContain("private-feedback.txt");

    const additional = importCompetitorCsv([competitorImportRow("Unsaved Import Rival")]);
    selectCandidateImportFile("Competitor CSV file", additional);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await screen.findByLabelText("Competitor candidate 2 name");
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBe(savedRaw);
    expect(screen.getByRole("button", { name: "Save browser draft" })).toBeEnabled();

    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    const clearDialog = screen.getByRole("alertdialog", { name: "Clear the saved browser draft?" });
    fireEvent.click(within(clearDialog).getByRole("button", { name: "Clear saved draft" }));
    expect(localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY)).toBeNull();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Draft Import Rival");
    expect(screen.getByLabelText("Competitor candidate 2 name")).toHaveValue("Unsaved Import Rival");
    expect(screen.getByLabelText("Feedback candidate 1 feedback"))
      .toHaveValue("Draft imported feedback.");
  });

  it("reports mixed find visibility and focuses the first visible imported candidate", async () => {
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    fireEvent.click(candidateFilterButton("Candidate"));
    fireEvent.change(screen.getByLabelText("Find candidates"), { target: { value: "Needle" } });
    const file = importCompetitorCsv([
      competitorImportRow("Needle Rival"),
      competitorImportRow("Other Rival")
    ]);
    selectCandidateImportFile("Competitor CSV file", file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));

    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Needle Rival");
    expect(screen.queryByLabelText("Competitor candidate 2 name")).not.toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Competitor candidate file import status" }))
      .toHaveTextContent(
        "Imported 2 competitor candidates: 1 visible; 0 hidden by the Candidate filter; " +
        "1 hidden by the active find; 0 hidden by both."
      );
    expect(candidateFilterButton("Candidate")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Find candidates")).toHaveValue("Needle");
  });

  it("hands off complete imported rows only after explicit approval without request or storage side effects", async () => {
    const onRequestHandoff = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={onRequestHandoff} />);

    const competitorFile = importCompetitorCsv([competitorImportRow("Handoff Rival")]);
    const feedbackFile = readableImportFile(
      "Handoff source\tHandoff feedback.\r\n",
      "handoff-feedback.txt"
    );
    selectCandidateImportFile("Competitor CSV file", competitorFile);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await screen.findByLabelText("Competitor candidate 1 name");
    selectCandidateImportFile("Feedback TXT or CSV file", feedbackFile);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    await screen.findByLabelText("Feedback candidate 1 feedback");

    const handoff = screen.getByRole("button", { name: "Use approved mappings in Custom Analysis" });
    expect(handoff).toBeDisabled();
    chooseReviewState("Competitor candidate 1 review state", "approved_for_mapping");
    chooseReviewState("Feedback candidate 1 review state", "approved_for_mapping");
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
    expect(storageSet).not.toHaveBeenCalled();
    expect(competitorFile.arrayBuffer).toHaveBeenCalledOnce();
    expect(feedbackFile.arrayBuffer).toHaveBeenCalledOnce();
  });

  it("uses commit-time identity for an async import and clears scope with the final row", async () => {
    identityPanelTestState.enabled = true;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    confirmAnalystSetup("Import Start Game", "Import race objective.");

    const pending = deferredImportFile("scope-race.csv");
    selectCandidateImportFile("Competitor CSV file", pending.file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(pending.file.arrayBuffer).toHaveBeenCalledOnce());
    fireEvent.click(screen.getByRole("button", { name: "Change game" }));
    pending.resolve(
      `${competitorImportHeader}\r\n${competitorImportRow("Commit-time Rival")}\r\n`
    );

    await screen.findByDisplayValue("Commit-time Rival");
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are not associated with a confirmed game.");
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .not.toHaveTextContent("Import Start Game");

    fireEvent.change(screen.getByLabelText("Game name"), {
      target: { value: "Import Commit Game" }
    });
    fireEvent.click(screen.getByRole("button", {
      name: "Use “Import Commit Game” for manual research"
    }));
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Association review required for Import Commit Game.");
    fireEvent.click(screen.getByRole("button", { name: "Remove competitor candidate 1" }));
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("No mapping candidates yet.");
    expect(storageSet).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("invalidates in-flight imports on Restore and Reset and keeps both importers mutually exclusive", async () => {
    const fixture = savedDraftFixture();
    localStorage.setItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY, fixture.serialized);
    render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);

    const lateCompetitor = deferredImportFile("late.csv");
    selectCandidateImportFile("Competitor CSV file", lateCompetitor.file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    expect(screen.getByLabelText("Competitor CSV file")).toBeDisabled();
    expect(screen.getByLabelText("Feedback TXT or CSV file")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Import feedback candidates" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Saved synthetic rival");
    lateCompetitor.resolve(
      `${competitorImportHeader}\r\n${competitorImportRow("Late Rival")}\r\n`
    );
    await waitFor(() => expect(lateCompetitor.file.arrayBuffer).toHaveBeenCalledOnce());
    expect(screen.queryByDisplayValue("Late Rival")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("Saved synthetic rival");

    const lateFeedback = deferredImportFile("late.txt");
    selectCandidateImportFile("Feedback TXT or CSV file", lateFeedback.file);
    fireEvent.click(screen.getByRole("button", { name: "Import feedback candidates" }));
    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    lateFeedback.resolve("Late source\tLate feedback.\r\n");
    await waitFor(() => expect(lateFeedback.file.arrayBuffer).toHaveBeenCalledOnce());
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("Late feedback.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import feedback candidates" })).toBeDisabled();
  });

  it("invalidates a pending import on unmount without a late React state update", async () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const view = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
    const pending = deferredImportFile("unmount.csv");
    selectCandidateImportFile("Competitor CSV file", pending.file);
    fireEvent.click(screen.getByRole("button", { name: "Import competitor candidates" }));
    await waitFor(() => expect(pending.file.arrayBuffer).toHaveBeenCalledOnce());

    view.unmount();
    pending.resolve(`${competitorImportHeader}\r\n${competitorImportRow("Unmount Rival")}\r\n`);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(consoleError).not.toHaveBeenCalled();
  });

  it("loses volatile Manual Intake state on remount", async () => {
    installFetch();
    const view = render(<App />);
    await openMode("Manual Intake");
    openManualResearchTools();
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

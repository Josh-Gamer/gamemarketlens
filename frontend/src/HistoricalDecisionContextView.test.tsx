import { createRef } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { HistoricalDecisionContextView } from "./HistoricalDecisionContextView";
import type { ProjectDecisionContextData } from "./types";

function historicalData(): ProjectDecisionContextData {
  const trace = {
    generated_at: "2026-07-12T10:00:00Z",
    provider: "mock" as const,
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    feedback_analyzer_version: "deterministic-keyword-rules-v1",
    opportunity_risk_analyzer_version: "deterministic-opportunity-risk-rules-v1",
    recommendation_candidate_analyzer_version: "deterministic-recommendation-candidate-rules-v1",
    executive_snapshot_analyzer_version: "deterministic-executive-snapshot-v1"
  };
  return {
    operation: "project_run_decision_context",
    project: { project_id: "project-alpha", title: "Project Alpha" },
    run: {
      run_id: "run-alpha",
      created_at: "2026-07-12T10:00:00Z",
      provider_mode: "offline",
      public_json_schema_version: "3c.3",
      provider: "mock",
      model: "deterministic-mock-v1",
      prompt_version: "mock-competitor-summary-v1",
      input_review_metadata: null,
      decision_continuity_available: true
    },
    snapshot: {
      snapshot_version: 1,
      snapshot_id: "snapshot-alpha",
      project_id: "project-alpha",
      run_id: "run-alpha",
      projection_kind: "decision_context_v1",
      captured_at: "2026-07-12T10:05:00Z",
      analysis_generated_at: "2026-07-12T10:00:00Z",
      source_public_json_schema_version: "3c.3",
      safe_analysis_trace: trace,
      scope_summary: {
        project_name: "Project Alpha",
        target_market: "North America",
        platforms: ["PC"],
        genre: "Action",
        audience: "Core players",
        business_question: "What should be reviewed?",
        competitor_count: 1,
        feedback_count: 1,
        game_source_label: "Supplied brief"
      },
      opportunities: [
        {
          item_key: "opportunity:0",
          family: "opportunity",
          original_index: 0,
          title: "Duplicate historical title",
          analysis: "Opportunity generated analysis sentinel",
          evidence_ids: ["cmp-111111111111", "fb-222222222222"]
        },
        {
          item_key: "opportunity:1",
          family: "opportunity",
          original_index: 1,
          title: "Duplicate historical title",
          analysis: "Second opportunity analysis sentinel",
          evidence_ids: ["cmp-111111111111"]
        }
      ],
      risks: [{
        item_key: "risk:0",
        family: "risk",
        original_index: 0,
        title: "Historical risk title",
        analysis: "Risk generated analysis sentinel",
        evidence_ids: ["fb-222222222222"]
      }],
      recommendations: [{
        item_key: "recommendation:0",
        family: "recommendation",
        original_index: 0,
        title: "Historical recommendation title",
        recommendation_type: "research_followup_candidate",
        rationale: "Historical rationale sentinel",
        caveat: "Historical caveat sentinel",
        supporting_evidence_ids: ["cmp-111111111111"],
        derived_from: ["Generated context sentinel"]
      }],
      competitor_evidence: [{
        evidence_id: "cmp-111111111111",
        name: "Historical competitor marker",
        genre: "Action",
        platforms: ["PC"],
        positioning: "Fast runs",
        differentiators: ["Variety"],
        source_label: "Competitor CSV",
        source_url: "https://example.invalid/competitor-path-marker",
        source_type: "store page"
      }],
      feedback_evidence: [{
        evidence_id: "fb-222222222222",
        text: "Historical feedback evidence sentinel",
        source_label: "Feedback TXT",
        source_url: null,
        source_type: null
      }]
    },
    decision: {
      decision_version: 1,
      decision_id: "decision-alpha",
      snapshot_id: "snapshot-alpha",
      revision: 1,
      items: [
        { item_key: "opportunity:0", disposition: "advance", note: "Historical analyst note sentinel" },
        { item_key: "opportunity:1", disposition: "hold", note: "  \n" },
        { item_key: "risk:0", disposition: "no_current_follow_up", note: "Risk note" },
        { item_key: "recommendation:0", disposition: "not_assessed", note: "" }
      ]
    },
    retention: {
      storage_format: "plaintext_json",
      application_layer_encryption: false,
      sensitive_contents: ["analyst_notes", "referenced_normalized_evidence"],
      retained_until: "explicit_project_or_internal_run_deletion",
      automatic_ttl: false,
      backup_or_cloud_sync_outside_application_control: true,
      secure_erase_guaranteed: false,
      raw_upload_files_stored: false,
      full_report_exports_stored: false
    }
  };
}

function renderHistoricalView() {
  return render(<HistoricalDecisionContextView data={historicalData()}
    headingRef={createRef<HTMLHeadingElement>()} onClose={vi.fn()} />);
}

describe("HistoricalDecisionContextView", () => {
  it("renders full totals, filters both card families independently, and clears with focus", () => {
    const view = renderHistoricalView();
    const input = screen.getByRole("searchbox", { name: "Find within saved decision context" });
    expect(screen.getByText("4 of 4 saved decision cards · 2 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(screen.getAllByRole("heading", { name: "Duplicate historical title" })).toHaveLength(2);

    fireEvent.change(input, { target: { value: "historical analyst note sentinel" } });
    expect(screen.getByText("1 of 4 saved decision cards · 0 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Duplicate historical title" })).toBeInTheDocument();
    expect(screen.getByText("No referenced evidence cards match this find query.")).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "historical feedback evidence sentinel" } });
    expect(screen.getByText("0 of 4 saved decision cards · 1 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(screen.getByText("No saved decision cards match this find query.")).toBeInTheDocument();
    expect(screen.getByText("Historical feedback evidence sentinel")).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "complete no-match marker" } });
    expect(screen.getByText("0 of 4 saved decision cards · 0 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(screen.getByText(/historical saved context, not current analysis/i)).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Historical context index" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Scope and capture metadata" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Retention and privacy" })).toBeInTheDocument();
    expect(screen.getByText(/plaintext JSON with no application-layer encryption/i)).toBeInTheDocument();
    expect(view.container.querySelector("mark")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(input).toHaveValue("");
    expect(input).toHaveFocus();
    expect(screen.getByText("4 of 4 saved decision cards · 2 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(screen.getAllByRole("heading", { name: "Duplicate historical title" })).toHaveLength(2);
  });

  it("finds a source URL as local text without navigation or forbidden controls", () => {
    const view = renderHistoricalView();
    const href = window.location.href;
    fireEvent.change(screen.getByRole("searchbox", { name: "Find within saved decision context" }), {
      target: { value: "competitor-path-marker" }
    });
    expect(screen.getByRole("heading", {
      name: "cmp-111111111111 · Historical competitor marker"
    })).toBeInTheDocument();
    expect(screen.getByText(/https:\/\/example\.invalid\/competitor-path-marker/)).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(window.location.href).toBe(href);
    expect(view.container.querySelector("mark")).toBeNull();
    expect(screen.queryByRole("button", {
      name: /edit|resave|rerun|compare|download|raw tab|restore live triage/i
    })).not.toBeInTheDocument();
  });

  it("navigates the four-section index with deterministic heading and Back focus without history writes", () => {
    const originalHref = window.location.href;
    window.history.replaceState(null, "", "/historical-test?mode=private#saved");
    const expectedHref = window.location.href;
    const pushState = vi.spyOn(window.history, "pushState");
    const replaceState = vi.spyOn(window.history, "replaceState");
    const scrollIntoView = vi.fn();
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      configurable: true,
      value: scrollIntoView
    });
    renderHistoricalView();
    const index = screen.getByRole("navigation", { name: "Historical context index" });
    const sectionNames = [
      "Scope and capture metadata",
      "Saved shortlist and decisions",
      "Referenced normalized evidence",
      "Retention and privacy"
    ];

    const input = screen.getByRole("searchbox", { name: "Find within saved decision context" });
    fireEvent.change(input, { target: { value: "temporary" } });
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    for (const sectionName of sectionNames) {
      const indexButton = within(index).getByRole("button", { name: sectionName });
      const heading = screen.getByRole("heading", { name: sectionName });
      fireEvent.click(indexButton);
      expect(heading).toHaveFocus();
      expect(scrollIntoView).toHaveBeenLastCalledWith({ behavior: "auto", block: "start" });
      const section = heading.closest("section");
      expect(section).not.toBeNull();
      fireEvent.click(within(section!).getByRole("button", {
        name: "Back to historical context index"
      }));
      expect(indexButton).toHaveFocus();
    }

    expect(scrollIntoView).toHaveBeenCalledTimes(4);
    expect(window.location.href).toBe(expectedHref);
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    pushState.mockRestore();
    replaceState.mockRestore();
    window.history.replaceState(null, "", originalHref);
  });
});

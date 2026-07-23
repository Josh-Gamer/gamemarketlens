import { describe, expect, it } from "vitest";

import {
  buildSavedProjectContextHandoff,
  latestHistoricalReview,
  mapSavedProjectValues
} from "./savedContextHandoff";
import type { ProjectDetail, ProjectInputReviewMetadata, ProjectRunRecord } from "./types";

const review: ProjectInputReviewMetadata = {
  competitor_input_kind: "CSV",
  feedback_input_kind: "TXT",
  competitor_record_count: 2,
  feedback_record_count: 4,
  required_competitor_columns_present: ["name"],
  required_competitor_columns_missing: [],
  competitor_source_type_status: "not_supplied",
  competitor_source_label_coverage: { present_count: 2, total_count: 2 },
  feedback_source_metadata_columns_present: [],
  feedback_source_metadata_status: "not_applicable_for_txt",
  feedback_source_label_coverage: { present_count: 4, total_count: 4 },
  supplied_project_context_fields: ["Target market"],
  missing_project_context_fields: ["Genre"]
};

function run(runId: string, createdAt: string, inputReview: ProjectInputReviewMetadata | null): ProjectRunRecord {
  return {
    run_id: runId,
    created_at: createdAt,
    provider_mode: "offline",
    public_json_schema_version: "3c.3",
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    decision_continuity_available: false,
    input_review_metadata: inputReview
  };
}

function project(runs: ProjectRunRecord[] = [run("run-current", "2026-07-13T10:00:00Z", review)]): ProjectDetail {
  return {
    project_id: "project-safe",
    title: "Safe title",
    created_at: "2026-07-13T08:00:00Z",
    updated_at: "2026-07-13T10:00:00Z",
    context: {
      target_market: "Not supplied by custom upload",
      platforms: ["PC", "Not supplied by project persistence service", "Nintendo Switch"],
      genre: "Unknown but supplied",
      audience: "Not supplied by project persistence service",
      business_question: "What should we build?"
    },
    inputs: [{
      reference_id: "internal-input-id",
      kind: "competitor_csv",
      display_label: "Historical competitor input",
      last_known_safe_metadata: { extension: ".csv", source_url: "https://not-copied.example" }
    }],
    runs
  };
}

describe("saved context handoff mapping", () => {
  it("copies only approved display-safe fields and maps known missing sentinels", () => {
    expect(mapSavedProjectValues(project())).toEqual({
      title: "Safe title",
      target_market: "",
      platforms: "PC; Nintendo Switch",
      genre: "Unknown but supplied",
      audience: "",
      business_question: "What should we build?"
    });
    expect(mapSavedProjectValues({
      ...project(),
      context: { ...project().context, platforms: ["Not supplied by custom upload"] }
    }).platforms).toBe("");
  });

  it("uses only the most recent run review and keeps its missing-review fallback", () => {
    const currentWithoutReview = project([
      run("run-older", "2026-07-12T10:00:00Z", review),
      run("run-newer", "2026-07-13T10:00:00Z", null)
    ]);
    expect(latestHistoricalReview(currentWithoutReview)).toBeNull();
  });

  it("builds an explicit independent handoff without inputs, paths, output, or run history", () => {
    const source = project();
    const handoff = buildSavedProjectContextHandoff(source, 7);
    expect(handoff).toEqual({
      handoffId: 7,
      projectId: "project-safe",
      projectTitle: "Safe title",
      values: mapSavedProjectValues(source),
      historicalReview: review
    });
    expect(Object.keys(handoff)).toEqual(["handoffId", "projectId", "projectTitle", "values", "historicalReview"]);
    expect(JSON.stringify(handoff)).not.toMatch(/internal-input-id|source_url|not-copied|storage_internal_reference|rendered_markdown|json_export/);
    expect(handoff.values).not.toBe(source.context);
  });
});

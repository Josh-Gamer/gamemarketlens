import { describe, expect, it, vi } from "vitest";
import {
  buildCustomFormData, buildProjectCreateRequest, createProjectMetadata, previewCustom, runCustom
} from "./api";
import type { CustomPreviewData, CustomRequestSnapshot, CustomRunData } from "./types";

function snapshot(): CustomRequestSnapshot {
  return {
    revision: 4,
    values: {
      title: "Reviewed title", target_market: "North America", platforms: "",
      genre: "Action", audience: "", business_question: ""
    },
    competitors: new File(["raw"], "competitors.csv"),
    feedback: new File(["raw"], "feedback.txt")
  };
}
function response(payload: unknown) {
  return new Response(JSON.stringify(payload), { headers: { "Content-Type": "application/json" } });
}
const previewData: CustomPreviewData = {
  operation: "custom_preview",
  input_review: {
    project_title: "Reviewed title",
    competitor: {
      display_label: "competitors.csv", input_kind: "CSV", record_count: 2,
      required_columns: { present: ["name", "genre"], missing: [] },
      source_label_coverage: { present_count: 2, total_count: 2 },
      source_metadata: { source_type_column_present: true, source_type_values_present: false, status: "Recognized" }
    },
    feedback: {
      display_label: "feedback.txt", input_kind: "TXT", record_count: 3,
      source_label_coverage: { present_count: 3, total_count: 3 },
      source_metadata: { columns_recognized: [], values_present: false, status: "Not applicable" }
    },
    context: { fields: [], supplied_fields: ["Target market", "Genre"], missing_fields: ["Platforms"] }
  },
  metadata: { upload_lifecycle: "request_scoped", analysis_executed: false, provider_called: false, persistence: "none" }
};
const runData: CustomRunData = {
  operation: "custom_run", rendered_markdown: "# report", json_export: { schema_version: "3c.3" },
  run_metadata: { schema_version: "3c.3", generated_at: "2026-07-13T08:00:00Z", provider: "mock", model: "deterministic-mock-v1", prompt_version: "mock-competitor-summary-v1", provider_mode: "offline" },
  analysis_trace: {
    generated_at: "2026-07-13T08:00:00Z", provider: "mock", model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1", feedback_analyzer_version: "feedback-v1",
    opportunity_risk_analyzer_version: "opportunity-risk-v1",
    recommendation_candidate_analyzer_version: "recommendation-v1",
    executive_snapshot_analyzer_version: "executive-snapshot-v1"
  },
  executive_snapshot: {}, evidence_audit: [], source_register: []
};
describe("custom api client", () => {
  it("builds exact declared multipart fields and preserves File identity", () => {
    const reviewed = snapshot(); const form = buildCustomFormData(reviewed);
    expect([...form.keys()]).toEqual(["title", "competitors", "feedback", "target_market", "genre"]);
    expect(form.get("competitors")).toBe(reviewed.competitors);
    expect(form.get("feedback")).toBe(reviewed.feedback);
    expect(form.has("revision")).toBe(false); expect(form.has("preview")).toBe(false);
  });
  it("includes all eight approved fields and no ninth field when fully populated", () => {
    const reviewed = snapshot();
    reviewed.values = {
      title: "Reviewed title", target_market: "North America", platforms: "PC; Switch",
      genre: "Action", audience: "Core", business_question: "Should we launch?"
    };
    const form = buildCustomFormData(reviewed);
    expect([...form.keys()]).toEqual([
      "title", "competitors", "feedback", "target_market", "platforms",
      "genre", "audience", "business_question"
    ]);
    expect(form.get("competitors")).toBe(reviewed.competitors);
    expect(form.get("feedback")).toBe(reviewed.feedback);
    expect([...form.keys()]).toHaveLength(8);
  });
  it("rejects malformed preview data as a safe protocol error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({
      data: { operation: "custom_preview", input_review: {} }, warnings: [], errors: []
    })));
    const result = await previewCustom(snapshot());
    expect(result.data).toBeNull();
    expect(result.errors[0].category).toBe("invalid_backend_response");
  });
  it("accepts a guarded custom run and does not set multipart Content-Type", async () => {
    const data = {
      operation: "custom_run", rendered_markdown: "# report", json_export: { schema_version: "3c.3" },
      run_metadata: { schema_version: "3c.3", generated_at: "now", provider: "mock", model: null, prompt_version: null, provider_mode: "offline" },
      analysis_trace: {}, executive_snapshot: {}, evidence_audit: [], source_register: []
    };
    const mock = vi.fn().mockResolvedValue(response({ data, warnings: [], errors: [] }));
    vi.stubGlobal("fetch", mock);
    await expect(runCustom(snapshot())).resolves.toEqual({ data, warnings: [], errors: [] });
    const init = mock.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).has("Content-Type")).toBe(false);
  });
  it("rejects malformed custom run data as a safe protocol error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({
      data: { operation: "custom_run", rendered_markdown: "# incomplete" }, warnings: [], errors: []
    })));
    const result = await runCustom(snapshot());
    expect(result.data).toBeNull();
    expect(result.errors[0].category).toBe("invalid_backend_response");
  });

  it("freezes the exact metadata-only create request without generated outputs", () => {
    const result = buildProjectCreateRequest(
      "123e4567-e89b-42d3-a456-426614174000", snapshot(), previewData, runData
    );
    expect(result.error).toBeNull();
    expect(result.request).toEqual({
      capture_id: "123e4567-e89b-42d3-a456-426614174000", title: "Reviewed title",
      context: { target_market: "North America", platforms: [], genre: "Action" },
      competitor_display_label: "competitors.csv", feedback_display_label: "feedback.txt",
      feedback_kind: "feedback_txt",
      input_review_metadata: {
        competitor_input_kind: "CSV", feedback_input_kind: "TXT",
        competitor_record_count: 2, feedback_record_count: 3,
        required_competitor_columns_present: ["name", "genre"], required_competitor_columns_missing: [],
        competitor_source_type_status: "column_recognized_no_values",
        competitor_source_label_coverage: { present_count: 2, total_count: 2 },
        feedback_source_metadata_columns_present: [], feedback_source_metadata_status: "not_applicable_for_txt",
        feedback_source_label_coverage: { present_count: 3, total_count: 3 },
        supplied_project_context_fields: ["Target market", "Genre"], missing_project_context_fields: ["Platforms"]
      },
      run_metadata: {
        provider_mode: "offline", public_json_schema_version: "3c.3",
        safe_analysis_trace: runData.analysis_trace
      }
    });
    const serialized = JSON.stringify(result.request);
    expect(serialized).not.toContain("rendered_markdown");
    expect(serialized).not.toContain("json_export");
    expect(serialized).not.toContain("# report");
    expect(serialized).not.toContain("raw");
  });
  it.each([
    ["offline", "openai"],
    ["online", "mock"]
  ] as const)("rejects inconsistent %s/%s metadata with a safe contract error", (providerMode, provider) => {
    const inconsistentRun: CustomRunData = {
      ...runData,
      run_metadata: { ...runData.run_metadata, provider_mode: providerMode, provider },
      analysis_trace: { ...runData.analysis_trace, provider }
    };

    const result = buildProjectCreateRequest(
      "123e4567-e89b-42d3-a456-426614174000", snapshot(), previewData, inconsistentRun
    );

    expect(result.request).toBeNull();
    expect(result.error).toEqual({
      category: "invalid_backend_response",
      message: "The completed analysis returned inconsistent metadata and cannot be saved safely.",
      field: null
    });
  });
  it("accepts the existing online/OpenAI metadata combination", () => {
    const openaiRun: CustomRunData = {
      ...runData,
      run_metadata: { ...runData.run_metadata, provider_mode: "online", provider: "openai" },
      analysis_trace: { ...runData.analysis_trace, provider: "openai" }
    };

    const result = buildProjectCreateRequest(
      "123e4567-e89b-42d3-a456-426614174000", snapshot(), previewData, openaiRun
    );

    expect(result.error).toBeNull();
    expect(result.request?.run_metadata.provider_mode).toBe("online");
    expect(result.request?.run_metadata.safe_analysis_trace.provider).toBe("openai");
  });
  it("reduces browser File names to display-safe leaf labels", () => {
    const reviewed = snapshot();
    reviewed.competitors = new File(["PRIVATE"], "C:\\private\\competitors.csv", { type: "text/csv" });
    reviewed.feedback = new File(["PRIVATE"], "../private/feedback.txt", { type: "text/plain" });
    const result = buildProjectCreateRequest(
      "123e4567-e89b-42d3-a456-426614174000", reviewed, previewData, runData
    );
    expect(result.request?.competitor_display_label).toBe("competitors.csv");
    expect(result.request?.feedback_display_label).toBe("feedback.txt");
    expect(JSON.stringify(result.request)).not.toMatch(/PRIVATE|C:\\\\|\.\.\//);
  });
  it("posts JSON to the ninth operation and strictly guards its response", async () => {
    const result = buildProjectCreateRequest(
      "123e4567-e89b-42d3-a456-426614174000", snapshot(), previewData, runData
    );
    const capture = result.request;
    expect(result.error).toBeNull();
    expect(capture).not.toBeNull();
    const data = {
      operation: "project_create",
      project: { project_id: "project-new", title: "Reviewed title", created_at: "now", updated_at: "now", run_count: 1 },
      created: true, idempotent_replay: false, retention: "metadata_only"
    };
    const mock = vi.fn().mockResolvedValue(response({ data, warnings: [], errors: [] }));
    vi.stubGlobal("fetch", mock);
    await expect(createProjectMetadata(capture!)).resolves.toEqual({ data, warnings: [], errors: [] });
    expect(mock).toHaveBeenCalledWith("/api/projects", expect.objectContaining({ method: "POST" }));
    const init = mock.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
    expect(JSON.parse(String(init.body))).toEqual(capture);

    mock.mockResolvedValueOnce(response({ data: { ...data, generated_output: "unsafe" }, warnings: [], errors: [] }));
    const malformed = await createProjectMetadata(capture!);
    expect(malformed.data).toBeNull();
    expect(malformed.errors[0].category).toBe("invalid_backend_response");
  });

  it("preserves unknown backend business-error categories", async () => {
    const envelope = {
      data: null,
      warnings: [],
      errors: [{ category: "future_safe_category", message: "Safe message.", field: null }]
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(envelope)));

    await expect(runCustom(snapshot())).resolves.toEqual(envelope);
  });
});

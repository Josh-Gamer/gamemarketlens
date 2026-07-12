import { describe, expect, it, vi } from "vitest";
import { buildCustomFormData, previewCustom, runCustom } from "./api";
import type { CustomRequestSnapshot } from "./types";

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

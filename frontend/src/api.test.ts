import { describe, expect, it, vi } from "vitest";

import { fetchSteamNewsCandidates, getHealth, listExamples, runExample } from "./api";
import type { ApiEnvelope, ExamplesData, HealthData } from "./types";

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

describe("api client", () => {
  it("preserves data, warnings, and errors separation", async () => {
    const envelope: ApiEnvelope<ExamplesData> = {
      data: { examples: [] },
      warnings: [{ category: "notice", message: "safe warning" }],
      errors: []
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(envelope)));

    await expect(listExamples()).resolves.toEqual(envelope);
  });

  it("posts exact Steam AppIDs and rejects widened source-candidate data", async () => {
    const sourceData = {
      operation: "steam_news_candidate_fetch",
      source_contract: "steam_news_candidate_v1",
      requested_app_ids: [440],
      fetched_at_utc: "2026-07-26T18:00:00Z",
      app_results: [{ app_id: 440, candidate_count: 0, candidates: [] }],
      total_candidate_count: 0
    };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ data: sourceData, warnings: [], errors: [] }))
      .mockResolvedValueOnce(jsonResponse({
        data: { ...sourceData, hidden: "not allowed" },
        warnings: [],
        errors: []
      }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    await expect(fetchSteamNewsCandidates([440], controller.signal)).resolves.toEqual({
      data: sourceData,
      warnings: [],
      errors: []
    });
    const [path, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(path).toBe("/api/source-candidates/steam-news/fetch");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ app_ids: [440] }));
    expect(init.signal).toBe(controller.signal);
    await expect(fetchSteamNewsCandidates([440])).resolves.toEqual({
      data: null,
      warnings: [],
      errors: [{
        category: "invalid_backend_response",
        message: "The local backend returned an unreadable response.",
        field: null
      }]
    });
  });

  it("returns safe health errors when the backend is unavailable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("Traceback C:\\Users\\secret.env"))
    );

    const result = await getHealth();

    expect(result.data).toBeNull();
    expect(result.warnings).toEqual([]);
    expect(result.errors).toEqual([
      {
        category: "network_error",
        message:
          "The local backend is unavailable. Start the local backend and try again.",
        field: null
      }
    ]);
    expect(JSON.stringify(result)).not.toContain("C:\\Users");
    expect(JSON.stringify(result)).not.toContain("secret.env");
  });

  it("returns backend unknown-example envelopes without rewriting them", async () => {
    const envelope = {
      data: null,
      warnings: [],
      errors: [
        {
          category: "unknown_example_id",
          message:
            "Unknown example ID. Available example IDs: hades, trails-first-chapter.",
          field: "example_id"
        }
      ]
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope, 404));
    vi.stubGlobal("fetch", fetchMock);

    await expect(runExample("missing/example")).resolves.toEqual(envelope);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/examples/missing%2Fexample/run",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("returns safe errors for unreadable backend responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("not json", {
          headers: { "Content-Type": "text/plain" },
          status: 500
        })
      )
    );

    const result = await getHealth();
    const expected: ApiEnvelope<HealthData> = {
      data: null,
      warnings: [],
      errors: [
        {
          category: "invalid_backend_response",
          message: "The local backend returned an unreadable error response.",
          field: null
        }
      ]
    };

    expect(result).toEqual(expected);
  });

  it("rethrows a deliberate abort from fetch", async () => {
    const abort = new DOMException("cancelled", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(abort));

    await expect(getHealth()).rejects.toBe(abort);
  });

  it("rethrows a deliberate abort while consuming the response body", async () => {
    const abort = new DOMException("cancelled", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      json: vi.fn().mockRejectedValue(abort)
    }));

    await expect(getHealth()).rejects.toBe(abort);
  });
});

import { afterEach, describe, expect, it, vi } from "vitest";

import {
  listResearchReportExamples,
  runIgdbGameProfileResearchReport,
  runIgdbWikidataGameProfileResearchReport,
  runIgdbSteamStoreResearchReport,
  runWikidataGameProfileResearchReport,
  runResearchReportExample
} from "./api";
import {
  createAutomaticResearchReportRunData,
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  createSelectedWikidataResearchReportRunData,
  researchReportCatalogueData,
  selectedIgdbResearchObject,
  selectedIgdbWikidataResearchObject,
  selectedIgdbSteamResearchObject,
  selectedWikidataResearchObject
} from "./test/automaticResearchReportFixture";

function response(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

describe("automatic research-report API boundary", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("loads the strict checked-in catalogue", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) => Promise.resolve(response({
      data: researchReportCatalogueData,
      warnings: [],
      errors: []
    })));
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await listResearchReportExamples();

    expect(envelope.data).toEqual(researchReportCatalogueData);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/research-report-examples");
  });

  it("posts one example ID without a body and applies the complete guard", async () => {
    const controller = new AbortController();
    const run = createAutomaticResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) => Promise.resolve(response({ data: run, warnings: [], errors: [] })));
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await runResearchReportExample(
      "synthetic-foundation",
      controller.signal,
      researchReportCatalogueData.examples[0]
    );

    expect(envelope.data).toEqual(run);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-report-examples/synthetic-foundation/run");
    expect(init).toMatchObject({ method: "POST", signal: controller.signal });
    expect(init).not.toHaveProperty("body");
  });

  it("posts only the selected IGDB ID, title, and revision and applies the live guard", async () => {
    const controller = new AbortController();
    const run = createSelectedIgdbResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: run, warnings: [], errors: [] }))
    );
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await runIgdbGameProfileResearchReport(
      selectedIgdbResearchObject,
      controller.signal
    );

    expect(envelope.data).toEqual(run);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-reports/igdb-game-profile");
    expect(init).toMatchObject({
      method: "POST",
      signal: controller.signal,
      headers: expect.any(Headers)
    });
    expect(JSON.parse(String(init?.body))).toEqual({
      igdb_id: 1942,
      selected_title: "Synthetic Quest",
      research_object_revision: 7
    });
  });

  it("posts the exact six-field Wikidata selected-match binding", async () => {
    const controller = new AbortController();
    const run = createSelectedWikidataResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: run, warnings: [], errors: [] }))
    );
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await runWikidataGameProfileResearchReport(
      selectedWikidataResearchObject, controller.signal
    );

    expect(envelope.data).toEqual(run);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-reports/wikidata-game-profile");
    expect(JSON.parse(String(init?.body))).toEqual({
      wikidata_qid: "Q42",
      selected_title: "Synthetic Adventure",
      selected_match_id: "gim-0123456789ab",
      aggregation_revision: "agr-0123456789ab",
      selection_revision: 3,
      requested_language: "en"
    });
  });

  it("posts the exact seven-field combined binding with Wikidata before IGDB", async () => {
    const controller = new AbortController();
    const run = createSelectedIgdbWikidataResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: run, warnings: [], errors: [] }))
    );
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await runIgdbWikidataGameProfileResearchReport(
      selectedIgdbWikidataResearchObject, controller.signal
    );

    expect(envelope.data).toEqual(run);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-reports/igdb-wikidata-game-profile");
    const body = JSON.parse(String(init?.body));
    expect(Object.keys(body)).toEqual([
      "selected_match_id", "selected_title", "match_classification",
      "aggregation_revision", "selection_revision", "member_source_references",
      "requested_language"
    ]);
    expect(body).toEqual({
      selected_match_id: "gim-ce910eef4171",
      selected_title: "Synthetic Lantern",
      match_classification: "strong_match",
      aggregation_revision: "agr-cc47f7c25ddb",
      selection_revision: 1,
      member_source_references: [
        {
          provider: "wikidata",
          record_id: "pir-66634e9aea43",
          provider_record_id: "Q101",
          selected_record_title: "Synthetic Lantern"
        },
        {
          provider: "igdb",
          record_id: "pir-a1bfa815b160",
          provider_record_id: 101,
          selected_record_title: "Synthetic Lantern"
        }
      ],
      requested_language: "en-US"
    });
  });

  it("posts only the exact composite five-field binding and applies the limited-report guard", async () => {
    const controller = new AbortController();
    const run = createSelectedIgdbSteamResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: run, warnings: [], errors: [] }))
    );
    vi.stubGlobal("fetch", fetchMock);

    const envelope = await runIgdbSteamStoreResearchReport(
      selectedIgdbSteamResearchObject,
      controller.signal
    );

    expect(envelope.data).toEqual(run);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-reports/igdb-steam-store-profile");
    expect(init).toMatchObject({
      method: "POST",
      signal: controller.signal,
      headers: expect.any(Headers)
    });
    expect(JSON.parse(String(init?.body))).toEqual({
      igdb_id: 1942,
      selected_title: "Synthetic Quest",
      steam_app_id: 1145360,
      steam_expected_title: "Synthetic Quest",
      research_object_revision: 9
    });
    expect(Object.keys(JSON.parse(String(init?.body)))).toEqual([
      "igdb_id",
      "selected_title",
      "steam_app_id",
      "steam_expected_title",
      "research_object_revision"
    ]);
  });
  it("fails closed on malformed catalogue and run data", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({
        data: { ...researchReportCatalogueData, extra: true }, warnings: [], errors: []
      }))
      .mockResolvedValueOnce(response({
        data: { ...createAutomaticResearchReportRunData(), extra: true }, warnings: [], errors: []
      }));
    vi.stubGlobal("fetch", fetchMock);

    const catalogue = await listResearchReportExamples();
    const run = await runResearchReportExample("synthetic-foundation");

    expect(catalogue.data).toBeNull();
    expect(catalogue.errors[0].category).toBe("invalid_backend_response");
    expect(run.data).toBeNull();
    expect(run.errors[0].category).toBe("invalid_backend_response");
  });
});

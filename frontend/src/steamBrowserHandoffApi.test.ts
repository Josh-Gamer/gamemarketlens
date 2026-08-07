import { afterEach, describe, expect, it, vi } from "vitest";

import {
  beginSteamBrowserPageHandoff,
  cancelSteamBrowserPageHandoff,
  submitSteamBrowserPageHandoff
} from "./api";
import {
  createSelectedIgdbSteamBrowserResearchReportRunData,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

const pairing = {
  pairingId: "A".repeat(22),
  pairingToken: "B".repeat(43),
  bridgeNonce: "C".repeat(22)
};

function response(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

function pairingData() {
  return {
    operation: "research_report_igdb_steam_store_browser_page_pairing",
    pairing_id: pairing.pairingId,
    pairing_token: pairing.pairingToken,
    bridge_nonce: pairing.bridgeNonce,
    expires_at: "2030-01-01T00:10:00Z",
    capture_protocol: "steam_store_browser_parser_capsule_v1",
    research_object: {
      igdb_id: 1942,
      selected_title: "Synthetic Quest",
      steam_app_id: 1145360,
      steam_expected_title: "Synthetic Quest",
      research_object_revision: 9
    }
  };
}

describe("Steam browser handoff API client", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("uses the sole user-page path and exact ordered begin body", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: pairingData(), warnings: [], errors: [] })));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    const envelope = await beginSteamBrowserPageHandoff(
      selectedIgdbSteamResearchObject,
      controller.signal
    );

    expect(envelope.data).toEqual(pairingData());
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/research-reports/igdb-steam-store-profile/user-page");
    expect(init).toMatchObject({ method: "POST", signal: controller.signal });
    expect((init?.headers as Headers).get("Accept")).toBe("application/json");
    const body = JSON.parse(String(init?.body));
    expect(Object.keys(body)).toEqual([
      "handoff_stage", "igdb_id", "selected_title", "steam_app_id",
      "steam_expected_title", "research_object_revision"
    ]);
    expect(body).toEqual({
      handoff_stage: "begin",
      igdb_id: 1942,
      selected_title: "Synthetic Quest",
      steam_app_id: 1145360,
      steam_expected_title: "Synthetic Quest",
      research_object_revision: 9
    });
  });

  it("constructs the exact submit body and accepts only the browser result", async () => {
    const run = createSelectedIgdbSteamBrowserResearchReportRunData();
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: run, warnings: [], errors: [] })));
    vi.stubGlobal("fetch", fetchMock);

    expect((await submitSteamBrowserPageHandoff(
      selectedIgdbSteamResearchObject,
      pairing,
      {
        pageUrl: "https://store.steampowered.com/app/1145360/synthetic-quest/",
        pageHtml: "<html lang=\"english\"></html>"
      }
    )).data).toEqual(run);

    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(Object.keys(body)).toEqual([
      "handoff_stage", "igdb_id", "selected_title", "steam_app_id",
      "steam_expected_title", "research_object_revision", "pairing_id",
      "pairing_token", "bridge_nonce", "capture_method", "capture_protocol",
      "page_url", "page_html"
    ]);
    expect(body.capture_method).toBe("webextension_active_tab");
    expect(body.capture_protocol).toBe("steam_store_browser_parser_capsule_v1");
    expect(body.pairing_token).toBe(pairing.pairingToken);
  });

  it("constructs exact cancel data and preserves safe HTTP 409 error envelopes", async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(response({ data: null, warnings: [], errors: [] })))
      .mockResolvedValueOnce(response({ data: {
        operation: "research_report_igdb_steam_store_browser_page_pairing_cancel",
        pairing_id: pairing.pairingId,
        cancelled: true,
        cancel_reason: "user_cancelled"
      }, warnings: [], errors: [] }))
      .mockResolvedValueOnce(response({
        data: null,
        warnings: [],
        errors: [{
          category: "source_age_assurance_unsupported",
          message: "Account- or payment-linked age assurance is unsupported.",
          field: null
        }]
      }, 409));
    vi.stubGlobal("fetch", fetchMock);

    const cancelled = await cancelSteamBrowserPageHandoff(
      selectedIgdbSteamResearchObject,
      pairing,
      "user_cancelled"
    );
    expect(cancelled.data?.cancelled).toBe(true);
    const firstBody = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(Object.keys(firstBody)).toEqual([
      "handoff_stage", "igdb_id", "selected_title", "steam_app_id",
      "steam_expected_title", "research_object_revision", "pairing_id",
      "pairing_token", "bridge_nonce", "cancel_reason"
    ]);

    const unsupported = await cancelSteamBrowserPageHandoff(
      selectedIgdbSteamResearchObject,
      pairing,
      "source_age_assurance_unsupported"
    );
    expect(unsupported.data).toBeNull();
    expect(unsupported.errors[0].category).toBe("source_age_assurance_unsupported");
  });
});
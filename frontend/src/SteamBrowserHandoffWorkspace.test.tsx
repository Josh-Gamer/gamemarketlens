import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import {
  createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

const {
  beginMock,
  cancelMock,
  directMock,
  submitMock
} = vi.hoisted(() => ({
  beginMock: vi.fn(),
  cancelMock: vi.fn(),
  directMock: vi.fn(),
  submitMock: vi.fn()
}));

vi.mock("./api", () => ({
  beginSteamBrowserPageHandoff: beginMock,
  cancelSteamBrowserPageHandoff: cancelMock,
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  listResearchReportExamples: vi.fn(),
  runIgdbGameProfileResearchReport: vi.fn(),
  runIgdbSteamStoreResearchReport: directMock,
  runResearchReportExample: vi.fn(),
  submitSteamBrowserPageHandoff: submitMock
}));

import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";

function envelope<T>(data: T): ApiEnvelope<T> {
  return { data, warnings: [], errors: [] };
}

const ageGate: ApiEnvelope<never> = {
  data: null,
  warnings: [],
  errors: [{
    category: "source_age_gate_required",
    message: "Steam requires user-completed age verification in a normal browser. No redirect was followed and no challenge was automated.",
    field: null
  }]
};

const pairingData = {
  operation: "research_report_igdb_steam_store_browser_page_pairing" as const,
  pairing_id: "A".repeat(22),
  pairing_token: "B".repeat(43),
  bridge_nonce: "C".repeat(22),
  expires_at: new Date(Date.now() + 600_000).toISOString(),
  capture_protocol: "steam_store_browser_parser_capsule_v1" as const,
  research_object: {
    igdb_id: 1942,
    selected_title: "Synthetic Quest",
    steam_app_id: 1145360,
    steam_expected_title: "Synthetic Quest",
    research_object_revision: 9
  }
};

function renderWorkspace() {
  return render(<AutomaticResearchReportWorkspace
    active
    selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
    selectedResearchObject={selectedIgdbResearchObject}
    surface="selected"
  />);
}

async function expectHandoffHeadingFocused() {
  const heading = await screen.findByRole("heading", {
    name: "Complete Steam access in your browser"
  });
  await waitFor(() => expect(heading).toHaveFocus());
  return heading;
}

async function prepareBrowserHandoff() {
  fireEvent.click(screen.getByRole("button", { name: "Prepare browser handoff" }));
  await screen.findByText(/Extension not yet confirmed/);
  await waitFor(() => {
    expect(beginMock).toHaveBeenCalledTimes(1);
    expect(document.getElementById("gmi-steam-page-handoff-marker")).not.toBeNull();
  });
  await expectHandoffHeadingFocused();
}

async function reachWaitingState() {
  directMock.mockResolvedValueOnce(ageGate);
  renderWorkspace();
  fireEvent.click(screen.getByRole("button", { name: "Generate limited report" }));
  await expectHandoffHeadingFocused();
  expect(beginMock).not.toHaveBeenCalled();
  await prepareBrowserHandoff();
}

beforeEach(() => {
  beginMock.mockReset().mockResolvedValue(envelope(pairingData));
  cancelMock.mockReset().mockResolvedValue(envelope({
    operation: "research_report_igdb_steam_store_browser_page_pairing_cancel",
    pairing_id: pairingData.pairing_id,
    cancelled: true,
    cancel_reason: "user_cancelled"
  }));
  directMock.mockReset();
  submitMock.mockReset();
  vi.restoreAllMocks();
});

describe("Automatic report Steam browser handoff lifecycle", () => {
  it("preserves a prior result, begins only explicitly, and keeps the token out of the DOM", async () => {
    directMock
      .mockResolvedValueOnce(envelope(createSelectedIgdbSteamResearchReportRunData()))
      .mockResolvedValueOnce(ageGate);
    renderWorkspace();
    const generate = screen.getByRole("button", { name: "Generate limited report" });
    fireEvent.click(generate);
    expect(await screen.findByRole("region", { name: /Limited multi-source research report result/ })).toBeInTheDocument();

    fireEvent.click(generate);
    await expectHandoffHeadingFocused();
    expect(screen.getByRole("region", { name: /Limited multi-source research report result/ })).toBeInTheDocument();
    expect(beginMock).not.toHaveBeenCalled();

    await prepareBrowserHandoff();
    const marker = document.getElementById("gmi-steam-page-handoff-marker");
    expect(marker).not.toBeNull();
    expect(marker?.dataset).toMatchObject({
      pairingId: pairingData.pairing_id,
      bridgeNonce: pairingData.bridge_nonce,
      steamAppId: "1145360",
      researchObjectRevision: "9"
    });
    expect(marker?.outerHTML).not.toContain(pairingData.pairing_token);
    expect(document.body.textContent).not.toContain(pairingData.pairing_token);
  }, 10_000);

  it("opens only the exact Steam URL, accepts one same-window message, and publishes provenance", async () => {
    const openMock = vi.spyOn(window, "open").mockReturnValue(null);
    const browserRun = createSelectedIgdbSteamBrowserResearchReportRunData();
    submitMock.mockResolvedValue(envelope(browserRun));
    await reachWaitingState();

    fireEvent.click(screen.getByRole("button", { name: "Open Steam page for manual verification" }));
    expect(openMock).toHaveBeenCalledWith(
      "https://store.steampowered.com/app/1145360/",
      "_blank",
      "noopener,noreferrer"
    );

    const raw = "<html lang=\"english\"><div class=\"apphub_AppName\">Synthetic Quest</div></html>";
    const message = {
      type: "gmi.steam-page-handoff.capture.v1",
      handoff_protocol: "gmi_steam_page_handoff_v1",
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      pairing_id: pairingData.pairing_id,
      bridge_nonce: pairingData.bridge_nonce,
      steam_app_id: 1145360,
      research_object_revision: 9,
      page_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
      page_html: raw
    };
    window.dispatchEvent(new MessageEvent("message", {
      data: message,
      origin: window.location.origin,
      source: window
    }));

    await screen.findByRole("heading", { name: "Browser-assisted source handoff" });
    expect(submitMock).toHaveBeenCalledTimes(1);
    expect(submitMock.mock.calls[0][1]).toEqual({
      pairingId: pairingData.pairing_id,
      pairingToken: pairingData.pairing_token,
      bridgeNonce: pairingData.bridge_nonce
    });
    expect(submitMock.mock.calls[0][2]).toEqual({
      pageUrl: message.page_url,
      pageHtml: raw
    });
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(document.body.textContent).not.toContain(raw);
    expect(document.body.textContent).not.toContain(pairingData.pairing_token);
    expect(screen.getByText(/backend did not fetch the accepted page/)).toBeInTheDocument();
    expect(screen.getByRole("heading", {
      name: "Limited multi-source browser-assisted research report"
    })).toBeInTheDocument();
    expect(screen.queryByText(/No second source, fallback/)).not.toBeInTheDocument();
  });

  it("ignores wrong messages and cancels only through an explicit user action", async () => {
    await reachWaitingState();
    window.dispatchEvent(new MessageEvent("message", {
      data: {
        type: "gmi.steam-page-handoff.capture.v1",
        handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        pairing_id: pairingData.pairing_id,
        bridge_nonce: "D".repeat(22),
        steam_app_id: 1145360,
        research_object_revision: 9,
        page_url: "https://store.steampowered.com/app/1145360/",
        page_html: "<html></html>"
      },
      origin: window.location.origin,
      source: window
    }));
    expect(submitMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cancel browser handoff" }));
    await waitFor(() => expect(cancelMock).toHaveBeenCalledTimes(1));
    expect(cancelMock.mock.calls[0][2]).toBe("user_cancelled");
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(await screen.findByText(/browser handoff was cancelled/i)).toBeInTheDocument();
    await expectHandoffHeadingFocused();
  });
});

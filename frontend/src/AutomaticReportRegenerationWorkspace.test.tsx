import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AutomaticReportRegenerationWorkspace } from
  "./AutomaticReportRegenerationWorkspace";
import type { AutomaticReportHistoryReadData } from "./automaticReportHistory";
import {
  createIgdbHistoryReadData,
  createPlayerFeedbackBrowserHistoryReadData,
  createSteamBrowserHistoryReadData
} from "./test/automaticReportHistoryFixture";
import {
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData
} from "./test/automaticResearchReportFixture";

const INTENT_ID = "A".repeat(43);
const PAIRING_ID = "B".repeat(22);
const PAIRING_TOKEN = "C".repeat(43);
const BRIDGE_NONCE = "D".repeat(22);

function envelope(data: unknown, errors: unknown[] = []): Response {
  return new Response(JSON.stringify({ data, warnings: [], errors }), {
    headers: { "Content-Type": "application/json" },
    status: errors.length ? 409 : 200
  });
}

function intent(parent: AutomaticReportHistoryReadData) {
  return {
    operation: "research_report_regeneration_intent_create",
    regeneration_intent_id: INTENT_ID,
    parent_report_id: parent.history.report_id,
    generation_operation: parent.history.generation_operation,
    report_family: parent.history.report_family,
    execution_kind: parent.regeneration_eligibility.execution_kind,
    expires_at: new Date(Date.now() + 600_000).toISOString(),
    research_object: parent.history.research_object
  };
}

function installScroll(): void {
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn()
  });
}

afterEach(() => {
  vi.useRealTimers();
});

describe("AutomaticReportRegenerationWorkspace", () => {
  it("cancels confirmation with zero requests and restores focus", async () => {
    installScroll();
    const parent = createIgdbHistoryReadData();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<AutomaticReportRegenerationWorkspace
      parent={parent}
      selectedParentId={parent.history.report_id}
    />);

    const opener = screen.getByRole("button", { name: "Regenerate same scope" });
    fireEvent.click(opener);
    const dialog = screen.getByRole("dialog", { name: "Regenerate this exact scope?" });
    expect(dialog).toHaveTextContent("single-use intent");
    expect(dialog).toHaveTextContent("Every source in the exact saved scope will be reacquired");
    expect(dialog).toHaveTextContent("possible provider cost");
    expect(dialog).toHaveTextContent("saved parent remains immutable");
    expect(dialog).toHaveTextContent("scope cannot be edited");
    expect(dialog).toHaveTextContent("new child with a new report ID");
    expect(dialog).toHaveTextContent("history saving fails");
    expect(dialog).toHaveTextContent("brand-new WebExtension handoff");
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(opener).toHaveFocus());
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("runs one single-use direct intent and keeps the result until selection changes", async () => {
    installScroll();
    const parent = createIgdbHistoryReadData();
    const regenerated = createSelectedIgdbResearchReportRunData();
    const initialUrl = window.location.href;
    const initialHistoryLength = window.history.length;
    const fetchMock = vi.fn((pathInput: RequestInfo | URL) => Promise.resolve(
      String(pathInput).endsWith("/regeneration-intents")
        ? envelope(intent(parent))
        : envelope(regenerated)
    ));
    vi.stubGlobal("fetch", fetchMock);
    const view = render(<AutomaticReportRegenerationWorkspace
      parent={parent}
      selectedParentId={parent.history.report_id}
    />);

    const opener = screen.getByRole("button", { name: "Regenerate same scope" });
    fireEvent.click(opener);
    const confirm = screen.getByRole("button", { name: "Confirm regeneration" });
    fireEvent.click(confirm);
    fireEvent.click(confirm);
    expect(await screen.findByText("Same-scope regeneration completed."))
      .toBeInTheDocument();
    const resultHeading = await screen.findByRole("heading", {
      name: `${regenerated.json_export.research_object.title} — Current generated result`
    });
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual([
      `/api/research-reports/history/${parent.history.report_id}/regeneration-intents`,
      "/api/research-reports/regeneration-intents/run"
    ]);
    expect(document.body).not.toHaveTextContent(INTENT_ID);
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
    expect(window.location.href).toBe(initialUrl);
    expect(window.history.length).toBe(initialHistoryLength);
    expect(screen.getByRole("region", {
      name: "Regenerate the same scope"
    })).toHaveAttribute("aria-busy", "false");

    view.rerender(<AutomaticReportRegenerationWorkspace
      parent={null}
      selectedParentId={null}
    />);
    expect(screen.getByRole("heading", {
      name: `${regenerated.json_export.research_object.title} — Current generated result`
    })).toBeInTheDocument();
    view.rerender(<AutomaticReportRegenerationWorkspace
      parent={createSteamBrowserHistoryReadData()}
      selectedParentId="report-999999999999"
    />);
    expect(screen.queryByRole("heading", {
      name: `${regenerated.json_export.research_object.title} — Current generated result`
    })).not.toBeInTheDocument();
  });

  it("preserves the current result when a later direct attempt fails", async () => {
    installScroll();
    const parent = createIgdbHistoryReadData();
    const regenerated = createSelectedIgdbResearchReportRunData();
    let directRunCount = 0;
    const fetchMock = vi.fn((pathInput: RequestInfo | URL) => {
      const path = String(pathInput);
      if (path.endsWith("/regeneration-intents")) {
        return Promise.resolve(envelope(intent(parent)));
      }
      directRunCount += 1;
      return Promise.resolve(directRunCount === 1
        ? envelope(regenerated)
        : envelope(null, [{
          category: "provider_call_failed",
          message: "Synthetic retry failure.",
          field: null
        }]));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<AutomaticReportRegenerationWorkspace
      parent={parent}
      selectedParentId={parent.history.report_id}
    />);

    const opener = screen.getByRole("button", { name: "Regenerate same scope" });
    fireEvent.click(opener);
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText("Same-scope regeneration completed."))
      .toBeInTheDocument();

    fireEvent.click(opener);
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText(/failed safely/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog", {
      name: "Regenerate this exact scope?"
    })).not.toBeInTheDocument());
    expect(screen.getByRole("heading", {
      name: `${regenerated.json_export.research_object.title} — Current generated result`
    })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(4);
  });

  it("uses a new isolated browser pairing and submits no regeneration intent in the capture", async () => {
    installScroll();
    const parent = createSteamBrowserHistoryReadData();
    const regenerated = createSelectedIgdbSteamBrowserResearchReportRunData();
    const source = regenerated.research_sources;
    const pairing = {
      operation: "research_report_regeneration_igdb_steam_store_browser_page_pairing",
      pairing_id: PAIRING_ID,
      pairing_token: PAIRING_TOKEN,
      bridge_nonce: BRIDGE_NONCE,
      expires_at: new Date(Date.now() + 600_000).toISOString(),
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      research_object: {
        igdb_id: source.igdb_game_profile.source_game_id,
        selected_title: source.igdb_game_profile.title,
        steam_app_id: source.steam_store_product_page.steam_app_id,
        steam_expected_title: source.steam_store_product_page.title,
        research_object_revision: regenerated.json_export.research_object.revision
      }
    };
    const requestBodies: Record<string, unknown>[] = [];
    const fetchMock = vi.fn((pathInput: RequestInfo | URL, init?: RequestInit) => {
      if (typeof init?.body === "string") {
        requestBodies.push(JSON.parse(init.body) as Record<string, unknown>);
      }
      const path = String(pathInput);
      if (path.endsWith("/regeneration-intents")) {
        return Promise.resolve(envelope(intent(parent)));
      }
      if (requestBodies.at(-1)?.handoff_stage === "begin") {
        return Promise.resolve(envelope(pairing));
      }
      return Promise.resolve(envelope(regenerated));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<AutomaticReportRegenerationWorkspace
      parent={parent}
      selectedParentId={parent.history.report_id}
    />);

    fireEvent.click(screen.getByRole("button", { name: "Regenerate same scope" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText(/Waiting for the WebExtension/)).toBeInTheDocument();
    const marker = document.getElementById("gmi-steam-page-handoff-marker");
    expect(marker).toHaveAttribute("data-pairing-id", PAIRING_ID);
    expect(marker).not.toHaveAttribute("data-pairing-token");
    expect(document.body).not.toHaveTextContent(PAIRING_TOKEN);
    expect(document.body).not.toHaveTextContent(INTENT_ID);

    window.dispatchEvent(new MessageEvent("message", {
      data: {
        type: "gmi.steam-page-handoff.capture.v1",
        handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        pairing_id: PAIRING_ID,
        bridge_nonce: BRIDGE_NONCE,
        steam_app_id: pairing.research_object.steam_app_id,
        research_object_revision: pairing.research_object.research_object_revision,
        page_url: `https://store.steampowered.com/app/${pairing.research_object.steam_app_id}/`,
        page_html: "<html lang=\"en\"><title>synthetic</title></html>"
      },
      origin: window.location.origin,
      source: window
    }));

    expect(await screen.findByText("Same-scope regeneration completed."))
      .toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(requestBodies[0]).toEqual({
      handoff_stage: "begin",
      regeneration_intent_id: INTENT_ID
    });
    expect(requestBodies[1]).toMatchObject({
      handoff_stage: "submit",
      pairing_id: PAIRING_ID,
      pairing_token: PAIRING_TOKEN
    });
    expect(requestBodies[1]).not.toHaveProperty("regeneration_intent_id");
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
  });

  it("uses the player-feedback browser route, cancels once, and expires a fresh pairing", async () => {
    const parent = createPlayerFeedbackBrowserHistoryReadData();
    const regenerated = createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData();
    const source = regenerated.research_sources;
    const pairing = {
      operation: "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing",
      pairing_id: PAIRING_ID,
      pairing_token: PAIRING_TOKEN,
      bridge_nonce: BRIDGE_NONCE,
      expires_at: new Date(Date.now() + 600_000).toISOString(),
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      research_object: {
        igdb_id: source.igdb_game_profile.source_game_id,
        selected_title: source.igdb_game_profile.title,
        steam_app_id: source.steam_store_product_page.steam_app_id,
        steam_expected_title: source.steam_store_product_page.title,
        research_object_revision: regenerated.json_export.research_object.revision
      }
    };
    const requestPaths: string[] = [];
    const requestBodies: Record<string, unknown>[] = [];
    let beginCount = 0;
    const fetchMock = vi.fn((pathInput: RequestInfo | URL, init?: RequestInit) => {
      const path = String(pathInput);
      requestPaths.push(path);
      const body = typeof init?.body === "string"
        ? JSON.parse(init.body) as Record<string, unknown>
        : null;
      if (body) requestBodies.push(body);
      if (path.endsWith("/regeneration-intents")) {
        return Promise.resolve(envelope(intent(parent)));
      }
      if (body?.handoff_stage === "begin") {
        beginCount += 1;
        return Promise.resolve(envelope(beginCount === 1 ? pairing : {
          ...pairing,
          pairing_id: "E".repeat(22),
          bridge_nonce: "F".repeat(22),
          expires_at: new Date(Date.now() + 80).toISOString()
        }));
      }
      return Promise.resolve(envelope({
        operation: "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing_cancel",
        pairing_id: PAIRING_ID,
        cancelled: true,
        cancel_reason: "user_cancelled"
      }));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<AutomaticReportRegenerationWorkspace
      parent={parent}
      selectedParentId={parent.history.report_id}
    />);

    const opener = screen.getByRole("button", { name: "Regenerate same scope" });
    fireEvent.click(opener);
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText(/Waiting for the WebExtension/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog", {
      name: "Regenerate this exact scope?"
    })).not.toBeInTheDocument());
    expect(screen.getByRole("region", {
      name: "Regenerate the same scope"
    })).toHaveAttribute("aria-busy", "true");
    fireEvent.click(screen.getByRole("button", { name: "Cancel browser handoff" }));
    expect(await screen.findByText(/browser-assisted regeneration was cancelled/))
      .toBeInTheDocument();
    expect(requestPaths.slice(1, 3)).toEqual([
      "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
      "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page"
    ]);
    expect(requestBodies[0]).toEqual({
      handoff_stage: "begin",
      regeneration_intent_id: INTENT_ID
    });
    expect(requestBodies[1]).toMatchObject({
      handoff_stage: "cancel",
      pairing_id: PAIRING_ID,
      pairing_token: PAIRING_TOKEN,
      cancel_reason: "user_cancelled"
    });

    fireEvent.click(opener);
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText(/Waiting for the WebExtension/)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog", {
      name: "Regenerate this exact scope?"
    })).not.toBeInTheDocument());
    expect(await screen.findByText(/pairing expired/, {}, { timeout: 2_000 }))
      .toBeInTheDocument();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(screen.getByRole("region", {
      name: "Regenerate the same scope"
    })).toHaveAttribute("aria-busy", "false");
  });

  it("renders legacy and cleanup-pending parents proactively without creating an intent", () => {
    const legacy = createIgdbHistoryReadData();
    legacy.regeneration_eligibility = {
      status: "legacy_unavailable",
      execution_kind: null
    };
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const view = render(<AutomaticReportRegenerationWorkspace
      parent={legacy}
      selectedParentId={legacy.history.report_id}
    />);
    expect(screen.getByText(/legacy saved report has no metadata-v2/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Regenerate same scope" }))
      .not.toBeInTheDocument();

    const cleanup = createIgdbHistoryReadData();
    cleanup.cleanup_pending = true;
    cleanup.regeneration_eligibility = {
      status: "cleanup_pending",
      execution_kind: null
    };
    view.rerender(<AutomaticReportRegenerationWorkspace
      parent={cleanup}
      selectedParentId={cleanup.history.report_id}
    />);
    expect(screen.getByText(/History cleanup is pending/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

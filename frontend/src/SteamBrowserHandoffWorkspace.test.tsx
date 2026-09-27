import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import {
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

const {
  beginMock,
  cancelMock,
  directMock,
  playerBeginMock,
  playerCancelMock,
  playerDirectMock,
  playerSubmitMock,
  submitMock
} = vi.hoisted(() => ({
  beginMock: vi.fn(),
  cancelMock: vi.fn(),
  directMock: vi.fn(),
  playerBeginMock: vi.fn(),
  playerCancelMock: vi.fn(),
  playerDirectMock: vi.fn(),
  playerSubmitMock: vi.fn(),
  submitMock: vi.fn()
}));

vi.mock("./api", () => ({
  beginSteamBrowserPageHandoff: beginMock,
  beginSteamPlayerFeedbackBrowserPageHandoff: playerBeginMock,
  cancelSteamBrowserPageHandoff: cancelMock,
  cancelSteamPlayerFeedbackBrowserPageHandoff: playerCancelMock,
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  listResearchReportExamples: vi.fn(),
  runIgdbGameProfileResearchReport: vi.fn(),
  runIgdbSteamPlayerFeedbackResearchReport: playerDirectMock,
  runIgdbSteamStoreResearchReport: directMock,
  runResearchReportExample: vi.fn(),
  submitSteamBrowserPageHandoff: submitMock,
  submitSteamPlayerFeedbackBrowserPageHandoff: playerSubmitMock
}));

import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";

function envelope<T>(data: T): ApiEnvelope<T> {
  return { data, warnings: [], errors: [] };
}

function failure<T>(message: string): ApiEnvelope<T> {
  return {
    data: null,
    warnings: [],
    errors: [{ category: "provider_execution", field: null, message }]
  };
}

function categorizedFailure<T>(
  category: ApiEnvelope<unknown>["errors"][number]["category"],
  message: string,
  field: string | null = null
): ApiEnvelope<T> {
  return { data: null, warnings: [], errors: [{ category, field, message }] };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

const scrollIntoViewMock = vi.fn();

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

const playerPairingData = {
  ...pairingData,
  operation:
    "research_report_igdb_steam_store_player_feedback_browser_page_pairing" as const,
  pairing_id: "D".repeat(22),
  pairing_token: "E".repeat(43),
  bridge_nonce: "F".repeat(22)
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
  const callsBeforePrepare = playerBeginMock.mock.calls.length;
  fireEvent.click(screen.getByRole("button", { name: "Prepare browser handoff" }));
  await screen.findByText(/Extension not yet confirmed/);
  await waitFor(() => {
    expect(playerBeginMock).toHaveBeenCalledTimes(callsBeforePrepare + 1);
    expect(document.getElementById("gmi-steam-page-handoff-marker")).not.toBeNull();
  });
  await expectHandoffHeadingFocused();
}

async function reachWaitingState() {
  playerDirectMock.mockResolvedValueOnce(ageGate);
  renderWorkspace();
  fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
  await expectHandoffHeadingFocused();
  expect(directMock).not.toHaveBeenCalled();
  expect(beginMock).not.toHaveBeenCalled();
  await prepareBrowserHandoff();
}

function dispatchPlayerCapture(pageHtml = "<html><div>synthetic capsule</div></html>") {
  window.dispatchEvent(new MessageEvent("message", {
    data: {
      type: "gmi.steam-page-handoff.capture.v1",
      handoff_protocol: "gmi_steam_page_handoff_v1",
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      pairing_id: playerPairingData.pairing_id,
      bridge_nonce: playerPairingData.bridge_nonce,
      steam_app_id: 1145360,
      research_object_revision: 9,
      page_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
      page_html: pageHtml
    },
    origin: window.location.origin,
    source: window
  }));
}

beforeEach(() => {
  vi.restoreAllMocks();
  beginMock.mockReset().mockResolvedValue(envelope(pairingData));
  cancelMock.mockReset().mockResolvedValue(envelope({
    operation: "research_report_igdb_steam_store_browser_page_pairing_cancel",
    pairing_id: pairingData.pairing_id,
    cancelled: true,
    cancel_reason: "user_cancelled"
  }));
  directMock.mockReset();
  playerBeginMock.mockReset().mockResolvedValue(envelope(playerPairingData));
  playerCancelMock.mockReset().mockResolvedValue(envelope({
    operation:
      "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel",
    pairing_id: playerPairingData.pairing_id,
    cancelled: true,
    cancel_reason: "user_cancelled"
  }));
  playerDirectMock.mockReset();
  playerSubmitMock.mockReset();
  submitMock.mockReset();
  scrollIntoViewMock.mockReset();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: scrollIntoViewMock
  });
});

describe("Automatic report Steam browser handoff lifecycle", () => {
  it("keeps the player-feedback age-gate pairing capability isolated", async () => {
    playerDirectMock.mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockResolvedValueOnce(envelope(
      createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData()
    ));
    renderWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await expectHandoffHeadingFocused();
    expect(screen.getByText(ageGate.errors[0].message)).toBeInTheDocument();
    expect(directMock).not.toHaveBeenCalled();
    expect(beginMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Prepare browser handoff" }));
    await screen.findByText(/Extension not yet confirmed/);
    await waitFor(() => expect(playerBeginMock).toHaveBeenCalledTimes(1));
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    expect(beginMock).not.toHaveBeenCalled();
    const marker = document.getElementById("gmi-steam-page-handoff-marker");
    expect(marker?.dataset.pairingId).toBe(playerPairingData.pairing_id);
    expect(marker?.outerHTML).not.toContain(playerPairingData.pairing_token);

    dispatchPlayerCapture();
    const reportTitle = "Synthetic Quest — Limited bilingual player-feedback research report";
    const reportHeading = await screen.findByText(reportTitle, { selector: "h2" });
    expect(reportHeading).toBeVisible();
    expect(reportHeading).toHaveAccessibleName(reportTitle);
    const resultHeading = document.getElementById("automatic-report-workspace-result-heading");
    expect(resultHeading).not.toBeNull();
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(playerSubmitMock).toHaveBeenCalledTimes(1);
    expect(submitMock).not.toHaveBeenCalled();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(screen.getByText("Completed")).toBeInTheDocument();
    expect(screen.getByText("The browser-assisted current-response report completed."))
      .toBeInTheDocument();
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    const result = screen.getByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    });
    expect(within(result).getByRole("tab", { name: "Report" }))
      .toHaveAttribute("aria-selected", "true");
  });

  it("preserves a prior result, begins only explicitly, and keeps the token out of the DOM", async () => {
    playerDirectMock
      .mockResolvedValueOnce(envelope(
        createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()
      ))
      .mockResolvedValueOnce(ageGate);
    renderWorkspace();
    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);
    expect(await screen.findByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    })).toBeInTheDocument();

    fireEvent.click(generate);
    await expectHandoffHeadingFocused();
    expect(screen.getByText(ageGate.errors[0].message)).toBeInTheDocument();
    expect(screen.getByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    })).toBeInTheDocument();
    expect(directMock).not.toHaveBeenCalled();
    expect(beginMock).not.toHaveBeenCalled();

    await prepareBrowserHandoff();
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    const marker = document.getElementById("gmi-steam-page-handoff-marker");
    expect(marker).not.toBeNull();
    expect(marker?.dataset).toMatchObject({
      pairingId: playerPairingData.pairing_id,
      bridgeNonce: playerPairingData.bridge_nonce,
      steamAppId: "1145360",
      researchObjectRevision: "9"
    });
    expect(marker?.outerHTML).not.toContain(playerPairingData.pairing_token);
    expect(document.body.textContent).not.toContain(playerPairingData.pairing_token);
  }, 10_000);

  it("supersedes only the direct age-gate envelope when valid Prepare begins", async () => {
    playerDirectMock.mockResolvedValueOnce(ageGate);
    playerBeginMock.mockResolvedValueOnce(failure("The browser handoff could not be prepared safely."));
    renderWorkspace();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await expectHandoffHeadingFocused();
    expect(screen.getByText(ageGate.errors[0].message)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Prepare browser handoff" }));
    expect(await screen.findByText("The browser handoff could not be prepared safely."))
      .toBeInTheDocument();
    expect(screen.getByText("Handoff failed")).toBeInTheDocument();
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    expect(playerBeginMock).toHaveBeenCalledTimes(1);
    expect(beginMock).not.toHaveBeenCalled();
    expect(directMock).not.toHaveBeenCalled();
  });

  it("keeps stable page-received feedback and prior-tab continuity while submit is pending and after failure", async () => {
    const pending = deferred<ApiEnvelope<ReturnType<
      typeof createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData
    >>>();
    const raw = "<html><div>private raw capsule sentinel</div></html>";
    playerDirectMock
      .mockResolvedValueOnce(envelope(
        createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()
      ))
      .mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockReturnValueOnce(pending.promise);
    renderWorkspace();

    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);
    const result = await screen.findByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    });
    const jsonTab = within(result).getByRole("tab", { name: "JSON" });
    fireEvent.click(jsonTab);

    fireEvent.click(generate);
    await expectHandoffHeadingFocused();
    expect(screen.getByText(ageGate.errors[0].message)).toBeInTheDocument();
    await prepareBrowserHandoff();
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    scrollIntoViewMock.mockClear();
    jsonTab.focus();

    dispatchPlayerCapture(raw);

    expect(await screen.findByText("Steam page received")).toBeInTheDocument();
    expect(screen.getByText(
      "The page was received. Keep this tab open while the supplied Steam page is validated and the report is generated."
    )).toHaveAttribute("aria-atomic", "true");
    const handoffHeading = screen.getByRole("heading", {
      name: "Complete Steam access in your browser"
    });
    await waitFor(() => expect(handoffHeading).toHaveFocus());
    expect(scrollIntoViewMock).toHaveBeenCalledTimes(1);
    expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    expect(result).toBeInTheDocument();
    expect(jsonTab).toHaveAttribute("aria-selected", "true");
    expect(document.body.textContent).not.toContain(raw);
    expect(document.body.textContent).not.toContain(playerPairingData.pairing_token);
    for (const unsupportedStage of ["Parsing reviews", "Extracting facts", "Selecting findings", "50%"])
      expect(screen.queryByText(unsupportedStage)).not.toBeInTheDocument();

    await act(async () => pending.resolve(failure(
      "The browser-assisted player-feedback report failed safely."
    )));
    expect(await screen.findByText(
      "The browser-assisted player-feedback report failed safely."
    )).toBeInTheDocument();
    expect(screen.getByText(
      "Browser access completed; report generation failed"
    )).toBeInTheDocument();
    expect(screen.getByText(
      "The browser handoff completed, but the report could not be generated safely. Run the direct report again to create new browser eligibility for another explicit attempt."
    )).toBeInTheDocument();
    expect(screen.queryByText("Handoff failed")).not.toBeInTheDocument();
    expect(screen.getByText("Steam binding confirmed")).toBeInTheDocument();
    await waitFor(() => expect(handoffHeading).toHaveFocus());
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
    expect(result).toBeInTheDocument();
    expect(jsonTab).toHaveAttribute("aria-selected", "true");
    expect(scrollIntoViewMock.mock.instances).not.toContain(result);
  }, 10_000);

  it("preserves the prior report evidence for reopening when browser submit fails", async () => {
    playerDirectMock
      .mockResolvedValueOnce(envelope(
        createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()
      ))
      .mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockResolvedValueOnce(failure(
      "The browser-assisted retry failed safely."
    ));
    renderWorkspace();

    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);
    const result = await screen.findByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    });
    const evidenceOpener = within(result).getAllByRole("button", {
      name: /^Inspect evidence for /
    })[0];
    fireEvent.click(evidenceOpener);
    const inspector = await screen.findByRole("region", { name: /^Evidence for / });
    const evidenceText = inspector.textContent;
    fireEvent.click(within(inspector).getByRole("button", { name: "Close evidence" }));
    await waitFor(() => expect(evidenceOpener).toHaveFocus());

    fireEvent.click(generate);
    await expectHandoffHeadingFocused();
    await prepareBrowserHandoff();
    dispatchPlayerCapture();

    expect(await screen.findByText("The browser-assisted retry failed safely."))
      .toBeInTheDocument();
    expect(result).toBeInTheDocument();
    expect(evidenceOpener).toBeVisible();
    fireEvent.click(evidenceOpener);
    const reopened = await screen.findByRole("region", { name: /^Evidence for / });
    expect(reopened).toBeVisible();
    expect(reopened.textContent).toBe(evidenceText);
    expect(screen.queryByText(ageGate.errors[0].message)).not.toBeInTheDocument();
  }, 10_000);

  it("keeps genuine handoff failures distinct from ambiguous assisted failures", async () => {
    playerDirectMock
      .mockResolvedValueOnce(ageGate)
      .mockResolvedValueOnce(ageGate);
    playerSubmitMock
      .mockResolvedValueOnce(categorizedFailure(
        "source_structure_changed",
        "The submitted synthetic page did not satisfy its bounded structure."
      ))
      .mockResolvedValueOnce(categorizedFailure(
        "unknown_internal",
        "The browser-assisted synthetic attempt failed safely."
      ));
    renderWorkspace();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await screen.findByText(ageGate.errors[0].message);
    await prepareBrowserHandoff();
    dispatchPlayerCapture();
    expect(await screen.findByText("Handoff failed")).toBeInTheDocument();
    expect(screen.queryByText(
      "Browser access completed; report generation failed"
    )).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await expectHandoffHeadingFocused();
    await prepareBrowserHandoff();
    dispatchPlayerCapture();
    expect(await screen.findByText("Browser-assisted report failed"))
      .toBeInTheDocument();
    expect(screen.queryByText("Handoff failed")).not.toBeInTheDocument();
    expect(screen.queryByText(
      "Browser access completed; report generation failed"
    )).not.toBeInTheDocument();
  }, 10_000);

  it("renders a filtered browser report as completed with its bounded warning", async () => {
    playerDirectMock.mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockResolvedValueOnce({
      data: createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(),
      warnings: [{
        category: "review_fact_trust_filtering",
        message: "One or more model-produced player-feedback facts were excluded by deterministic trust validation. The published report contains only surviving validated facts."
      }],
      errors: []
    });
    renderWorkspace();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await screen.findByText(ageGate.errors[0].message);
    await prepareBrowserHandoff();
    dispatchPlayerCapture();

    expect(await screen.findByText("Completed")).toBeInTheDocument();
    expect(screen.getByText(
      "One or more model-produced player-feedback facts were excluded by deterministic trust validation. The published report contains only surviving validated facts."
    )).toBeInTheDocument();
    expect(screen.queryByText("Handoff failed")).not.toBeInTheDocument();
    expect(screen.queryByText(
      "Browser access completed; report generation failed"
    )).not.toBeInTheDocument();
  });

  it("renders a pair warning on the normal completed browser-report path", async () => {
    const warning = "The Simplified Chinese Steam review pair was unavailable because its negative stratum did not satisfy the bounded review-text limits. The pair was omitted atomically.";
    playerDirectMock.mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockResolvedValueOnce({
      data: createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(),
      warnings: [{ category: "steam_review_pair_unavailable", message: warning }],
      errors: []
    });
    renderWorkspace();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await screen.findByText(ageGate.errors[0].message);
    await prepareBrowserHandoff();
    dispatchPlayerCapture();

    expect(await screen.findByText("Completed")).toBeInTheDocument();
    expect(screen.getByText(warning)).toBeInTheDocument();
    const result = screen.getByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    });
    expect(result).toBeInTheDocument();
    const resultHeading = document.getElementById("automatic-report-workspace-result-heading");
    expect(resultHeading).not.toBeNull();
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(screen.queryByText("Handoff failed")).not.toBeInTheDocument();
    expect(screen.queryByText(
      "Browser access completed; report generation failed"
    )).not.toBeInTheDocument();
    expect(playerDirectMock).toHaveBeenCalledTimes(1);
    expect(playerSubmitMock).toHaveBeenCalledTimes(1);
  });

  it("reveals a completed browser report once without changing warning order", async () => {
    const itemWarning = "The Simplified Chinese negative Steam review stratum omitted 1 returned item because its language or recommendation polarity did not match the requested stratum. Only matching items remained eligible for projection.";
    const trustWarning = "One or more model-produced player-feedback facts were excluded by deterministic trust validation. The published report contains only surviving validated facts.";
    playerDirectMock.mockResolvedValueOnce(ageGate);
    playerSubmitMock.mockResolvedValueOnce({
      data: createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(),
      warnings: [
        { category: "steam_review_item_contract_omission", message: itemWarning },
        { category: "review_fact_trust_filtering", message: trustWarning }
      ],
      errors: []
    });
    const focusMock = vi.spyOn(HTMLElement.prototype, "focus");
    renderWorkspace();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    await screen.findByText(ageGate.errors[0].message);
    await prepareBrowserHandoff();
    scrollIntoViewMock.mockClear();
    focusMock.mockClear();
    dispatchPlayerCapture();

    expect(await screen.findByText("Completed")).toBeInTheDocument();
    const itemWarningElement = screen.getByText(itemWarning);
    const trustWarningElement = screen.getByText(trustWarning);
    expect(itemWarningElement.compareDocumentPosition(trustWarningElement) &
      Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
    const result = screen.getByRole("region", {
      name: /Limited bilingual player-feedback research report result/
    });
    const coverageHeading = within(result).getByRole("heading", {
      name: "Bounded review-pair coverage"
    });
    expect(within(coverageHeading.parentElement as HTMLElement)
      .getAllByText("Collected")).toHaveLength(2);
    const resultHeading = document.getElementById("automatic-report-workspace-result-heading");
    const resultSurface = document.getElementById("automatic-report-workspace-result-surface");
    expect(resultHeading).not.toBeNull();
    expect(resultSurface).not.toBeNull();
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(scrollIntoViewMock).toHaveBeenCalledTimes(1);
    expect(scrollIntoViewMock.mock.instances[0]).toBe(resultSurface);
    expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    const resultFocusIndex = focusMock.mock.instances.indexOf(resultHeading as HTMLElement);
    expect(resultFocusIndex).toBeGreaterThanOrEqual(0);
    expect(focusMock.mock.calls[resultFocusIndex]).toEqual([{ preventScroll: true }]);
    expect(screen.queryByText("Handoff failed")).not.toBeInTheDocument();
    expect(screen.queryByText(
      "Browser access completed; report generation failed"
    )).not.toBeInTheDocument();
    expect(playerDirectMock).toHaveBeenCalledTimes(1);
    expect(playerBeginMock).toHaveBeenCalledTimes(1);
    expect(playerSubmitMock).toHaveBeenCalledTimes(1);
    expect(directMock).not.toHaveBeenCalled();
    expect(beginMock).not.toHaveBeenCalled();
  });

  it("opens only the exact Steam URL, accepts one same-window message, and publishes provenance", async () => {
    const openMock = vi.spyOn(window, "open").mockReturnValue(null);
    const browserRun = createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData();
    playerSubmitMock.mockResolvedValue(envelope(browserRun));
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
      pairing_id: playerPairingData.pairing_id,
      bridge_nonce: playerPairingData.bridge_nonce,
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
    expect(playerSubmitMock).toHaveBeenCalledTimes(1);
    expect(playerSubmitMock.mock.calls[0][1]).toEqual({
      pairingId: playerPairingData.pairing_id,
      pairingToken: playerPairingData.pairing_token,
      bridgeNonce: playerPairingData.bridge_nonce
    });
    expect(playerSubmitMock.mock.calls[0][2]).toEqual({
      pageUrl: message.page_url,
      pageHtml: raw
    });
    expect(submitMock).not.toHaveBeenCalled();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(document.body.textContent).not.toContain(raw);
    expect(document.body.textContent).not.toContain(playerPairingData.pairing_token);
    expect(screen.getByText(/backend did not fetch the accepted page/)).toBeInTheDocument();
    expect(screen.getByRole("heading", {
      name: "Limited bilingual player-feedback research report"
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
        pairing_id: playerPairingData.pairing_id,
        bridge_nonce: "D".repeat(22),
        steam_app_id: 1145360,
        research_object_revision: 9,
        page_url: "https://store.steampowered.com/app/1145360/",
        page_html: "<html></html>"
      },
      origin: window.location.origin,
      source: window
    }));
    expect(playerSubmitMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cancel browser handoff" }));
    await waitFor(() => expect(playerCancelMock).toHaveBeenCalledTimes(1));
    expect(playerCancelMock.mock.calls[0][2]).toBe("user_cancelled");
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(await screen.findByText(/browser handoff was cancelled/i)).toBeInTheDocument();
    await expectHandoffHeadingFocused();
  });
});

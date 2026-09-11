import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type {
  SelectedIgdbAutomaticResearchReportRunData,
  SelectedIgdbSteamPlayerFeedbackResearchReportRunData
} from "./automaticResearchReport";
import {
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";
import type { ApiEnvelope } from "./types";

const {
  listResearchReportExamplesMock,
  runIgdbGameProfileResearchReportMock,
  runIgdbSteamPlayerFeedbackResearchReportMock
} = vi.hoisted(() => ({
  listResearchReportExamplesMock: vi.fn(),
  runIgdbGameProfileResearchReportMock: vi.fn(),
  runIgdbSteamPlayerFeedbackResearchReportMock: vi.fn()
}));

vi.mock("./api", () => ({
  beginSteamBrowserPageHandoff: vi.fn(),
  beginSteamPlayerFeedbackBrowserPageHandoff: vi.fn(),
  cancelSteamBrowserPageHandoff: vi.fn(),
  cancelSteamPlayerFeedbackBrowserPageHandoff: vi.fn(),
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  listResearchReportExamples: listResearchReportExamplesMock,
  runIgdbGameProfileResearchReport: runIgdbGameProfileResearchReportMock,
  runIgdbSteamPlayerFeedbackResearchReport: runIgdbSteamPlayerFeedbackResearchReportMock,
  runIgdbSteamStoreResearchReport: vi.fn(),
  runResearchReportExample: vi.fn(),
  submitSteamBrowserPageHandoff: vi.fn(),
  submitSteamPlayerFeedbackBrowserPageHandoff: vi.fn()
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

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

beforeEach(() => {
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: vi.fn()
  });
  listResearchReportExamplesMock.mockReset();
  runIgdbGameProfileResearchReportMock.mockReset();
  runIgdbSteamPlayerFeedbackResearchReportMock.mockReset();
  listResearchReportExamplesMock.mockResolvedValue({ data: null, warnings: [], errors: [] });
  runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValue(
    envelope(createSelectedIgdbSteamPlayerFeedbackResearchReportRunData())
  );
});

describe("AutomaticResearchReportWorkspace execution-state alignment", () => {
  it("suppresses the empty fallback while the first player-feedback run is pending", async () => {
    const pending = deferred<ApiEnvelope<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>>();
    const onReportRunStart = vi.fn();
    runIgdbSteamPlayerFeedbackResearchReportMock.mockReturnValue(pending.promise);

    render(<AutomaticResearchReportWorkspace
      onReportRunStart={onReportRunStart}
      selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);

    expect(screen.getByText("No completed automatic report yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    expect(onReportRunStart).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(
      "Generating a bounded bilingual player-feedback report for Synthetic Quest."
    )).toBeInTheDocument();
    expect(screen.queryByText("No completed automatic report yet")).not.toBeInTheDocument();
    expect(screen.queryByText("No profile report run yet")).not.toBeInTheDocument();

    await act(async () => pending.resolve(
      envelope(createSelectedIgdbSteamPlayerFeedbackResearchReportRunData())
    ));
    const completed = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    expect(completed).toBeInTheDocument();
    const heading = within(completed).getByRole("heading", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report"
    });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalledWith({
      behavior: "auto", block: "start"
    });
  });

  it("shows contextual first-run failure guidance without contradictory confirmation copy", async () => {
    runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValueOnce(
      failure<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
        "The bilingual player-feedback report failed safely."
      )
    );

    render(<AutomaticResearchReportWorkspace
      selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    expect(await screen.findByText("The bilingual player-feedback report failed safely."))
      .toBeInTheDocument();
    expect(screen.getByText("Latest attempt failed")).toBeInTheDocument();
    expect(screen.getByText(
      "The latest bounded bilingual player-feedback report attempt failed. The confirmed IGDB selection and Steam binding remain available for another explicit attempt."
    )).toBeInTheDocument();
    expect(screen.queryByText("No completed automatic report yet")).not.toBeInTheDocument();
    expect(screen.queryByText(/Confirm an IGDB candidate and explicitly generate/))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Prepare browser handoff" }))
      .not.toBeInTheDocument();
    expect(screen.getByText("The bilingual player-feedback report failed safely."))
      .toBeInTheDocument();
  });

  it("keeps the previous result clearly labeled during a rerun and after latest-attempt failure", async () => {
    const pending = deferred<ApiEnvelope<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>>();
    runIgdbSteamPlayerFeedbackResearchReportMock
      .mockResolvedValueOnce(envelope(createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()))
      .mockReturnValueOnce(pending.promise);

    render(<AutomaticResearchReportWorkspace
      selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);
    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    fireEvent.click(within(result).getByRole("tab", { name: "JSON" }));

    fireEvent.click(generate);
    expect(await screen.findByText(
      "The completed report below is the previous successful result. It is not the result of the running attempt."
    )).toBeInTheDocument();
    expect(result).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" }))
      .toHaveAttribute("aria-selected", "true");

    await act(async () => pending.resolve(
      failure<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
        "The latest player-feedback attempt failed safely."
      )
    ));
    expect(await screen.findByText("The latest player-feedback attempt failed safely."))
      .toBeInTheDocument();
    expect(screen.getByText(
      "The completed report below is the previous successful result. It does not belong to the failed latest attempt."
    )).toBeInTheDocument();
    expect(result).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" }))
      .toHaveAttribute("aria-selected", "true");
  });

  it("does not leak a failed attempt into a changed selected research object", async () => {
    runIgdbGameProfileResearchReportMock.mockResolvedValueOnce(
      failure<SelectedIgdbAutomaticResearchReportRunData>("The old selection failed safely.")
    );
    const view = render(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));
    expect(await screen.findByText("The old selection failed safely.")).toBeInTheDocument();
    expect(screen.getByText("Latest attempt failed")).toBeInTheDocument();

    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={{ ...selectedIgdbResearchObject, selectionRevision: 8 }}
      surface="selected"
    />);

    await waitFor(() => {
      expect(screen.queryByText("Latest attempt failed")).not.toBeInTheDocument();
      expect(screen.queryByText("The old selection failed safely.")).not.toBeInTheDocument();
    });
    expect(screen.getByText("No completed automatic report yet")).toBeInTheDocument();
    expect(screen.getByText(
      "Generate the selected one-source profile report, or confirm a Steam binding to make Generate report available."
    )).toBeInTheDocument();
  });
});

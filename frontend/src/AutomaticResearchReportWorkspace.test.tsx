import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import type {
  AutomaticResearchReportRunData,
  ResearchReportExamplesData
} from "./automaticResearchReport";
import {
  createAutomaticResearchReportRunData,
  researchReportCatalogueData
} from "./test/automaticResearchReportFixture";

const { listResearchReportExamplesMock, runResearchReportExampleMock } = vi.hoisted(() => ({
  listResearchReportExamplesMock: vi.fn(),
  runResearchReportExampleMock: vi.fn()
}));

vi.mock("./api", () => ({
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  listResearchReportExamples: listResearchReportExamplesMock,
  runResearchReportExample: runResearchReportExampleMock
}));

import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";

function envelope<T>(data: T): ApiEnvelope<T> {
  return { data, warnings: [], errors: [] };
}

function failure<T>(message: string): ApiEnvelope<T> {
  return {
    data: null,
    warnings: [],
    errors: [{ category: "provider_execution", message, field: null }]
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, reject, resolve };
}

function createRichRun(): AutomaticResearchReportRunData {
  const run = structuredClone(createAutomaticResearchReportRunData());
  const report = run.json_export;
  const sourceId = report.source_records[0].source_id;
  const originalFact = report.structured_facts[0];
  const originalClaim = report.report_claims[0];
  const quotationFact = {
    ...originalFact,
    fact_id: "fact-666666666666",
    statement: "A fictional source quotation is summarized without adding a new observation.",
    classification: "quotation_summary" as const,
    source_references: [{ source_id: sourceId, locator: "Overview paragraph 2" }],
    conflict_group: null,
    limitation: "This summary is based on a fictional source."
  };
  const inferenceFact = {
    ...originalFact,
    fact_id: "fact-888888888888",
    statement: "The fictional positioning may create a cooperative discovery opportunity.",
    classification: "analysis_inference" as const,
    source_references: [{ source_id: sourceId, locator: "Overview paragraph 3" }],
    conflict_group: null,
    limitation: "This is an analysis inference over fictional evidence."
  };
  const quotationClaim = {
    ...originalClaim,
    claim_id: "claim-777777777777",
    title: "The fictional source describes cooperative discovery",
    statement: "The source summary retains the fictional source's bounded framing.",
    classification: "quotation_summary" as const,
    importance: "supporting" as const,
    fact_ids: [quotationFact.fact_id]
  };
  const inferenceClaim = {
    ...originalClaim,
    claim_id: "claim-999999999999",
    title: "Cooperative discovery may be a positioning opportunity",
    statement: "The checked-in evidence supports one explicitly labeled analysis inference.",
    classification: "analysis_inference" as const,
    importance: "primary" as const,
    fact_ids: [inferenceFact.fact_id]
  };
  report.structured_facts = [originalFact, quotationFact, inferenceFact];
  report.report_claims = [inferenceClaim, originalClaim, quotationClaim];
  report.sections[0].claim_ids = report.report_claims.map((claim) => claim.claim_id);
  report.top_finding_claim_ids = [inferenceClaim.claim_id, originalClaim.claim_id];
  report.claim_evidence_audit = report.report_claims.map((claim) => ({
    claim_id: claim.claim_id,
    section_id: claim.section_id,
    resolved_fact_ids: [...claim.fact_ids],
    resolved_source_ids: [sourceId]
  }));
  return run;
}

function withTitle(title: string): AutomaticResearchReportRunData {
  const run = createRichRun();
  run.json_export.research_object.title = title;
  return run;
}

async function loadAndRun(): Promise<HTMLElement> {
  render(<AutomaticResearchReportWorkspace active />);
  const action = await screen.findByRole("button", { name: "Run automatic report" });
  fireEvent.click(action);
  return screen.findByRole("region", { name: "Synthetic automatic-report foundation result" });
}

function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result)));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(blob);
  });
}

beforeEach(() => {
  listResearchReportExamplesMock.mockReset();
  runResearchReportExampleMock.mockReset();
  listResearchReportExamplesMock.mockResolvedValue(envelope<ResearchReportExamplesData>(researchReportCatalogueData));
  runResearchReportExampleMock.mockResolvedValue(envelope(createRichRun()));
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("AutomaticResearchReportWorkspace", () => {
  it("loads the catalogue only on first entry and never runs an example automatically", async () => {
    const view = render(<AutomaticResearchReportWorkspace active={false} />);
    expect(listResearchReportExamplesMock).not.toHaveBeenCalled();
    expect(runResearchReportExampleMock).not.toHaveBeenCalled();

    view.rerender(<AutomaticResearchReportWorkspace active />);
    expect(await screen.findByRole("heading", { name: "Synthetic automatic-report foundation" })).toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
    expect(runResearchReportExampleMock).not.toHaveBeenCalled();

    view.rerender(<AutomaticResearchReportWorkspace active={false} />);
    view.rerender(<AutomaticResearchReportWorkspace active />);
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
  });

  it("shows a safe catalogue failure and retries only on the explicit action", async () => {
    listResearchReportExamplesMock
      .mockResolvedValueOnce(failure<ResearchReportExamplesData>("The checked-in catalogue is temporarily unavailable."))
      .mockResolvedValueOnce(envelope<ResearchReportExamplesData>(researchReportCatalogueData));
    render(<AutomaticResearchReportWorkspace active />);
    expect(await screen.findByText("The checked-in catalogue is temporarily unavailable.")).toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Retry catalogue" }));
    expect(await screen.findByRole("button", { name: "Run automatic report" })).toBeEnabled();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(2);
  });

  it("disables duplicate runs while one explicit request is pending", async () => {
    const pending = deferred<ApiEnvelope<AutomaticResearchReportRunData>>();
    runResearchReportExampleMock.mockReturnValue(pending.promise);
    render(<AutomaticResearchReportWorkspace active />);
    const action = await screen.findByRole("button", { name: "Run automatic report" });
    fireEvent.click(action);
    expect(await screen.findByRole("status")).toHaveTextContent("Running checked-in automatic report");
    expect(action).toBeDisabled();
    fireEvent.click(action);
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(1);
    await act(async () => pending.resolve(envelope(createRichRun())));
    expect(await screen.findByRole("region", { name: "Synthetic automatic-report foundation result" })).toBeInTheDocument();
  });

  it("renders top findings in exact order, all sections and statuses, and every contract label", async () => {
    const result = await loadAndRun();
    const topFindings = within(result).getByRole("region", { name: "Automatic top findings" });
    expect(within(topFindings).getAllByRole("heading", { level: 4 }).map((heading) => heading.textContent)).toEqual([
      "Cooperative discovery may be a positioning opportunity",
      "Cooperative exploration anchors the synthetic profile"
    ]);
    expect(within(result).getAllByText(/Section \d+ of 12/)).toHaveLength(12);
    for (const label of ["Insufficient evidence", "Not collected", "Source unavailable", "Conflicting sources"]) {
      expect(within(result).getAllByText(label).length).toBeGreaterThan(0);
    }
    for (const label of ["Observation", "Source summary", "Analysis / inference", "Primary", "Supporting"]) {
      expect(within(result).getAllByText(label).length).toBeGreaterThan(0);
    }
    expect(within(result).getByText("mock / offline")).toBeInTheDocument();
    expect(within(result).getByText("0")).toBeInTheDocument();
    expect(within(result).getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Report", "Evidence", "Markdown", "JSON"
    ]);
  });

  it("inspects returned claim-to-fact-to-source evidence without another request and returns focus", async () => {
    const result = await loadAndRun();
    const opener = within(result).getAllByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    })[0];
    fireEvent.click(opener);
    const inspector = within(result).getByRole("region", {
      name: "Evidence for Cooperative discovery may be a positioning opportunity"
    });
    expect(within(inspector).getByText("claim-999999999999")).toBeInTheDocument();
    expect(within(inspector).getByText("fact-888888888888")).toBeInTheDocument();
    expect(within(inspector).getAllByText("src-333333333333")).toHaveLength(2);
    expect(within(inspector).getByText(/Overview paragraph 3/)).toBeInTheDocument();
    expect(within(inspector).getByText("https://example.com/games/aster-vale/overview").tagName).toBe("DD");
    expect(within(inspector).queryByText("a".repeat(64))).not.toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(1);

    fireEvent.click(within(inspector).getByRole("button", { name: "Close evidence" }));
    await waitFor(() => expect(opener).toHaveFocus());
    fireEvent.click(within(result).getByRole("tab", { name: "Evidence" }));
    expect(within(result).getByRole("heading", { name: "Claim evidence audit" })).toBeInTheDocument();
    expect(within(result).getByRole("heading", { name: "Structured fact register" })).toBeInTheDocument();
    expect(within(result).getByRole("heading", { name: "Safe Source Record register" })).toBeInTheDocument();
    expect(within(result).getByText(/not automatically a verified fact/i)).toBeInTheDocument();
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(1);
  });

  it("supports the four-tab keyboard model and exact current-response downloads", async () => {
    const createObjectURL = vi.fn().mockReturnValueOnce("blob:automatic-markdown").mockReturnValueOnce("blob:automatic-json");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const downloads: Array<{ filename: string; href: string }> = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloads.push({ filename: this.download, href: this.href });
    });
    const run = createRichRun();
    runResearchReportExampleMock.mockResolvedValue(envelope(run));
    const result = await loadAndRun();
    const reportTab = within(result).getByRole("tab", { name: "Report" });
    reportTab.focus();
    fireEvent.keyDown(reportTab, { key: "End" });
    const jsonTab = within(result).getByRole("tab", { name: "JSON" });
    expect(jsonTab).toHaveAttribute("aria-selected", "true");
    expect(jsonTab).toHaveFocus();
    fireEvent.keyDown(jsonTab, { key: "Home" });
    expect(reportTab).toHaveAttribute("aria-selected", "true");
    expect(reportTab).toHaveFocus();

    fireEvent.click(within(result).getByRole("button", { name: "Download automatic report Markdown" }));
    fireEvent.click(within(result).getByRole("button", { name: "Download automatic report JSON" }));
    expect(downloads).toEqual([
      { filename: "synthetic-foundation-automatic-report.md", href: "blob:automatic-markdown" },
      { filename: "synthetic-foundation-automatic-report.json", href: "blob:automatic-json" }
    ]);
    const markdownBlob = createObjectURL.mock.calls[0][0] as Blob;
    const jsonBlob = createObjectURL.mock.calls[1][0] as Blob;
    expect(markdownBlob.type).toBe("text/markdown;charset=utf-8");
    expect(jsonBlob.type).toBe("application/json;charset=utf-8");
    await expect(readBlob(markdownBlob)).resolves.toBe(run.rendered_markdown);
    await expect(readBlob(jsonBlob)).resolves.toBe(`${JSON.stringify(run.json_export, null, 2)}\n`);
    expect(revokeObjectURL.mock.calls).toEqual([["blob:automatic-markdown"], ["blob:automatic-json"]]);
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(1);
  });

  it("preserves a prior report and local view after failure, then resets on a new success", async () => {
    runResearchReportExampleMock
      .mockResolvedValueOnce(envelope(createRichRun()))
      .mockResolvedValueOnce(failure<AutomaticResearchReportRunData>("The bounded fixture run failed safely."))
      .mockResolvedValueOnce(envelope(withTitle("Replacement synthetic title")));
    const result = await loadAndRun();
    const opener = within(result).getAllByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    })[0];
    fireEvent.click(opener);
    fireEvent.click(within(result).getByRole("tab", { name: "JSON" }));
    fireEvent.click(screen.getByRole("button", { name: "Run automatic report" }));
    expect(await screen.findByText("The bounded fixture run failed safely.")).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" })).toHaveAttribute("aria-selected", "true");
    expect(within(result).getByRole("region", {
      name: "Evidence for Cooperative discovery may be a positioning opportunity"
    })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Run automatic report" }));
    await waitFor(() => expect(screen.getByText("Replacement synthetic title")).toBeInTheDocument());
    const replacement = screen.getByRole("region", { name: "Synthetic automatic-report foundation result" });
    expect(within(replacement).getByRole("tab", { name: "Report" })).toHaveAttribute("aria-selected", "true");
    expect(within(replacement).queryByRole("region", { name: /Evidence for/ })).not.toBeInTheDocument();
  });

  it("ignores a stale run response after a newer request becomes authoritative", async () => {
    const first = deferred<ApiEnvelope<AutomaticResearchReportRunData>>();
    const second = deferred<ApiEnvelope<AutomaticResearchReportRunData>>();
    runResearchReportExampleMock
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise);
    render(<AutomaticResearchReportWorkspace active />);
    const action = await screen.findByRole("button", { name: "Run automatic report" });
    await act(async () => {
      action.click();
      action.click();
    });
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(2);
    const firstSignal = runResearchReportExampleMock.mock.calls[0][1] as AbortSignal;
    expect(firstSignal.aborted).toBe(true);

    await act(async () => second.resolve(envelope(withTitle("Current request title"))));
    expect(await screen.findByText("Current request title")).toBeInTheDocument();
    await act(async () => first.resolve(envelope(withTitle("Stale request title"))));
    expect(screen.queryByText("Stale request title")).not.toBeInTheDocument();
    expect(screen.getByText("Current request title")).toBeInTheDocument();
  });

  it("aborts an in-flight run on unmount and ignores its late completion", async () => {
    const pending = deferred<ApiEnvelope<AutomaticResearchReportRunData>>();
    runResearchReportExampleMock.mockReturnValue(pending.promise);
    const view = render(<AutomaticResearchReportWorkspace active />);
    fireEvent.click(await screen.findByRole("button", { name: "Run automatic report" }));
    await screen.findByRole("status");
    const signal = runResearchReportExampleMock.mock.calls[0][1] as AbortSignal;
    expect(signal.aborted).toBe(false);
    view.unmount();
    expect(signal.aborted).toBe(true);
    await act(async () => pending.resolve(envelope(withTitle("Late unmounted title"))));
  });
});
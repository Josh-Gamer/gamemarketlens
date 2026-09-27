import { useState } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiEnvelope } from "./types";
import type {
  AutomaticReportResultData,
  AutomaticResearchReportRunData,
  ResearchReportExamplesData,
  SelectedIgdbAutomaticResearchReportRunData,
  SelectedIgdbSteamPlayerFeedbackResearchReportRunData
} from "./automaticResearchReport";
import {
  createAutomaticResearchReportRunData,
  createSelectedIgdbResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData,
  createSelectedWikidataResearchReportRunData,
  researchReportCatalogueData,
  selectedIgdbResearchObject,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

const {
  listResearchReportExamplesMock,
  beginSteamPlayerFeedbackBrowserPageHandoffMock,
  cancelSteamPlayerFeedbackBrowserPageHandoffMock,
  runIgdbGameProfileResearchReportMock,
  runIgdbSteamPlayerFeedbackResearchReportMock,
  runIgdbSteamStoreResearchReportMock,
  runResearchReportExampleMock,
  submitSteamPlayerFeedbackBrowserPageHandoffMock
} = vi.hoisted(() => ({
  listResearchReportExamplesMock: vi.fn(),
  beginSteamPlayerFeedbackBrowserPageHandoffMock: vi.fn(),
  cancelSteamPlayerFeedbackBrowserPageHandoffMock: vi.fn(),
  runIgdbGameProfileResearchReportMock: vi.fn(),
  runIgdbSteamPlayerFeedbackResearchReportMock: vi.fn(),
  runIgdbSteamStoreResearchReportMock: vi.fn(),
  runResearchReportExampleMock: vi.fn(),
  submitSteamPlayerFeedbackBrowserPageHandoffMock: vi.fn()
}));
const scrollIntoViewMock = vi.fn();

vi.mock("./api", () => ({
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
  beginSteamPlayerFeedbackBrowserPageHandoff: beginSteamPlayerFeedbackBrowserPageHandoffMock,
  cancelSteamPlayerFeedbackBrowserPageHandoff: cancelSteamPlayerFeedbackBrowserPageHandoffMock,
  listResearchReportExamples: listResearchReportExamplesMock,
  runIgdbGameProfileResearchReport: runIgdbGameProfileResearchReportMock,
  runIgdbSteamPlayerFeedbackResearchReport: runIgdbSteamPlayerFeedbackResearchReportMock,
  runIgdbSteamStoreResearchReport: runIgdbSteamStoreResearchReportMock,
  runResearchReportExample: runResearchReportExampleMock,
  submitSteamPlayerFeedbackBrowserPageHandoff: submitSteamPlayerFeedbackBrowserPageHandoffMock
}));

import { AutomaticResearchReportResult } from "./AutomaticResearchReportResult";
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

function BoundSteamWorkspace() {
  const [binding, setBinding] = useState<typeof selectedIgdbSteamResearchObject | null>(selectedIgdbSteamResearchObject);
  return <AutomaticResearchReportWorkspace
    onClearSteamBinding={() => setBinding(null)}
    selectedIgdbSteamResearchObject={binding}
    selectedResearchObject={selectedIgdbResearchObject}
    surface="selected"
  />;
}
function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result)));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(blob);
  });
}

function ReportResultHarness({ data }: { data: AutomaticReportResultData }) {
  const [activeTab, setActiveTab] = useState<"report" | "evidence" | "markdown" | "json">("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  return <AutomaticResearchReportResult
    activeTab={activeTab}
    data={data}
    idPrefix="test-automatic-report"
    inspectedClaimId={inspectedClaimId}
    onCloseInspector={() => setInspectedClaimId(null)}
    onInspect={(claimId) => setInspectedClaimId(claimId)}
    onTabChange={setActiveTab}
  />;
}

function createCombinedPartialRun(): AutomaticReportResultData {
  const data = createSelectedIgdbWikidataResearchReportRunData();
  const collectedSource = data.json_export.report.source_records[0]!;
  data.json_export.report.source_records = [collectedSource];
  data.json_export.source_coverage.publication_mode = "igdb_partial";
  data.json_export.source_coverage.collected_source_count = 1;
  data.json_export.source_coverage.sources[1] = {
    provider: "wikidata",
    status: "failed",
    source_id: null,
    source_error_code: "source_upstream",
    explanation: "Fresh exact-QID Wikidata profile was unavailable."
  };
  data.json_export.selection_binding.fresh_cross_source_relation = "relation_unverified";
  data.json_export.conflict_groups = [];
  data.json_export.report.structured_facts = data.json_export.report.structured_facts.filter((fact) =>
    fact.source_references.every((reference) => reference.source_id === collectedSource.source_id)
  );
  return data;
}

beforeEach(() => {
  listResearchReportExamplesMock.mockReset();
  beginSteamPlayerFeedbackBrowserPageHandoffMock.mockReset();
  cancelSteamPlayerFeedbackBrowserPageHandoffMock.mockReset();
  runIgdbGameProfileResearchReportMock.mockReset();
  runIgdbSteamPlayerFeedbackResearchReportMock.mockReset();
  runIgdbSteamStoreResearchReportMock.mockReset();
  runResearchReportExampleMock.mockReset();
  submitSteamPlayerFeedbackBrowserPageHandoffMock.mockReset();
  scrollIntoViewMock.mockReset();
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true,
    value: scrollIntoViewMock
  });
  listResearchReportExamplesMock.mockResolvedValue(envelope<ResearchReportExamplesData>(researchReportCatalogueData));
  runIgdbGameProfileResearchReportMock.mockResolvedValue(
    envelope(createSelectedIgdbResearchReportRunData())
  );
  runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValue(
    envelope(createSelectedIgdbSteamPlayerFeedbackResearchReportRunData())
  );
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
    expect(await screen.findByRole(
      "heading",
      { name: "Synthetic automatic-report foundation" },
      { timeout: 5_000 }
    )).toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
    expect(runResearchReportExampleMock).not.toHaveBeenCalled();

    view.rerender(<AutomaticResearchReportWorkspace active={false} />);
    view.rerender(<AutomaticResearchReportWorkspace active />);
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
  }, 10_000);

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

  it.each([
    ["checked-in synthetic", createAutomaticResearchReportRunData()],
    ["selected IGDB-only", createSelectedIgdbResearchReportRunData()],
    ["selected Wikidata-only", createSelectedWikidataResearchReportRunData()],
    ["combined G11C success", createSelectedIgdbWikidataResearchReportRunData()],
    ["G11C one-source partial", createCombinedPartialRun()],
    ["direct Steam profile", createSelectedIgdbSteamResearchReportRunData()],
    ["browser-assisted Steam profile", createSelectedIgdbSteamBrowserResearchReportRunData()],
    ["direct player feedback", createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()],
    ["browser-assisted player feedback", createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData()]
  ] satisfies Array<[string, AutomaticReportResultData]>)(
    "keeps %s critical scope visible and secondary trust detail request-free",
    async (_label, data) => {
      const fetchSpy = vi.fn();
      vi.stubGlobal("fetch", fetchSpy);
      const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
      const pushStateSpy = vi.spyOn(window.history, "pushState");
      const replaceStateSpy = vi.spyOn(window.history, "replaceState");
      const startingUrl = window.location.href;
      const startingHistoryLength = window.history.length;
      render(<ReportResultHarness data={structuredClone(data)} />);

      const scopeDetails = screen.getByText("Source, sampling, and retention details")
        .parentElement as HTMLDetailsElement;
      expect(scopeDetails.open).toBe(false);
      expect(screen.getByText("Current response only")).toBeInTheDocument();
      if (data.operation !== "research_report_example_run") {
        expect(screen.getByText(/capture status above is authoritative/)).toBeInTheDocument();
      }
      expect(fetchSpy).not.toHaveBeenCalled();
      fireEvent.click(within(scopeDetails).getByText("Source, sampling, and retention details"));
      expect(scopeDetails.open).toBe(true);
      expect(fetchSpy).not.toHaveBeenCalled();
      expect(window.location.href).toBe(startingUrl);
      expect(window.history.length).toBe(startingHistoryLength);
      expect(setItemSpy).not.toHaveBeenCalled();
      expect(pushStateSpy).not.toHaveBeenCalled();
      expect(replaceStateSpy).not.toHaveBeenCalled();
      expect(screen.getByRole("tab", { name: "Report" }))
        .toHaveAttribute("aria-selected", "true");
    }
  );

  it.each([
    ["saved", "Saved to automatic-report history"],
    ["save_failed", "Current response available; history save failed"]
  ] as const)("shows the authoritative %s capture status without client persistence", (
    status, label
  ) => {
    const data = createSelectedIgdbResearchReportRunData();
    data.history_capture = status;
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    render(<ReportResultHarness data={data} />);

    expect(screen.getByText(label)).toBeInTheDocument();
    expect(screen.getByText(/capture status above is authoritative/)).toBeInTheDocument();
    expect(setItemSpy).not.toHaveBeenCalled();
    expect(fetchSpy).not.toHaveBeenCalled();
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
    const primaryMetadata = within(result).getByLabelText(
      "Primary automatic report metadata"
    );
    expect(within(primaryMetadata).getByText("Research object")).toBeInTheDocument();
    expect(within(primaryMetadata).getByText("Sources collected")).toBeInTheDocument();
    expect(within(primaryMetadata).getByText("Generated")).toBeInTheDocument();
    expect(within(primaryMetadata).getByText(String(createRichRun().json_export.source_records.length)))
      .toBeInTheDocument();
    const technicalDetails = within(result).getByText("Technical report details")
      .parentElement as HTMLDetailsElement;
    expect(technicalDetails.open).toBe(false);
    fireEvent.click(within(technicalDetails).getByText("Technical report details"));
    expect(technicalDetails.open).toBe(true);
    for (const label of ["Canonical source", "Report ID", "Provider mode", "Provider calls"]) {
      expect(within(technicalDetails).getByText(label)).toBeInTheDocument();
    }
    expect(within(technicalDetails).getByText("mock / offline")).toBeInTheDocument();
    expect(within(technicalDetails).getByText("0")).toBeInTheDocument();
    expect(within(result).getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Report", "Evidence", "Markdown", "JSON"
    ]);
  });

  it.each([1, 2, 4, 6])(
    "derives the primary Sources collected value from exactly %i nested Source Records",
    async (sourceCount) => {
      const data = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
      const seed = structuredClone(data.json_export.source_records[0]!);
      data.json_export.source_records = Array.from({ length: sourceCount }, (_, index) => ({
        ...seed,
        source_id: `src-${String(index + 1).padStart(12, "0")}`,
        provider_source_id: String(index + 1),
        canonical_url: `https://example.com/source-${index + 1}`,
        source_label: `Synthetic source ${index + 1}`
      }));
      render(<ReportResultHarness data={data} />);
      const metadata = screen.getByLabelText("Primary automatic report metadata");
      expect(within(metadata).getByText("Sources collected")).toBeInTheDocument();
      expect(within(metadata).getByText(String(sourceCount))).toBeInTheDocument();
    }
  );

  it.each([
    ["G11C combined success", createSelectedIgdbWikidataResearchReportRunData(), 2],
    ["G11C one-source partial", createCombinedPartialRun(), 1]
  ] satisfies Array<[string, AutomaticReportResultData, number]>)(
    "derives the %s Sources collected value from its actual nested Source Records",
    (_label, data, sourceCount) => {
      render(<ReportResultHarness data={data} />);
      const metadata = screen.getByLabelText("Primary automatic report metadata");
      expect(within(metadata).getByText(String(sourceCount))).toBeInTheDocument();
      expect(data.operation === "research_report_igdb_wikidata_game_profile_run"
        ? data.json_export.report.source_records
        : data.json_export.source_records).toHaveLength(sourceCount);
    }
  );

  it("derives all five section status counts and keeps zero-count statuses visible without scoring", async () => {
    const run = createRichRun();
    run.json_export.sections.forEach((section, index) => {
      section.status = index === 11 ? "conflicting_sources" : "available";
      if (index > 0) {
        section.summary = index === 11 ? null : `Synthetic available summary ${index}.`;
        section.limitation = index === 11 ? "Synthetic conflict limitation." : null;
      }
    });
    runResearchReportExampleMock.mockResolvedValue(envelope(run));
    const result = await loadAndRun();
    const summary = within(result).getByRole("region", { name: "Section status summary" });
    for (const count of [
      "11 Available",
      "0 Insufficient evidence",
      "0 Not collected",
      "0 Source unavailable",
      "1 Conflicting sources"
    ]) expect(within(summary).getByText((_, element) => element?.tagName === "LI" && element.textContent === count)).toBeInTheDocument();
    expect(within(summary).getByText(
      "These counts describe section availability in this report. They are not a confidence, credibility, quality, or source-coverage score."
    )).toBeInTheDocument();
    expect(within(summary).queryByText(/\d+%/)).not.toBeInTheDocument();
    expect(within(summary).queryByRole("progressbar")).not.toBeInTheDocument();
    expect(within(summary).queryByText(/confidence score/i)).not.toBeInTheDocument();
  });

  it("indexes exactly twelve sections in export order and focuses the selected section without URL mutation", async () => {
    const run = createRichRun();
    runResearchReportExampleMock.mockResolvedValue(envelope(run));
    const startingUrl = window.location.href;
    const startingHistoryLength = window.history.length;
    const result = await loadAndRun();
    const index = within(result).getByRole("navigation", { name: "Report sections" });
    const items = within(index).getAllByRole("button");
    expect(items).toHaveLength(12);
    expect(items.map((item) => item.textContent)).toEqual(run.json_export.sections.map((section, sectionIndex) =>
      `${String(sectionIndex + 1).padStart(2, "0")}${section.title}${section.status === "available" ? "Available" : section.status === "insufficient_evidence" ? "Insufficient evidence" : section.status === "not_collected" ? "Not collected" : section.status === "source_unavailable" ? "Source unavailable" : "Conflicting sources"}`
    ));
    run.json_export.sections.forEach((section, sectionIndex) => {
      const label = section.status === "available" ? "Available" : section.status === "insufficient_evidence" ? "Insufficient evidence" : section.status === "not_collected" ? "Not collected" : section.status === "source_unavailable" ? "Source unavailable" : "Conflicting sources";
      expect(items[sectionIndex]).toHaveAccessibleName(`Go to section ${sectionIndex + 1}: ${section.title} — ${label}`);
    });

    const targetSection = run.json_export.sections[4];
    const targetHeading = document.getElementById(`automatic-report-demo-section-${targetSection.section_id}`);
    fireEvent.click(items[4]);
    expect(scrollIntoViewMock).toHaveBeenLastCalledWith({ behavior: "auto", block: "start" });
    expect(targetHeading).toHaveFocus();
    expect(window.location.href).toBe(startingUrl);
    expect(window.history.length).toBe(startingHistoryLength);
  });

  it("returns every section to its exact index control with deterministic scroll and focus", async () => {
    const run = createRichRun();
    const result = await loadAndRun();
    const index = within(result).getByRole("navigation", { name: "Report sections" });
    const indexItems = within(index).getAllByRole("button");
    const backActions = within(result).getAllByRole("button", { name: "Back to report sections" });
    expect(backActions).toHaveLength(12);

    for (const sectionIndex of [0, 11]) {
      scrollIntoViewMock.mockClear();
      fireEvent.click(backActions[sectionIndex]);
      expect(indexItems[sectionIndex]).toHaveFocus();
      expect(scrollIntoViewMock).toHaveBeenCalledTimes(1);
      expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
      expect(indexItems[sectionIndex]).toHaveAttribute(
        "id",
        `automatic-report-demo-section-index-${run.json_export.sections[sectionIndex].section_id}`
      );
    }
  });

  it("round-trips top findings to the exact section claim while preserving claim identity and order", async () => {
    const run = createRichRun();
    runResearchReportExampleMock.mockResolvedValue(envelope(run));
    const result = await loadAndRun();
    const topFindings = within(result).getByRole("region", { name: "Automatic top findings" });
    const reviewActions = within(topFindings).getAllByRole("button", { name: "Review in report section" });
    expect(reviewActions).toHaveLength(run.json_export.top_finding_claim_ids.length);
    const topTitles = within(topFindings).getAllByRole("heading", { level: 4 }).map((heading) => heading.textContent);
    expect(topTitles).toEqual(run.json_export.top_finding_claim_ids.map((claimId) =>
      run.json_export.report_claims.find((claim) => claim.claim_id === claimId)?.title
    ));

    const claimId = run.json_export.top_finding_claim_ids[0];
    const sectionClaim = document.getElementById(`automatic-report-demo-section-claim-${claimId}`);
    fireEvent.click(reviewActions[0]);
    expect(sectionClaim).toHaveFocus();
    expect(scrollIntoViewMock).toHaveBeenLastCalledWith({ behavior: "auto", block: "start" });

    const sectionArticle = sectionClaim?.closest("article");
    if (!sectionArticle) throw new Error("Expected the authoritative section claim card.");
    fireEvent.click(within(sectionArticle).getByRole("button", { name: "Back to top finding" }));
    expect(reviewActions[0]).toHaveFocus();
    expect(reviewActions[0]).toHaveAttribute("id", `automatic-report-demo-top-finding-${claimId}`);

    const nonTopFinding = within(result).getByRole("heading", {
      name: "The fictional source describes cooperative discovery",
      level: 4
    });
    const nonTopFindingArticle = nonTopFinding.closest("article");
    if (!nonTopFindingArticle) throw new Error("Expected the non-top-finding section claim card.");
    expect(within(nonTopFindingArticle).queryByRole("button", { name: "Back to top finding" })).not.toBeInTheDocument();
  });

  it("opens one immediate evidence inspector, announces and focuses it, then returns to the exact top-finding opener", async () => {
    const result = await loadAndRun();
    const openerName = "Inspect evidence for Cooperative discovery may be a positioning opportunity";
    const opener = within(result).getAllByLabelText(openerName)[0];
    expect(opener).toHaveRole("button"); expect(opener).toHaveAccessibleName(openerName); expect(opener).toBeVisible();
    const tabList = within(result).getByLabelText("Automatic report views");
    expect(tabList).toHaveRole("tablist"); expect(tabList).toBeVisible();
    scrollIntoViewMock.mockClear();
    fireEvent.click(opener);
    const inspectorName = "Evidence for Cooperative discovery may be a positioning opportunity";
    const drawer = await screen.findByRole("dialog", { name: "Cooperative discovery may be a positioning opportunity" });
    const inspector = within(drawer).getByLabelText(inspectorName);
    expect(inspector).toHaveRole("region"); expect(inspector).toHaveAccessibleName(inspectorName); expect(inspector).toBeVisible();
    const inspectorHeading = within(inspector).getByRole("heading", {
      name: "Cooperative discovery may be a positioning opportunity",
      level: 3
    });
    await waitFor(() => expect(inspectorHeading).toHaveFocus());
    expect(scrollIntoViewMock).not.toHaveBeenCalled();
    expect(within(inspector).getByRole("status")).toHaveTextContent(
      "Evidence opened for Cooperative discovery may be a positioning opportunity."
    );
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(result.contains(drawer)).toBe(false);
    expect(screen.queryByRole("tablist", { name: "Automatic report views" })).not.toBeInTheDocument();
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
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(within(tabList).getByRole("tab", { name: "Evidence" }));
    fireEvent.click(within(result).getByText("Complete evidence registers and validation limits", { selector: "summary" }));
    for (const name of ["Claim evidence audit", "Structured fact register", "Safe Source Record register"]) {
      const heading = within(result).getByText(name, { selector: "h3" });
      expect(heading).toHaveRole("heading"); expect(heading).toHaveAccessibleName(name);
      expect(heading).toBeInTheDocument(); expect(heading).toBeVisible();
    }
    for (const trustStatement of [
      "Observation and source-summary claim text is projected from the displayed validated fact.",
      "The trace proves claim → fact → source relationship resolution.",
      "It does not independently verify source truth, credibility, freshness, or provider-wide factual accuracy.",
      "Inference, when present, remains explicitly labeled and supporting-only under the report contract."
    ]) expect(within(result).getByText(trustStatement)).toBeInTheDocument();
    expect(runResearchReportExampleMock).toHaveBeenCalledTimes(1);
  });

  it("returns evidence focus to a section opener and falls back safely when the opener disconnects", async () => {
    const result = await loadAndRun();
    const sectionClaim = document.getElementById("automatic-report-demo-section-claim-claim-999999999999");
    const sectionArticle = sectionClaim?.closest("article");
    if (!sectionArticle) throw new Error("Expected the section claim card.");
    const sectionOpener = within(sectionArticle).getByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    });
    fireEvent.click(sectionOpener);
    let inspector = await screen.findByRole("region", {
      name: "Evidence for Cooperative discovery may be a positioning opportunity"
    });
    fireEvent.click(within(inspector).getByRole("button", { name: "Close evidence" }));
    await waitFor(() => expect(sectionOpener).toHaveFocus());

    const topOpener = within(result).getAllByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    })[0];
    fireEvent.click(topOpener);
    inspector = await screen.findByRole("region", {
      name: "Evidence for Cooperative discovery may be a positioning opportunity"
    });
    topOpener.remove();
    fireEvent.click(within(inspector).getByRole("button", { name: "Close evidence" }));
    const resultHeading = within(result).getByRole("heading", {
      name: "Synthetic automatic-report foundation",
      level: 2
    });
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(document.body).not.toHaveFocus();
  });

  it("closes the inspector before result-tab transitions and preserves keyboard focus", async () => {
    const result = await loadAndRun();
    const opener = within(result).getAllByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    })[0];
    fireEvent.click(opener);
    const drawer = await screen.findByRole("dialog", { name: "Cooperative discovery may be a positioning opportunity" });
    expect(within(drawer).getByRole("region", { name: /Evidence for/ })).toBeInTheDocument();
    fireEvent.keyDown(drawer, { key: "Escape" });
    await waitFor(() => expect(opener).toHaveFocus());
    const reportTab = within(result).getByRole("tab", { name: "Report" });
    reportTab.focus();
    fireEvent.keyDown(reportTab, { key: "End" });
    const jsonTab = within(result).getByRole("tab", { name: "JSON" });
    expect(jsonTab).toHaveAttribute("aria-selected", "true");
    expect(jsonTab).toHaveFocus();
    expect(within(result).queryByRole("region", { name: /Evidence for/ })).not.toBeInTheDocument();
    expect(within(result).getByRole("tabpanel")).toHaveAccessibleName("JSON");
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

  it("preserves prior JSON navigation after a failed rerun", async () => {
    runResearchReportExampleMock
      .mockResolvedValueOnce(envelope(createRichRun()))
      .mockResolvedValueOnce(failure<AutomaticResearchReportRunData>("The bounded fixture run failed safely."));
    const result = await loadAndRun();
    fireEvent.click(within(result).getByRole("tab", { name: "JSON" }));
    fireEvent.click(screen.getByRole("button", { name: "Run automatic report" }));
    expect(await screen.findByText("The bounded fixture run failed safely.")).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" })).toHaveAttribute("aria-selected", "true");
    expect(within(result).queryByRole("region", { name: /Evidence for/ })).not.toBeInTheDocument();
  });

  it("preserves the inspector after a failed rerun, then clears it on success", async () => {
    runResearchReportExampleMock
      .mockResolvedValueOnce(envelope(createRichRun()))
      .mockResolvedValueOnce(failure<AutomaticResearchReportRunData>("The second bounded fixture run failed safely."))
      .mockResolvedValueOnce(envelope(withTitle("Replacement synthetic title")));
    const result = await loadAndRun();
    const opener = within(result).getAllByRole("button", {
      name: "Inspect evidence for Cooperative discovery may be a positioning opportunity"
    })[0];
    // Retain controls before the modal opens: simulate an external completion,
    // rather than exposing background controls through a modal accessibility tree.
    const rerun = screen.getByRole("button", { name: "Run automatic report" });
    const reportTab = within(result).getByRole("tab", { name: "Report" });
    fireEvent.click(opener);
    fireEvent.click(rerun);
    expect(await screen.findByText("The second bounded fixture run failed safely.")).toBeInTheDocument();
    expect(reportTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("region", {
      name: "Evidence for Cooperative discovery may be a positioning opportunity"
    })).toBeInTheDocument();

    fireEvent.click(rerun);
    await waitFor(() => expect(screen.getByText("Replacement synthetic title")).toBeInTheDocument());
    const replacement = screen.getByRole("region", { name: "Synthetic automatic-report foundation result" });
    expect(within(replacement).getByRole("tab", { name: "Report" })).toHaveAttribute("aria-selected", "true");
    expect(within(replacement).queryByRole("region", { name: /Evidence for/ })).not.toBeInTheDocument();
  }, 10_000);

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

  it("rejects invalid Steam identity drafts locally and moves focus to the failing field", () => {
    render(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    const appId = screen.getByLabelText("Steam AppID");
    const title = screen.getByLabelText("Expected Steam display title");
    fireEvent.change(appId, { target: { value: "0" } });
    fireEvent.change(title, { target: { value: "Hades" } });
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    expect(screen.getByText("Enter a positive Steam AppID from 1 to 4294967295, or an exact HTTPS Steam store app link."))
      .toBeInTheDocument();
    expect(appId).toHaveFocus();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();

    fireEvent.change(appId, { target: { value: "1145360" } });
    fireEvent.change(title, { target: { value: "x".repeat(181) } });
    fireEvent.click(screen.getByRole("button", { name: "Review Steam binding" }));
    expect(screen.getByText(
      "Enter the expected Steam display title within 180 characters and 720 UTF-8 bytes."
    )).toBeInTheDocument();
    expect(title).toHaveFocus();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });
  it("reviews and confirms a Steam binding without requests, then exposes one G10B action", async () => {
    const onConfirm = vi.fn();
    const view = render(<AutomaticResearchReportWorkspace
      onConfirmSteamBinding={onConfirm}
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    expect(screen.getByRole("button", { name: "Generate profile report" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Steam AppID"), { target: { value: "1145360" } });
    fireEvent.change(screen.getByLabelText("Expected Steam display title"), {
      target: { value: "Synthetic Quest" }
    });
    const review = screen.getByRole("button", { name: "Review Steam binding" });
    fireEvent.click(review);
    expect(screen.getByRole("alertdialog", { name: "Confirm this Steam Store binding?" }))
      .toBeInTheDocument();
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).not.toHaveBeenCalled();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(review).toHaveFocus());
    fireEvent.click(review);
    fireEvent.click(screen.getByRole("button", { name: "Confirm binding" }));
    expect(onConfirm).toHaveBeenCalledWith(1145360, "Synthetic Quest");
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).not.toHaveBeenCalled();

    view.rerender(<AutomaticResearchReportWorkspace
      onConfirmSteamBinding={onConfirm}
      selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject}
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    const generate = screen.getByRole("button", { name: "Generate report" });
    await waitFor(() => expect(generate).toHaveFocus());
    expect(screen.getByText("Steam binding confirmed")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate limited report" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate bilingual player-feedback report" }))
      .not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Generate report" })).toHaveLength(1);
    expect(screen.getByText(/Any unavailable review coverage is reported explicitly/))
      .toBeInTheDocument();
    expect(screen.getByText("Independent triangulation").nextSibling).toHaveTextContent("False");
    fireEvent.click(generate);

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbSteamPlayerFeedbackResearchReportMock.mock.calls[0][0])
      .toEqual(selectedIgdbSteamResearchObject);
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
    expect(within(result).getByRole("heading", { name: "Bounded review-pair coverage" }))
      .toBeInTheDocument();
  });

  it("keeps full review coverage and failed reruns on G10B without a G9B fallback", async () => {
    render(<BoundSteamWorkspace />);
    expect(screen.getByText("Bounded bilingual player-feedback scope")).toBeInTheDocument();
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).not.toHaveBeenCalled();

    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbSteamPlayerFeedbackResearchReportMock.mock.calls[0][0])
      .toEqual(selectedIgdbSteamResearchObject);
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
    const english = within(result).getByRole("heading", { name: "English pair" }).parentElement;
    const schinese = within(result).getByRole("heading", {
      name: "Simplified Chinese pair"
    }).parentElement;
    expect(english).not.toBeNull();
    expect(schinese).not.toBeNull();
    expect(within(english as HTMLElement).getAllByText("4")).toHaveLength(2);
    expect(within(schinese as HTMLElement).getAllByText("4")).toHaveLength(2);

    fireEvent.click(within(result).getByRole("tab", { name: "JSON" }));
    runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValueOnce(
      failure<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
        "The bilingual player-feedback report failed atomically."
      )
    );
    fireEvent.click(generate);
    expect(await screen.findByText(
      "The bilingual player-feedback report failed atomically."
    )).toBeInTheDocument();
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
    expect(result).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" }))
      .toHaveAttribute("aria-selected", "true");
  }, 10_000);

  it("keeps unavailable review coverage in the G10B workflow without a G9B fallback", async () => {
    const unavailable = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    unavailable.coverage.source_count = 2;
    unavailable.coverage.collected_dimensions = [
      "identity_and_profile_metadata",
      "official_product_description"
    ];
    unavailable.coverage.player_feedback.language_pairs[0] = {
      ...unavailable.coverage.player_feedback.language_pairs[0],
      status: "source_unavailable",
      strata: []
    };
    unavailable.coverage.player_feedback.language_pairs[1] = {
      ...unavailable.coverage.player_feedback.language_pairs[1],
      status: "source_unavailable",
      strata: []
    };
    unavailable.json_export.source_records = unavailable.json_export.source_records.slice(0, 2);
    runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValueOnce(envelope(unavailable));

    render(<BoundSteamWorkspace />);
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    const coverageHeading = within(result).getByRole("heading", {
      name: "Bounded review-pair coverage"
    });
    expect(within(coverageHeading.parentElement as HTMLElement)
      .getAllByText("Source unavailable")).toHaveLength(2);
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });

  it("keeps a direct player-feedback report completed while rendering a pair warning", async () => {
    const run = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    run.coverage.source_count = 4;
    run.coverage.player_feedback.language_pairs[0] = {
      ...run.coverage.player_feedback.language_pairs[0],
      status: "source_unavailable",
      strata: []
    };
    const warning = "The English Steam review pair was unavailable because its positive stratum request timed out. The pair was omitted atomically.";
    runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValueOnce({
      data: run,
      warnings: [{ category: "steam_review_pair_unavailable", message: warning }],
      errors: []
    });
    const focusMock = vi.spyOn(HTMLElement.prototype, "focus");
    render(<BoundSteamWorkspace />);
    scrollIntoViewMock.mockClear();
    focusMock.mockClear();

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    expect(screen.getByText(warning)).toBeInTheDocument();
    expect(within(result).getByRole("heading", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report"
    })).toBeInTheDocument();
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
    expect(screen.queryByText("Report generation failed")).not.toBeInTheDocument();
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });

  it("keeps a direct player-feedback report completed while rendering an item-omission warning", async () => {
    const run = createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    const warning = "The Simplified Chinese negative Steam review stratum omitted 2 returned items because their language or recommendation polarity did not match the requested stratum. Only matching items remained eligible for projection.";
    runIgdbSteamPlayerFeedbackResearchReportMock.mockResolvedValueOnce({
      data: run,
      warnings: [{
        category: "steam_review_item_contract_omission",
        message: warning
      }],
      errors: []
    });
    render(<BoundSteamWorkspace />);

    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    expect(screen.getByText(warning)).toBeInTheDocument();
    const coverageHeading = within(result).getByRole("heading", {
      name: "Bounded review-pair coverage"
    });
    expect(within(coverageHeading.parentElement as HTMLElement)
      .getAllByText("Collected")).toHaveLength(2);
    const resultHeading = document.getElementById("automatic-report-workspace-result-heading");
    expect(resultHeading).not.toBeNull();
    await waitFor(() => expect(resultHeading).toHaveFocus());
    expect(screen.queryByText("Report generation failed")).not.toBeInTheDocument();
    expect(runIgdbSteamPlayerFeedbackResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });

  it("keeps binding changes enabled during generation and aborts the stale composite run", async () => {
    const pending = deferred<ApiEnvelope<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>>();
    runIgdbSteamPlayerFeedbackResearchReportMock.mockReturnValueOnce(pending.promise);
    render(<BoundSteamWorkspace />);
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));
    const signal = runIgdbSteamPlayerFeedbackResearchReportMock.mock.calls[0][1] as AbortSignal;
    const change = screen.getByRole("button", { name: "Change binding" });
    expect(change).toBeEnabled();
    fireEvent.click(change);
    expect(signal.aborted).toBe(true);
    expect(screen.getByRole("button", { name: "Review Steam binding" })).toBeInTheDocument();
    await act(async () => pending.resolve(
      envelope(createSelectedIgdbSteamPlayerFeedbackResearchReportRunData())
    ));
    expect(screen.queryByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    })).not.toBeInTheDocument();
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });

  it("preserves the prior composite result and tab after a failed rerun", async () => {
    runIgdbSteamPlayerFeedbackResearchReportMock
      .mockResolvedValueOnce(envelope(
        createSelectedIgdbSteamPlayerFeedbackResearchReportRunData()
      ))
      .mockResolvedValueOnce(failure<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
        "The Steam-bound report failed atomically."
      ));
    render(<BoundSteamWorkspace />);
    const generate = screen.getByRole("button", { name: "Generate report" });
    fireEvent.click(generate);
    const result = await screen.findByRole("region", {
      name: "Synthetic Quest — Limited bilingual player-feedback research report result"
    });
    fireEvent.click(within(result).getByRole("tab", { name: "JSON" }));
    fireEvent.click(generate);
    expect(await screen.findByText("The Steam-bound report failed atomically."))
      .toBeInTheDocument();
    expect(result).toBeInTheDocument();
    expect(within(result).getByRole("tab", { name: "JSON" }))
      .toHaveAttribute("aria-selected", "true");
    expect(runIgdbSteamStoreResearchReportMock).not.toHaveBeenCalled();
  });
  it("generates only on the selected-game action and preserves exact current-response downloads", async () => {
    const createObjectURL = vi.fn().mockReturnValueOnce("blob:selected-markdown").mockReturnValueOnce("blob:selected-json");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const downloads: Array<{ filename: string; href: string }> = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloads.push({ filename: this.download, href: this.href });
    });
    const run = createSelectedIgdbResearchReportRunData();
    runIgdbGameProfileResearchReportMock.mockResolvedValue(envelope(run));
    render(<AutomaticResearchReportWorkspace
      active
      selectedResearchObject={selectedIgdbResearchObject}
    />);
    expect(await screen.findByText("IGDB ID 1942 · selection revision 7")).toBeInTheDocument();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest automatic research report result"
    });
    expect(runIgdbGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runIgdbGameProfileResearchReportMock.mock.calls[0][0]).toEqual(
      selectedIgdbResearchObject
    );
    expect(within(result).getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Report", "Evidence", "Markdown", "JSON"
    ]);
    expect(within(result).getByText("openai / online")).toBeInTheDocument();
    expect(within(result).getByText(/third-party database/)).toBeInTheDocument();

    fireEvent.click(within(result).getByRole("button", { name: "Download automatic report Markdown" }));
    fireEvent.click(within(result).getByRole("button", { name: "Download automatic report JSON" }));
    expect(downloads).toEqual([
      { filename: "synthetic-quest-igdb-1942-automatic-report.md", href: "blob:selected-markdown" },
      { filename: "synthetic-quest-igdb-1942-automatic-report.json", href: "blob:selected-json" }
    ]);
    const markdownBlob = createObjectURL.mock.calls[0][0] as Blob;
    const jsonBlob = createObjectURL.mock.calls[1][0] as Blob;
    expect(markdownBlob.type).toBe("text/markdown;charset=utf-8");
    expect(jsonBlob.type).toBe("application/json;charset=utf-8");
    await expect(readBlob(markdownBlob)).resolves.toBe(run.rendered_markdown);
    await expect(readBlob(jsonBlob)).resolves.toBe(`${JSON.stringify(run.json_export, null, 2)}\n`);
    expect(revokeObjectURL.mock.calls).toEqual([["blob:selected-markdown"], ["blob:selected-json"]]);
  });

  it("keeps a generated report visible when history capture fails and shows the warning", async () => {
    const run = createSelectedIgdbResearchReportRunData();
    run.history_capture = "save_failed";
    runIgdbGameProfileResearchReportMock.mockResolvedValue({
      data: run,
      warnings: [{
        category: "report_history_capture",
        message: "The report was generated successfully, but it could not be saved to automatic-report history."
      }],
      errors: []
    });
    const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
    render(<AutomaticResearchReportWorkspace
      active
      selectedResearchObject={selectedIgdbResearchObject}
    />);

    fireEvent.click(await screen.findByRole("button", { name: "Generate profile report" }));

    const result = await screen.findByRole("region", {
      name: "Synthetic Quest automatic research report result"
    });
    expect(within(result).getByText("Current response available; history save failed"))
      .toBeInTheDocument();
    expect(screen.getByText(
      "The report was generated successfully, but it could not be saved to automatic-report history."
    )).toBeInTheDocument();
    expect(within(result).getByText("Synthetic Quest automatic research report"))
      .toBeInTheDocument();
    expect(setItemSpy).not.toHaveBeenCalled();
  });

  it("aborts and clears only a stale selected-game result when selection revision changes", async () => {
    const pending = deferred<ApiEnvelope<SelectedIgdbAutomaticResearchReportRunData>>();
    runIgdbGameProfileResearchReportMock.mockReturnValueOnce(pending.promise);
    const view = render(<AutomaticResearchReportWorkspace
      active
      selectedResearchObject={selectedIgdbResearchObject}
    />);
    fireEvent.click(await screen.findByRole("button", {
      name: "Generate profile report"
    }));
    const signal = runIgdbGameProfileResearchReportMock.mock.calls[0][1] as AbortSignal;
    expect(signal.aborted).toBe(false);
    view.rerender(<AutomaticResearchReportWorkspace
      active
      selectedResearchObject={{ ...selectedIgdbResearchObject, selectionRevision: 8 }}
    />);
    expect(signal.aborted).toBe(true);
    await act(async () => pending.resolve(envelope(createSelectedIgdbResearchReportRunData())));
    expect(screen.queryByRole("region", {
      name: "Synthetic Quest automatic research report result"
    })).not.toBeInTheDocument();

    runResearchReportExampleMock.mockResolvedValueOnce(envelope(createRichRun()));
    fireEvent.click(screen.getByRole("button", { name: "Run automatic report" }));
    const exampleResult = await screen.findByRole("region", {
      name: "Synthetic automatic-report foundation result"
    });
    view.rerender(<AutomaticResearchReportWorkspace
      active
      selectedResearchObject={null}
    />);
    expect(exampleResult).toBeInTheDocument();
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
  it("keeps the selected-game primary surface free of checked-in catalogue requests and content", () => {
    render(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);

    expect(screen.getByRole("heading", { name: "One-source game profile" })).toBeInTheDocument();
    expect(screen.getByText("One exact-ID IGDB game profile")).toBeInTheDocument();
    expect(screen.getByText(/Player feedback, competitor research, market data/)).toBeInTheDocument();
    expect(screen.getByText(/Capture status is returned after generation/)).toBeInTheDocument();
    expect(screen.getByText(/may capture only the validated final public report/))
      .toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate profile report" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Automatic report technical demo" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Checked-in report examples" }))
      .not.toBeInTheDocument();
    expect(listResearchReportExamplesMock).not.toHaveBeenCalled();
    expect(runIgdbGameProfileResearchReportMock).not.toHaveBeenCalled();
  });

  it("isolates the checked-in demo surface from the selected-game panel and loads its catalogue once", async () => {
    const view = render(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="examples"
    />);

    expect(await screen.findByRole("heading", { name: "Synthetic automatic-report foundation" }))
      .toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Automatic report technical demo" }))
      .toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "One-source game profile" }))
      .not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate profile report" }))
      .not.toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
    expect(runResearchReportExampleMock).not.toHaveBeenCalled();

    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="hidden"
    />);
    expect(screen.queryByRole("heading", { name: "Automatic report technical demo" }))
      .not.toBeInTheDocument();
    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="examples"
    />);
    expect(screen.getByRole("heading", { name: "Automatic report technical demo" }))
      .toBeInTheDocument();
    expect(listResearchReportExamplesMock).toHaveBeenCalledTimes(1);
  });

  it("preserves a selected current response and its tab across hidden and demo-surface round trips", async () => {
    const view = render(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    fireEvent.click(screen.getByRole("button", { name: "Generate profile report" }));
    const resultName = "Synthetic Quest automatic research report result";
    const result = await screen.findByRole("region", { name: resultName });
    fireEvent.click(within(result).getByRole("tab", { name: "Markdown" }));
    expect(within(result).getByRole("tab", { name: "Markdown" }))
      .toHaveAttribute("aria-selected", "true");

    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="hidden"
    />);
    expect(screen.queryByRole("region", { name: resultName })).not.toBeInTheDocument();
    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="examples"
    />);
    expect(await screen.findByRole("heading", { name: "Synthetic automatic-report foundation" }))
      .toBeInTheDocument();
    expect(screen.queryByRole("region", { name: resultName })).not.toBeInTheDocument();
    view.rerender(<AutomaticResearchReportWorkspace
      selectedResearchObject={selectedIgdbResearchObject}
      surface="selected"
    />);
    const restored = screen.getByRole("region", { name: resultName });
    expect(within(restored).getByRole("tab", { name: "Markdown" }))
      .toHaveAttribute("aria-selected", "true");
    expect(runIgdbGameProfileResearchReportMock).toHaveBeenCalledTimes(1);
    expect(runResearchReportExampleMock).not.toHaveBeenCalled();
  });
});

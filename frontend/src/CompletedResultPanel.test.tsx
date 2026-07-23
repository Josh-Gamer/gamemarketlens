import { createRef, useState } from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  CompletedResultPanel,
  type CompletedResultPanelHandle,
  type ResultTab
} from "./CompletedResultPanel";
import type { CompletedRunData, JsonObject } from "./types";

function structuredResultJson(): JsonObject {
  return {
    schema_version: "3c.3",
    normalized_inputs: {
      game: {
        name: "Project Aurora", genre: "Action roguelike", platforms: ["PC"],
        target_market: "North America", audience: "Core players",
        business_question: "Which supplied signals deserve follow-up?",
        source_label: "Supplied project scope"
      },
      competitors: [{
        name: "Rival One", genre: "Action roguelike", platforms: ["PC"],
        positioning: "Fast repeat runs", differentiators: ["Weapon variety"],
        source_label: "Competitor source", source_url: "https://example.com/rival",
        source_type: null, evidence_id: "cmp-111111111111"
      }],
      player_feedback: [{
        text: "Combat variety supports another run.", source_label: "Feedback source",
        source_url: null, source_type: null, evidence_id: "fb-222222222222"
      }]
    },
    competitor_summary: {
      overview: "The supplied set emphasizes repeat-run combat.",
      claims: [{ text: "Rival One emphasizes fast runs.", evidence_ids: ["cmp-111111111111"] }],
      provider: "mock", model: "deterministic-mock-v1", prompt_version: "mock-v1"
    },
    player_feedback_themes: [{
      title: "Combat variety", sentiment: "positive",
      analysis: "The supplied feedback links variety with replay interest.",
      evidence_ids: ["fb-222222222222"], classification: "analysis_inference"
    }],
    opportunities_and_risks: [{
      kind: "opportunity", title: "Validate replay depth",
      analysis: "The bounded set supports follow-up validation.",
      evidence_ids: ["fb-222222222222"], classification: "analysis_inference"
    }, {
      kind: "risk", title: "Bounded sample",
      analysis: "The sample is not representative.",
      evidence_ids: ["cmp-111111111111"], classification: "analysis_inference"
    }],
    recommendation_candidates: [{
      title: "Research replay depth", classification: "analysis/inference",
      recommendation_type: "research_followup_candidate",
      rationale: "The supplied evidence supports further validation.",
      caveat: "This bounded dataset is not representative research.",
      supporting_evidence_ids: ["fb-222222222222"], derived_from: ["Validate replay depth"]
    }],
    executive_snapshot: {
      classification: "analysis/inference", items: [],
      coverage_note: "No supported primary item was selected from this bounded set."
    }
  };
}

const data: CompletedRunData = {
  rendered_markdown: "# Download report",
  json_export: structuredResultJson(),
  run_metadata: {
    schema_version: "3c.3", generated_at: "2026-07-11T00:00:00Z",
    provider: "mock", model: null, prompt_version: null, provider_mode: "offline"
  },
  analysis_trace: { provider: "mock" }, executive_snapshot: { classification: "analysis/inference" },
  evidence_audit: [{ review_marker: "retained audit" }], source_register: [{ review_marker: "retained sources" }]
};
function ResultHarness() {
  const [tab, setTab] = useState<ResultTab>("review");
  return <CompletedResultPanel activeTab={tab} data={data} errors={[]}
    identity={{ eyebrow: "Custom analysis", title: "Reviewed title",
      markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json",
      idPrefix: "result-a11y" }}
    onTabChange={setTab} warnings={[]} />;
}
function ResultDataHarness({ runData }: { runData: CompletedRunData }) {
  const [tab, setTab] = useState<ResultTab>("review");
  return <CompletedResultPanel activeTab={tab} data={runData} errors={[]}
    identity={{ eyebrow: "Custom analysis", title: "Lifecycle result",
      markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json",
      idPrefix: "lifecycle-result" }}
    onTabChange={setTab} warnings={[]} />;
}
function DualResultHarness() {
  const [exampleTab, setExampleTab] = useState<ResultTab>("review");
  const [customTab, setCustomTab] = useState<ResultTab>("review");
  return <>
    <CompletedResultPanel activeTab={exampleTab} data={data} errors={[]}
      identity={{ eyebrow: "Example analysis", title: "Hades",
        markdownFilename: "example-report.md", jsonFilename: "example-export.json",
        idPrefix: "example-result" }}
      onTabChange={setExampleTab} warnings={[]} />
    <CompletedResultPanel activeTab={customTab} data={data} errors={[]}
      identity={{ eyebrow: "Custom analysis", title: "Custom test",
        markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json",
        idPrefix: "custom-result" }}
      onTabChange={setCustomTab} warnings={[]} />
  </>;
}
function MalformedResultHarness() {
  const [tab, setTab] = useState<ResultTab>("review");
  return <CompletedResultPanel activeTab={tab} data={{ ...data, json_export: { schema_version: "3c.3" } }}
    errors={[]} identity={{ eyebrow: "Custom analysis", title: "Malformed review",
      markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json",
      idPrefix: "malformed-result" }} onTabChange={setTab} warnings={[]} />;
}
describe("CompletedResultPanel downloads", () => {
  it("uses fixed filenames, current-response Blobs, and immediately revokes URLs", () => {
    const createObjectURL = vi.fn().mockReturnValueOnce("blob:markdown").mockReturnValueOnce("blob:json");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const downloads: Array<{ filename: string; href: string }> = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      downloads.push({ filename: this.download, href: this.href });
    });
    render(<CompletedResultPanel activeTab="markdown" data={data} errors={[]}
      identity={{ eyebrow: "Custom analysis", title: "Reviewed title",
        markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json", idPrefix: "download-test" }}
      onTabChange={() => undefined} warnings={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Download Markdown" }));
    fireEvent.click(screen.getByRole("button", { name: "Download JSON" }));
    const markdownBlob = createObjectURL.mock.calls[0][0] as Blob;
    const jsonBlob = createObjectURL.mock.calls[1][0] as Blob;
    expect(markdownBlob.type).toBe("text/markdown;charset=utf-8");
    expect(markdownBlob.size).toBe(new Blob([data.rendered_markdown]).size);
    expect(jsonBlob.type).toBe("application/json;charset=utf-8");
    expect(jsonBlob.size).toBe(new Blob([JSON.stringify(data.json_export, null, 2)]).size);
    expect(downloads).toEqual([
      { filename: "custom-analysis-report.md", href: "blob:markdown" },
      { filename: "custom-analysis-export.json", href: "blob:json" }
    ]);
    expect(revokeObjectURL.mock.calls).toEqual([["blob:markdown"], ["blob:json"]]);
  });

  it("keeps six tabs associated to one panel and supports the full keyboard model", () => {
    render(<ResultHarness />);
    const tabs = screen.getAllByRole("tab");
    const panel = screen.getByRole("tabpanel");
    expect(tabs.map((tab) => tab.textContent)).toEqual([
      "Review", "Markdown", "JSON", "Trace", "Audit", "Sources"
    ]);
    expect(screen.getByRole("heading", { name: "Executive snapshot" })).toBeInTheDocument();
    for (const tab of tabs) {
      expect(tab).toHaveAttribute("aria-controls", "result-a11y-panel");
      expect(document.getElementById(tab.getAttribute("aria-controls")!)).toBe(panel);
    }
    function expectActive(name: string): HTMLElement {
      const active = screen.getByRole("tab", { name });
      for (const tab of tabs) {
        expect(tab).toHaveAttribute("aria-selected", String(tab === active));
        expect(tab).toHaveAttribute("tabindex", tab === active ? "0" : "-1");
      }
      expect(panel).toHaveAttribute("aria-labelledby", active.id);
      return active;
    }

    const review = expectActive("Review");
    review.focus();
    fireEvent.keyDown(review, { key: "ArrowRight" });
    const markdown = expectActive("Markdown");
    expect(markdown).toHaveFocus();

    fireEvent.keyDown(markdown, { key: "ArrowLeft" });
    expect(expectActive("Review")).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("tab", { name: "Review" }), { key: "ArrowLeft" });
    const wrappedSources = expectActive("Sources");
    expect(wrappedSources).toHaveFocus();

    fireEvent.keyDown(wrappedSources, { key: "ArrowRight" });
    expect(expectActive("Review")).toHaveFocus();

    fireEvent.click(screen.getByRole("tab", { name: "Trace" }));
    const trace = expectActive("Trace");
    expect(screen.getByRole("heading", { name: "Analysis Trace" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Executive Snapshot" })).toBeInTheDocument();
    expect(screen.getByText(/"provider": "mock"/)).toBeInTheDocument();
    expect(screen.getByText(/"classification": "analysis\/inference"/)).toBeInTheDocument();

    fireEvent.keyDown(trace, { key: "Home" });
    expect(expectActive("Review")).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("tab", { name: "Review" }), { key: "End" });
    expect(expectActive("Sources")).toHaveFocus();

    fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
    expectActive("Markdown");
    expect(screen.getByText("# Download report")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expectActive("JSON");
    expect(screen.getByText(/"schema_version": "3c.3"/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Audit" }));
    expectActive("Audit");
    expect(screen.getByText(/"review_marker": "retained audit"/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Sources" }));
    expectActive("Sources");
    expect(screen.getByText(/"review_marker": "retained sources"/)).toBeInTheDocument();
  });

  it("keeps evidence inspection inside Review without changing the six raw escape-hatch tabs", () => {
    render(<ResultHarness />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(6);
    expect(screen.queryByRole("tab", { name: "Evidence" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeEnabled();

    const trigger = screen.getAllByRole("button", { name: "View evidence cmp-111111111111" })[0];
    fireEvent.click(trigger);
    const inspector = screen.getByRole("region", { name: "Evidence detail" });
    expect(inspector.id).toBe("result-a11y-review-evidence-inspector");
    expect(trigger).toHaveAttribute("aria-controls", inspector.id);
    expect(trigger).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(screen.getByText(/"schema_version": "3c.3"/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Review" }));
    expect(screen.queryByRole("region", { name: "Evidence detail" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("tab")).toHaveLength(6);
  });

  it("retains decision triage across raw tabs and clears before rendering a replacement response", async () => {
    const { rerender } = render(<ResultDataHarness runData={data} />);
    const summary = screen.getByRole("region", { name: "Analyst shortlist" });
    const opportunity = screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate replay depth" to Analyst shortlist'
    });
    fireEvent.click(opportunity);
    fireEvent.change(within(summary).getByRole("combobox", {
      name: 'Disposition for opportunity 1 "Validate replay depth"'
    }), { target: { value: "advance" } });
    fireEvent.change(within(summary).getByRole("textbox", {
      name: 'Analyst note for opportunity 1 "Validate replay depth" (optional)'
    }), { target: { value: "Private current-response rationale" } });
    expect(opportunity).toBeChecked();
    expect(within(summary).getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();

    for (const tabName of ["Markdown", "JSON", "Trace", "Audit", "Sources"] as const) {
      fireEvent.click(screen.getByRole("tab", { name: tabName }));
      const rawPanel = screen.getByRole("tabpanel");
      expect(rawPanel).not.toHaveTextContent("Private current-response rationale");
      expect(rawPanel).not.toHaveTextContent("Analyst shortlist");
      expect(rawPanel).not.toHaveTextContent("decisionTriageState");
      expect(rawPanel).not.toHaveTextContent("analyst_note");
      expect(rawPanel).not.toHaveTextContent("disposition");
    }
    fireEvent.click(screen.getByRole("tab", { name: "Review" }));
    expect(screen.getByRole("checkbox", {
      name: 'Remove opportunity 1 "Validate replay depth" from Analyst shortlist and discard its current-response disposition and analyst note'
    })).toBeChecked();
    expect(within(summary).getByRole("combobox")).toHaveValue("advance");
    expect(within(summary).getByRole("textbox")).toHaveValue("Private current-response rationale");

    const replacementJson = structuredResultJson();
    (replacementJson.opportunities_and_risks as JsonObject[])[0] = {
      ...((replacementJson.opportunities_and_risks as JsonObject[])[0]),
      title: "Replacement response opportunity"
    };
    const replacement: CompletedRunData = {
      ...data,
      json_export: replacementJson,
      run_metadata: { ...data.run_metadata, generated_at: "2026-07-12T00:00:00Z" }
    };
    rerender(<ResultDataHarness runData={replacement} />);
    expect(screen.getByText("0 selected, 0 assessed, 0 not assessed")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: /Analyst note/ })).not.toBeInTheDocument();
    expect(screen.queryByText("Private current-response rationale")).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Replacement response opportunity" to Analyst shortlist'
    })).not.toBeChecked());
  });

  it("keeps downloads and raw tabs available when structured Review fails closed", () => {
    render(<MalformedResultHarness />);
    expect(screen.getByRole("heading", { name: "Structured review unavailable" })).toBeInTheDocument();
    expect(screen.getByText(/Raw views and current-response downloads remain available/i)).toBeInTheDocument();
    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Review", "Markdown", "JSON", "Trace", "Audit", "Sources"
    ]);
    expect(screen.getByRole("button", { name: "Download Markdown" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download JSON" })).toBeEnabled();
    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expect(screen.getByText(/"schema_version": "3c.3"/)).toBeInTheDocument();
  });

  it("still keeps example and custom result IDs unique and locally associated", () => {
    const { container } = render(<DualResultHarness />);
    const ids = [...container.querySelectorAll<HTMLElement>("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);

    const exampleResult = within(screen.getByRole("region", { name: "Hades result" }));
    const customResult = within(screen.getByRole("region", { name: "Custom test result" }));
    fireEvent.click(exampleResult.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate replay depth" to Analyst shortlist'
    }));
    const exampleSummary = within(exampleResult.getByRole("region", { name: "Analyst shortlist" }));
    const customSummary = within(customResult.getByRole("region", { name: "Analyst shortlist" }));
    fireEvent.change(exampleSummary.getByRole("combobox"), { target: { value: "hold" } });
    fireEvent.change(exampleSummary.getByRole("textbox"), { target: { value: "Example-only note" } });
    expect(exampleSummary.getByText("1 selected, 1 assessed, 0 not assessed")).toBeInTheDocument();
    expect(customSummary.getByText("0 selected, 0 assessed, 0 not assessed")).toBeInTheDocument();
    expect(customSummary.queryByRole("combobox")).not.toBeInTheDocument();
    expect(customSummary.queryByRole("textbox")).not.toBeInTheDocument();
    expect(customResult.queryByText("Example-only note")).not.toBeInTheDocument();

    for (const [regionName, prefix] of [
      ["Hades result", "example-result"],
      ["Custom test result", "custom-result"]
    ] as const) {
      const region = screen.getByRole("region", { name: regionName });
      const scoped = within(region);
      const tabs = scoped.getAllByRole("tab");
      const panel = scoped.getByRole("tabpanel");
      expect(panel.id).toBe(prefix + "-panel");
      expect(panel).toHaveAttribute("aria-labelledby", prefix + "-tab-review");
      for (const tab of tabs) {
        expect(tab.id.startsWith(prefix + "-tab-")).toBe(true);
        expect(tab).toHaveAttribute("aria-controls", panel.id);
        expect(document.getElementById(tab.getAttribute("aria-controls")!)).toBe(panel);
      }
    }
  });

  it("keeps triage authoritative locally and exposes an immutable save-time capture", async () => {
    const ref = createRef<CompletedResultPanelHandle>();
    const availability = vi.fn();
    render(<CompletedResultPanel activeTab="review" data={data} errors={[]}
      identity={{ eyebrow: "Custom analysis", title: "Capture test",
        markdownFilename: "report.md", jsonFilename: "export.json", idPrefix: "capture-test" }}
      onDecisionContinuityAvailabilityChange={availability}
      onTabChange={() => undefined} ref={ref} warnings={[]} />);

    await waitFor(() => expect(availability).toHaveBeenLastCalledWith({
      available: false, shortlistedCount: 0
    }));
    expect(ref.current?.captureDecisionContinuity()).toEqual({ status: "unavailable" });

    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate replay depth" to Analyst shortlist'
    }));
    const shortlist = screen.getByRole("region", { name: "Analyst shortlist" });
    fireEvent.change(within(shortlist).getByRole("combobox"), {
      target: { value: "advance" }
    });
    fireEvent.change(within(shortlist).getByRole("textbox"), {
      target: { value: "  save-time note\n" }
    });
    await waitFor(() => expect(availability).toHaveBeenLastCalledWith({
      available: true, shortlistedCount: 1
    }));

    const capture = ref.current?.captureDecisionContinuity();
    expect(capture).toEqual({
      status: "available",
      capture: {
        json_export: data.json_export,
        triage_items: [{
          item_key: "opportunity:0",
          disposition: "advance",
          note: "  save-time note\n"
        }]
      }
    });
    expect(within(shortlist).getByRole("textbox")).toHaveValue("  save-time note\n");
    expect(ref.current?.captureDecisionContinuity()).toEqual(capture);
    expect(availability.mock.calls.every(([value]) =>
      Object.keys(value as object).sort().join(",") === "available,shortlistedCount"
    )).toBe(true);
  });

  it("re-publishes review availability for a replacement completed result", async () => {
    const availability = vi.fn();
    const identity = {
      eyebrow: "Custom analysis", title: "Replacement capture test",
      markdownFilename: "report.md", jsonFilename: "export.json", idPrefix: "replacement-capture-test"
    };
    const { rerender } = render(<CompletedResultPanel activeTab="review" data={data} errors={[]}
      identity={identity} onDecisionContinuityAvailabilityChange={availability}
      onTabChange={() => undefined} warnings={[]} />);

    fireEvent.click(screen.getByRole("checkbox", {
      name: 'Add opportunity 1 "Validate replay depth" to Analyst shortlist'
    }));
    await waitFor(() => expect(availability).toHaveBeenLastCalledWith({
      available: true, shortlistedCount: 1
    }));

    const replacementData = { ...data, rendered_markdown: `${data.rendered_markdown}\nreplacement` };
    rerender(<CompletedResultPanel activeTab="review" data={replacementData} errors={[]}
      identity={identity} onDecisionContinuityAvailabilityChange={availability}
      onTabChange={() => undefined} warnings={[]} />);
    await waitFor(() => expect(availability).toHaveBeenLastCalledWith({
      available: false, shortlistedCount: 0
    }));
    const replacementToggle = await screen.findByRole("checkbox", {
      name: 'Add opportunity 1 "Validate replay depth" to Analyst shortlist'
    });
    fireEvent.click(replacementToggle);
    await waitFor(() => expect(availability).toHaveBeenLastCalledWith({
      available: true, shortlistedCount: 1
    }));
  });
});

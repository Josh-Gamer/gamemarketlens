import { useState } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CompletedResultPanel } from "./CompletedResultPanel";
import type { CompletedRunData } from "./types";

const data: CompletedRunData = {
  rendered_markdown: "# Download report",
  json_export: { schema_version: "3c.3", markdown: "# Download report" },
  run_metadata: {
    schema_version: "3c.3", generated_at: "2026-07-11T00:00:00Z",
    provider: "mock", model: null, prompt_version: null, provider_mode: "offline"
  },
  analysis_trace: { provider: "mock" }, executive_snapshot: { classification: "analysis/inference" }, evidence_audit: [], source_register: []
};
function ResultHarness() {
  const [tab, setTab] = useState<"markdown" | "json" | "trace" | "audit" | "sources">("markdown");
  return <CompletedResultPanel activeTab={tab} data={data} errors={[]}
    identity={{ eyebrow: "Custom analysis", title: "Reviewed title",
      markdownFilename: "custom-analysis-report.md", jsonFilename: "custom-analysis-export.json",
      idPrefix: "result-a11y" }}
    onTabChange={setTab} warnings={[]} />;
}
function DualResultHarness() {
  const [exampleTab, setExampleTab] = useState<"markdown" | "json" | "trace" | "audit" | "sources">("markdown");
  const [customTab, setCustomTab] = useState<"markdown" | "json" | "trace" | "audit" | "sources">("markdown");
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

  it("keeps five tabs associated to one panel and supports the full keyboard model", () => {
    render(<ResultHarness />);
    const tabs = screen.getAllByRole("tab");
    const panel = screen.getByRole("tabpanel");
    expect(tabs.map((tab) => tab.textContent)).toEqual(["Markdown", "JSON", "Trace", "Audit", "Sources"]);
    expect(screen.queryByRole("tab", { name: "Executive Snapshot" })).not.toBeInTheDocument();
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

    const markdown = expectActive("Markdown");
    markdown.focus();
    fireEvent.keyDown(markdown, { key: "ArrowRight" });
    const json = expectActive("JSON");
    expect(json).toHaveFocus();

    fireEvent.keyDown(json, { key: "ArrowLeft" });
    expect(expectActive("Markdown")).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("tab", { name: "Markdown" }), { key: "ArrowLeft" });
    const wrappedSources = expectActive("Sources");
    expect(wrappedSources).toHaveFocus();

    fireEvent.keyDown(wrappedSources, { key: "ArrowRight" });
    expect(expectActive("Markdown")).toHaveFocus();

    fireEvent.click(screen.getByRole("tab", { name: "Trace" }));
    const trace = expectActive("Trace");
    expect(screen.getByRole("heading", { name: "Analysis Trace" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Executive Snapshot" })).toBeInTheDocument();
    expect(screen.getByText(/"provider": "mock"/)).toBeInTheDocument();
    expect(screen.getByText(/"classification": "analysis\/inference"/)).toBeInTheDocument();

    fireEvent.keyDown(trace, { key: "Home" });
    expect(expectActive("Markdown")).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("tab", { name: "Markdown" }), { key: "End" });
    expect(expectActive("Sources")).toHaveFocus();
  });

  it("keeps example and custom result IDs unique and locally associated", () => {
    const { container } = render(<DualResultHarness />);
    const ids = [...container.querySelectorAll<HTMLElement>("[id]")].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);

    for (const [regionName, prefix] of [
      ["Hades result", "example-result"],
      ["Custom test result", "custom-result"]
    ] as const) {
      const region = screen.getByRole("region", { name: regionName });
      const scoped = within(region);
      const tabs = scoped.getAllByRole("tab");
      const panel = scoped.getByRole("tabpanel");
      expect(panel.id).toBe(prefix + "-panel");
      expect(panel).toHaveAttribute("aria-labelledby", prefix + "-tab-markdown");
      for (const tab of tabs) {
        expect(tab.id.startsWith(prefix + "-tab-")).toBe(true);
        expect(tab).toHaveAttribute("aria-controls", panel.id);
        expect(document.getElementById(tab.getAttribute("aria-controls")!)).toBe(panel);
      }
    }
  });
});

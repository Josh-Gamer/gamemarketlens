import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { HistoricalAutomaticResearchReportResult } from
  "./HistoricalAutomaticResearchReportResult";
import type { AutomaticReportHistoryReadData } from "./automaticReportHistory";
import {
  createCombinedHistoryReadData,
  createPlayerFeedbackBrowserHistoryReadData
} from "./test/automaticReportHistoryFixture";
import { createSelectedIgdbResearchReportRunData } from
  "./test/automaticResearchReportFixture";

function HistoricalHarness({ data }: { data: AutomaticReportHistoryReadData }) {
  const [tab, setTab] = useState<AutomaticReportResultTab>("report");
  const [claimId, setClaimId] = useState<string | null>(null);
  return <HistoricalAutomaticResearchReportResult
    activeTab={tab}
    data={data}
    inspectedClaimId={claimId}
    onCloseInspector={() => setClaimId(null)}
    onInspect={(nextClaimId) => setClaimId(nextClaimId)}
    onTabChange={(nextTab) => {
      setClaimId(null);
      setTab(nextTab);
    }}
  />;
}

describe("HistoricalAutomaticResearchReportResult", () => {
  it("presents browser-assisted player-feedback history from safe summaries only", () => {
    const data = createPlayerFeedbackBrowserHistoryReadData();
    render(<HistoricalHarness data={data} />);

    expect(screen.getByText("Saved automatic report · Read-only history"))
      .toBeInTheDocument();
    expect(screen.getByText(/reopened from immutable local history/))
      .toBeInTheDocument();
    const scope = screen.getByRole("heading", { name: "Saved operation scope" })
      .closest("section");
    if (!scope) throw new Error("Expected saved operation scope.");
    expect(within(scope).getByText("Browser-assisted IGDB + Steam bilingual player feedback"))
      .toBeInTheDocument();
    expect(within(scope).getByText("2 of 2")).toBeInTheDocument();
    expect(within(scope).getAllByText("Collected")).toHaveLength(2);
    expect(within(scope).getByText("Yes")).toBeInTheDocument();
    expect(within(scope).getByText("No")).toBeInTheDocument();
    expect(screen.queryByText(/projected count/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/pairing|capsule|source_handoff/i)).not.toBeInTheDocument();
    expect(screen.getByText(/plaintext local filesystem storage/)).toBeInTheDocument();
  });

  it("keeps the exact combined outer wrapper in the JSON view", () => {
    const data = createCombinedHistoryReadData();
    render(<HistoricalHarness data={data} />);
    expect(screen.getByText("Stored combined publication")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    const panel = screen.getByRole("tabpanel");
    expect(panel).toHaveTextContent(
      '"schema_version": "selected_igdb_wikidata_research_report_v1"'
    );
    expect(panel).toHaveTextContent('"selection_binding"');
    expect(panel).toHaveTextContent('"source_coverage"');
    expect(panel).toHaveTextContent('"conflict_groups"');
  });

  it("isolates every mounted current and historical presenter DOM ID", () => {
    const current = createSelectedIgdbResearchReportRunData();
    const history = createCombinedHistoryReadData();
    render(<>
      <AutomaticResearchReportResult
        activeTab="report"
        data={current}
        idPrefix="primary-game-research-report"
        inspectedClaimId={null}
        onCloseInspector={() => undefined}
        onInspect={() => undefined}
        onTabChange={() => undefined}
      />
      <HistoricalHarness data={history} />
    </>);

    const ids = [...document.querySelectorAll<HTMLElement>("[id]")]
      .map((element) => element.id);
    const duplicates = ids.filter((id, index) => ids.indexOf(id) !== index);
    expect(duplicates).toEqual([]);
    for (const tab of screen.getAllByRole("tab")) {
      const controlled = tab.getAttribute("aria-controls");
      expect(controlled).not.toBeNull();
      expect(document.getElementById(controlled ?? "")).not.toBeNull();
    }
    expect(document.getElementById("primary-game-research-report-result-heading"))
      .not.toBeNull();
    expect(document.getElementById("saved-automatic-report-result-heading"))
      .not.toBeNull();
  });
});

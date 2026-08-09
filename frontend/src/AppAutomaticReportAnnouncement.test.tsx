import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("./api", () => ({
  getHealth: vi.fn().mockResolvedValue({
    data: { status: "ok", runtime: "local-only", capabilities: [] },
    warnings: [],
    errors: []
  }),
  listExamples: vi.fn(),
  runExample: vi.fn()
}));

vi.mock("./ManualIntakeWorkspace", () => ({
  ManualIntakeWorkspace: ({
    onOpenAutomaticReport,
    onSelectedAutomaticReportResearchObjectChange,
    selectedAutomaticReportResearchObject
  }: {
    onOpenAutomaticReport?: () => void;
    onSelectedAutomaticReportResearchObjectChange?: (value: {
      provider: "igdb";
      sourceGameId: number;
      title: string;
      selectionRevision: number;
    } | null) => void;
    selectedAutomaticReportResearchObject?: {
      provider: "igdb";
      sourceGameId: number;
      title: string;
      selectionRevision: number;
    } | null;
  }) => <>
    <button
      onClick={() => onSelectedAutomaticReportResearchObjectChange?.({
        provider: "igdb",
        sourceGameId: 1942,
        title: "Synthetic Quest",
        selectionRevision: 7
      })}
      type="button"
    >Confirm mock IGDB report object</button>
    {selectedAutomaticReportResearchObject ? <button
      onClick={onOpenAutomaticReport}
      type="button"
    >Continue to profile report</button> : null}
  </>
}));

vi.mock("./AutomaticResearchReportWorkspace", () => ({
  AutomaticResearchReportWorkspace: ({
    onReportRunStart
  }: {
    onReportRunStart?: () => void;
  }) => <section>
    <h2 id="automatic-report-scope-heading" tabIndex={-1}>One-source game profile</h2>
    <button onClick={onReportRunStart} type="button">Start automatic report</button>
  </section>
}));

vi.mock("./CustomAnalysisWorkspace", () => ({
  CustomAnalysisWorkspace: () => null
}));
vi.mock("./ProjectRecordsWorkspace", () => ({
  ProjectRecordsWorkspace: () => null
}));
vi.mock("./CompletedResultPanel", () => ({
  CompletedResultPanel: () => null
}));

import App from "./App";

describe("App automatic-report navigation announcement lifecycle", () => {
  it("keeps Continue request-free semantics but clears its stale announcement when generation starts", async () => {
    render(<App />);
    expect(await screen.findByText("Backend available")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Confirm mock IGDB report object" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue to profile report" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "One-source game profile" })).toHaveFocus();
    });
    expect(screen.getByText("Profile report scope opened. Generation was not started."))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Start automatic report" }));
    expect(screen.queryByText("Profile report scope opened. Generation was not started."))
      .not.toBeInTheDocument();
  });
});

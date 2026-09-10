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
  ManualIntakeWorkspace: () => null
}));
vi.mock("./AutomaticResearchReportWorkspace", () => ({
  AutomaticResearchReportWorkspace: () => null
}));
vi.mock("./GameMatchTechnicalPreviewWorkspace", () => ({
  GameResearchWorkspace: () => <section>
    <h2 id="game-research-workspace-heading" tabIndex={-1}>Provider-neutral game research</h2>
    <button type="button">Search games</button>
  </section>,
  GameIdentityDiagnostics: () => null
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

import App from "./LegacyWorkbenchApp";

describe("App automatic-report navigation announcement lifecycle", () => {
  it("keeps provider-neutral research mounted while Advanced navigation announcements remain exact", async () => {
    const view = render(<App />);
    expect(await screen.findByText("Backend available")).toBeInTheDocument();
    const navigationStatus = view.container.querySelector<HTMLElement>(
      'p[role="status"][data-state="populated"]'
    );
    expect(navigationStatus).not.toBeNull();
    expect(navigationStatus).toHaveTextContent("Research a game is open.");
    expect(screen.getByRole("heading", { name: "Provider-neutral game research" }))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Advanced tools" }));
    await waitFor(() => {
      expect(navigationStatus).toHaveAttribute("data-state", "populated");
    });
    expect(navigationStatus).toHaveTextContent(
      "Advanced tools opened. Choose one secondary workflow."
    );
    expect(screen.getByRole("heading", { name: "Provider-neutral game research", hidden: true }))
      .toBeInTheDocument();
  });
});

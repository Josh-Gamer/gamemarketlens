import { lazy, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import type { AdvancedTool } from "./advancedTools";
import type { GameResearchDiagnosticsSnapshot } from "./gameResearchDiagnostics";
import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest,
  useNavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import type { ManualIntakeHandoffRequest } from "./manualIntake";
import type { ManualResearchGameScope } from "./manualResearchScope";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type {
  CustomWorkspaceStateDescriptor,
  ManualIntakeFileHandoff,
  SavedProjectContextHandoff
} from "./types";

const CustomAnalysisEntry = lazy(() => import("./lazy/CustomAnalysisEntry"));
const ExactIgdbCompatibilityEntry = lazy(
  () => import("./lazy/ExactIgdbCompatibilityEntry")
);
const ExamplesAndDemosEntry = lazy(() => import("./lazy/ExamplesAndDemosEntry"));
const GameIdentityDiagnosticsEntry = lazy(
  () => import("./lazy/GameIdentityDiagnosticsEntry")
);
const ManualResearchEntry = lazy(() => import("./lazy/ManualResearchEntry"));

type AdvancedLeaf = Exclude<AdvancedTool, "overview">;
type VisitedLeaves = Record<AdvancedLeaf, boolean>;

const EMPTY_VISITED: VisitedLeaves = {
  "custom-analysis": false,
  "examples-and-demos": false,
  "exact-igdb-compatibility": false,
  "game-identity-diagnostics": false,
  "manual-research": false
};

export function AdvancedToolsWorkspace({
  active,
  diagnosticsSnapshot,
  focusRequest,
  handoffAppliedRevision,
  handoffDisabled,
  handoffDisabledReason,
  manualResearchGameScope,
  onBackToResearch,
  onManualIntakeHandoffApplied,
  onNavigationAnnouncement,
  onRequestManualIntakeHandoff,
  onSavedContextHandoffApplied,
  onSelectTool,
  onStateDescriptorChange,
  pendingManualIntakeHandoff,
  pendingSavedContextHandoff,
  tool
}: {
  active: boolean;
  diagnosticsSnapshot: GameResearchDiagnosticsSnapshot | null;
  focusRequest: NavigationFocusRequest | null;
  handoffAppliedRevision: number;
  handoffDisabled: boolean;
  handoffDisabledReason: string;
  manualResearchGameScope: ManualResearchGameScope | null;
  onBackToResearch: () => void;
  onManualIntakeHandoffApplied: (handoffId: number) => void;
  onNavigationAnnouncement: (message: string) => void;
  onRequestManualIntakeHandoff: (
    request: ManualIntakeHandoffRequest,
    focusTarget?: HTMLElement
  ) => void;
  onSavedContextHandoffApplied: (handoffId: number) => void;
  onSelectTool: (tool: AdvancedTool, opener?: HTMLElement | null) => void;
  onStateDescriptorChange: (descriptor: CustomWorkspaceStateDescriptor) => void;
  pendingManualIntakeHandoff: ManualIntakeFileHandoff | null;
  pendingSavedContextHandoff: SavedProjectContextHandoff | null;
  tool: AdvancedTool;
}) {
  const [visited, setVisited] = useState<VisitedLeaves>(() => ({
    ...EMPTY_VISITED,
    ...(tool === "overview" ? {} : { [tool]: true })
  }));
  const toolOpener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (tool === "overview") return;
    setVisited((current) => current[tool] ? current : { ...current, [tool]: true });
  }, [tool]);

  useNavigationFocusRequest(active && tool === "overview", focusRequest);

  function openTool(nextTool: AdvancedLeaf, opener: HTMLElement): void {
    toolOpener.current = opener;
    onSelectTool(nextTool, opener);
  }

  function backToOverview(): void {
    onSelectTool("overview", toolOpener.current);
  }

  function failedLeafBackToOverview(): void {
    onSelectTool("overview", null);
  }

  const toolOpen = active && tool !== "overview";
  return <>
    <section
      aria-labelledby="advanced-tools-heading"
      className={shellStyles.advancedOverview}
      hidden={!active || tool !== "overview"}
      id="advanced-tools-overview"
    >
      <div className={shellStyles.advancedHeading}>
        <div>
          <Typography className={shellStyles.eyebrow} component="p">Secondary workflows</Typography>
          <Typography component="h2" id="advanced-tools-heading" tabIndex={-1} variant="h2">Advanced tools</Typography>
          <Typography component="p">Open a focused workflow without changing the current research selection or report.</Typography>
        </div>
        <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onBackToResearch} type="button">
          Back to research
        </Button>
      </div>
      <div className={shellStyles.toolGrid}>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Game identity diagnostics</Typography>
          <Typography component="p">Inspect the current ordinary aggregate request, provider records, matches, capability codes, and selection without sending requests or changing state.</Typography>
          <Button id="advanced-tool-game-identity-diagnostics" onClick={(event) => openTool("game-identity-diagnostics", event.currentTarget)} type="button">Open Game identity diagnostics</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Exact-ID IGDB compatibility</Typography>
          <Typography component="p">Use the retained provider-specific exact-ID resolver and G4 profile path without changing ordinary research state.</Typography>
          <Button id="advanced-tool-exact-igdb-compatibility" onClick={(event) => openTool("exact-igdb-compatibility", event.currentTarget)} type="button">Open Exact-ID IGDB compatibility</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Manual research</Typography>
          <Typography component="p">Add and review analyst-supplied competitor or player-feedback material for the existing Custom Analysis workflow. It does not refine the automatic profile report.</Typography>
          <Button id="advanced-tool-manual-research" onClick={(event) => openTool("manual-research", event.currentTarget)} type="button">Open Manual research</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Custom analysis</Typography>
          <Typography component="p">Run the existing fresh-file competitor and player-feedback analysis workflow.</Typography>
          <Button id="advanced-tool-custom-analysis" onClick={(event) => openTool("custom-analysis", event.currentTarget)} type="button">Open Custom analysis</Button>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <Typography component="h3" variant="h3">Examples and technical demos</Typography>
          <Typography component="p">Open checked-in analysis examples or the synthetic automatic-report foundation.</Typography>
          <Button id="advanced-tool-examples-and-demos" onClick={(event) => openTool("examples-and-demos", event.currentTarget)} type="button">Open Examples and technical demos</Button>
        </Card>
      </div>
    </section>

    <nav aria-label="Advanced tool navigation" className={shellStyles.navigationActions} hidden={!toolOpen}>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToOverview} type="button">
        Back to Advanced tools
      </Button>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onBackToResearch} type="button">
        Back to research
      </Button>
    </nav>

    {visited["game-identity-diagnostics"] ? <LazyWorkspaceBoundary
      active={active && tool === "game-identity-diagnostics"}
      boundaryId="game-identity-diagnostics"
      focusRequest={focusRequest}
      label="Game identity diagnostics"
      onReturn={failedLeafBackToOverview}
      returnLabel="Back to Advanced tools"
    >
      <GameIdentityDiagnosticsEntry
        active={active && tool === "game-identity-diagnostics"}
        snapshot={diagnosticsSnapshot}
      />
    </LazyWorkspaceBoundary> : null}

    {visited["exact-igdb-compatibility"] ? <LazyWorkspaceBoundary
      active={active && tool === "exact-igdb-compatibility"}
      boundaryId="exact-igdb-compatibility"
      focusRequest={focusRequest}
      label="Exact-ID IGDB compatibility"
      onReturn={failedLeafBackToOverview}
      returnLabel="Back to Advanced tools"
    >
      <ExactIgdbCompatibilityEntry active={active && tool === "exact-igdb-compatibility"} />
    </LazyWorkspaceBoundary> : null}

    {visited["manual-research"] ? <LazyWorkspaceBoundary
      active={active && tool === "manual-research"}
      boundaryId="manual-research"
      focusRequest={focusRequest}
      label="Manual research"
      onReturn={failedLeafBackToOverview}
      returnLabel="Back to Advanced tools"
    >
      <ManualResearchEntry
        draftDiscoveryEnabled
        handoffAppliedRevision={handoffAppliedRevision}
        handoffDisabled={handoffDisabled}
        handoffDisabledReason={handoffDisabledReason}
        manualResearchGameScope={manualResearchGameScope}
        onRequestHandoff={onRequestManualIntakeHandoff}
        surface={active && tool === "manual-research" ? "advanced" : "hidden"}
      />
    </LazyWorkspaceBoundary> : null}

    {visited["custom-analysis"] ? <LazyWorkspaceBoundary
      active={active && tool === "custom-analysis"}
      boundaryId="custom-analysis"
      focusRequest={focusRequest}
      label="Custom analysis"
      onReturn={failedLeafBackToOverview}
      returnLabel="Back to Advanced tools"
    >
      <CustomAnalysisEntry
        manualIntakeHandoff={pendingManualIntakeHandoff}
        onHandoffApplied={onSavedContextHandoffApplied}
        onManualIntakeHandoffApplied={onManualIntakeHandoffApplied}
        onStateDescriptorChange={onStateDescriptorChange}
        savedContextHandoff={pendingSavedContextHandoff}
      />
    </LazyWorkspaceBoundary> : null}

    {visited["examples-and-demos"] ? <LazyWorkspaceBoundary
      active={active && tool === "examples-and-demos"}
      boundaryId="examples-and-demos"
      label="Examples and technical demos"
      onReturn={failedLeafBackToOverview}
      returnLabel="Back to Advanced tools"
    >
      <ExamplesAndDemosEntry
        active={active && tool === "examples-and-demos"}
        focusRequest={focusRequest}
        onNavigationAnnouncement={onNavigationAnnouncement}
      />
    </LazyWorkspaceBoundary> : null}
  </>;
}

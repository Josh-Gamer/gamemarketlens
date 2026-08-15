import { useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
import { StatusChip } from "./components/StatusChip";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type { ProjectDetail } from "./types";

type SavedWorkView = "custom-analysis-records" | "overview";

interface SavedWorkWorkspaceProps {
  active: boolean;
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onBackToResearch: () => void;
  onNavigationAnnouncement: (message: string) => void;
  onRequestContextHandoff: (project: ProjectDetail) => void;
  overviewRevision: number;
}

export function SavedWorkWorkspace({
  active,
  handoffDisabled = false,
  handoffDisabledReason,
  onBackToResearch,
  onNavigationAnnouncement,
  onRequestContextHandoff,
  overviewRevision
}: SavedWorkWorkspaceProps) {
  const [view, setView] = useState<SavedWorkView>("overview");
  const [recordsVisited, setRecordsVisited] = useState(false);
  const [focusRevision, setFocusRevision] = useState(0);
  const recordsOpener = useRef<HTMLButtonElement | null>(null);
  const pendingFocus = useRef<{ element: HTMLElement | null; fallbackId: string } | null>(null);

  function scheduleFocus(element: HTMLElement | null, fallbackId: string): void {
    pendingFocus.current = { element, fallbackId };
    setFocusRevision((current) => current + 1);
  }

  useEffect(() => {
    if (!active) return;
    setView("overview");
    scheduleFocus(null, "saved-work-heading");
  }, [active, overviewRevision]);

  useEffect(() => {
    const request = pendingFocus.current;
    if (!active || !request) return;
    pendingFocus.current = null;
    const requested = request.element;
    const target = requested?.isConnected && !requested.closest("[hidden]")
      ? requested
      : document.getElementById(request.fallbackId);
    if (!target || target.closest("[hidden]")) return;
    target.focus();
  }, [active, focusRevision, view]);

  function openCustomAnalysisRecords(opener: HTMLButtonElement): void {
    recordsOpener.current = opener;
    setRecordsVisited(true);
    setView("custom-analysis-records");
    onNavigationAnnouncement("Custom Analysis records opened.");
    scheduleFocus(null, "project-list-heading");
  }

  function backToOverview(): void {
    setView("overview");
    onNavigationAnnouncement("Saved work overview opened. Current record state was preserved.");
    scheduleFocus(recordsOpener.current, "saved-work-heading");
  }

  const recordsActive = active && view === "custom-analysis-records";

  return <>
    <section
      aria-labelledby="saved-work-heading"
      className={shellStyles.savedWorkOverview}
      hidden={!active || view !== "overview"}
      id="saved-work-overview"
    >
      <div className={shellStyles.advancedHeading}>
        <div>
          <Typography className={shellStyles.eyebrow} component="p">Saved work</Typography>
          <Typography component="h2" id="saved-work-heading" tabIndex={-1} variant="h2">Saved work</Typography>
          <Typography component="p">
            Review retained local work without combining two different storage contracts.
          </Typography>
        </div>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={onBackToResearch}
          type="button"
        >
          Back to research
        </Button>
      </div>
      <div className={shellStyles.toolGrid}>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <div className={shellStyles.cardTitleRow}>
            <Typography component="h3" variant="h3">Recent reports</Typography>
            <StatusChip label="Not available yet" tone="neutral" />
          </div>
          <Typography component="p">
            Not available in this build. Current selected-game automatic reports remain current-response-only. Bounded read-only reopen, download, and delete require the separately approved report-history storage and API slices.
          </Typography>
        </Card>
        <Card className={[cardStyles.panel, shellStyles.toolCard].join(" ")} component="article">
          <div className={shellStyles.cardTitleRow}>
            <Typography component="h3" variant="h3">Custom Analysis records</Typography>
            <StatusChip label="Available" tone="success" />
          </div>
          <Typography component="p">
            Review supplied-input Custom Analysis metadata and optional analyst decision continuity. These records contain no raw input files or full report exports and remain separate from automatic-report history.
          </Typography>
          <Button
            id="saved-work-open-custom-analysis-records"
            onClick={(event) => openCustomAnalysisRecords(event.currentTarget)}
            type="button"
          >
            Open Custom Analysis records
          </Button>
        </Card>
      </div>
    </section>

    <nav
      aria-label="Custom Analysis records navigation"
      className={shellStyles.navigationActions}
      hidden={!recordsActive}
    >
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={backToOverview}
        type="button"
      >
        Back to Saved work
      </Button>
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={onBackToResearch}
        type="button"
      >
        Back to research
      </Button>
    </nav>

    <section aria-labelledby="project-list-heading" hidden={!recordsActive}>
      {recordsVisited ? <ProjectRecordsWorkspace
        active={recordsActive}
        handoffDisabled={handoffDisabled}
        handoffDisabledReason={handoffDisabledReason}
        onRequestContextHandoff={onRequestContextHandoff}
      /> : null}
    </section>
  </>;
}

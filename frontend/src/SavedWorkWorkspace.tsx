import { lazy, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import { StatusChip } from "./components/StatusChip";
import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest,
  useNavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type { ProjectDetail } from "./types";

type SavedWorkView = "custom-analysis-records" | "overview";

const ProjectRecordsEntry = lazy(() => import("./lazy/ProjectRecordsEntry"));

interface SavedWorkWorkspaceProps {
  active: boolean;
  focusRequest: NavigationFocusRequest | null;
  handoffDisabled?: boolean;
  handoffDisabledReason?: string;
  onBackToResearch: () => void;
  onNavigationAnnouncement: (message: string) => void;
  onRequestContextHandoff: (project: ProjectDetail) => void;
  overviewRevision: number;
}

export function SavedWorkWorkspace({
  active,
  focusRequest,
  handoffDisabled = false,
  handoffDisabledReason,
  onBackToResearch,
  onNavigationAnnouncement,
  onRequestContextHandoff,
  overviewRevision
}: SavedWorkWorkspaceProps) {
  const [view, setView] = useState<SavedWorkView>("overview");
  const [recordsVisited, setRecordsVisited] = useState(false);
  const [recordsFocusRequest, setRecordsFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const nextFocusRevision = useRef(0);
  const recordsOpener = useRef<HTMLButtonElement | null>(null);

  function requestFocus(fallbackId: string, preferredElement?: HTMLElement | null): void {
    setRecordsFocusRequest({
      fallbackId,
      preferredElement,
      revision: ++nextFocusRevision.current
    });
  }

  useEffect(() => {
    if (!active) return;
    setView("overview");
  }, [active, overviewRevision]);

  useNavigationFocusRequest(active && view === "overview", focusRequest);
  useNavigationFocusRequest(active && view === "overview", recordsFocusRequest);

  function openCustomAnalysisRecords(opener: HTMLButtonElement): void {
    recordsOpener.current = opener;
    setRecordsVisited(true);
    setView("custom-analysis-records");
    onNavigationAnnouncement("Custom Analysis records opened.");
    requestFocus("project-list-heading");
  }

  function backToOverview(): void {
    setView("overview");
    onNavigationAnnouncement("Saved work overview opened. Current record state was preserved.");
    requestFocus("saved-work-heading", recordsOpener.current);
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
            Eligible reports may now be retained by a configured backend. Browsing, reopening, downloading, and deleting them from Saved work are not available in this interface yet.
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

    {recordsVisited ? <LazyWorkspaceBoundary
      active={recordsActive}
      boundaryId="project-records"
      focusRequest={recordsFocusRequest}
      label="Custom Analysis records"
      onReturn={backToOverview}
      returnLabel="Back to Saved work"
    >
      <ProjectRecordsEntry
        active={recordsActive}
        handoffDisabled={handoffDisabled}
        handoffDisabledReason={handoffDisabledReason}
        onRequestContextHandoff={onRequestContextHandoff}
      />
    </LazyWorkspaceBoundary> : null}
  </>;
}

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

type SavedWorkView = "custom-analysis-records" | "overview" | "recent-reports";

const RecentReportsEntry = lazy(() => import("./lazy/RecentReportsEntry"));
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
  const [recentReportsVisited, setRecentReportsVisited] = useState(false);
  const [recordsVisited, setRecordsVisited] = useState(false);
  const [recentReportsFocusRequest, setRecentReportsFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const [recordsFocusRequest, setRecordsFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const recentReportsFocusRevision = useRef(0);
  const recordsFocusRevision = useRef(0);
  const recentReportsOpener = useRef<HTMLButtonElement | null>(null);
  const recordsOpener = useRef<HTMLButtonElement | null>(null);

  function requestRecentReportsFocus(
    fallbackId: string,
    preferredElement?: HTMLElement | null
  ): void {
    setRecentReportsFocusRequest({
      fallbackId,
      preferredElement,
      revision: ++recentReportsFocusRevision.current
    });
  }

  function requestRecordsFocus(
    fallbackId: string,
    preferredElement?: HTMLElement | null
  ): void {
    setRecordsFocusRequest({
      fallbackId,
      preferredElement,
      revision: ++recordsFocusRevision.current
    });
  }

  useEffect(() => {
    if (!active) return;
    setView("overview");
  }, [active, overviewRevision]);

  useNavigationFocusRequest(active && view === "overview", focusRequest);
  useNavigationFocusRequest(active && view === "overview", recentReportsFocusRequest);
  useNavigationFocusRequest(active && view === "overview", recordsFocusRequest);

  function openRecentReports(opener: HTMLButtonElement): void {
    recentReportsOpener.current = opener;
    setRecentReportsVisited(true);
    setView("recent-reports");
    onNavigationAnnouncement("Recent reports opened.");
    requestRecentReportsFocus("recent-reports-heading");
  }

  function openCustomAnalysisRecords(opener: HTMLButtonElement): void {
    recordsOpener.current = opener;
    setRecordsVisited(true);
    setView("custom-analysis-records");
    onNavigationAnnouncement("Custom Analysis records opened.");
    requestRecordsFocus("project-list-heading");
  }

  function backToOverview(owner: "recent-reports" | "custom-analysis-records"): void {
    setView("overview");
    onNavigationAnnouncement("Saved work overview opened. Current leaf state was preserved.");
    if (owner === "recent-reports") {
      requestRecentReportsFocus("saved-work-heading", recentReportsOpener.current);
    } else {
      requestRecordsFocus("saved-work-heading", recordsOpener.current);
    }
  }

  const recentReportsActive = active && view === "recent-reports";
  const recordsActive = active && view === "custom-analysis-records";
  const detailActive = recentReportsActive || recordsActive;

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
            <StatusChip label="Available" tone="success" />
          </div>
          <Typography component="p">
            Review up to five eligible automatic reports retained by a backend started with an explicit report-history root. Reopening makes no provider, source, or model request and remains separate from Custom Analysis records.
          </Typography>
          <Button
            id="saved-work-open-recent-reports"
            onClick={(event) => openRecentReports(event.currentTarget)}
            type="button"
          >Open Recent reports</Button>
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
      aria-label="Saved work detail navigation"
      className={shellStyles.navigationActions}
      hidden={!detailActive}
    >
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={() => backToOverview(
          recentReportsActive ? "recent-reports" : "custom-analysis-records"
        )}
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

    {recentReportsVisited ? <LazyWorkspaceBoundary
      active={recentReportsActive}
      boundaryId="recent-reports"
      focusRequest={recentReportsFocusRequest}
      label="Recent reports"
      onReturn={() => backToOverview("recent-reports")}
      returnLabel="Back to Saved work"
    >
      <RecentReportsEntry active={recentReportsActive} />
    </LazyWorkspaceBoundary> : null}

    {recordsVisited ? <LazyWorkspaceBoundary
      active={recordsActive}
      boundaryId="project-records"
      focusRequest={recordsFocusRequest}
      label="Custom Analysis records"
      onReturn={() => backToOverview("custom-analysis-records")}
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

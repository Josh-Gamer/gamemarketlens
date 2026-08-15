import { lazy, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";

import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest,
  useNavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";

const AnalysisExamplesEntry = lazy(() => import("./lazy/AnalysisExamplesEntry"));
const AutomaticReportTechnicalDemoEntry = lazy(
  () => import("./lazy/AutomaticReportTechnicalDemoEntry")
);

type DemoTool = "analysis-examples" | "automatic-report-demo" | "overview";

export function ExamplesAndDemosWorkspace({
  active,
  focusRequest,
  onNavigationAnnouncement
}: {
  active: boolean;
  focusRequest: NavigationFocusRequest | null;
  onNavigationAnnouncement: (message: string) => void;
}) {
  const [tool, setTool] = useState<DemoTool>("overview");
  const [analysisVisited, setAnalysisVisited] = useState(false);
  const [automaticReportVisited, setAutomaticReportVisited] = useState(false);
  const [leafFocusRequest, setLeafFocusRequest] = useState<NavigationFocusRequest | null>(null);
  const nextFocusRevision = useRef(0);
  const toolOpener = useRef<HTMLElement | null>(null);
  const wasActive = useRef(false);

  useEffect(() => {
    if (active && !wasActive.current) setTool("overview");
    wasActive.current = active;
  }, [active]);

  useNavigationFocusRequest(active && tool === "overview", focusRequest);

  function requestLeafFocus(fallbackId: string, preferredElement?: HTMLElement | null): void {
    setLeafFocusRequest({
      fallbackId,
      preferredElement,
      revision: ++nextFocusRevision.current
    });
  }

  function openTool(nextTool: Exclude<DemoTool, "overview">, opener: HTMLElement): void {
    toolOpener.current = opener;
    if (nextTool === "analysis-examples") setAnalysisVisited(true);
    else setAutomaticReportVisited(true);
    setTool(nextTool);
    onNavigationAnnouncement(
      nextTool === "analysis-examples"
        ? "Analysis examples opened."
        : "Automatic report technical demo opened."
    );
    requestLeafFocus(
      nextTool === "analysis-examples"
        ? "examples-heading"
        : "automatic-report-demo-heading"
    );
  }

  function backToOverview(): void {
    setTool("overview");
    onNavigationAnnouncement("Examples and technical demos opened.");
    requestLeafFocus("examples-demos-heading", toolOpener.current);
  }

  return <>
    <section
      aria-labelledby="examples-demos-heading"
      className={shellStyles.demoOverview}
      hidden={!active || tool !== "overview"}
    >
      <Typography component="h2" id="examples-demos-heading" tabIndex={-1} variant="h2">Examples and technical demos</Typography>
      <Typography component="p">Choose one checked-in proof. Opening this overview runs nothing and loads no catalogue.</Typography>
      <div className={shellStyles.demoActions}>
        <Button id="demo-tool-analysis-examples" onClick={(event) => openTool("analysis-examples", event.currentTarget)} type="button">
          Analysis examples
        </Button>
        <Button id="demo-tool-automatic-report-demo" onClick={(event) => openTool("automatic-report-demo", event.currentTarget)} type="button">
          Automatic report technical demo
        </Button>
      </div>
    </section>

    <nav
      aria-label="Examples and technical demos navigation"
      className={shellStyles.navigationActions}
      hidden={!active || tool === "overview"}
    >
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={backToOverview} type="button">
        Back to Examples and technical demos
      </Button>
    </nav>

    {analysisVisited ? <LazyWorkspaceBoundary
      active={active && tool === "analysis-examples"}
      boundaryId="analysis-examples"
      focusRequest={leafFocusRequest}
      label="Analysis examples"
      onReturn={backToOverview}
      returnLabel="Back to Examples and technical demos"
    >
      <AnalysisExamplesEntry active={active && tool === "analysis-examples"} />
    </LazyWorkspaceBoundary> : null}

    {automaticReportVisited ? <LazyWorkspaceBoundary
      active={active && tool === "automatic-report-demo"}
      boundaryId="automatic-report-technical-demo"
      focusRequest={leafFocusRequest}
      label="Automatic report technical demo"
      onReturn={backToOverview}
      returnLabel="Back to Examples and technical demos"
    >
      <AutomaticReportTechnicalDemoEntry
        surface={active && tool === "automatic-report-demo" ? "examples" : "hidden"}
      />
    </LazyWorkspaceBoundary> : null}
  </>;
}

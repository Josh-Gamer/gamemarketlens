import { lazy, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Container from "@mui/material/Container";
import Typography from "@mui/material/Typography";

import { getHealth } from "./api";
import { AccountControls, PrivateWorkspace, useAccountSession } from "./AccountSessionBoundary";
import { useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { SavedReportCapacity } from "./SavedReportCapacity";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest,
  useNavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import { StatusChip } from "./components/StatusChip";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type { ApiEnvelope, HealthData } from "./types";

type BackendHealthStatus = "checking" | "available" | "unavailable";
type AppDestination = "research" | "recent-reports";

const RecentReportsEntry = lazy(() => import("./lazy/RecentReportsEntry"));

function BackendHealthSummary({
  healthEnvelope,
  status
}: {
  healthEnvelope: ApiEnvelope<HealthData> | null;
  status: BackendHealthStatus;
}) {
  const health = healthEnvelope?.data;
  const label = status === "checking"
    ? "Checking backend"
    : status === "available"
      ? "Backend available"
      : "Backend unavailable";
  return <div className={shellStyles.healthSummary}>
    <StatusChip label={label} tone={status === "available" ? "success" : status === "unavailable" ? "error" : "neutral"} />
    {health ? <details className={shellStyles.healthDetails}>
      <summary>Backend details</summary>
      <dl className={shellStyles.metaList}>
        <div className={shellStyles.metaItem}><dt>Runtime</dt><dd>{health.runtime}</dd></div>
        <div className={shellStyles.metaItem}><dt>Capabilities</dt><dd>{health.capabilities.join(", ")}</dd></div>
      </dl>
    </details> : null}
    <EnvelopeMessages errors={healthEnvelope?.errors ?? []} label="Backend health messages" warnings={healthEnvelope?.warnings ?? []} />
  </div>;
}

export default function App() {
  const account = useAccountSession();
  return account ? <ProtectedApp account={account} /> : <ApplicationContent />;
}
function ProtectedApp({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  return <ApplicationContent ready={state.status === "authenticated"} epoch={state.epoch} />;
}
function ApplicationContent({ ready = true, epoch = 0 }: { ready?: boolean; epoch?: number }) {
  const account = useAccountSession();
  const [destination, setDestination] = useState<AppDestination>("research");
  const [recentReportsVisited, setRecentReportsVisited] = useState(false);
  const [navigationAnnouncement, setNavigationAnnouncement] = useState("Research a game is open.");
  const [destinationFocusRequest, setDestinationFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const nextDestinationFocusRevision = useRef(0);
  const recentReportsOpener = useRef<HTMLButtonElement>(null);

  useNavigationFocusRequest(ready && destination === "research", destinationFocusRequest);

  const [renderedEpoch, setRenderedEpoch] = useState(epoch);
  if (renderedEpoch !== epoch) {
    // Reset navigation before committing a new private subtree or its initialization effects.
    setRenderedEpoch(epoch);
    setDestination("research"); setRecentReportsVisited(false);
    setNavigationAnnouncement("Research a game is open."); setDestinationFocusRequest(null);
  }

  useEffect(() => {
    if (account) return;
    let current = true;
    async function loadHealth() {
      const health = await getHealth();
      if (!current) return;
      setHealthEnvelope(health);
      setBackendHealthStatus(health.data?.status === "ok" ? "available" : "unavailable");
    }
    void loadHealth();
    return () => { current = false; };
  }, [account]);

  function openRecentReports(): void {
    setRecentReportsVisited(true);
    setDestination("recent-reports");
    setNavigationAnnouncement("Recent reports opened.");
    setDestinationFocusRequest({
      fallbackId: "recent-reports-heading",
      revision: ++nextDestinationFocusRevision.current
    });
  }

  function openResearch(preferredElement?: HTMLElement | null): void {
    setDestination("research");
    setNavigationAnnouncement("Research a game is open. Current workspace state was preserved.");
    setDestinationFocusRequest({
      fallbackId: "research-heading",
      preferredElement,
      revision: ++nextDestinationFocusRevision.current
    });
  }

  return <Container className={shellStyles.appShell} component="main" maxWidth={false}>
    <header className={shellStyles.header}>
      <div className={shellStyles.headerLead}>
        <div className={shellStyles.brandTitle}>
          <img
            alt=""
            aria-hidden="true"
            className={shellStyles.brandMark}
            draggable="false"
            height="48"
            src="/gmi-mark.svg"
            tabIndex={-1}
            width="48"
          />
          <Typography className={shellStyles.title} component="h1" variant="h1">Game Market Intelligence Agent</Typography>
        </div>
        <Typography className={shellStyles.slogan} component="p">Research one game through a traceable, current-response path.</Typography>
        <Typography className={shellStyles.trustLine} component="p">Select one game, then generate its supported IGDB, Wikidata, or combined profile. Selections with an exact IGDB member may also bind Steam for a bounded English/Simplified-Chinese player-feedback report.</Typography>
      </div>
      <div className={shellStyles.headerActions}>
        <nav aria-label="Product destinations" className={shellStyles.headerNavigation}>
          <Button
            aria-current={destination === "research" ? "page" : undefined}
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={!ready}
            onClick={() => { if (!account || account.snapshot().status === "authenticated") openResearch(); }}
            type="button"
          >Research a game</Button>
          <Button
            aria-current={destination === "recent-reports" ? "page" : undefined}
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            disabled={!ready}
            id="recent-reports-button"
            onClick={() => { if (!account || account.snapshot().status === "authenticated") openRecentReports(); }}
            ref={recentReportsOpener}
            type="button"
          >Recent reports</Button>
        </nav>
        {account ? null : <BackendHealthSummary healthEnvelope={healthEnvelope} status={backendHealthStatus} />}
      </div>
    </header>
    <AccountControls />
    <PrivateWorkspace>
    <SavedReportCapacity onManage={openRecentReports} />
    <section aria-labelledby="research-heading" className={shellStyles.primaryRoute} hidden={destination !== "research"}>
      <Card className={[cardStyles.panel, shellStyles.primaryLead].join(" ")} component="section">
        <Typography className={shellStyles.eyebrow} component="p">Primary research</Typography>
        <Typography component="h2" id="research-heading" tabIndex={-1} variant="h2">Research a game</Typography>
        <Typography component="p">
          Search provider-neutral matches and explicitly select one game, then generate its supported profile or bind a known Steam AppID when the selection includes an exact IGDB member.
        </Typography>
      </Card>
    </section>

    <GameResearchWorkspace active={destination === "research"} />

    <nav
      aria-label="Recent reports navigation"
      className={shellStyles.navigationActions}
      hidden={destination !== "recent-reports"}
    >
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={() => openResearch(recentReportsOpener.current)}
        type="button"
      >Back to research</Button>
    </nav>

    {recentReportsVisited ? <LazyWorkspaceBoundary
      active={destination === "recent-reports"}
      boundaryId="recent-reports"
      focusRequest={destinationFocusRequest}
      label="Recent reports"
      onReturn={() => openResearch(recentReportsOpener.current)}
      returnLabel="Back to research"
    >
      <RecentReportsEntry active={destination === "recent-reports"} />
    </LazyWorkspaceBoundary> : null}

    <p
      aria-live="polite"
      className={shellStyles.navigationStatus}
      data-state={navigationAnnouncement ? "populated" : "empty"}
      role="status"
    >{navigationAnnouncement}</p>
    </PrivateWorkspace>
  </Container>;
}

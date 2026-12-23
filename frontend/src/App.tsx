import { lazy, useEffect, useRef, useState } from "react";

import { BrowserRouter, useInRouterContext, useLocation, useNavigate } from "react-router";
import { PrivateAccessNotice } from "./components/PrivateAccessNotice";
import { SiteFrame } from "./components/SiteFrame";
import { textVisit } from "./libraryNavigation";
import { AccountPageIntro, MethodologyPage, NotFoundPage, OverviewPage } from "./pages/PublicPages";

import { getHealth } from "./api";
import { AccountControls, PrivateWorkspace, useAccountSession } from "./AccountSessionBoundary";
import { useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { useSignInNavigation } from "./useSignInNavigation";
import { EnvelopeMessages } from "./EnvelopeMessages";
// Research and capacity own the report validators; load them only on private routes.
import {
  LazyWorkspaceBoundary,
  type NavigationFocusRequest,
  useNavigationFocusRequest
} from "./LazyWorkspaceBoundary";
import { StatusChip } from "./components/StatusChip";
import QualityStudy from "./QualityStudy";
import LookupCommand from "./LookupCommand";
import ProfileReview from "./ProfileReview";
import StudyCommands from "./StudyCommands";
import { ScopedStudyReader, StudyPdfOnly, StudyRedelivery } from "./StudyReader";
import { AdministrationProvider } from "./AdministrationContext";
import shellStyles from "./styles/app-shell.module.css";
import type { ApiEnvelope, HealthData } from "./types";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

type BackendHealthStatus = "checking" | "available" | "unavailable";
type AppDestination = "overview" | "research" | "recent-reports" | "account" | "login" | "administration" | "methodology" | "not-found";
function destinationFor(path: string): AppDestination {
  if (path === "/") return "overview";
  if (path === "/research") return "research";
  if (path === "/library" || /^\/reports\/report-[0-9a-f]{12}$/.test(path)) return "recent-reports";
  if (path === "/account") return "account";
  if (path === "/administration") return "administration";
  if (path === "/login") return "login";
  if (path === "/methodology") return "methodology";
  return "not-found";
}

const RecentReportsEntry = lazy(() => import("./lazy/RecentReportsEntry"));
const ResearchEntry = lazy(() => import("./lazy/ResearchEntry"));
const CapacityEntry = lazy(() => import("./lazy/CapacityEntry"));
const AdministrationEntry = lazy(() => import("./AdministrationPage"));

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
      <summary><UiText text={"Backend details"} /></summary>
      <dl className={shellStyles.metaList}>
        <div className={shellStyles.metaItem}><dt><UiText text={"Runtime"} /></dt><dd>{health.runtime}</dd></div>
        <div className={shellStyles.metaItem}><dt><UiText text={"Capabilities"} /></dt><dd>{health.capabilities.join(", ")}</dd></div>
      </dl>
    </details> : null}
    <UiElement as={EnvelopeMessages} textProps={["label"]} errors={healthEnvelope?.errors ?? []} label="Backend health messages" warnings={healthEnvelope?.warnings ?? []} />
  </div>;
}

export default function App() {
  const routed = useInRouterContext();
  return routed ? <RoutedApplication /> : <BrowserRouter><RoutedApplication /></BrowserRouter>;
}
function RoutedApplication() {
  const account = useAccountSession();
  return account ? <ProtectedApp account={account} /> : <ApplicationContent />;
}
function ProtectedApp({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  return <AdministrationProvider account={account}>
    <ApplicationContent ready={state.status === "authenticated"} epoch={state.epoch} />
  </AdministrationProvider>;
}
function ApplicationContent({ ready = true, epoch = 0 }: { ready?: boolean; epoch?: number }) {
  const account = useAccountSession();
  const signIn = useSignInNavigation(account);
  const location = useLocation();
  const navigate = useNavigate();
  const priorEpoch = useRef(epoch);
  const hadPrivateSession = useRef(ready);
  const requestedDestination = destinationFor(location.pathname);
  const hardNavigationReset = priorEpoch.current !== epoch && hadPrivateSession.current &&
    (requestedDestination === "recent-reports" || requestedDestination === "account" || requestedDestination === "administration");
  const destination = hardNavigationReset ? "research" : requestedDestination;
  const [managingReports, setManagingReports] = useState(false);
  const libraryManagement = managingReports && location.pathname === "/library";
  // Use the history marker on reload and also guard in-place switches between
  // readers until the user leaves the library or crosses an account boundary.
  const [textVisitActive, setTextVisitActive] = useState(false);
  const hideThumbnails = !!account && destination === "recent-reports" &&
    (location.state === textVisit || textVisitActive);
  if (textVisitActive !== hideThumbnails) setTextVisitActive(hideThumbnails);
  const libraryState = hideThumbnails ? textVisit : null;
  const reportPage = /^\/reports\/report-[0-9a-f]{12}$/.test(location.pathname);
  useEffect(() => { setManagingReports(false); }, [location.pathname, epoch]);
  const [recentReportsVisited, setRecentReportsVisited] =
    useState(destination === "recent-reports");
  const [researchVisited, setResearchVisited] = useState(destination === "research");
  if (destination === "recent-reports" && !recentReportsVisited) setRecentReportsVisited(true);
  if (destination === "research" && !researchVisited) setResearchVisited(true);
  const privateVisited = researchVisited || recentReportsVisited;
  const privateActive = destination === "research" || destination === "recent-reports";
  useEffect(() => {
    const changed = priorEpoch.current !== epoch;
    priorEpoch.current = epoch;
    // Initial session admission preserves a deep link. A later hard boundary
    // clears the prior owner's report URL and private navigation together.
    if (changed && hadPrivateSession.current &&
        (location.pathname.startsWith("/reports/") || location.pathname === "/library" ||
         location.pathname === "/account" || location.pathname === "/administration")) {
      void navigate("/research", { replace: true });
    }
    if (ready) hadPrivateSession.current = true;
  }, [epoch, ready, location.pathname, navigate]);
  const [navigationAnnouncement, setNavigationAnnouncement] = useState("Research a game is open.");
  const currentAnnouncement = destination === "research"
    ? navigationAnnouncement.startsWith("Research") ? navigationAnnouncement : "Research a game is open."
    : destination === "recent-reports"
      ? location.pathname === "/library" ? "Report library opened." : ""
      : "";
  const [destinationFocusRequest, setDestinationFocusRequest] =
    useState<NavigationFocusRequest | null>(null);
  const [backendHealthStatus, setBackendHealthStatus] = useState<BackendHealthStatus>("checking");
  const [healthEnvelope, setHealthEnvelope] = useState<ApiEnvelope<HealthData> | null>(null);
  const nextDestinationFocusRevision = useRef(0);

  useNavigationFocusRequest(ready && destination === "research", destinationFocusRequest);
  useEffect(() => {
    if (destination === "recent-reports" && location.pathname === "/library") {
      setDestinationFocusRequest({
        fallbackId: "recent-reports-heading", revision: ++nextDestinationFocusRevision.current
      });
    }
  }, [location.key, location.pathname, destination]);

  const [renderedEpoch, setRenderedEpoch] = useState(epoch);
  if (renderedEpoch !== epoch) {
    // Reset navigation before committing a new private subtree or its initialization effects.
    setRenderedEpoch(epoch);
    setRecentReportsVisited(destination === "recent-reports");
    setResearchVisited(destination === "research");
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
    void navigate("/library", { state: libraryState });
    setNavigationAnnouncement("Report library opened.");
    setDestinationFocusRequest({
      fallbackId: "recent-reports-heading",
      revision: ++nextDestinationFocusRevision.current
    });
  }

  function openResearch(): void {
    void navigate("/research");
    setNavigationAnnouncement("Research a game is open. Current workspace state was preserved.");
    setDestinationFocusRequest({
      fallbackId: "research-heading",
      revision: ++nextDestinationFocusRevision.current
    });
  }

  return <SiteFrame onSignIn={signIn}
    account={<AccountControls expanded={destination === "account"} deviceChoice={destination === "login"}
      statusOnly={destination !== "account" && destination !== "login"}
      onSignIn={signIn} />}
    accountIntro={destination === "account" || destination === "login" ? <AccountPageIntro login={destination === "login"} /> : undefined}
  >
    {destination === "overview" && <OverviewPage />}
    {destination === "account" && account && location.search === "?quality-study=controlled" &&
      <PrivateWorkspace label="Controlled comparison controls">
        <StudyCommands key={epoch} account={account} restore />
      </PrivateWorkspace>}
    {destination === "account" && ready && account && location.search === "?quality-study=exact-lookup" &&
      <LookupCommand key={epoch} account={account} />}
    {destination === "account" && ready && account && location.search === "?quality-study=profile-review" &&
      <ProfileReview key={epoch} account={account} />}
    {destination === "account" && ready && account && ["?quality-study=1", "?quality-study=paired", "?quality-study=followup"].includes(location.search) &&
      <QualityStudy key={epoch} account={account} paired={location.search === "?quality-study=paired"} followup={location.search === "?quality-study=followup"} />}
    {destination === "account" && ready && account && ["?quality-study=paired-reading", "?quality-study=remaining-reading", "?quality-study=first-editions", "?quality-study=attribution-reading", "?quality-study=remaining-editions"].includes(location.search) &&
      <ScopedStudyReader key={epoch + location.search} account={account} firstEditions={location.search === "?quality-study=first-editions"}
        remainingEditionsOnly={location.search === "?quality-study=remaining-editions"}
        attribution={location.search === "?quality-study=attribution-reading"}
        candidateOnly={["?quality-study=remaining-reading", "?quality-study=attribution-reading", "?quality-study=remaining-editions"].includes(location.search)} />}
    {destination === "account" && ready && account && location.search === "?quality-study=redelivery" &&
      <StudyRedelivery account={account} key={epoch} />}
    {destination === "account" && ready && account && ["?quality-study=valley-quotes", "?quality-study=returned-quotes"].includes(location.search) &&
      <QualityStudy key={epoch + location.search} account={account} valleyQuotes returnedQuotes={location.search === "?quality-study=returned-quotes"} />}
    {destination === "account" && ready && account && location.search === "?quality-study=pdf-only" &&
      <StudyPdfOnly key={epoch} />}
    {destination === "methodology" && <MethodologyPage />}
    {destination === "not-found" && <NotFoundPage />}
    {destination === "administration" && account && <PrivateWorkspace label="Management center">
      <UiElement as={LazyWorkspaceBoundary} textProps={["label", "returnLabel"]} active
        boundaryId="administration" label="Management center" onReturn={() => { void navigate("/account"); }} returnLabel="Account">
        <AdministrationEntry />
      </UiElement>
    </PrivateWorkspace>}
    <div className="gml-private-pages" hidden={destination !== "research" && destination !== "recent-reports"}>
    {account ? <PrivateAccessNotice /> : <BackendHealthSummary healthEnvelope={healthEnvelope} status={backendHealthStatus} />}
    <PrivateWorkspace preserveReading>
    {privateVisited && !reportPage ? <UiElement as={LazyWorkspaceBoundary} textProps={["label", "returnLabel"]}
      active={privateActive} boundaryId="saved-capacity" label="Saved reports"
      onReturn={() => { void navigate("/"); }} returnLabel="Home"
    >
      <CapacityEntry active={privateActive} managing={libraryManagement}
        onBrowseText={destination === "research" ? () => {
          void navigate("/library", { state: textVisit });
        } : undefined}
        onManage={() => {
          if (location.pathname === "/library") setManagingReports(value => !value);
          else openRecentReports();
        }} />
    </UiElement> : null}
    <section aria-labelledby="research-heading" className={shellStyles.primaryRoute} hidden={destination !== "research"}>
      <header className="gml-research-intro">
        <p className="gml-kicker"><UiText text={"The research workspace"} /></p>
        <h1 id="research-heading" tabIndex={-1}><UiText text={"Start with the right game."} /></h1>
        <p><UiText text={"Find its identity. Review the available evidence. Build a report you can inspect."} /></p>
      </header>
    </section>

    {researchVisited ? <UiElement as={LazyWorkspaceBoundary} textProps={["label", "returnLabel"]}
      active={destination === "research"} boundaryId="research" label="Research"
      onReturn={openRecentReports} returnLabel="Recent reports"
    >
      <ResearchEntry active={destination === "research"} />
    </UiElement> : null}

    {recentReportsVisited ? <UiElement as={LazyWorkspaceBoundary} textProps={["label","returnLabel"]}
      active={destination === "recent-reports"}
      boundaryId="recent-reports"
      focusRequest={destinationFocusRequest}
      label="Recent reports"
      onReturn={reportPage ? openRecentReports : openResearch}
      returnLabel={reportPage ? "Return to report library" : "Back to research"}
    >
      <RecentReportsEntry
        active={destination === "recent-reports"}
        managing={libraryManagement}
        hideThumbnails={hideThumbnails}
        requestedReportId={reportPage ? location.pathname.slice(9) : null}
        onOpenReport={reportId => { void navigate(`/reports/${reportId}`, { state: libraryState }); }}
        onReturnLibrary={() => { void navigate("/library", { state: libraryState }); }}
        onStartResearch={openResearch}
      />
    </UiElement> : null}

    <p
      aria-live="polite"
      className={shellStyles.navigationStatus}
      data-state={currentAnnouncement ? "populated" : "empty"}
      role="status"
    ><UiText text={currentAnnouncement} /></p>
    </PrivateWorkspace>
    </div>
  </SiteFrame>;
}

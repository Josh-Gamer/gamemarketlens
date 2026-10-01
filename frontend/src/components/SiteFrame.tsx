import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { NavLink, Link, useLocation } from "react-router";
import { ArrowUpRight, BookOpen, Library, Search, UserRound } from "lucide-react";
import { BrandWordmark, BrandMonogram } from "./BrandMark";
import { useAccountSession } from "../AccountSessionBoundary";
import type { AccountSession } from "../accountSession";
import "../styles/site-frame.css";
import { UiElement, UiText } from "../i18n/InterfaceLanguage";
import { LanguageSwitcher } from "../i18n/LanguageSwitcher";
import { AppearanceControl } from "../appearance/AppearanceControl";
import { NavigationPanel } from "./NavigationPanel";
import "../styles/navigation.css";

function HeaderSessionStatus() {
  const account = useAccountSession();
  return account ? <SessionDestination account={account} /> : null;
}
function SessionDestination({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const label = state.status === "authenticated" ? "Signed in"
    : state.status === "anonymous" ? "Signed out"
      : state.status === "checking" ? "Checking…" : "Unavailable";
  return <span className="gml-session-label" id="header-account-state" data-state={state.status}><UiText text={label} /></span>;
}

export function SiteFrame({ children, account, accountIntro }: { children: ReactNode; account: ReactNode; accountIntro?: ReactNode }) {
  const location = useLocation();
  useEffect(() => {
    const target = document.getElementById("page-heading") ??
      (location.pathname === "/research" ? document.getElementById("research-heading") : null) ??
      document.getElementById("main-content");
    target?.focus({ preventScroll: true });
  }, [location.pathname]);
  return <div className="gml-root">
    <a className="gml-skip" href="#main-content"><UiText text={"Skip to content"} /></a>
    <header className="gml-site-header">
      <div className="gml-header-inner">
        <UiElement as={Link} textProps={["aria-label"]} to="/" className="gml-brand-link" aria-label="GameMarketLens home"><span className="gml-full-brand"><BrandWordmark /></span><span className="gml-compact-brand"><BrandMonogram /></span></UiElement>
        <UiElement as="nav" textProps={["aria-label"]} className="gml-main-nav" aria-label="Product destinations">
          <NavLink to="/research"><Search aria-hidden="true" /><span><UiText text={"Research"} /></span></NavLink>
          <NavLink to="/library" className={({ isActive }) => isActive || location.pathname.startsWith("/reports/") ? "active" : undefined}><Library aria-hidden="true" /><span><UiText text={"Library"} /></span></NavLink>
          <NavLink to="/methodology"><BookOpen aria-hidden="true" /><span><UiText text={"Methodology"} /></span></NavLink>
        </UiElement>
        <div className="gml-desktop-preferences"><LanguageSwitcher /><AppearanceControl /></div>
        <div className="gml-main-nav gml-account-nav">
          <UiElement as={NavLink} textProps={["aria-label"]} to="/account" aria-label="Account" aria-describedby="header-account-state"><UserRound aria-hidden="true" /><span><UiText text="Account" /></span></UiElement>
        </div>
        <div className="gml-header-actions"><HeaderSessionStatus /><NavigationPanel /></div>
      </div>
    </header>
    <main id="main-content" tabIndex={-1}>
      {accountIntro}
      <div className="gml-account-strip" data-account-page={["/account", "/login"].includes(location.pathname) ? "true" : "false"}>{account}</div>
      {children}
    </main>
    <footer className="gml-site-footer">
      <div><BrandWordmark /><p><UiText text={"Evidence-backed game market intelligence."} /></p></div>
      <div className="gml-footer-note"><p><UiText text={"Sources have limits. Good research makes them visible."} /></p>
        <Link to="/methodology"><UiText text={"How the research works "} /><ArrowUpRight size={15} aria-hidden="true" /></Link>
        <span><UiText text={"GameMarketLens · Controlled research workspace"} /></span>
      </div>
    </footer>
  </div>;
}

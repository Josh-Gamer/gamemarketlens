import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { NavLink, Link, useLocation } from "react-router";
import { ArrowUpRight, BookOpen, Library, Search, UserRound } from "lucide-react";
import { BrandWordmark } from "./BrandMark";
import { useAccountSession } from "../AccountSessionBoundary";
import type { AccountSession } from "../accountSession";
import "../styles/site-frame.css";

function AccountDestination() {
  const account = useAccountSession();
  return account ? <SessionDestination account={account} /> : <AccountLink />;
}
function SessionDestination({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const label = state.status === "authenticated" ? "Signed in"
    : state.status === "anonymous" ? "Signed out"
      : state.status === "checking" ? "Checking…" : "Unavailable";
  return <AccountLink state={state.status} label={label} />;
}
function AccountLink({ state, label }: { state?: string; label?: string }) {
  return <div className="gml-account-area">
    <NavLink to="/account" className="gml-account-link" aria-label="Account"
      aria-describedby={label ? "header-account-state" : undefined}>
      <UserRound aria-hidden="true" /><span>Account</span>
    </NavLink>
    {label && <span className="gml-session-label" id="header-account-state" data-state={state}>{label}</span>}
  </div>;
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
    <a className="gml-skip" href="#main-content">Skip to content</a>
    <header className="gml-site-header">
      <div className="gml-header-inner">
        <Link to="/" className="gml-brand-link" aria-label="GameMarketLens home"><BrandWordmark /></Link>
        <nav className="gml-main-nav" aria-label="Product destinations">
          <NavLink to="/research"><Search aria-hidden="true" /><span>Research</span></NavLink>
          <NavLink to="/library" className={({ isActive }) => isActive || location.pathname.startsWith("/reports/") ? "active" : undefined}><Library aria-hidden="true" /><span>Library</span></NavLink>
          <NavLink to="/methodology"><BookOpen aria-hidden="true" /><span>Methodology</span></NavLink>
          <AccountDestination />
        </nav>
      </div>
    </header>
    <main id="main-content" tabIndex={-1}>
      {accountIntro}
      <div className="gml-account-strip" data-account-page={location.pathname === "/account" ? "true" : "false"}>{account}</div>
      {children}
    </main>
    <footer className="gml-site-footer">
      <div><BrandWordmark /><p>Evidence-backed game market intelligence.</p></div>
      <div className="gml-footer-note"><p>Sources have limits. Good research makes them visible.</p>
        <Link to="/methodology">How the research works <ArrowUpRight size={15} aria-hidden="true" /></Link>
        <span>GameMarketLens · Controlled research workspace</span>
      </div>
    </footer>
  </div>;
}

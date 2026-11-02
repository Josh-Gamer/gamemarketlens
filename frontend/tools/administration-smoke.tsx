// Actual application with explicit synthetic transport; no live requests.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import { AdministrationFixtureTransport, fixture, notify } from "./administration-smoke-state";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";
import "./administration-smoke.css";
import { notificationFixture, notificationUpdate } from "./administration-notifications-smoke";
import { webAccountingFixture } from "./administration-web-smoke";

if (location.hostname !== "127.0.0.1") throw new Error("Loopback-only fixture");
window.fetch = async () => { throw new Error("No network API calls are allowed in this fixture"); };
const account = new AccountSession(new AdministrationFixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
history.replaceState(null, "", "/administration");
function Controls() {
  useSyncExternalStore(listener => { fixture.listeners.add(listener); return () => fixture.listeners.delete(listener); },
    () => fixture.calls.join(",") + fixture.denied + fixture.readFailure + fixture.fresh + fixture.manual + fixture.loseNextWrite);
  return <details className="administration-fixture" aria-label="Offline fixture controls">
    <summary>Offline fixture controls</summary>
    <p>Synthetic metadata; actual App. No database, provider, model, Auth0 or TLS acceptance. Sensitive-window controls simulate server authentication age; expiry uses the normal browser clock.</p>
    {[0, 30, 120, 300].map(seconds => <button key={seconds} onClick={() => {
      fixture.legacyAccess = false; fixture.sensitiveUntil = Date.now() + seconds * 1000;
      notify(); void account.check();
    }}>Sensitive window: {seconds}s</button>)}
    <button onClick={() => { fixture.legacyAccess = true; notify(); void account.check(); }}>Legacy access without timing</button>
    <button onClick={() => { void account.check(); }}>Reread access without renewal</button>
    <button onClick={() => { fixture.readFailure = !fixture.readFailure; notify(); }}>Read failure: {String(fixture.readFailure)}</button>
    <button onClick={() => { fixture.denied = !fixture.denied; notify(); void account.check(); }}>Management refusal: {String(fixture.denied)}</button>
    <button onClick={() => { fixture.fresh = !fixture.fresh; notify(); void account.check(); }}>Fresh sign-in: {String(fixture.fresh)}</button>
    <button onClick={() => { fixture.manual = !fixture.manual; notify(); }}>Manual checks: {String(fixture.manual)}</button>
    <button onClick={() => { fixture.loseNextWrite = true; notify(); }}>Lose next write response: {String(fixture.loseNextWrite)}</button>
    {webAccountingFixture.enabled && <>
      {(["pending", "overage", "unknown", "zero", "assessed", "assessed_pending", "assessed_posted"] as const).map(mode =>
        <button key={mode} onClick={() => { webAccountingFixture.mode = mode; notify(); }}>Web fixture: {mode}</button>)}
      <button onClick={() => { webAccountingFixture.proposalAvailable = !webAccountingFixture.proposalAvailable; notify(); }}>Toggle current proposal availability</button>
    </>}
    {notificationFixture.enabled && <>
      <button onClick={() => { notificationUpdate("progress"); notify(); }}>Add routine progress</button>
      <button onClick={() => { notificationUpdate("outcome"); notify(); }}>Add important result</button>
      <button onClick={() => { notificationUpdate("expire"); notify(); }}>Advance selection clock by 301 seconds</button>
    </>}
    <button onClick={() => { fixture.signedIn = false; account.invalidate("Synthetic account switch"); notify(); }}>Invalidate account</button>
    <output aria-label="Synthetic request log">{fixture.calls.join(", ")}</output>
  </details>;
}
createRoot(document.getElementById("fixture")!).render(<Controls />);
createRoot(document.getElementById("root")!).render(<AppearanceProvider><InterfaceLanguageProvider initialLanguage="en">
  <AccountSessionProvider account={account}><App /></AccountSessionProvider>
</InterfaceLanguageProvider></AppearanceProvider>);

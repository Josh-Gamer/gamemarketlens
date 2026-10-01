import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";
import { Dialog, DialogActions, DialogContent, DialogTitle } from "./components/ui/dialog";
import { PortalSessionContext } from "./components/ui/privacy";
import { AccountSession, type AccountOperation } from "./accountSession";
import { readPublicSignupCapability, type PublicSignupCapability } from "./accountCapabilities";
import type { InventoryData } from "./bffWire";
import { PrivateSessionGate } from "./PrivateSessionGate";
import { SessionRevocationDialog } from "./SessionRevocationDialog";
import styles from "./AccountSessionBoundary.module.css";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

export function PrivateWorkspace({ children, label = "Protected report workspace", preserveReading = false }: {
  children: ReactNode; label?: string; preserveReading?: boolean;
}) {
  const account = useAccountSession();
  return account ? <ConfirmedWorkspace account={account} label={label} preserveReading={preserveReading}>{children}</ConfirmedWorkspace> : children;
}
function ConfirmedWorkspace({ account, label, children, preserveReading }: {
  account: AccountSession; label: string; children: ReactNode; preserveReading: boolean;
}) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  return state.session ? <PrivateSessionGate key={state.epoch} account={account} label={label} preserveReading={preserveReading}>{children}</PrivateSessionGate> : null;
}

const AccountContext = createContext<AccountSession | null>(null);
export const useAccountSession = () => useContext(AccountContext);

type AccountControlsProps = { expanded?: boolean; statusOnly?: boolean; onOpen?: () => void; onSignIn?: () => void };

function AccountPanel({ account, expanded = false, statusOnly = false, onOpen, onSignIn }: AccountControlsProps & { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const [inventory, setInventory] = useState<{ epoch: number; data: InventoryData } | null>(null);
  const [inventoryBusy, setInventoryBusy] = useState(false);
  const [inventoryError, setInventoryError] = useState("");
  const [securityOpen, setSecurityOpen] = useState(false);
  const [capability, setCapability] = useState<{ account: AccountSession; value: PublicSignupCapability } | null>(null);
  const publicSignup = capability?.account === account ? capability.value : null;
  useEffect(() => {
    if (state.status !== "anonymous") return;
    let current = true;
    void readPublicSignupCapability(account.transport).then((value) => {
      if (current) setCapability({ account, value });
    });
    return () => { current = false; };
  }, [account, state.status]);
  const [retrying, setRetrying] = useState(false);
  const [confirmation, setConfirmation] = useState<{ epoch: number; observation: number; operation: AccountOperation; id?: string } | null>(null);
  const inventoryRevision = useRef(0);
  const mounted = useRef(false);
  const inventoryPending = useRef(false);
  const confirmationOpen = useRef(false);
  const restoreFocus = useRef<{ epoch: number; target: HTMLElement } | null>(null);
  confirmationOpen.current = confirmation?.epoch === state.epoch &&
    confirmation.observation === state.observation && state.status === "authenticated";
  function openConfirmation(operation: AccountOperation, target: HTMLElement, id?: string) {
    const current = account.snapshot();
    if (!mounted.current || current.epoch !== state.epoch || current.status !== "authenticated" || current.busy) return;
    restoreFocus.current = { epoch: current.epoch, target };
    if (current.revocationEnabled && (operation === "revokeOther" || operation === "revokeAll")) {
      void account.revocationIntent("create", operation === "revokeOther" ? "revoke_other" : "revoke_all", id);
      return;
    }
    setConfirmation({ epoch: current.epoch, observation: current.observation, operation, id });
  }
  function finishConfirmationExit() {
    if (confirmationOpen.current) return;
    const restore = restoreFocus.current;
    restoreFocus.current = null;
    const current = account.snapshot();
    if (!mounted.current) return;
    if (current.status !== "authenticated") {
      document.getElementById("account-session-status")?.focus({ preventScroll: true });
      return;
    }
    if (restore && current.epoch === restore.epoch && restore.target.isConnected &&
        !restore.target.closest("[hidden], [inert], [aria-hidden='true']")) {
      restore.target.focus({ preventScroll: true });
    } else document.getElementById("account-session-status")?.focus({ preventScroll: true });
  }
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; ++inventoryRevision.current; }; }, []);
  useEffect(() => {
    ++inventoryRevision.current;
    inventoryPending.current = false;
    setInventory(null); setInventoryBusy(false); setInventoryError(""); setConfirmation(null); setSecurityOpen(false);
    restoreFocus.current = null;
  }, [state.epoch]);
  useEffect(() => {
    if (state.status === "authenticated") return;
    if (confirmation) document.getElementById("account-session-status")?.focus({ preventScroll: true });
    setConfirmation(null); restoreFocus.current = null;
  }, [state.status, confirmation]);
  async function loadSessions() {
    if (inventoryPending.current || account.snapshot().status !== "authenticated") return;
    inventoryPending.current = true;
    const revision = ++inventoryRevision.current;
    const lease = account.lease();
    setInventoryBusy(true); setInventoryError("");
    try {
      const result = await account.inventory();
      if (!mounted.current || !lease.current() || revision !== inventoryRevision.current) return;
      if (result.ok) setInventory({ epoch: state.epoch, data: result.data });
      else setInventoryError("Your session list could not be confirmed. You can explicitly refresh it.");
    } catch { /* Epoch invalidation deliberately discards late outcomes. */ }
    finally {
      if (mounted.current && lease.current() && revision === inventoryRevision.current) {
        inventoryPending.current = false; setInventoryBusy(false);
      }
    }
  }
  const authenticated = state.status === "authenticated";
  const pending = confirmationOpen.current ? confirmation : null;
  const summary = state.session;
  const display = authenticated ? "authenticated" : summary ? "revalidating"
    : state.status === "checking" ? (state.busy || state.epoch > 1 ? "hard-transition" : "initial-check") : state.status;
  const statusText = authenticated ? "Signed in" : state.status === "checking" ? "Checking session…"
    : state.status === "anonymous" ? "Signed out" : "Session unavailable";
  const ordinaryConfirmation = !state.note || state.note === "Current session confirmed." || Boolean(state.revocationIntent);
  const unavailableNotice = state.status === "unavailable" || retrying;
  const genericUnavailableNote = !state.note || [
    "Your session could not be confirmed. Check again when ready.",
    "Your session could not be confirmed.",
    "Access could not be confirmed. Check your session before continuing.",
  ].includes(state.note);
  const unavailableDetail = genericUnavailableNote || retrying
    ? "We couldn't confirm your session. This doesn't mean it has expired."
    : `${state.note} This doesn't mean your session has expired.`;
  const quiet = statusOnly && ((state.status === "checking" && !retrying) ||
    (authenticated && ordinaryConfirmation) || (state.status === "anonymous" &&
      (!state.note || state.note === "Sign in to continue.")));
  return <UiElement as={"section"} textProps={["aria-label"]} aria-label="Account" className={styles.panel} data-session-display={display} data-session-quiet={quiet}>
    <div className={`${styles.toolbar}${unavailableNotice ? ` ${styles.unavailableToolbar}` : ""}`}>
      <p id="account-session-status" role="status" aria-live="polite" tabIndex={-1}>
        <span className={unavailableNotice ? styles.statusTitle : undefined}><UiText text={statusText} /></span>
        {unavailableNotice ? <span className={styles.statusDetail}><UiText text={unavailableDetail} /></span>
          : state.status === "anonymous" && state.note ? <span><br /><UiText text={state.note} /></span> : null}
      </p>
      {!statusOnly && summary ? <div className={styles.actions}>
        {!expanded && <Button type="button" disabled={!authenticated || state.busy} aria-expanded={onOpen ? undefined : securityOpen} aria-controls={onOpen ? undefined : "account-security"}
          onClick={() => {
            if (account.snapshot().status !== "authenticated") return;
            if (onOpen) onOpen();
            else setSecurityOpen(open => !open);
          }}><UiText text={"Account & security"} /></Button>}
        <Button type="button" disabled={!authenticated || state.busy} onClick={(event) => openConfirmation("logout", event.currentTarget)}><UiText text={"Sign out"} /></Button>
      </div> : !statusOnly && state.status === "anonymous" ? <div className={styles.actions}>
        <Button type="button" variant="contained" disabled={state.busy}
          onClick={() => {
            if (account.snapshot().status !== "anonymous" || account.snapshot().busy) return;
            if (onSignIn) onSignIn();
            else void account.startAuthorization("signIn", (url) => window.location.assign(url));
          }}><UiText text={"Sign in"} /></Button>
        {publicSignup === "enabled" ? <Button type="button" disabled={state.busy}
          onClick={() => {
            if (account.snapshot().status !== "anonymous" || account.snapshot().busy) return;
            document.getElementById("account-session-status")?.focus({ preventScroll: true });
            void account.startAuthorization("signUp", (url) => window.location.assign(url));
          }}><UiText text={"Create account"} /></Button> : null}
      </div> : state.status === "unavailable" || retrying ? <Button type="button" disabled={state.busy || retrying || state.status === "checking"}
          onClick={() => {
            if (account.snapshot().status !== "unavailable") return;
            setRetrying(true);
            void account.check().finally(() => { if (mounted.current) setRetrying(false); });
          }}><UiText text={"Retry session check"} /></Button> : null}
    </div>
    {!statusOnly && state.status === "anonymous" ? <>
      <p>{publicSignup === "enabled" ? <UiText text={"Create account opens the secure identity page for password setup and email verification."} /> : publicSignup === "disabled" ? <UiText text={"Self-service registration is not available."} /> : publicSignup === "unavailable" ? <UiText text={"Registration status is temporarily unavailable. Sign in is still available."} /> : <UiText text={"Checking registration availability."} />}</p>
      <details className={styles.advanced}>
        <summary><UiText text={"Registration, verification & account help"} /></summary>
        <p><UiText text={"GameMarketLens does not receive your password or email verification code. Complete these steps on the identity page."} /></p>
        <p><UiText text={"If a verification email has not arrived, check your spam folder and use the options offered on that identity page. GameMarketLens cannot confirm that an email was sent."} /></p>
        <p><UiText text={"If you return here without access, the flow may be incomplete or expired. Start a new flow; an old verification link or callback cannot sign you in here."} /></p>
        <p>{publicSignup === "enabled" ? <UiText text={"For first activation, choose Create account again, then use your existing identity account on the secure page if you already registered. Switching from Sign in to registration on that page does not activate your GameMarketLens account."} /> : <UiText text={"If your identity account was prepared for you but has never opened GameMarketLens, ask the author for the controlled activation path. Ordinary Sign in cannot create your first GameMarketLens binding."} />}</p>
        <p><UiText text={"For password recovery, choose Sign in and use the password recovery option on the identity page. After resetting, return here and begin a new sign-in. Resetting the provider password does not guarantee that existing GameMarketLens sessions are revoked."} /></p>
        <p><UiText text={"Account activation starts an empty personal report space, with up to five saved reports. It does not grant research access, model credit or source permissions. Research availability is controlled separately."} /></p>
      </details>
    </> : null}
    <div id="account-security" hidden={!expanded && !securityOpen}>
      {(expanded || securityOpen) && summary ? <UiElement as={PrivateWorkspace} textProps={["label"]} label="Account security details"><Card className={styles.security}>
      <Typography component="h2" variant="h2"><UiText text={"Account & security"} /></Typography>
      <p><UiText text={"Manage application sessions. These actions do not sign out your identity provider or delete downloaded files."} /></p>
      <p>{state.sessionPolicy === "r5-research-idle1800-absolute14400-v2" ? <UiText text={"This research session has a 30-minute inactivity limit and a fixed limit of up to 4 hours after authentication. Session checks do not extend it."} /> : <UiText text={"This session uses the existing short authentication policy. The expiry times below apply."} />}</p>
      <div className={styles.actions}>
        <Button type="button" disabled={!authenticated || state.busy || inventoryBusy} onClick={() => void loadSessions()}><UiText text={"Show or refresh my sessions"} /></Button>
        <Button type="button" disabled={!authenticated || state.busy} onClick={(event) => openConfirmation("revokeAll", event.currentTarget)}><UiText text={"Revoke all my sessions"} /></Button>
      </div>
      <details className={styles.advanced}>
        <summary><UiText text={"Session details / Advanced"} /></summary>
        <dl className={styles.summary}>
          <div><dt><UiText text={"Session ID"} /></dt><dd>{summary.session_id}</dd></div>
          <div><dt><UiText text={"Created"} /></dt><dd><time dateTime={summary.created_at}>{summary.created_at}</time></dd></div>
          <div><dt><UiText text={"Last seen"} /></dt><dd><time dateTime={summary.last_seen_at}>{summary.last_seen_at}</time></dd></div>
          <div><dt><UiText text={"Idle expiry"} /></dt><dd><time dateTime={summary.idle_expires_at}>{summary.idle_expires_at}</time></dd></div>
          <div><dt><UiText text={"Absolute expiry"} /></dt><dd><time dateTime={summary.absolute_expires_at}>{summary.absolute_expires_at}</time></dd></div>
        </dl>
        <div className={styles.actions}>
          <Button type="button" disabled={!authenticated || state.busy} onClick={() => { if (account.snapshot().status === "authenticated") void account.check(); }}><UiText text={"Check session again"} /></Button>
          <Button type="button" disabled={!authenticated || state.busy} onClick={(event) => openConfirmation("rotate", event.currentTarget)}><UiText text={"Rotate current session"} /></Button>
        </div>
      </details>
      {inventoryError ? <p role="alert"><UiText text={inventoryError} /></p> : null}
      {inventory?.epoch === state.epoch ? <ul className={styles.sessions}>{inventory.data.sessions.map((item) =>
        <li key={item.session_id}>
          <strong>{item.is_current ? <UiText text={"Current session"} /> : <UiText text={"Other session"} />}</strong>
          <span>{item.browser_family ?? <UiText text={"Unknown browser"} />} / {item.operating_system_family ?? <UiText text={"Unknown operating system"} />}</span>
          <span><UiText text={"Last seen: "} /><time dateTime={item.last_seen_at}>{item.last_seen_at}</time></span>
          <span><UiText text={"Created: "} /><time dateTime={item.created_at}>{item.created_at}</time></span>
          <span><UiText text={"Idle expiry: "} /><time dateTime={item.idle_expires_at}>{item.idle_expires_at}</time></span>
          <span><UiText text={"Absolute expiry: "} /><time dateTime={item.absolute_expires_at}>{item.absolute_expires_at}</time></span>
          {!item.is_current ? <Button type="button" disabled={state.busy} onClick={(event) => openConfirmation("revokeOther", event.currentTarget, item.session_id)}><UiText text={"Revoke this other session"} /></Button> : null}
        </li>)}</ul> : null}
      </Card></UiElement> : null}
    </div>
    {authenticated ? <Dialog open={Boolean(pending)} disableRestoreFocus
      slotProps={{ transition: { onExited: finishConfirmationExit } }}
      onClose={() => !account.snapshot().busy && setConfirmation(null)} aria-labelledby="session-confirmation-title">
      <DialogTitle id="session-confirmation-title"><UiText text={"Confirm session action"} /></DialogTitle>
      <DialogContent><p>{pending?.operation === "rotate" ? <UiText text={"Replace this session's credentials. Unsaved work in this tab will be cleared. The session row may stay the same."} /> : pending?.operation === "revokeAll" ? <UiText text={"Revoke all your application sessions, including this one. Unsaved work will be cleared and you will need to sign in again."} /> : pending?.operation === "revokeOther" ? <UiText text={"Revoke the selected other application session. This does not sign out the identity provider. Current work will be cleared while the session is checked again."} /> : <UiText text={"Sign out this application session and clear unsaved work. This does not sign out the identity provider or delete files you already saved."} />}</p></DialogContent>
      <DialogActions>
        <Button type="button" disabled={state.busy} onClick={() => setConfirmation(null)}><UiText text={"Cancel"} /></Button>
        <Button type="button" disabled={state.busy} onClick={() => {
          const current = account.snapshot();
          if (!pending || current.epoch !== pending.epoch || current.observation !== pending.observation ||
              current.status !== "authenticated" || current.busy) return;
          setConfirmation(null); void account.mutate(pending.operation, pending.id);
        }}><UiText text={"Confirm session action"} /></Button>
      </DialogActions>
    </Dialog> : null}
    <SessionRevocationDialog account={account} restoreFocus={finishConfirmationExit} />
  </UiElement>;
}

export function AccountSessionProvider({ account, children }: { account: AccountSession; children: ReactNode }) {
  const connection = useRef(0);
  useEffect(() => {
    const revision = ++connection.current;
    let channel: BroadcastChannel | null = null;
    if (typeof BroadcastChannel !== "undefined") {
      channel = new BroadcastChannel("gmi-session-invalidation-v1");
      channel.onmessage = (event: MessageEvent<unknown>) => {
        if (event.data !== "invalidate") return;
        void account.revalidate("Another tab changed session state. Checking this tab's session.");
      };
    }
    account.setBroadcast(() => channel?.postMessage("invalidate"));
    const pagehide = () => account.invalidate("Page suspended. Private work was cleared.");
    const pageshow = (event: PageTransitionEvent) => { if (event.persisted) void account.revalidate("Restored page: checking your session."); };
    let hidden = document.visibilityState === "hidden";
    const visibility = () => {
      const nextHidden = document.visibilityState === "hidden";
      if (hidden && !nextHidden) void account.check("Page visible again: checking your session.");
      hidden = nextHidden;
    };
    window.addEventListener("pagehide", pagehide);
    window.addEventListener("pageshow", pageshow);
    document.addEventListener("visibilitychange", visibility);
    void account.check();
    return () => {
      window.removeEventListener("pagehide", pagehide);
      window.removeEventListener("pageshow", pageshow);
      document.removeEventListener("visibilitychange", visibility);
      channel?.close(); account.setBroadcast(() => undefined);
      // StrictMode immediately remounts the same boundary. Do not duplicate bootstrap.
      queueMicrotask(() => { if (connection.current === revision) account.invalidate("Session view unmounted."); });
    };
  }, [account]);
  return <AccountContext.Provider value={account}>
    <PortalSessionContext.Provider value={account}>{children}</PortalSessionContext.Provider>
  </AccountContext.Provider>;
}

export function AccountControls(props: AccountControlsProps = {}) {
  const account = useAccountSession();
  return account ? <AccountPanel account={account} {...props} /> : null;
}

// Retained for isolated workflow consumers; the product entry composes its public shell separately.
export function AccountSessionBoundary({ account, children }: { account: AccountSession; children: ReactNode }) {
  return <AccountSessionProvider account={account}>
    <AccountControls />
    <PrivateWorkspace>{children}</PrivateWorkspace>
  </AccountSessionProvider>;
}

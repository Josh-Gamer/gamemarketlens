import { createContext, useContext, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import Button from "./components/ui/button";
import { ActivityIndicator } from "./components/ActivityStatus";
import { AccountSecurityPanel } from "./AccountSecurityPanel";
import { AllowanceNotices } from "./AllowanceNotices";
import { accountActions } from "./AccountPresentation";
import { accountNotice } from "./accountNotices";
import { Dialog, DialogActions, DialogContent, DialogTitle } from "./components/ui/dialog";
import { PortalSessionContext } from "./components/ui/privacy";
import { AccountSession, type AccountOperation } from "./accountSession";
import { readSignInCapabilities, type SignInCapabilities } from "./accountCapabilities";
import type { InventoryData } from "./bffWire";
import { refusalNotice } from "./requestRefusal";
import { PrivateSessionGate } from "./PrivateSessionGate";
import { SessionRevocationDialog } from "./SessionRevocationDialog";
import styles from "./AccountSessionBoundary.module.css";
import { UiElement, UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";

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

type AccountControlsProps = { expanded?: boolean; statusOnly?: boolean; deviceChoice?: boolean; onOpen?: () => void; onSignIn?: (keepDevice?: boolean) => void };

function AccountPanel({ account, expanded = false, statusOnly = false, deviceChoice = false, onOpen, onSignIn }: AccountControlsProps & { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const [inventory, setInventory] = useState<{ epoch: number; data: InventoryData } | null>(null);
  const [inventoryBusy, setInventoryBusy] = useState(false);
  const [inventoryError, setInventoryError] = useState("");
  const [securityOpen, setSecurityOpen] = useState(false);
  const [capability, setCapability] = useState<{ account: AccountSession; value: SignInCapabilities } | null>(null);
  const signInCapabilities = capability?.account === account ? capability.value : null;
  const publicSignup = signInCapabilities?.publicSignup ?? null;
  const deviceCheckbox = useRef<HTMLInputElement>(null);
  const activationVisible = useRef(false);
  activationVisible.current = !statusOnly && publicSignup === "disabled";
  useEffect(() => {
    if (state.status !== "anonymous") return;
    let current = true;
    void readSignInCapabilities(account.transport).then((value) => {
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
    if (!mounted.current || current.epoch !== state.epoch || current.observation !== state.observation ||
        current.status !== "authenticated" || current.busy) return;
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
      else {
        if (result.failure.status === 403) setInventory(null);
        setInventoryError(refusalNotice(result.failure) ?? "Login records could not be loaded. Please try refreshing the list.");
      }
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
  const statusText = state.busy && state.note === "Starting secure sign-in. The outcome is not yet confirmed."
    ? "Opening secure sign-in…"
    : authenticated ? "Signed in" : state.status === "checking" ? "Checking login status…"
      : state.status === "anonymous" ? "Signed out" : "Login status unavailable";
  const ordinaryConfirmation = !state.note || state.note === "Current session confirmed." || Boolean(state.revocationIntent);
  const unavailableNotice = state.status === "unavailable" || retrying;
  const genericUnavailableNote = !state.note || [
    "Your session could not be confirmed. Check again when ready.",
    "Your session could not be confirmed.",
    "Access could not be confirmed. Check your session before continuing.",
  ].includes(state.note);
  const unavailableDetail = genericUnavailableNote || retrying
    ? "We couldn't confirm your login status. This doesn't mean your login has expired."
    : accountNotice(state.note);
  const quiet = statusOnly && ((state.status === "checking" && !retrying) ||
    (authenticated && ordinaryConfirmation && !state.revocationReadFailure) || (state.status === "anonymous" &&
      (!state.note || state.note === "Sign in to continue.")));
  const signedOutCard = expanded && !statusOnly && state.status === "anonymous";
  const registrationNotice = publicSignup === "enabled"
    ? "Create account opens the secure identity page for password setup and email verification."
    : publicSignup === "disabled" ? "Self-service registration is not available."
      : publicSignup === "unavailable" ? "Registration status is temporarily unavailable. Sign in is still available."
        : "Checking registration availability.";
  return <UiElement as={"section"} textProps={["aria-label"]} aria-label="Account" className={styles.panel} data-account-controls={!statusOnly} data-session-display={display} data-session-quiet={quiet}>
    <div className={`${styles.toolbar}${unavailableNotice ? ` ${styles.unavailableToolbar}` : ""}${signedOutCard ? ` ${styles.signInCard}` : ""}`}>
      {signedOutCard ? <h2 className={styles.signInTitle}><UiText text="Sign in to GameMarketLens" /></h2> : null}
      <p id="account-session-status" role="status" aria-live="polite" tabIndex={-1}>
        <span className={unavailableNotice ? styles.statusTitle : state.status === "checking" ? styles.checkingStatus : undefined}>
          {state.status === "checking" ? <ActivityIndicator /> : null}
          <UiText text={signedOutCard && !state.busy ? "Sign in to manage your account and open saved reports." : statusText} />
        </span>
        {!statusOnly && authenticated && state.accountEmail ? <span className={styles.accountIdentity}>
          <span><UiText text="Signed in as" /></span><bdi>{state.accountEmail}</bdi>
        </span> : null}
        {unavailableNotice ? <span className={styles.statusDetail}><UiText text={unavailableDetail} /></span>
          : state.status === "anonymous" && state.note && !(signedOutCard && state.note === "Sign in to continue.") ? <span><br /><UiText text={accountNotice(state.note)} /></span> : null}
      </p>
      {!statusOnly && summary ? <div className={styles.actions}>
        {!expanded && <Button type="button" disabled={!authenticated || state.busy} aria-expanded={onOpen ? undefined : securityOpen} aria-controls={onOpen ? undefined : "account-security"}
          onClick={() => {
            if (account.snapshot().status !== "authenticated") return;
            if (onOpen) onOpen();
            else setSecurityOpen(open => !open);
          }}><UiText text={"Account & security"} /></Button>}
        {!expanded && !securityOpen ? <Button type="button" disabled={!authenticated || state.busy} onClick={(event) => openConfirmation("logout", event.currentTarget)}><UiText text={"Sign out"} /></Button> : null}
      </div> : !statusOnly && state.status === "anonymous" ? <div className={styles.actions}>
        {deviceChoice && signInCapabilities?.deviceLogin && <label>
          <input key={state.epoch} ref={deviceCheckbox} id="keep-device-sign-in" type="checkbox" defaultChecked={false} disabled={state.busy} />
          {" "}<UiText text="Keep me signed in on this device for 7 days" />
        </label>}
        <Button type="button" variant="contained" disabled={state.busy}
          onClick={() => {
            if (account.snapshot().status !== "anonymous" || account.snapshot().busy) return;
            const keepDevice = deviceCheckbox.current?.checked === true;
            if (onSignIn) onSignIn(keepDevice);
            else void account.startAuthorization("signIn", (url) => window.location.assign(url), undefined, keepDevice);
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
          }}><UiText text={"Check login status"} /></Button> : null}
      {signedOutCard ? <p className={styles.registrationHint}><UiText text={registrationNotice} /></p> : null}
    </div>
    {!statusOnly && state.status === "anonymous" ? <>
      {!signedOutCard ? <p><UiText text={registrationNotice} /></p> : null}
      <details className={styles.advanced}>
        <summary><UiText text={"Registration, verification & account help"} /></summary>
        <p><UiText text={"GameMarketLens does not receive your password or email verification code. Complete these steps on the identity page."} /></p>
        <p><UiText text={"If a verification email has not arrived, check your spam folder and use the options offered on that identity page. GameMarketLens cannot confirm that an email was sent."} /></p>
        <p><UiText text={"If you return here without access, the flow may be incomplete or expired. Start a new flow; an old verification link or callback cannot sign you in here."} /></p>
        {publicSignup === "enabled" || publicSignup === "disabled" ? <p>{publicSignup === "enabled" ? <UiText text={"For first activation, choose Create account again, then use your existing identity account on the secure page if you already registered. Switching from Sign in to registration on that page does not activate your GameMarketLens account."} /> : <UiText text={"If the author has prepared your account and arranged activation, verify your email, then activate it below. Use ordinary Sign in on later visits. Public registration remains closed."} />}</p> : null}
        {publicSignup === "disabled" ? <Button type="button" disabled={state.busy}
          onClick={() => {
            const current = account.snapshot();
            if (current.status !== "anonymous" || current.busy || !activationVisible.current) return;
            document.getElementById("account-session-status")?.focus({ preventScroll: true });
            void account.startAuthorization("signUp", (url) => {
              if (!mounted.current || !activationVisible.current) throw new Error("Activation view changed.");
              window.location.assign(url);
            });
          }}><UiText text={"Activate a prepared account"} /></Button> : null}
        <p><UiText text={"To reset your password, choose Sign in and use password recovery on the secure login page. Then return here and sign in again. A password reset does not necessarily end your other GameMarketLens logins."} /></p>
        <p><UiText text={"Account activation starts an empty personal report space, with up to five saved reports. It does not grant research access, model credit or source permissions. Research availability is controlled separately."} /></p>
      </details>
    </> : null}
    <div id="account-security" hidden={!expanded && !securityOpen}>
      {(expanded || securityOpen) && summary ? <UiElement as={PrivateWorkspace} textProps={["label"]} label="Account security details">
        <AccountSecurityPanel summary={summary}
          sessionPolicy={state.sessionPolicy}
          disabled={!authenticated || state.busy} inventoryBusy={inventoryBusy}
          inventory={inventory?.epoch === state.epoch ? inventory.data : null} inventoryError={inventoryError}
          onLoad={() => void loadSessions()} onConfirm={openConfirmation}
          onCheck={() => { if (account.snapshot().status === "authenticated") void account.check(); }} />
        <AllowanceNotices account={account} />
      </UiElement> : null}
    </div>
    {authenticated ? <Dialog open={Boolean(pending)} disableRestoreFocus
      slotProps={{ transition: { onExited: finishConfirmationExit } }}
      onClose={() => !account.snapshot().busy && setConfirmation(null)} aria-labelledby="session-confirmation-title">
      <DialogTitle id="session-confirmation-title"><UiText text={accountActions[pending?.operation ?? "logout"].title} /></DialogTitle>
      <DialogContent>
        <p><UiText text={accountActions[pending?.operation ?? "logout"].description} /></p>
        <p><UiText text="After signing out, you may be able to sign in again without entering your password." /></p>
        {pending?.operation !== "logout" ? <p><UiText text="Saved reports and downloaded files are kept when you sign out." /></p> : null}
      </DialogContent>
      <DialogActions>
        <Button type="button" disabled={state.busy} onClick={() => setConfirmation(null)}><UiText text={"Cancel"} /></Button>
        <Button type="button" disabled={state.busy} onClick={() => {
          const current = account.snapshot();
          if (!pending || current.epoch !== pending.epoch || current.observation !== pending.observation ||
              current.status !== "authenticated" || current.busy) return;
          setConfirmation(null); void account.mutate(pending.operation, pending.id);
        }}><UiText text={accountActions[pending?.operation ?? "logout"].action} /></Button>
      </DialogActions>
    </Dialog> : null}
    <SessionRevocationDialog account={account} restoreFocus={finishConfirmationExit} />
  </UiElement>;
}

export function AccountSessionProvider({ account, children }: { account: AccountSession; children: ReactNode }) {
  const websiteLanguage = useWebsiteLanguage();
  useLayoutEffect(() => { account.setAuthorizationLanguage(websiteLanguage); }, [account, websiteLanguage]);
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

import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import Typography from "@mui/material/Typography";
import { AccountSession, type AccountOperation } from "./accountSession";
import type { InventoryData } from "./bffWire";
import styles from "./AccountSessionBoundary.module.css";

const AccountContext = createContext<AccountSession | null>(null);
export const useAccountSession = () => useContext(AccountContext);

function AccountPanel({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const [inventory, setInventory] = useState<{ epoch: number; data: InventoryData } | null>(null);
  const [inventoryBusy, setInventoryBusy] = useState(false);
  const [inventoryError, setInventoryError] = useState("");
  const [confirmation, setConfirmation] = useState<{ epoch: number; operation: AccountOperation; id?: string } | null>(null);
  const inventoryRevision = useRef(0);
  const mounted = useRef(false);
  const inventoryPending = useRef(false);
  const confirmationOpen = useRef(false);
  const restoreFocus = useRef<{ epoch: number; target: HTMLElement } | null>(null);
  confirmationOpen.current = confirmation?.epoch === state.epoch && state.status === "authenticated";
  function openConfirmation(operation: AccountOperation, target: HTMLElement, id?: string) {
    const current = account.snapshot();
    if (!mounted.current || current.epoch !== state.epoch || current.status !== "authenticated" || current.busy) return;
    restoreFocus.current = { epoch: current.epoch, target };
    setConfirmation({ epoch: current.epoch, operation, id });
  }
  function finishConfirmationExit() {
    if (confirmationOpen.current) return;
    const restore = restoreFocus.current;
    restoreFocus.current = null;
    if (!mounted.current || !restore || account.snapshot().epoch !== restore.epoch) return;
    if (restore.target.isConnected && !restore.target.closest("[hidden], [aria-hidden='true']")) restore.target.focus();
  }
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; ++inventoryRevision.current; }; }, []);
  useEffect(() => {
    ++inventoryRevision.current;
    inventoryPending.current = false;
    setInventory(null); setInventoryBusy(false); setInventoryError(""); setConfirmation(null);
  }, [state.epoch]);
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
  const pending = confirmation?.epoch === state.epoch && authenticated ? confirmation : null;
  const summary = state.session;
  return <Card component="section" aria-labelledby="account-session-heading" className={styles.panel}>
    <Typography component="h2" variant="h2" id="account-session-heading">Account and sessions</Typography>
    <p role="status" aria-live="polite">{state.note}</p>
    {authenticated && summary ? <>
      <dl className={styles.summary}>
        <div><dt>Current session</dt><dd>{summary.session_id}</dd></div>
        <div><dt>Created</dt><dd><time dateTime={summary.created_at}>{summary.created_at}</time></dd></div>
        <div><dt>Last seen</dt><dd><time dateTime={summary.last_seen_at}>{summary.last_seen_at}</time></dd></div>
        <div><dt>Idle expiry</dt><dd><time dateTime={summary.idle_expires_at}>{summary.idle_expires_at}</time></dd></div>
        <div><dt>Absolute expiry</dt><dd><time dateTime={summary.absolute_expires_at}>{summary.absolute_expires_at}</time></dd></div>
      </dl>
      <div className={styles.actions}>
        <Button type="button" disabled={state.busy || inventoryBusy} onClick={() => void loadSessions()}>Show or refresh my sessions</Button>
        <Button type="button" disabled={state.busy} onClick={(event) => openConfirmation("rotate", event.currentTarget)}>Rotate current session</Button>
        <Button type="button" disabled={state.busy} onClick={(event) => openConfirmation("logout", event.currentTarget)}>Sign out</Button>
        <Button type="button" disabled={state.busy} onClick={(event) => openConfirmation("revokeAll", event.currentTarget)}>Revoke all my sessions</Button>
      </div>
      {inventoryError ? <p role="alert">{inventoryError}</p> : null}
      {inventory?.epoch === state.epoch ? <ul className={styles.sessions}>{inventory.data.sessions.map((item) =>
        <li key={item.session_id}>
          <strong>{item.is_current ? "Current session" : "Other session"}</strong>
          <span>{item.browser_family ?? "Unknown browser"} / {item.operating_system_family ?? "Unknown operating system"}</span>
          <span>Last seen: <time dateTime={item.last_seen_at}>{item.last_seen_at}</time></span>
          <span>Created: <time dateTime={item.created_at}>{item.created_at}</time></span>
          <span>Idle expiry: <time dateTime={item.idle_expires_at}>{item.idle_expires_at}</time></span>
          <span>Absolute expiry: <time dateTime={item.absolute_expires_at}>{item.absolute_expires_at}</time></span>
          {!item.is_current ? <Button type="button" disabled={state.busy} onClick={(event) => openConfirmation("revokeOther", event.currentTarget, item.session_id)}>Revoke this other session</Button> : null}
        </li>)}</ul> : null}
    </> : null}
    {!authenticated ? <p>Your reports are available only after the current application session is confirmed.</p> : null}
    <div className={styles.actions}>
      <Button type="button" disabled={state.busy || state.status === "checking"} onClick={() => void account.check()}>Check session again</Button>
      <Button type="button" disabled={state.busy} onClick={() => void account.startAuthorization("signIn", (url) => window.location.assign(url))}>Sign in</Button>
      <Button type="button" disabled={state.busy} onClick={() => void account.startAuthorization("signUp", (url) => window.location.assign(url))}>Sign up</Button>
    </div>
    <p>Sign-in opens the configured identity provider. Returning to an active session does not confirm that a new sign-in or account change succeeded.</p>
    <Dialog open={Boolean(pending)} disableRestoreFocus slotProps={{ transition: { onExited: finishConfirmationExit } }}
      onClose={() => !account.snapshot().busy && setConfirmation(null)} aria-labelledby="session-confirmation-title">
      <DialogTitle id="session-confirmation-title">Confirm session action</DialogTitle>
      <DialogContent><p>{pending?.operation === "rotate"
        ? "Replace this session's credentials. Unsaved work in this tab will be cleared. The session row may stay the same."
        : pending?.operation === "revokeAll"
          ? "Revoke all your application sessions, including this one. Unsaved work will be cleared and you will need to sign in again."
          : pending?.operation === "revokeOther"
            ? "Revoke the selected other application session. This does not sign out the identity provider. Current work will be cleared while the session is checked again."
            : "Sign out this application session and clear unsaved work. This does not sign out the identity provider or delete files you already saved."}</p></DialogContent>
      <DialogActions>
        <Button type="button" disabled={state.busy} onClick={() => setConfirmation(null)}>Cancel</Button>
        <Button type="button" disabled={state.busy} onClick={() => {
          const current = account.snapshot();
          if (!pending || current.epoch !== pending.epoch || current.status !== "authenticated" || current.busy) return;
          setConfirmation(null); void account.mutate(pending.operation, pending.id);
        }}>Confirm session action</Button>
      </DialogActions>
    </Dialog>
  </Card>;
}

export function AccountSessionBoundary({ account, children }: { account: AccountSession; children: ReactNode }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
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
    <AccountPanel account={account} />
    {state.session ? <section key={state.epoch} aria-label="Protected report workspace"
      hidden={state.status !== "authenticated"} inert={state.status !== "authenticated"}
      style={state.status !== "authenticated" ? { display: "none" } : undefined}
      onClickCapture={(event) => { if (account.snapshot().status !== "authenticated") event.stopPropagation(); }}
      onChangeCapture={(event) => { if (account.snapshot().status !== "authenticated") event.stopPropagation(); }}
      onSubmitCapture={(event) => {
        if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); }
      }}>{children}</section> : null}
  </AccountContext.Provider>;
}

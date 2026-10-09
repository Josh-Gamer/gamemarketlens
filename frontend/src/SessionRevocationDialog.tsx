import { useEffect, useRef, useSyncExternalStore } from "react";
import Button from "./components/ui/button";
import { Dialog, DialogActions, DialogContent, DialogTitle } from "./components/ui/dialog";
import type { AccountSession } from "./accountSession";
import styles from "./AccountSessionBoundary.module.css";
import { AccountTime, accountActions } from "./AccountPresentation";
import { accountNotice } from "./accountNotices";
import { UiText } from "./i18n/InterfaceLanguage";
import { SessionConfirmationReadNotice } from "./SessionConfirmationReadNotice";

/** A returned authentication only restores confirmation; it never submits a mutation. */
export function SessionRevocationDialog({ account, restoreFocus }: {
  account: AccountSession;
  restoreFocus: () => void;
}) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const restored = useRef<{ account: AccountSession; epoch: number } | null>(null);
  useEffect(() => {
    if (state.status !== "authenticated" || !state.revocationEnabled || state.busy ||
        (restored.current?.account === account && restored.current.epoch === state.epoch)) return;
    restored.current = { account, epoch: state.epoch };
    void account.revocationIntent("read");
  }, [account, state.status, state.revocationEnabled, state.busy, state.epoch]);
  const item = state.status === "authenticated" ? state.revocationIntent : null;
  const cancel = () => { if (!account.snapshot().busy) void account.revocationIntent("cancel"); };
  return <>
    <SessionConfirmationReadNotice account={account} state={state} />
    {state.revocationEnabled && state.status === "authenticated" && state.note &&
      state.note !== "Current session confirmed." ? <p role="status" aria-live="polite"><UiText text={accountNotice(state.note)} /></p> : null}
    <Dialog open={Boolean(item)} onClose={cancel} disableRestoreFocus
      slotProps={{ transition: { onExited: restoreFocus } }}
      aria-labelledby="revocation-confirmation-title">
      <DialogTitle id="revocation-confirmation-title"><UiText text={accountActions[item?.purpose === "revoke_all" ? "revokeAll" : "revokeOther"].title} /></DialogTitle>
      <DialogContent>
        <p><UiText text={item?.purpose === "revoke_all" ? "Every GameMarketLens login for your account, including this one, will end. Unsaved work will be cleared and you'll need to sign in again." : "The selected other GameMarketLens login will end. This browser will stay signed in."} /></p>
        {item?.target_session_id ? <details className={styles.advanced}>
          <summary><UiText text="Selected login details" /></summary>
          <dl className={styles.summary}><div><dt><UiText text="Login record ID" /></dt><dd>{item.target_session_id}</dd></div></dl>
        </details> : null}
        <p><UiText text="Saved reports and downloaded files are kept when you sign out." /></p>
        <p><UiText text="After signing out, you may be able to sign in again without entering your password." /></p>
        {item?.recent_authentication ? <p><UiText text={"Confirm only if this is the action you chose."} /></p>
          : <p><UiText text="Sign in again to verify this action. After returning, you'll confirm it yourself. Starting sign-in clears unsaved work." /></p>}
        {item ? <p><UiText text={"This confirmation expires at "} /><AccountTime value={item.expires_at} /><UiText text={". The server checks the deadline."} /></p> : null}
      </DialogContent>
      <DialogActions>
        <Button autoFocus type="button" disabled={state.busy} onClick={cancel}><UiText text={"Cancel"} /></Button>
        {item?.recent_authentication ? <Button type="button" disabled={state.busy}
          onClick={() => void account.confirmRevocation(item.intent_id)}><UiText text={accountActions[item?.purpose === "revoke_all" ? "revokeAll" : "revokeOther"].action} /></Button>
          : <Button type="button" disabled={state.busy || !item}
            onClick={() => { if (item) void account.startAuthorization("signIn", (url) => window.location.assign(url), item.intent_id); }}><UiText text={"Sign in to confirm"} /></Button>}
      </DialogActions>
    </Dialog>
  </>;
}

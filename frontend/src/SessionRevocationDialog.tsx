import { useEffect, useRef, useSyncExternalStore } from "react";
import Button from "./components/ui/button";
import { Dialog, DialogActions, DialogContent, DialogTitle } from "./components/ui/dialog";
import type { AccountSession } from "./accountSession";
import styles from "./AccountSessionBoundary.module.css";
import { UiText } from "./i18n/InterfaceLanguage";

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
    {state.revocationEnabled && state.status === "authenticated" && state.note &&
      state.note !== "Current session confirmed." ? <p role="status" aria-live="polite"><UiText text={state.note} /></p> : null}
    <Dialog open={Boolean(item)} onClose={cancel} disableRestoreFocus
      slotProps={{ transition: { onExited: restoreFocus } }}
      aria-labelledby="revocation-confirmation-title">
      <DialogTitle id="revocation-confirmation-title"><UiText text={"Confirm application session revocation"} /></DialogTitle>
      <DialogContent>
        <p>{item?.purpose === "revoke_all" ? <UiText text={"Revoke all your application sessions, including this one. You will need to sign in again."} /> : <UiText text={"Revoke this other application session. Your current session will stay signed in."} />}</p>
        {item?.target_session_id ? <dl className={styles.summary}>
          <div><dt><UiText text={"Selected session"} /></dt><dd>{item.target_session_id}</dd></div>
        </dl> : null}
        <p><UiText text={"This does not sign out your identity provider or delete reports or downloaded files."} /></p>
        {item?.recent_authentication ? <p><UiText text={"Confirm only if this is the action you chose."} /></p>
          : <p><UiText text={"Sign in again to verify this action. Returning here will ask you to confirm; it will not revoke sessions automatically. Starting sign-in clears unsaved work."} /></p>}
        {item ? <p><UiText text={"This confirmation expires at "} /><time dateTime={item.expires_at}>{item.expires_at}</time><UiText text={". The server checks the deadline."} /></p> : null}
      </DialogContent>
      <DialogActions>
        <Button autoFocus type="button" disabled={state.busy} onClick={cancel}><UiText text={"Cancel"} /></Button>
        {item?.recent_authentication ? <Button type="button" disabled={state.busy}
          onClick={() => void account.confirmRevocation(item.intent_id)}><UiText text={"Confirm revocation"} /></Button>
          : <Button type="button" disabled={state.busy || !item}
            onClick={() => { if (item) void account.startAuthorization("signIn", (url) => window.location.assign(url), item.intent_id); }}><UiText text={"Sign in to confirm"} /></Button>}
      </DialogActions>
    </Dialog>
  </>;
}

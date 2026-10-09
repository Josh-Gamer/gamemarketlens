import type { AccountSession, AccountSnapshot } from "./accountSession";
import { useLayoutEffect, useRef } from "react";
import Button from "./components/ui/button";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";
import styles from "./AccountSessionBoundary.module.css";

const reasons: Record<NonNullable<AccountSnapshot["revocationReadFailure"]>, string> = {
  forbidden: "A security check rejected the read of pending session confirmations. No session action was performed.",
  rate_limited: "Pending session confirmations could not be read because too many requests were made. Wait before retrying.",
  unavailable: "The service for reading pending session confirmations is temporarily unavailable.",
  timeout: "Reading pending session confirmations timed out.",
  network: "A network connection failed while reading pending session confirmations.",
  invalid_response: "The response for pending session confirmations could not be verified.",
};

/** A failure of this optional read is separate from the current login status. */
export function SessionConfirmationReadNotice({ account, state }: {
  account: AccountSession; state: AccountSnapshot;
}) {
  const retryTarget = useRef<HTMLButtonElement | null>(null);
  useLayoutEffect(() => {
    const target = retryTarget.current;
    if (!target || state.busy) return;
    retryTarget.current = null;
    const retainedFocus = document.activeElement === target ||
      (!target.isConnected && document.activeElement === document.body);
    if (retainedFocus && state.status === "authenticated" && !state.revocationReadFailure) {
      (document.getElementById("main-content") ?? document.getElementById("account-session-status"))?.focus({ preventScroll: true });
    }
  }, [state.busy, state.status, state.revocationReadFailure]);
  if (state.status !== "authenticated" || !state.revocationEnabled || !state.revocationReadFailure) return null;
  return <UiElement as="section" textProps={["aria-label"]} aria-label="Pending session confirmation"
    className={styles.intentReadNotice}>
    <p role="status" aria-live="polite"><UiText text={reasons[state.revocationReadFailure]} /></p>
    <p><UiText text="Retry only reads confirmation status. It does not sign out any login or start research." /></p>
    <Button type="button" disabled={state.busy} onClick={event => {
      retryTarget.current = event.currentTarget;
      void account.revocationIntent("read");
    }}>
      <UiText text={state.busy ? "Reading confirmation status…" : "Retry confirmation check"} />
    </Button>
  </UiElement>;
}

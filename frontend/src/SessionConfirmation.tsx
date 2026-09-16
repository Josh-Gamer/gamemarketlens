import { useLayoutEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { useAccountSession } from "./AccountSessionBoundary";
import type { AccountSession } from "./accountSession";

/** A displayed private confirmation expires on every session check, including a soft check. */
export function SessionConfirmation({ open, onInvalidate, children }: {
  open: boolean; onInvalidate: () => void; children: ReactNode;
}) {
  const account = useAccountSession();
  return account ? <ProtectedConfirmation account={account} open={open} onInvalidate={onInvalidate}>{children}</ProtectedConfirmation> : children;
}
function ProtectedConfirmation({ account, open, onInvalidate, children }: {
  account: AccountSession; open: boolean; onInvalidate: () => void; children: ReactNode;
}) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const admission = useRef<{ epoch: number; observation: number } | null>(null);
  if (!open) admission.current = null;
  else if (!admission.current) admission.current = { epoch: state.epoch, observation: state.observation };
  const expired = open && (state.status !== "authenticated" || admission.current?.epoch !== state.epoch ||
    admission.current?.observation !== state.observation);
  useLayoutEffect(() => {
    if (!expired) return;
    onInvalidate();
    document.getElementById("account-session-status")?.focus({ preventScroll: true });
  }, [expired, onInvalidate]);
  return expired ? null : children;
}

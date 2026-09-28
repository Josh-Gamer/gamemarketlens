import { useCallback, useLayoutEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import type { AccountSession } from "./accountSession";
import styles from "./AccountSessionBoundary.module.css";
import { UiText, useUiCopy } from "./i18n/InterfaceLanguage";

/** Only geometry and a same-epoch focus reference survive a soft check. */
export function PrivateSessionGate({ account, label, children }: {
  account: AccountSession; label: string; children: ReactNode;
}) {
  const t = useUiCopy();
  const workspace = useRef<HTMLElement>(null);
  const size = useRef(0);
  const restore = useRef<HTMLElement | null>(null);
  const confirmed = useRef(false);
  const measure = useCallback(() => {
    const node = workspace.current;
    if (!node || node.hidden) return;
    const height = node.getBoundingClientRect().height;
    if (height > 0) size.current = height;
  }, []);
  const subscribe = useCallback((changed: () => void) => account.subscribe(() => {
    // Read before React applies hidden; a hidden zero never replaces the last confirmed size.
    if (confirmed.current && account.snapshot().status !== "authenticated") {
      measure();
      const active = document.activeElement;
      restore.current = active instanceof HTMLElement && workspace.current?.contains(active) ? active : null;
    }
    confirmed.current = account.snapshot().status === "authenticated";
    changed();
  }), [account, measure]);
  const state = useSyncExternalStore(subscribe, account.snapshot);
  const pending = state.status !== "authenticated";
  useLayoutEffect(() => {
    confirmed.current = !pending;
    if (!pending) {
      measure();
      const target = restore.current;
      restore.current = null;
      if (target?.isConnected && document.activeElement?.id === "account-session-status" &&
          !target.closest("[hidden], [inert], [aria-hidden='true']") && !target.matches(":disabled")) {
        target.focus({ preventScroll: true });
      }
      const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
      if (workspace.current) observer?.observe(workspace.current);
      return () => observer?.disconnect();
    }
    const status = document.getElementById("account-session-status");
    if (restore.current) status?.focus({ preventScroll: true });
    const chosenFocus = (event: FocusEvent) => { if (event.target !== status) restore.current = null; };
    const userChoice = () => { restore.current = null; };
    document.addEventListener("focusin", chosenFocus);
    document.addEventListener("pointerdown", userChoice);
    document.addEventListener("keydown", userChoice);
    return () => {
      document.removeEventListener("focusin", chosenFocus);
      document.removeEventListener("pointerdown", userChoice);
      document.removeEventListener("keydown", userChoice);
    };
  }, [measure, pending]);
  return <div className={styles.frame} data-session-layout={pending ? "pending" : "confirmed"}>
    {/* An empty SVG's native height attribute reserves measured geometry without inline styling or private content. */}
    {pending ? <svg aria-hidden="true" focusable="false" width="1" height={size.current} className={styles.spacer} /> : null}
    <div hidden={!pending} aria-hidden="true" className={styles.placeholder}><UiText text={"Checking session…"} /></div>
    <section ref={workspace} aria-label={t(label)} hidden={pending} inert={pending} className={styles.workspace}
      onClickCapture={(event) => { if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); } }}
      onChangeCapture={(event) => { if (account.snapshot().status !== "authenticated") event.stopPropagation(); }}
      onKeyDownCapture={(event) => { if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); } }}
      onSubmitCapture={(event) => { if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); } }}
    >{children}</section>
  </div>;
}

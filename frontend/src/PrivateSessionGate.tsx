import { useCallback, useLayoutEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import type { AccountSession } from "./accountSession";
import styles from "./AccountSessionBoundary.module.css";
import { useUiCopy } from "./i18n/InterfaceLanguage";

/** A same-epoch report may remain readable; no operation lease is extended. */
export function PrivateSessionGate({ account, label, children, preserveReading = false }: {
  account: AccountSession; label: string; children: ReactNode; preserveReading?: boolean;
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
  const readable = preserveReading && !state.reviewingAccess && state.status === "checking" && state.session !== null;
  const hidden = pending && !readable;
  useLayoutEffect(() => {
    confirmed.current = !pending;
    if (!pending) {
      measure();
      const target = restore.current;
      restore.current = null;
      const active = document.activeElement;
      if (target?.isConnected && (active?.id === "account-session-status" ||
          (preserveReading && (active === document.body || active === document.documentElement))) &&
          !target.closest("[hidden], [inert], [aria-hidden='true']") && !target.matches(":disabled")) {
        target.focus({ preventScroll: true });
      }
      const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
      if (workspace.current) observer?.observe(workspace.current);
      return () => observer?.disconnect();
    }
    const status = document.getElementById("account-session-status");
    if (hidden && restore.current) status?.focus({ preventScroll: true });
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
  }, [hidden, measure, pending, preserveReading]);
  return <div className={styles.frame} data-session-layout={readable ? "revalidating" : pending ? "pending" : "confirmed"}>
    {/* An empty SVG's native height attribute reserves measured geometry without inline styling or private content. */}
    {hidden ? <svg aria-hidden="true" focusable="false" width="1" height={size.current} className={styles.spacer} /> : null}
    <div hidden={!hidden || state.status !== "checking"} aria-hidden="true" className={styles.placeholder}>
      <span className={styles.skeletonHeading} />
      <div className={styles.skeletonRows}>{[0, 1, 2].map(row => <span key={row} />)}</div>
    </div>
    <section ref={workspace} aria-label={t(label)} hidden={hidden} inert={hidden} className={styles.workspace}
      onClickCapture={(event) => { if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); } }}
      onChangeCapture={(event) => { if (account.snapshot().status !== "authenticated") event.stopPropagation(); }}
      onKeyDownCapture={(event) => {
        if (account.snapshot().status === "authenticated") return;
        event.stopPropagation();
        const readingKey = ["Tab", "Escape", "PageUp", "PageDown", "Home", "End", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key) ||
          ((event.ctrlKey || event.metaKey) && ["a", "c"].includes(event.key.toLowerCase())) ||
          (event.key === " " && event.target instanceof HTMLElement && !event.target.closest("input, textarea, select, button, a, summary, [role='button'], [role='tab']"));
        if (!readable || !readingKey) event.preventDefault();
      }}
      onSubmitCapture={(event) => { if (account.snapshot().status !== "authenticated") { event.preventDefault(); event.stopPropagation(); } }}
    >{preserveReading ? <fieldset role="presentation" disabled={pending} className={styles.readingControls}>{children}</fieldset> : children}</section>
  </div>;
}

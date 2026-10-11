import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useLocation, useNavigate } from "react-router";
import { Menu } from "@base-ui/react/menu";
import { CSPProvider } from "@base-ui/react/csp-provider";
import { ChevronDown, LogIn, LogOut, RefreshCw, Settings } from "lucide-react";
import { useAdministrationEntry } from "./AdministrationContext";
import type { AccountSession } from "./accountSession";
import { useSignInNavigation } from "./useSignInNavigation";
import Button from "./components/ui/button";
import { Dialog, DialogActions, DialogContent, DialogTitle } from "./components/ui/dialog";
import { UiText, useUiCopy } from "./i18n/InterfaceLanguage";
import styles from "./AccountMenu.module.css";

type Observation = { epoch: number; observation: number; path: string };

/** The trigger stays public; the expanded menu shows only the current verified email. */
export function AccountMenu({ account, onSignIn }: { account: AccountSession; onSignIn?: () => void }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const administration = useAdministrationEntry();
  const fallbackSignIn = useSignInNavigation(account);
  const managementUnread = administration?.entry.status === "ready" && administration.entry.unread === true;
  const t = useUiCopy();
  const [menu, setMenu] = useState<Observation | null>(null);
  const [confirmation, setConfirmation] = useState<Observation | null>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const mounted = useRef(false);
  const navigating = useRef(false);
  const confirming = useRef(false);
  const matches = (item: Observation | null) => Boolean(item && item.epoch === state.epoch &&
    item.observation === state.observation && item.path === pathname);
  const open = matches(menu) && state.status !== "checking" && !state.busy;
  const pending = matches(confirmation) && state.status === "authenticated" ? confirmation : null;
  confirming.current = Boolean(pending);
  const label = state.status === "authenticated" ? "Signed in"
    : state.status === "anonymous" ? "Signed out"
      : state.status === "checking" ? "Checking…" : "Unavailable";
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => { setMenu(null); setConfirmation(null); }, [state.epoch, state.observation, pathname]);
  function requestLogout() {
    const current = account.snapshot();
    if (!mounted.current || current.status !== "authenticated" || current.busy ||
        current.epoch !== state.epoch || current.observation !== state.observation) return;
    setMenu(null);
    setConfirmation({ epoch: current.epoch, observation: current.observation, path: pathname });
    confirming.current = true;
  }
  function restoreFocus() {
    if (!mounted.current || confirming.current) return;
    const current = account.snapshot();
    if (current.status === "authenticated" && !current.busy && trigger.current?.isConnected) {
      trigger.current.focus({ preventScroll: true });
    } else document.getElementById("account-session-status")?.focus({ preventScroll: true });
  }
  return <>
    <CSPProvider disableStyleElements><Menu.Root modal={false} open={open} onOpenChange={next => {
      if (!next) { setMenu(null); return; }
      const current = account.snapshot();
      if (current.status === "checking" || current.busy || current.epoch !== state.epoch ||
          current.observation !== state.observation) return;
      navigating.current = false;
      setMenu({ epoch: current.epoch, observation: current.observation, path: pathname });
    }}>
      <Menu.Trigger ref={trigger} className={styles.trigger} disabled={state.status === "checking" || state.busy}
        data-state={state.status} aria-label={t(label)} aria-describedby={managementUnread ? "management-unread-hint" : undefined}>
        <span className={styles.labelStack}>
          {["Signed in", "Signed out", "Checking…", "Unavailable"].map(text =>
            <span key={text} className={styles.labelSizer} aria-hidden="true"><UiText text={text} /></span>)}
          <span id="header-account-state"><UiText text={label} /></span>
        </span>
        {managementUnread && <span className={styles.attentionDot} aria-hidden="true" />}
        <ChevronDown size={14} aria-hidden="true" />
      </Menu.Trigger>
      {managementUnread && <span id="management-unread-hint" className="sr-only"><UiText text="Unread management updates" /></span>}
      <Menu.Portal><Menu.Positioner className={styles.positioner} align="end" sideOffset={8}>
        <Menu.Popup className={styles.menu} aria-label={t("Account menu")}
          finalFocus={() => confirming.current || navigating.current ? false : trigger.current}>
          {state.status === "authenticated" ? <>
            {state.accountEmail && <div className={styles.identity}>
              <span><UiText text="Signed in as" /></span><bdi>{state.accountEmail}</bdi>
            </div>}
            {administration?.entry.status === "ready" && <Menu.Item className={styles.item} onClick={() => {
              const current = account.snapshot();
              if (current.status !== "authenticated" || current.busy || current.epoch !== state.epoch ||
                  current.observation !== state.observation || administration.entry.status !== "ready") return;
              navigating.current = true; setMenu(null); void navigate("/administration");
            }}>
              <Settings size={18} aria-hidden="true" /><UiText text="Management center" />
              {administration.entry.unread === true && <span className={styles.unread}><UiText text="Unread" /></span>}
            </Menu.Item>}
            {administration?.entry.status === "unavailable" && <Menu.Item className={styles.item} onClick={administration.retry}>
              <RefreshCw size={18} aria-hidden="true" /><UiText text="Retry management access check" />
            </Menu.Item>}
            <Menu.Item className={styles.item} onClick={requestLogout}>
              <LogOut size={18} aria-hidden="true" /><UiText text="Sign out" />
            </Menu.Item>
          </> : state.status === "anonymous" ? <Menu.Item className={styles.item} onClick={() => {
            const current = account.snapshot();
            if (current.status !== "anonymous" || current.busy || current.epoch !== state.epoch ||
                current.observation !== state.observation) return;
            navigating.current = true;
            setMenu(null);
            (onSignIn ?? fallbackSignIn)();
          }}><LogIn size={18} aria-hidden="true" /><UiText text="Sign in" /></Menu.Item>
            : state.status === "unavailable" ? <Menu.Item className={styles.item} onClick={() => {
              if (account.snapshot().status === "unavailable" && !account.snapshot().busy) void account.check();
            }}><RefreshCw size={18} aria-hidden="true" /><UiText text="Check login status" /></Menu.Item> : null}
        </Menu.Popup>
      </Menu.Positioner></Menu.Portal>
    </Menu.Root></CSPProvider>
    {state.status === "authenticated" ? <Dialog open={Boolean(pending)} disableRestoreFocus
      aria-labelledby="header-signout-title" slotProps={{ transition: { onExited: restoreFocus } }}
      onClose={() => { if (!account.snapshot().busy) setConfirmation(null); }}>
      <DialogTitle id="header-signout-title"><UiText text="Sign out of GameMarketLens?" /></DialogTitle>
      <DialogContent><p><UiText text="You'll leave GameMarketLens in this browser and clear unsaved work. Saved reports and downloaded files will remain." /></p>
        <p><UiText text="After signing out, you may be able to sign in again without entering your password." /></p></DialogContent>
      <DialogActions>
        <Button type="button" disabled={state.busy} onClick={() => setConfirmation(null)}><UiText text="Cancel" /></Button>
        <Button type="button" disabled={state.busy} onClick={() => {
          const current = account.snapshot();
          if (!pending || current.status !== "authenticated" || current.busy ||
              current.epoch !== pending.epoch || current.observation !== pending.observation) return;
          setConfirmation(null);
          void account.mutate("logout");
        }}><UiText text="Sign out of GameMarketLens" /></Button>
      </DialogActions>
    </Dialog> : null}
  </>;
}

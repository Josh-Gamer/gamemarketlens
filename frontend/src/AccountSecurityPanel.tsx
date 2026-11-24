import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import type { AccountOperation } from "./accountSession";
import type { InventoryData, SessionPolicy, SessionSummary } from "./bffWire";
import { AccountTime, AccountTimeZone, LoginBrowserDetails } from "./AccountPresentation";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AccountSessionBoundary.module.css";

export function AccountSecurityPanel({ summary, sessionPolicy, disabled, inventory, inventoryBusy,
  inventoryError, onLoad, onConfirm, onCheck }: {
  summary: SessionSummary; sessionPolicy: SessionPolicy | null | undefined; disabled: boolean;
  inventory: InventoryData | null; inventoryBusy: boolean; inventoryError: string;
  onLoad: () => void; onCheck: () => void;
  onConfirm: (operation: AccountOperation, target: HTMLElement, id?: string) => void;
}) {
  const otherLogins = inventory?.sessions.filter(item => !item.is_current);
  return <div className={styles.securityGrid}>
    <section className={styles.security} aria-labelledby="current-login-heading">
      <div className={styles.sectionHeading}>
        <div><p className={styles.eyebrow}><UiText text="This browser" /></p>
          <h2 id="current-login-heading"><UiText text="Current login" /></h2></div>
        <Button type="button" disabled={disabled} onClick={event => onConfirm("logout", event.currentTarget)}><UiText text="Sign out" /></Button>
      </div>
      <p><UiText text="Signing out here ends your GameMarketLens login in this browser." /></p>
      <dl className={styles.summary}>
        <div><dt><UiText text="Signed in at" /></dt><dd><AccountTime value={summary.created_at} /></dd></div>
        <div><dt><UiText text="Last activity recorded" /></dt><dd><AccountTime value={summary.last_seen_at} /></dd></div>
        <div><dt><UiText text="Inactivity deadline" /></dt><dd><AccountTime value={summary.idle_expires_at} /></dd></div>
        <div><dt><UiText text="Sign-in required by" /></dt><dd><AccountTime value={summary.absolute_expires_at} /></dd></div>
      </dl>
      <p className={styles.hint}><AccountTimeZone /></p>
      <p className={styles.hint}><UiText text={sessionPolicy === "r5-device-absolute604800-v4"
        ? "You chose to stay signed in on this device for 7 days. You can close your browser and return before the sign-in deadline shown above."
        : sessionPolicy === "r5-research-idle3600-absolute14400-v3"
        ? "Your GameMarketLens login ends after 60 minutes of inactivity, or at most 4 hours after authentication."
        : sessionPolicy === "r5-research-idle1800-absolute14400-v2"
        ? "Your GameMarketLens login ends after 30 minutes of inactivity, or at most 4 hours after authentication."
        : "Your GameMarketLens login uses a shorter authentication period. The displayed deadlines apply."} /></p>
      <p className={styles.hint}><UiText text="Checking login status does not extend these deadlines." /></p>
      <Button type="button" disabled={disabled} onClick={onCheck}><UiText text="Check login status" /></Button>
      <details className={styles.advanced}>
        <summary><UiText text="Technical details" /></summary>
        <p><UiText text="These details are for troubleshooting. You don't need them for everyday research." /></p>
        <dl className={styles.summary}>
          <div><dt><UiText text="Login record ID" /></dt><dd>{summary.session_id}</dd></div>
        </dl>
      </details>
    </section>
    <details className={styles.loginInventory}>
      <summary><UiText text="Other login management" /></summary>
      <p><UiText text="Review logins in other browsers, or sign out everywhere if you left your account open elsewhere." /></p>
      <Button type="button" disabled={disabled || inventoryBusy} onClick={onLoad}><UiText text="Show or refresh logins" /></Button>
      {inventoryBusy ? <ActivityStatus compact><UiText text="Loading login records…" /></ActivityStatus> : null}
      {inventoryError ? <p role="alert"><UiText text={inventoryError} /></p> : null}
      {otherLogins ? otherLogins.length ? <ul className={styles.sessions}>{otherLogins.map(item =>
        <li key={item.session_id}>
          <strong><UiText text="Another login" /></strong>
          <LoginBrowserDetails item={item} />
          <dl className={styles.summary}>
            <div><dt><UiText text="Signed in at" /></dt><dd><AccountTime value={item.created_at} /></dd></div>
            <div><dt><UiText text="Last activity recorded" /></dt><dd><AccountTime value={item.last_seen_at} /></dd></div>
            <div><dt><UiText text="Inactivity deadline" /></dt><dd><AccountTime value={item.idle_expires_at} /></dd></div>
            <div><dt><UiText text="Sign-in required by" /></dt><dd><AccountTime value={item.absolute_expires_at} /></dd></div>
          </dl>
          <Button type="button" disabled={disabled} onClick={event => onConfirm("revokeOther", event.currentTarget, item.session_id)}><UiText text="End this login" /></Button>
        </li>)}</ul> : <p role="status"><UiText text="No other active logins were found." /></p>
        : !inventoryBusy ? <p className={styles.hint}><UiText text="Login records are loaded only when you request them." /></p> : null}
      <div className={styles.allLogins}>
        <div><strong><UiText text="Sign out everywhere" /></strong><p><UiText text="End all GameMarketLens logins for your account, including this browser." /></p></div>
        <Button type="button" disabled={disabled} onClick={event => onConfirm("revokeAll", event.currentTarget)}><UiText text="Sign out everywhere" /></Button>
      </div>
    </details>
  </div>;
}

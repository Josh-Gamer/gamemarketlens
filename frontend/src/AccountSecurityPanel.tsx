import Button from "./components/ui/button";
import type { AccountOperation } from "./accountSession";
import type { InventoryData, SessionSummary } from "./bffWire";
import { AccountTime, browserName, operatingSystemName } from "./AccountPresentation";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AccountSessionBoundary.module.css";

export function AccountSecurityPanel({ summary, researchPolicy, disabled, inventory, inventoryBusy,
  inventoryError, onLoad, onConfirm, onCheck }: {
  summary: SessionSummary; researchPolicy: boolean; disabled: boolean;
  inventory: InventoryData | null; inventoryBusy: boolean; inventoryError: string;
  onLoad: () => void; onCheck: () => void;
  onConfirm: (operation: AccountOperation, target: HTMLElement, id?: string) => void;
}) {
  return <div className={styles.securityGrid}>
    <section className={styles.security} aria-labelledby="current-login-heading">
      <p className={styles.eyebrow}><UiText text="This browser" /></p>
      <h2 id="current-login-heading"><UiText text="Current login" /></h2>
      <dl className={styles.summary}>
        <div><dt><UiText text="Signed in at" /></dt><dd><AccountTime value={summary.created_at} /></dd></div>
        <div><dt><UiText text="Last activity recorded" /></dt><dd><AccountTime value={summary.last_seen_at} /></dd></div>
        <div><dt><UiText text="Inactivity deadline" /></dt><dd><AccountTime value={summary.idle_expires_at} /></dd></div>
        <div><dt><UiText text="Sign-in required by" /></dt><dd><AccountTime value={summary.absolute_expires_at} /></dd></div>
      </dl>
      <p className={styles.hint}><UiText text="Times are shown in UTC. Checking your login does not extend these deadlines." /></p>
      <Button type="button" disabled={disabled} onClick={onCheck}><UiText text="Check login status" /></Button>
      <details className={styles.advanced}>
        <summary><UiText text="Technical details" /></summary>
        <p><UiText text="These details are for troubleshooting. You don't need them for everyday research." /></p>
        <dl className={styles.summary}>
          <div><dt><UiText text="Login record ID" /></dt><dd>{summary.session_id}</dd></div>
        </dl>
        <Button type="button" disabled={disabled} onClick={event => onConfirm("rotate", event.currentTarget)}>
          <UiText text="Replace login credentials" />
        </Button>
      </details>
    </section>
    <aside className={styles.security} aria-labelledby="login-protection-heading">
      <p className={styles.eyebrow}><UiText text="Account protection" /></p>
      <h2 id="login-protection-heading"><UiText text="When to sign in again" /></h2>
      <p><UiText text={researchPolicy
        ? "Your GameMarketLens login ends after 30 minutes of inactivity, or at most 4 hours after authentication."
        : "Your GameMarketLens login uses a shorter authentication period. The displayed deadlines apply."} /></p>
      <p><UiText text="Your secure identity-provider login is separate. Signing out here does not sign out that service." /></p>
      <p><UiText text="Saved reports and downloaded files are kept when you sign out." /></p>
    </aside>
    <section className={styles.loginInventory} aria-labelledby="your-logins-heading">
      <div className={styles.sectionHeading}>
        <div><p className={styles.eyebrow}><UiText text="Access management" /></p><h2 id="your-logins-heading"><UiText text="Your logins" /></h2></div>
        <Button type="button" disabled={disabled || inventoryBusy} onClick={onLoad}><UiText text="Show or refresh logins" /></Button>
      </div>
      <p><UiText text="Review the logins linked to your account and end any you no longer need." /></p>
      {inventoryBusy ? <p role="status"><UiText text="Loading login records…" /></p> : null}
      {inventoryError ? <p role="alert"><UiText text={inventoryError} /></p> : null}
      {inventory ? <ul className={styles.sessions}>{inventory.sessions.map(item =>
        <li key={item.session_id}>
          <strong><UiText text={item.is_current ? "This browser's login" : "Another login"} /></strong>
          <span><UiText text={browserName(item.browser_family)} /> / <UiText text={operatingSystemName(item.operating_system_family)} /></span>
          <dl className={styles.summary}>
            <div><dt><UiText text="Signed in at" /></dt><dd><AccountTime value={item.created_at} /></dd></div>
            <div><dt><UiText text="Last activity recorded" /></dt><dd><AccountTime value={item.last_seen_at} /></dd></div>
            <div><dt><UiText text="Inactivity deadline" /></dt><dd><AccountTime value={item.idle_expires_at} /></dd></div>
            <div><dt><UiText text="Sign-in required by" /></dt><dd><AccountTime value={item.absolute_expires_at} /></dd></div>
          </dl>
          {!item.is_current ? <Button type="button" disabled={disabled} onClick={event => onConfirm("revokeOther", event.currentTarget, item.session_id)}><UiText text="End this login" /></Button> : null}
        </li>)}</ul> : !inventoryBusy ? <p className={styles.hint}><UiText text="Login records are loaded only when you request them." /></p> : null}
      <div className={styles.allLogins}>
        <div><strong><UiText text="Sign out everywhere" /></strong><p><UiText text="End all GameMarketLens logins for your account, including this browser." /></p></div>
        <Button type="button" disabled={disabled} onClick={event => onConfirm("revokeAll", event.currentTarget)}><UiText text="Sign out everywhere" /></Button>
      </div>
    </section>
  </div>;
}

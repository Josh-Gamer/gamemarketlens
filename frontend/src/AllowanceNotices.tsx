import { useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import type { BffFailure } from "./bffTransport";
import { useAllowanceNotices } from "./useAllowanceNotices";
import { allowanceReasonLabels } from "./administrationAllowanceWire";
import { AllowanceNumbers } from "./AllowanceNumbers";
import { AccountTime } from "./AccountPresentation";
import { UiText } from "./i18n/InterfaceLanguage";
import Button from "./components/ui/button";
import styles from "./AllowanceNotices.module.css";

export function AllowanceNotices({ account }: { account: AccountSession }) {
  const session = useSyncExternalStore(account.subscribe, account.snapshot);
  return session.status === "authenticated" && !session.busy
    ? <Notices key={session.epoch + ":" + session.observation} account={account} /> : null;
}
function readMessage(failure: BffFailure) {
  if (failure.status === 403) return "Access to allowance notices was refused. Your other account functions remain available.";
  if (failure.code === "response_timeout") return "Allowance notices could not be read before the timeout.";
  if (failure.code === "network_unavailable") return "The connection interrupted the allowance-notice read.";
  if (failure.code === "invalid_response") return "The allowance notices failed validation and were not displayed.";
  return "Allowance notices are temporarily unavailable.";
}
function Notices({ account }: { account: AccountSession }) {
  const { view, cursor, page, refresh, acknowledge, ackBusy, ackFailure } = useAllowanceNotices(account);
  if (view.status === "disabled") return null;
  return <section className={styles.panel} aria-labelledby="allowance-notices-title">
    <div className={styles.heading}><h2 id="allowance-notices-title"><UiText text="Daily allowance notices" /></h2>
      {view.status === "ready" && <Button type="button" disabled={ackBusy} onClick={refresh}><UiText text="Refresh notices" /></Button>}
    </div>
    {view.status === "loading" ? <p role="status"><UiText text="Reading allowance notices…" /></p> :
      view.status === "failed" ? <div role="status"><p><UiText text={readMessage(view.failure)} /></p>
        <Button type="button" onClick={refresh}><UiText text="Retry read" /></Button></div> : view.status === "ready" && <>
        <p><UiText text="Unread notices" />: {view.data.unread_count}</p>
        <p><UiText text="These are saved changes to your daily allowance. Reading or marking a notice as read does not add allowance or change fees." /></p>
        {ackFailure && <div role="alert"><p><UiText text={ackFailure.status === 403
          ? "This notice could not be marked as read because access was refused."
          : "The read acknowledgement could not be confirmed. Refresh notices to check its saved state."} /></p>
          <Button type="button" onClick={refresh}><UiText text="Retry read" /></Button></div>}
        {!view.data.items.length ? <p><UiText text="No allowance notices were found." /></p> : <ul className={styles.list}>
          {view.data.items.map(notice => <li key={notice.notification_id}>
            <h3><UiText text="Allowance changed" /> — {notice.day} UTC</h3>
            <p><UiText text="Recorded at" />: <AccountTime value={notice.created_at} /></p>
            <p><UiText text="Adjustment reason" />: <UiText text={allowanceReasonLabels[notice.reason]} /></p>
            <div className={styles.values}><div><h4><UiText text="Previous daily totals" /></h4><AllowanceNumbers value={notice.previous} /></div>
              <div><h4><UiText text="Changed daily totals" /></h4><AllowanceNumbers value={notice.proposed} /></div></div>
            <p><UiText text="Expires at" />: <AccountTime value={notice.expires_at} /></p>
            {notice.acknowledged_at ? <p><UiText text="Read at" />: <AccountTime value={notice.acknowledged_at} /></p> :
              <Button type="button" disabled={ackBusy} onClick={() => void acknowledge(notice)}><UiText text="Mark notice as read" /></Button>}
          </li>)}</ul>}
        <div className={styles.actions}>
          {cursor && <Button type="button" disabled={ackBusy} onClick={() => page(null)}><UiText text="Latest notices" /></Button>}
          {view.data.next_cursor && <Button type="button" disabled={ackBusy} onClick={() => page(view.data.next_cursor)}><UiText text="Older notices" /></Button>}
        </div>
      </>}
  </section>;
}

import { useEffect, useId, useRef } from "react";
import type { useNotificationBatch } from "./useNotificationBatch";
import { AdministrationTime } from "./AdministrationValues";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationNotificationBatch({ batch }: { batch: ReturnType<typeof useNotificationBatch> }) {
  const id = useId();
  const { view } = batch;
  const heading = useRef<HTMLHeadingElement>(null);
  const selectionId = view.intent?.selection.request_id;
  useEffect(() => { if (selectionId) heading.current?.focus(); }, [selectionId]);
  if (!view.intent) return null;
  const status = view.result;
  return <section className={styles.notice} aria-labelledby={id}>
    <h3 id={id} ref={heading} tabIndex={-1}><UiText text="Mark observed notifications as read" /></h3>
    <p><UiText text={view.intent.selection.scope === "all"
      ? "This selection covers your unread notifications across all accounts."
      : "This selection uses only the incident versions you observed."} /></p>
    <p><UiText text="New notifications after this selection remain unread. Read status does not change fees, accounts or execution." /></p>
    {status && <p><UiText text="Selected notifications: {count}" values={{ count: status.snapshot.item_count }} />
      {" · "}<UiText text="Observed at" />: <AdministrationTime value={status.snapshot.observed_at} /></p>}
    {view.pending ? <p role="status"><UiText text="Checking read operation…" /></p> :
      status?.state === "applied" ? <p role="status"><UiText text="Read status saved. Newer notifications remain unread." /></p> :
        status?.state === "expired" ? <p role="status"><UiText text="This selection expired without being applied. Refresh incidents before making a new selection." /></p> :
          status?.state === "ready" && !view.failure && !view.uncertain ? <p>
            <UiText text="This selection can be applied until" />{" "}<AdministrationTime value={status.snapshot.expires_at} />.
          </p> : null}
    {view.failure && <p role="alert"><UiText text={view.uncertain
      ? "The read operation could not be confirmed. Check its saved result before submitting again."
      : view.failure.code === "incident_conflict"
        ? "The selection could not be prepared. Refresh incidents before selecting again."
        : "The read operation is unavailable. Its saved result can be checked without changing any status."} /></p>}
    <div className={styles.actions}>
      {status?.state === "ready" && !view.uncertain && !view.failure && <Button type="button"
        disabled={view.pending} onClick={batch.apply}><UiText text="Confirm mark as read" /></Button>}
      {(view.failure || view.uncertain) && <Button type="button" disabled={view.pending} onClick={batch.check}>
        <UiText text="Check saved read result" /></Button>}
      {!status && view.failure?.code === "not_found" && <Button type="button" disabled={view.pending} onClick={batch.retryPrepare}>
        <UiText text="Retry the same selection request" /></Button>}
      {!view.uncertain && <Button type="button" disabled={view.pending} onClick={batch.dismiss}>
        <UiText text={status?.state === "applied" ? "Close read result" : "Dismiss selection"} /></Button>}
    </div>
  </section>;
}

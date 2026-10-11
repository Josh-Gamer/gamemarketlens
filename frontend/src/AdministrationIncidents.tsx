import { useCallback, useEffect, useState } from "react";
import { AdministrationIncidentDetails } from "./AdministrationIncidentDetails";
import { administrationEventLabels } from "./administrationEventLabels";
import type { AccountSession } from "./accountSession";
import { administrationRequest } from "./administrationRequests";
import { incidentPageEnvelope, type IncidentCursor, type IncidentPage, type IncidentSummary } from "./administrationIncidentWire";
import type { BffFailure } from "./bffTransport";
import Button from "./components/ui/button";
import { UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import styles from "./AdministrationPage.module.css";

const events = administrationEventLabels;
type View = { status: "loading" } | { status: "failed"; failure: BffFailure } |
  { status: "ready"; page: IncidentPage };

export function AdministrationIncidents({ account, denied }: { account: AccountSession; denied: () => void }) {
  const language = useWebsiteLanguage();
  const [cursors, setCursors] = useState<(IncidentCursor | null)[]>([null]);
  const [revision, setRevision] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [view, setView] = useState<View>({ status: "loading" });
  const cursor = cursors.at(-1)!;
  const acknowledged = useCallback((incidentId: string, revision: number) => {
    setView(current => current.status !== "ready" ? current : { ...current, page: { ...current.page,
      items: current.page.items.map(item => item.incident_id !== incidentId ? item :
        { ...item, acknowledged_revision: Math.max(item.acknowledged_revision, revision) })
    } });
  }, []);
  useEffect(() => {
    const abort = new AbortController();
    setView({ status: "loading" });
    setSelected(null);
    void administrationRequest(account, "administrationIncidents", incidentPageEnvelope(cursor), {
      signal: abort.signal, forbidden: denied, body: { cursor }
    }).then(reply => {
      if (!abort.signal.aborted) setView(reply.ok ? { status: "ready", page: reply.data } : { status: "failed", failure: reply.failure });
    }).catch(error => {
      if (!abort.signal.aborted && !(error instanceof DOMException && error.name === "AbortError"))
        setView({ status: "failed", failure: { code: "response_unavailable", status: null, outcomeUncertain: false } });
    });
    return () => abort.abort();
  }, [account, denied, cursor, revision]);
  const stamp = (value: string) => new Intl.DateTimeFormat(language, {
    dateStyle: "medium", timeStyle: "medium", timeZone: "UTC"
  }).format(new Date(value)) + " UTC";
  function refresh() { setCursors([null]); setRevision(value => value + 1); }
  return <section aria-labelledby="administration-incidents-title">
    <div className={styles.toolbar}>
      <h2 id="administration-incidents-title"><UiText text="Incidents and recovery" /></h2>
      <Button type="button" disabled={view.status === "loading"} onClick={refresh}><UiText text="Refresh incidents" /></Button>
    </div>
    <p><UiText text="Read status, account recovery and fee settlement are separate. Reading this page changes none of them." /></p>
    {view.status === "loading" ? <p role="status"><UiText text="Reading incidents…" /></p>
      : view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={() => setRevision(value => value + 1)} />
        : <>
          <p><UiText text="Observed at" />: <time dateTime={view.page.observed_at}>{stamp(view.page.observed_at)}</time></p>
          {view.page.items.length === 0 ? <p role="status"><UiText text="No incidents in this page of the journal." /></p> :
            <ol className={styles.list}>{view.page.items.map(item => <li key={item.incident_id} className={styles.incident}>
              <div className={styles.toolbar}>
                <h3><UiText text={events[item.latest_event]} /></h3>
                {item.revision > item.acknowledged_revision && <span className={styles.badge}><UiText text="New journal updates" /></span>}
              </div>
              <dl className={styles.metadata}>
                <div><dt><UiText text="Incident reference" /></dt><dd><code>{item.incident_id}</code></dd></div>
                <div><dt><UiText text="Account reference" /></dt><dd><code>{item.owner_user_id}</code></dd></div>
                <div><dt><UiText text="First recorded" /></dt><dd><time dateTime={item.first_recorded_at}>{stamp(item.first_recorded_at)}</time></dd></div>
                <div><dt><UiText text="Last recorded" /></dt><dd><time dateTime={item.last_recorded_at}>{stamp(item.last_recorded_at)}</time></dd></div>
              </dl>
              <Button type="button" aria-expanded={selected === item.incident_id}
                aria-controls={"incident-" + item.incident_id} onClick={() => setSelected(value => value === item.incident_id ? null : item.incident_id)}>
                <UiText text={selected === item.incident_id ? "Close incident details" : "View incident details"} />
              </Button>
              <div id={"incident-" + item.incident_id}>
                {selected === item.incident_id && <AdministrationIncidentDetails account={account} denied={denied} incident={item} onAcknowledged={acknowledged} />}
              </div>
            </li>)}</ol>}
        </>}
    <div className={styles.pagination}>
      {cursors.length > 1 && <Button type="button" disabled={view.status === "loading"} onClick={() => setCursors(value => value.slice(0, -1))}><UiText text="Newer incidents" /></Button>}
      {view.status === "ready" && view.page.next_cursor && <Button type="button" onClick={() => {
        const next = view.page.next_cursor; if (next) setCursors(value => [...value, next]);
      }}><UiText text="Older incidents" /></Button>}
    </div>
  </section>;
}

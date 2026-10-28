import { useId, useMemo, useState } from "react";
import type { AccountSession } from "./accountSession";
import { timelineEnvelope, type IncidentEvent } from "./administrationTimelineWire";
import { administrationEventLabels } from "./administrationEventLabels";
import { useAdministrationRead } from "./useAdministrationRead";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationState as State, AdministrationTime as Time } from "./AdministrationValues";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

const factNames: Record<string, string> = {
  operation_kind: "Operation kind", operation_id: "Operation reference", stage: "Stage",
  product_kind: "Product kind", action: "Recorded action", closed: "Request closed",
  complete_saved: "Complete product saved", original_saved: "Original report saved",
  held_units: "Held fees", actual_units: "Actual cost", unknown_stages: "Unknown stages",
  dispatched_stages: "Dispatched stages", held_at_isolation: "Held at isolation",
  isolated_at: "Execution isolated at", remote_status_known_at: "Remote state confirmed at",
  state: "Verification state", attempts: "Verification attempts", next_at: "Next verification time",
  deadline: "Verification deadline", provisioned_units: "Unverified risk retained",
  settled_at: "Settled at", attempt: "Verification attempt", issued_at: "Issued at",
  outcome: "Verification outcome", released_units: "Reservation released",
  reading_outcome: "Saved report outcome"
};
const values: Record<string, string> = {
  reserve: "Reserve", claim: "Claim", dispatch: "Dispatch", settle: "Settle", fence: "Fence",
  complete: "Complete", reconcile: "Reconcile", abandon: "Abandon", expire: "Expire",
  late: "Late observation", publish: "Publish", native_language: "Original language used",
  leased: "Verification lease held", provisioned: "Risk retained",
  terminal_usage: "Terminal usage verified", terminal_usage_missing: "Terminal usage unavailable",
  pending: "Remote task pending", binding_mismatch: "Response binding differs", not_found: "Response not found",
  transport_unavailable: "Connection unavailable", invalid_response: "Response invalid",
  local_deadline: "Verification deadline reached", unverified: "Not verified",
  outputs_received: "Model outputs received; complete success not established",
  interrupted: "Processing interrupted; saved report retained",
  unknown: "Execution outcome unconfirmed; saved report retained"
};
function TimelineFacts({ event }: { event: IncidentEvent }) {
  return <Facts rows={Object.entries(event.facts).map(([key, value]) => [
    factNames[key],
    key.endsWith("_units") || key === "held_at_isolation" ? <Money value={value as number} /> :
      key.endsWith("_at") || key === "deadline" ? <Time value={value as string | null} /> :
        typeof value === "boolean" ? <UiText text={value ? "Yes" : "No"} /> :
          typeof value === "string" && key !== "operation_id" ? <State value={values[value] ?? value} /> : value
  ])} />;
}
export function AdministrationTimeline({ account, denied, incidentId, ownerId }: {
  account: AccountSession; denied: () => void; incidentId: string; ownerId: string;
}) {
  const id = useId();
  const [cursor, setCursor] = useState<{ after: number; through: number | null }>({ after: 0, through: null });
  const guard = useMemo(() => timelineEnvelope(incidentId, ownerId, cursor.after, cursor.through), [incidentId, ownerId, cursor]);
  const { view, retry } = useAdministrationRead(account, denied, "administrationTimeline", guard, {
    incident_id: incidentId, after_revision: cursor.after, through_revision: cursor.through
  });
  return <section className={styles.detailSection} aria-labelledby={id}>
    <div className={styles.toolbar}>
      <h4 id={id}><UiText text="Recovery timeline" /></h4>
      <Button type="button" disabled={view.status === "loading"} onClick={() => {
        if (cursor.after === 0 && cursor.through === null) retry();
        else setCursor({ after: 0, through: null });
      }}><UiText text="Refresh timeline" /></Button>
    </div>
    <p><UiText text="Recorded events are distinct from current state. Pages remain bound to one journal revision." /></p>
    {view.status === "loading" ? <p role="status"><UiText text="Reading recovery timeline…" /></p> :
      view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={retry} /> : <>
        <p><UiText text="Observed at" /> <Time value={view.data.observed_at} /></p>
        <ol className={styles.timeline}>{view.data.events.map(event => <li key={event.revision}>
          <h5><UiText text={administrationEventLabels[event.event]} /> · {event.revision}</h5>
          <Facts rows={[
            ["Occurred at", <Time value={event.occurred_at} />], ["Recorded at", <Time value={event.recorded_at} />]
          ]} />
          {event.event === "recovery_snapshot" && <p><UiText text="This is a state captured during migration, not a reconstructed historical transition." /></p>}
          <TimelineFacts event={event} />
        </li>)}</ol>
        <div className={styles.pagination}>
          {cursor.after > 0 && <Button type="button" onClick={() => setCursor({
            after: Math.max(0, cursor.after - 10), through: view.data.through_revision
          })}><UiText text="Earlier events" /></Button>}
          {view.data.next_after_revision !== null && <Button type="button" onClick={() => setCursor({
            after: view.data.next_after_revision!, through: view.data.through_revision
          })}><UiText text="Later events" /></Button>}
        </div>
      </>}
  </section>;
}

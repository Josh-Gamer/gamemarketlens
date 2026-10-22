import type { OperationState } from "./administrationOperationWire";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationState as State, AdministrationTime as Time } from "./AdministrationValues";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationOperationView({ value }: { value: OperationState }) {
  return <>
    <p><UiText text="Current operation records, observed at" /> <Time value={value.observed_at} /></p>
    <p><UiText text="Releasing an execution slot does not confirm remote completion or settle fees." /></p>
    {value.operations.length === 0 ? <p><UiText text="No linked operation records are available. Execution and fees are unknown." /></p> :
      value.operations.map(operation => <section key={operation.operation_kind + operation.operation_id} className={styles.operation}>
        <h5><State value={operation.operation_kind} /></h5>
        <Facts rows={[
          ["Operation reference", operation.operation_id],
          ["Execution slot", operation.ledger === null ? <UiText text="Unknown" /> :
            <UiText text={operation.ledger.slot_released ? "Released" : "Held"} />],
          ["Queue state", operation.queue ? <State value={operation.queue.state} /> : <UiText text="Queue record unavailable" />],
          ...(operation.queue ? [
            ["Queue entered", <Time value={operation.queue.created_at} />],
            ["Queue deadline", <Time value={operation.queue.deadline} />],
            ["Queue finished", <Time value={operation.queue.finished_at} />]
          ] as const : [])
        ]} />
        <h6><UiText text="Fees" /></h6>
        {operation.ledger === null ? <p><UiText text="Fee records are unavailable. No zero-cost conclusion can be made." /></p> :
          operation.ledger.stages.map(stage => <div className={styles.stage} key={stage.stage}>
            <strong><State value={stage.stage} /></strong>
            <Facts rows={[
              ["Fee state", <State value={stage.state} />],
              ["Original reservation", <Money value={stage.reserved_units} />],
              ["Still held", <Money value={stage.held_units} />],
              ["Actual cost", <Money value={stage.actual_units} />]
            ]} />
            {stage.risk_disposition && <>
              <p><strong><UiText text={stage.risk_disposition.action === "close" ? "Historical risk closed" : "Historical risk reinstated"} /></strong>
                {stage.actual_units === null && <> <span><UiText text="Actual cost remains unknown; releasing a hold is not a zero-cost settlement." /></span></>}</p>
              <Facts rows={[
                ["Disposition reference", stage.risk_disposition.request_id],
                ["Disposition time", <Time value={stage.risk_disposition.changed_at} />]
              ]} />
            </>}
          </div>)}
        <h6><UiText text="Remote observations" /></h6>
        {operation.remote.length === 0 ? <p><UiText text="No remote observation is recorded." /></p> :
          operation.remote.map(remote => <div className={styles.stage} key={remote.stage}>
            <strong><State value={remote.stage} /></strong>
            <Facts rows={[
              ["Remote state", <State value={remote.status} />],
              ["First observed", <Time value={remote.created_at} />],
              ["Last observed", <Time value={remote.updated_at} />]
            ]} />
          </div>)}
        {operation.isolation && <Facts rows={[
          ["Execution isolated at", <Time value={operation.isolation.isolated_at} />],
          ["Held at isolation", <Money value={operation.isolation.held_at_isolation} />],
          ["Remote state confirmed at", <Time value={operation.isolation.remote_status_known_at} />]
        ]} />}
      </section>)}
  </>;
}

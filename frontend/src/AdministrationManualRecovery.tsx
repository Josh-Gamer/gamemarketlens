import { useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import type { OperationState } from "./administrationOperationWire";
import { useAdministrationEntry } from "./AdministrationContext";
import { useAdministrationAction } from "./useAdministrationAction";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationState as State, AdministrationTime as Time } from "./AdministrationValues";
import {
  manualOutcomeLabels, manualPreviewEnvelope, manualReason, manualRefusal, manualStatusEnvelope,
  type ManualPreview, type ManualReason, type ManualRequest, type ManualStatus, type ManualTarget
} from "./administrationRecoveryWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationManualRecovery({ account, denied, operation }: {
  account: AccountSession; denied: () => void; operation: OperationState;
}) {
  const administration = useAdministrationEntry();
  const entry = administration?.entry;
  const [target, setTarget] = useState<ManualTarget | null>(null);
  const guard = useMemo(() => target ? manualPreviewEnvelope(target, operation.owner_user_id) : null, [target, operation.owner_user_id]);
  if (entry?.status !== "ready" || !entry.access.capabilities.includes("manual_recovery")) return null;
  const choices = operation.operations.flatMap(item => item.ledger?.stages.filter(stage => stage.held_units > 0).map(stage => ({
    incident_id: operation.incident_id, operation_kind: item.operation_kind, operation_id: item.operation_id, stage: stage.stage
  })) ?? []);
  return <section className={styles.detailSection}>
    <h5><UiText text="Manual cost verification" /></h5>
    <p><UiText text="Each explicit check reads one saved provider response. It does not generate a report, rerun a model or assume that unknown fees are zero." /></p>
    {!choices.length && <p><UiText text="No recorded held stage is available for a manual check." /></p>}
    {!target && <div className={styles.actions}>{choices.map(choice =>
      <Button key={choice.operation_id + choice.stage} type="button" onClick={() => setTarget(choice)}>
        <UiText text="Inspect manual-check eligibility" />: <State value={choice.operation_kind} /> / <State value={choice.stage} />
      </Button>)}</div>}
    {target && guard && <AdministrationReadPanel key={target.operation_id + target.stage} account={account} denied={denied}
      operation="administrationRecoveryPreview" guard={guard} body={target} title="Manual-check eligibility" refreshable={false}>
      {preview => <ManualCheck key={preview.snapshot_sha256} account={account} denied={denied} preview={preview}
        fresh={administration?.sensitiveFresh === true} chooseStage={() => setTarget(null)} />}
    </AdministrationReadPanel>}
  </section>;
}
function ManualCheck({ account, denied, preview, fresh, chooseStage }: {
  account: AccountSession; denied: () => void; preview: ManualPreview; fresh: boolean; chooseStage: () => void;
}) {
  const id = useId();
  const administration = useAdministrationEntry();
  const submitted = useRef(false);
  const action = useAdministrationAction<ManualStatus>(account, denied);
  const [reason, setReason] = useState<ManualReason>("support_review");
  const [request, setRequest] = useState<ManualRequest | null>(null);
  const [result, setResult] = useState<ManualStatus | "uncertain" | "refused" | null>(null);
  const [statusRead, setStatusRead] = useState(false);
  const statusGuard = useMemo(() => request ? manualStatusEnvelope(request, preview) : null, [request, preview]);
  const refusal = manualRefusal(preview);
  const expiryNotice = useRef<HTMLParagraphElement>(null);
  const focusedControl = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (fresh) return;
    const target = focusedControl.current;
    focusedControl.current = null;
    if (target && !target.isConnected && document.activeElement === document.body) {
      expiryNotice.current?.focus({ preventScroll: true });
    }
  }, [fresh]);
  async function check() {
    if (!fresh || refusal || submitted.current || action.busy) return;
    if (!administration?.canUseSensitiveAccess()) { administration?.refreshSensitiveAccess(); return; }
    submitted.current = true;
    const packet: ManualRequest = { request_id: crypto.randomUUID(), target: preview.target,
      snapshot_sha256: preview.snapshot_sha256, reason };
    setRequest(packet);
    const reply = await action.run("administrationRecoveryCheck", manualStatusEnvelope(packet, preview), packet);
    if (!reply) return;
    setResult(reply.ok ? reply.data : reply.failure.outcomeUncertain ? "uncertain" : "refused");
  }
  return <div>
    <Facts rows={[
      ["Operation reference", <code>{preview.target.operation_id}</code>],
      ["Stage", <State value={preview.target.stage} />], ["Held fees", <Money value={preview.held_units} />],
      ["Manual checks already requested", preview.manual_requests], ["Observed at", <Time value={preview.observed_at} />],
      ["Next check allowed at", <Time value={preview.next_allowed_at} />]
    ]} />
    <p><UiText text="At most four manual checks per stage, at least one hour apart. The server verifies current authority and eligibility again when you submit." /></p>
    {refusal ? <p role="status"><UiText text={refusal} /></p> : !fresh ?
      <p ref={expiryNotice} tabIndex={-1}><UiText text="Confirm your sign-in before requesting a manual cost check." /></p> : !request &&
        <form className={styles.form} onFocusCapture={event => { focusedControl.current = event.target; }}
          onBlurCapture={() => { focusedControl.current = null; }}
          onSubmit={event => { event.preventDefault(); void check(); }}>
          <label htmlFor={id}><UiText text="Manual-check reason" /></label>
          <select id={id} value={reason} disabled={action.busy} onChange={event => { if (manualReason(event.target.value)) setReason(event.target.value); }}>
            <option value="support_review"><UiText text="Support review" /></option>
            <option value="provider_recovered"><UiText text="Provider recovered" /></option>
          </select>
          <Button type="submit" disabled={action.busy}><UiText text="Request one saved-response check" /></Button>
        </form>}
    {!request && <Button type="button" onClick={chooseStage}><UiText text="Choose a stage" /></Button>}
    {action.busy && <p role="status"><UiText text="Checking the saved response…" /></p>}
    {result === "uncertain" && <p role="alert"><UiText text="The check may have started. Read its status; no check will be repeated automatically." /></p>}
    {result === "refused" && <p role="alert"><UiText text="The manual check was refused. Read its status before leaving this view." /></p>}
    {typeof result === "object" && result && <ManualStatusView value={result} />}
    {request && <><p><UiText text="Manual-check reference" />: <code>{request.request_id}</code></p>
      {!statusRead && <Button type="button" disabled={action.busy} onClick={() => setStatusRead(true)}><UiText text="Read check status" /></Button>}
    </>}
    {statusRead && request && statusGuard && <AdministrationReadPanel account={account} denied={denied}
      operation="administrationRecoveryStatus" guard={statusGuard} body={{ request_id: request.request_id }} title="Saved manual-check status">
      {value => <ManualStatusView value={value} />}
    </AdministrationReadPanel>}
  </div>;
}
function ManualStatusView({ value }: { value: ManualStatus }) {
  return <div role="status">
    <p><UiText text={value.state === "ended" ? "The manual check has ended. Unknown fees remain protected." :
      value.state === "finished" ? "The manual check finished." : "The manual check is still pending."} /></p>
    {value.outcome && <p><UiText text={manualOutcomeLabels[value.outcome]} /></p>}
    <p><UiText text="Observed at" />: <Time value={value.observed_at} /></p>
  </div>;
}

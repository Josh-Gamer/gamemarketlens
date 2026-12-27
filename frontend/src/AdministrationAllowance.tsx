import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { useAdministrationRead } from "./useAdministrationRead";
import { useAdministrationAction } from "./useAdministrationAction";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationFacts as Facts, AdministrationTime as Time } from "./AdministrationValues";
import { AllowanceNumbers } from "./AllowanceNumbers";
import {
  allowanceEnvelope, allowanceReason, allowanceReasonLabels, allowanceReceiptEnvelope, allowanceSubmission,
  allowanceUsd, committedAllowanceRisk, parseAllowanceUsd, type AllowancePreview, type AllowanceReason,
  type AllowanceState, type AllowanceSubmission
} from "./administrationAllowanceWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationAllowance({ account, denied, ownerId, autoRead = false, onSelectionLockChange }: {
  account: AccountSession; denied: () => void; ownerId: string; autoRead?: boolean;
  onSelectionLockChange?: (locked: boolean) => void;
}) {
  const [opened, setOpened] = useState(autoRead);
  const administration = useAdministrationEntry();
  const entry = administration?.entry;
  if (entry?.status !== "ready" || !entry.access.capabilities.includes("adjust_allowance")) return null;
  return <section className={styles.detailSection}>
    <h4><UiText text="Daily allowance adjustment" /></h4>
    <p><UiText text="Adjust this account's current UTC-day totals. Usage, reservations, pending fees and platform protections remain in place." /></p>
    {!opened ? <Button type="button" onClick={() => setOpened(true)}><UiText text="Read current allowance" /></Button>
      : <AllowanceRead account={account} denied={denied} ownerId={ownerId} fresh={administration?.sensitiveFresh === true} onSelectionLockChange={onSelectionLockChange} />}
  </section>;
}
function AllowanceRead({ account, denied, ownerId, fresh, onSelectionLockChange }: {
  account: AccountSession; denied: () => void; ownerId: string; fresh: boolean;
  onSelectionLockChange?: (locked: boolean) => void;
}) {
  const guard = useMemo(() => allowanceEnvelope(ownerId), [ownerId]);
  const { view, retry } = useAdministrationRead(account, denied, "administrationAllowanceRead", guard, { target_user_id: ownerId });
  return view.status === "loading" ? <p role="status"><UiText text="Reading current allowance…" /></p> :
    view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={retry} /> :
      <AllowanceEditor key={view.data.snapshot_sha256} account={account} denied={denied} state={view.data} fresh={fresh} refresh={retry} onSelectionLockChange={onSelectionLockChange} />;
}
function AllowanceEditor({ account, denied, state, fresh, refresh, onSelectionLockChange }: {
  account: AccountSession; denied: () => void; state: AllowanceState; fresh: boolean; refresh: () => void;
  onSelectionLockChange?: (locked: boolean) => void;
}) {
  const id = useId();
  const action = useAdministrationAction<AllowancePreview>(account, denied);
  const [reports, setReports] = useState(String(state.current.successful_reports));
  const [attempts, setAttempts] = useState(String(state.current.paid_attempts));
  const [risk, setRisk] = useState(allowanceUsd(state.current.risk_units));
  const [reason, setReason] = useState<AllowanceReason>("service_incident");
  const [proposal, setProposal] = useState<{ submission: AllowanceSubmission; preview: AllowancePreview } | null>(null);
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<"draft" | "uncertain" | "saved" | "conflict">("draft");
  const [readback, setReadback] = useState(0);
  const previewHeading = useRef<HTMLHeadingElement>(null), reportsInput = useRef<HTMLInputElement>(null);
  const hadProposal = useRef(false);
  const expiryNotice = useRef<HTMLParagraphElement>(null);
  const focusedDraftControl = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (fresh) return;
    const target = focusedDraftControl.current;
    focusedDraftControl.current = null;
    if (target && !target.isConnected && document.activeElement === document.body) {
      expiryNotice.current?.focus({ preventScroll: true });
    }
  }, [fresh]);
  useEffect(() => {
    if (proposal) previewHeading.current?.focus();
    else if (hadProposal.current) reportsInput.current?.focus();
    hadProposal.current = proposal !== null;
  }, [proposal]);
  useEffect(() => { onSelectionLockChange?.(action.busy || result === "uncertain"); }, [action.busy, result, onSelectionLockChange]);
  const readGuard = useMemo(() => allowanceEnvelope(state.target_user_id), [state.target_user_id]);
  const countValue = (text: string) => /^(0|[1-9]\d{0,6})$/.test(text) && Number(text) <= 1_000_000 ? Number(text) : null;
  async function preview() {
    if (action.busy || !fresh || state.exempt) return;
    const successful_reports = countValue(reports), paid_attempts = countValue(attempts), risk_units = parseAllowanceUsd(risk);
    const usage = state.usage;
    if (successful_reports === null || paid_attempts === null || risk_units === null ||
        successful_reports < usage.successful_reports + usage.reserved_reports ||
        paid_attempts < usage.paid_attempts + usage.reserved_attempts ||
        BigInt(risk_units) < committedAllowanceRisk(usage)) {
      setMessage("Enter valid totals that cover existing usage and reservations."); return;
    }
    if (successful_reports === state.current.successful_reports && paid_attempts === state.current.paid_attempts &&
        risk_units === state.current.risk_units) { setMessage("The proposed allowance is unchanged."); return; }
    if (Date.now() >= Date.parse(usage.window.resets_at)) { setMessage("This UTC day has ended. Refresh the allowance before making a change."); return; }
    const submission = allowanceSubmission(state, { successful_reports, paid_attempts, risk_units }, reason);
    setMessage("");
    const reply = await action.run("administrationAllowancePreview", allowanceReceiptEnvelope(submission), submission);
    if (!reply) return;
    if (reply.ok) { setProposal({ submission, preview: reply.data }); setResult("draft"); }
    else setMessage(reply.failure.code === "allowance_conflict" ? "The allowance or usage changed. Refresh and prepare a new preview." :
      "The allowance preview could not be confirmed. No adjustment was submitted.");
  }
  async function commit() {
    if (!proposal || action.busy || !fresh || result === "saved" || result === "conflict") return;
    if (result === "draft" && Date.now() >= Date.parse(proposal.preview.expires_at)) {
      setMessage("This UTC day has ended. Refresh the allowance before making a change."); return;
    }
    setMessage("");
    const reply = await action.run("administrationAllowanceChange", allowanceReceiptEnvelope(proposal.submission), proposal.submission);
    if (!reply) return;
    if (reply.ok) { setResult("saved"); setReadback(value => value + 1); }
    else if (reply.failure.outcomeUncertain) { setResult("uncertain"); setReadback(value => value + 1); }
    else { setResult("conflict"); setMessage(reply.failure.code === "allowance_conflict" ?
      "The allowance or usage changed. Refresh and prepare a new preview." : "The adjustment was refused. Refresh the allowance before trying again."); }
  }
  return <div>
    <Facts rows={[
      ["Account reference", <code>{state.target_user_id}</code>], ["UTC day", state.day],
      ["Policy version", state.policy.version], ["Observed at", <Time value={state.observed_at} />]
    ]} />
    <h5 ref={previewHeading} tabIndex={-1}><UiText text={proposal ? "Before adjustment" : "Current allowance"} /></h5><AllowanceNumbers value={state.current} />
    {!fresh && proposal && <p role="status"><UiText text="Confirm your sign-in to preview and submit an allowance adjustment." /></p>}
    {state.exempt ? <p><UiText text="This long-term account has no personal daily allowance to adjust." /></p> : !fresh && !proposal ?
      <p ref={expiryNotice} tabIndex={-1}><UiText text="Confirm your sign-in to preview and submit an allowance adjustment." /></p> : !proposal ?
        <form className={styles.form} onFocusCapture={event => { focusedDraftControl.current = event.target; }}
          onBlurCapture={() => { focusedDraftControl.current = null; }}
          onSubmit={event => { event.preventDefault(); void preview(); }}>
          <fieldset disabled={action.busy}><legend><UiText text="Proposed daily totals" /></legend>
            <label htmlFor={id + "-reports"}><UiText text="Complete reports" /></label>
            <input ref={reportsInput} id={id + "-reports"} inputMode="numeric" maxLength={7} value={reports} onChange={event => setReports(event.target.value)} />
            <label htmlFor={id + "-attempts"}><UiText text="Dispatched product requests" /></label>
            <input id={id + "-attempts"} inputMode="numeric" maxLength={7} value={attempts} onChange={event => setAttempts(event.target.value)} />
            <label htmlFor={id + "-risk"}><UiText text="Fee risk limit (USD)" /></label>
            <input id={id + "-risk"} inputMode="decimal" maxLength={17} value={risk} onChange={event => setRisk(event.target.value)} />
            <label htmlFor={id + "-reason"}><UiText text="Adjustment reason" /></label>
            <select id={id + "-reason"} value={reason} onChange={event => { if (allowanceReason(event.target.value)) setReason(event.target.value); }}>
              {Object.entries(allowanceReasonLabels).map(([key, label]) => <option key={key} value={key}><UiText text={label} /></option>)}
            </select>
          </fieldset>
          <Button type="submit" disabled={action.busy}><UiText text={action.busy ? "Preparing preview…" : "Preview adjustment"} /></Button>
        </form> : <>
          <h5><UiText text="Proposed daily totals" /></h5><AllowanceNumbers value={proposal.preview.proposed} />
          <h5><UiText text="Already used or reserved" /></h5><AllowanceNumbers value={proposal.preview.committed} feeLabel="Fees used or reserved" />
          <h5><UiText text="Remaining after adjustment" /></h5><AllowanceNumbers value={proposal.preview.remaining} feeLabel="Remaining fee risk allowance" />
          <Facts rows={[
            ["Adjustment reason", <UiText text={allowanceReasonLabels[proposal.preview.reason]} />],
            ["Expires at", <Time value={proposal.preview.expires_at} />],
            ["Adjustment reference", <code>{proposal.preview.request_id}</code>]
          ]} />
          {result === "draft" && <div className={styles.actions}>
            <Button type="button" disabled={action.busy || !fresh} onClick={() => void commit()}><UiText text="Confirm daily allowance adjustment" /></Button>
            <Button type="button" disabled={action.busy || !fresh} onClick={() => { setProposal(null); setMessage(""); }}><UiText text="Edit proposal" /></Button>
          </div>}
          {result === "saved" && <p role="status"><UiText text="Adjustment saved with its audit record and account notification. Usage and reservations are unchanged." /></p>}
          {result === "uncertain" && <div role="alert">
            <p><UiText text="The adjustment may have been saved. The current allowance below is a separate read, not a receipt for this submission." /></p>
            <p><UiText text="Resubmitting uses the same request reference and exact adjustment; it cannot apply the same adjustment twice." /></p>
            <Button type="button" disabled={action.busy || !fresh} onClick={() => void commit()}><UiText text="Resubmit the same adjustment" /></Button>
          </div>}
        </>}
    {action.busy && <p role="status"><UiText text="Waiting for the management response…" /></p>}
    {message && <p role="alert"><UiText text={message} /></p>}
    {!proposal || result === "conflict" || result === "saved" ? <Button type="button" disabled={action.busy} onClick={refresh}>
      <UiText text="Refresh allowance" /></Button> : null}
    {readback > 0 && <AdministrationReadPanel key={readback} account={account} denied={denied} operation="administrationAllowanceRead"
      guard={readGuard} body={{ target_user_id: state.target_user_id }} title="Current allowance readback">
      {value => <><p><UiText text="Observed at" />: <Time value={value.observed_at} /></p><AllowanceNumbers value={value.current} /></>}
    </AdministrationReadPanel>}
  </div>;
}

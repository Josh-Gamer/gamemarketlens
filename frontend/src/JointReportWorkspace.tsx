import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import { Dialog, DialogTitle, DialogContent, DialogActions } from "./components/ui/dialog";
import { useReportWorkflow, type ReportHistoryDetail, type WorkflowReply, type ReportCapture } from "./reportWorkflow";
import type { JointIdentity, JointRunData, JointInsufficient } from "./jointReport";
import { JointCoverage } from "./JointEvidence";
import { SessionConfirmation } from "./SessionConfirmation";
import { JointReportResult } from "./JointReportResult";
import { JointSteamSupplementPanel } from "./JointSteamSupplementPanel";
import { NativeSourcePanel } from "./NativeSourcePanel";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { ResearchPreparation } from "./components/ResearchPreparation";
import styles from "./JointReportResult.module.css";
import { UiElement, UiText, useUiCopy } from "./i18n/InterfaceLanguage";

export function JointReportWorkspace({ identity, parent, active = true, onReportAvailableChange, onIdentityChange }: {
  identity?: JointIdentity; parent?: Extract<ReportHistoryDetail, { kind: "protected" }>; active?: boolean;
  onIdentityChange?: (identity: JointIdentity) => void;
  onReportAvailableChange?: (available: boolean) => void;
}) {
  const t = useUiCopy();
  const workflow = useReportWorkflow();
  const [pending, setPending] = useState(false);
  const [supplementBusy, setSupplementBusy] = useState(false);
  const [nativeBusy, setNativeBusy] = useState(false);
  const sameScopeUnavailable = parent?.value.json_export.schema_version === "selected_joint_game_evidence_v1" &&
    !!parent.value.json_export.descriptor.steam_supplement;
  const [confirm, setConfirm] = useState(false);
  const [confirmationClosing, setConfirmationClosing] = useState(false);
  const [reply, setReply] = useState<WorkflowReply<JointRunData | JointInsufficient> | null>(null);
  const [completed, setCompleted] = useState<{ data: JointRunData; capture?: ReportCapture } | null>(null);
  const request = useRef<AbortController | null>(null);
  const alive = useRef(true);
  const revealedReport = useRef<string | null>(null);
  useLayoutEffect(() => {
    if (!completed || !active || pending || supplementBusy || confirmationClosing || !workflow.current()) return;
    const reportId = completed.data.run_metadata.report_id;
    if (revealedReport.current === reportId) return;
    const heading = document.getElementById(parent ? "joint-child-heading" : "joint-current-heading");
    if (!heading?.isConnected || heading.closest("[hidden], [inert]")) return;
    revealedReport.current = reportId;
    heading.scrollIntoView({ block: "start", behavior: "instant" });
    heading.focus({ preventScroll: true });
  }, [completed, active, pending, supplementBusy, confirmationClosing, parent, workflow]);
  useEffect(() => {
    onReportAvailableChange?.(completed !== null);
  }, [completed, onReportAvailableChange]);
  useEffect(() => {
    alive.current = true;
    const cancel = () => { request.current?.abort(); request.current = null; setPending(false); setConfirm(false); setConfirmationClosing(false); };
    const unregister = workflow.onInvalidation(() => { cancel(); setReply(null); setCompleted(null); });
    if (!active) cancel();
    return () => { alive.current = false; cancel(); unregister(); };
  }, [active, identity, parent, workflow]);
  async function generate() {
    if (pending || supplementBusy || nativeBusy || sameScopeUnavailable || request.current || !active || !workflow.canGenerate() || (!identity && !parent)) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(true);
    if (confirm) setConfirmationClosing(true);
    setConfirm(false); setReply(null);
    const current = () => alive.current && !controller.signal.aborted && request.current === controller && workflow.inFlight();
    try {
      let next: WorkflowReply<JointRunData | JointInsufficient>;
      if (parent) {
        const intent = await workflow.createReportRegenerationIntent(parent, controller.signal);
        if (!current()) return;
        if (!intent.data) { setReply({ ...intent, data: null }); return; }
        next = await workflow.runJointContinuation(parent.value, intent.data.regeneration_intent_id, controller.signal);
      } else next = await workflow.runJointReport(identity!, controller.signal);
      if (!current()) return;
      setReply(next);
      if (next.data && "json_export" in next.data) setCompleted({ data: next.data, capture: next.capture });
    } catch {
      if (current()) setReply({ data: null, warnings: [], errors: [{
        category: "service_unavailable", message: "The joint report did not complete. No automatic retry occurred.", field: null
      }] });
    } finally { if (current()) { request.current = null; setPending(false); } }
  }
  const insufficient = reply?.data && "status" in reply.data ? reply.data : null;
  return <section aria-label={t(parent ? "Joint same-scope report" : "Joint game research")}>
    <Card component="section" className={styles.result}>
      {identity ? <ResearchPreparation identity={identity} pending={pending} sourceControls={
        onIdentityChange && !completed ? <NativeSourcePanel identity={identity} active={active} locked={pending || supplementBusy}
          onBusy={setNativeBusy} onConfirmed={onIdentityChange} /> : undefined
      }>
        <Button variant="contained" disabled={!active || pending || supplementBusy || nativeBusy || !workflow.canGenerate()} onClick={() => void generate()}>
          {pending ? <UiText text={"Generating report…"} /> : <UiText text={"Generate report"} />}
        </Button>
      </ResearchPreparation> : <>
        <p className="gml-kicker"><UiText text={"A new edition of this research"} /></p><h3><UiText text={"Create a new report for this scope"} /></h3>
        <p><UiText text={"The saved parent stays unchanged. Bindings, requested streams, permissions, limits and report family remain the same."} /></p>
        <p><UiText text={"A fresh run uses admitted source and model allowances and can occupy one of your five saved slots."} /></p>
        {sameScopeUnavailable && <p><UiText text={"This report includes one-time browser input. Select the game and explicitly prepare a new supplement to create another report."} /></p>}
        <Button variant="contained" disabled={!active || pending || supplementBusy || sameScopeUnavailable || !workflow.canGenerate()} onClick={() => setConfirm(true)}>
          {pending ? <UiText text={"Generating report…"} /> : <UiText text={"Create same-scope report"} />}
        </Button>
        <p role="status">{pending ? <UiText text={"Collecting bounded evidence and preparing one joint report…"} /> : ""}</p>
      </>}
      {reply && <UiElement as={EnvelopeMessages} textProps={["label"]} label="Joint report messages" errors={reply.errors} warnings={reply.warnings} />}
      {insufficient && <UiElement as={"section"} textProps={["aria-label"]} aria-label="Insufficient evidence">
        <h4><UiText text={"Insufficient evidence"} /></h4><p><UiText text={"No substantive evidence was acquired. Model calls: 0. No report was published or saved."} /></p>
        <JointCoverage outcomes={insufficient.outcomes} />
      </UiElement>}
    </Card>
    {identity && "igdb_id" in identity.selection && !identity.trial_ends_at && <JointSteamSupplementPanel key={identity.selection.igdb_id + ":" + identity.selection.research_object_revision}
      identity={identity} active={active} locked={pending || nativeBusy} previousReportId={completed?.data.run_metadata.report_id ?? null}
      onBusy={setSupplementBusy} onResult={next => {
        setReply(next);
        if (next.data && "json_export" in next.data) setCompleted({ data: next.data, capture: next.capture });
      }} />}
    <SessionConfirmation open={confirm} onInvalidate={() => setConfirm(false)}>
      <Dialog open={confirm && active} onClose={() => setConfirm(false)} aria-labelledby="joint-confirm-heading"
        slotProps={{ transition: { onExited: () => setConfirmationClosing(false) } }}>
        <DialogTitle id="joint-confirm-heading"><UiText text={"Generate a fresh report?"} /></DialogTitle>
        <DialogContent><UiText text={"This uses a new admitted source and model allowance and saves a separate child report. Your parent report remains unchanged."} /></DialogContent>
        <DialogActions><Button onClick={() => setConfirm(false)}><UiText text={"Cancel"} /></Button>
          <Button disabled={!workflow.canGenerate() || pending} onClick={() => void generate()}><UiText text={"Confirm new report"} /></Button></DialogActions>
      </Dialog>
    </SessionConfirmation>
    {completed && <JointReportResult key={completed.data.run_metadata.report_id}
      value={completed.data.json_export} capture={completed.capture} enabled={active && !pending}
      idPrefix={parent ? "joint-child" : "joint-current"} before={
        (insufficient || (reply && reply.errors.length > 0)) ?
          <p><UiText text={"Previous successful report — the latest attempt did not produce a new report."} /></p> : undefined
      } />}
  </section>;
}

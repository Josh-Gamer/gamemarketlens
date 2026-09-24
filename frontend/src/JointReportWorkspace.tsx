import { useEffect, useRef, useState } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogTitle from "@mui/material/DialogTitle";
import DialogContent from "@mui/material/DialogContent";
import DialogActions from "@mui/material/DialogActions";
import { useReportWorkflow, type ReportHistoryDetail, type WorkflowReply, type ReportCapture } from "./reportWorkflow";
import type { JointIdentity, JointRunData, JointInsufficient } from "./jointReport";
import { JointCoverage } from "./JointEvidence";
import { SessionConfirmation } from "./SessionConfirmation";
import { JointReportResult } from "./JointReportResult";
import { JointSteamSupplementPanel } from "./JointSteamSupplementPanel";
import { EnvelopeMessages } from "./EnvelopeMessages";
import styles from "./JointReportResult.module.css";

export function JointReportWorkspace({ identity, parent, active = true }: {
  identity?: JointIdentity; parent?: Extract<ReportHistoryDetail, { kind: "protected" }>; active?: boolean;
}) {
  const workflow = useReportWorkflow();
  const [pending, setPending] = useState(false);
  const [supplementBusy, setSupplementBusy] = useState(false);
  const sameScopeUnavailable = parent?.value.json_export.schema_version === "selected_joint_game_evidence_v1" &&
    !!parent.value.json_export.descriptor.steam_supplement;
  const [confirm, setConfirm] = useState(false);
  const [reply, setReply] = useState<WorkflowReply<JointRunData | JointInsufficient> | null>(null);
  const [completed, setCompleted] = useState<{ data: JointRunData; capture?: ReportCapture } | null>(null);
  const request = useRef<AbortController | null>(null);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    const cancel = () => { request.current?.abort(); request.current = null; setPending(false); setConfirm(false); };
    const unregister = workflow.onInvalidation(() => { cancel(); setReply(null); setCompleted(null); });
    if (!active) cancel();
    return () => { alive.current = false; cancel(); unregister(); };
  }, [active, identity, parent, workflow]);
  async function generate() {
    if (pending || supplementBusy || sameScopeUnavailable || request.current || !active || !workflow.canGenerate() || (!identity && !parent)) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(true); setConfirm(false); setReply(null);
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
  return <section aria-label={parent ? "Joint same-scope report" : "Joint game research"}>
    <Card component="section" className={styles.result}>
      <h3>{parent ? "Create a new report for this scope" : identity?.selection.selected_title}</h3>
      {identity && <>
        <p>Previously verified identity · IGDB {identity.selection.igdb_id}. This lookup made no fresh source request and generated no report.</p>
        <p>Verified: {identity.verified_at} · Expires: {identity.expires_at}.</p>
        <p>Requested evidence: {identity.requested_streams.map((s) => s.replaceAll("_", " ")).join(", ")}.</p>
      </>}
      <p>One joint report with 14 sections. Missing sources remain explicit; one substantive stream can support a limited report.
        A fresh run uses the admitted source and model allowances and can create one of your five saved reports.</p>
      {parent && <p>The saved parent stays unchanged. Bindings, requested streams, permissions, limits and report family remain the same.</p>}
      {sameScopeUnavailable && <p>This report includes one-time browser input. Select the game and explicitly prepare a new supplement to create another report.</p>}
      <Button variant="contained" disabled={!active || pending || supplementBusy || sameScopeUnavailable || !workflow.canGenerate()}
        onClick={() => parent ? setConfirm(true) : void generate()}>
        {pending ? "Generating report…" : parent ? "Create same-scope report" : "Generate report"}
      </Button>
      <p role="status">{pending ? "Collecting bounded evidence and preparing one joint report…" : ""}</p>
      {reply && <EnvelopeMessages label="Joint report messages" errors={reply.errors} warnings={reply.warnings} />}
      {insufficient && <section aria-label="Insufficient evidence">
        <h4>Insufficient evidence</h4><p>No substantive evidence was acquired. Model calls: 0. No report was published or saved.</p>
        <JointCoverage outcomes={insufficient.outcomes} />
      </section>}
    </Card>
    {identity && <JointSteamSupplementPanel key={identity.selection.igdb_id + ":" + identity.selection.research_object_revision}
      identity={identity} active={active} locked={pending} previousReportId={completed?.data.run_metadata.report_id ?? null}
      onBusy={setSupplementBusy} onResult={next => {
        setReply(next);
        if (next.data && "json_export" in next.data) setCompleted({ data: next.data, capture: next.capture });
      }} />}
    <SessionConfirmation open={confirm} onInvalidate={() => setConfirm(false)}>
      <Dialog open={confirm && active} onClose={() => setConfirm(false)} aria-labelledby="joint-confirm-heading">
        <DialogTitle id="joint-confirm-heading">Generate a fresh report?</DialogTitle>
        <DialogContent>This uses a new admitted source and model allowance and saves a separate child report. Your parent report remains unchanged.</DialogContent>
        <DialogActions><Button onClick={() => setConfirm(false)}>Cancel</Button>
          <Button disabled={!workflow.canGenerate() || pending} onClick={() => void generate()}>Confirm new report</Button></DialogActions>
      </Dialog>
    </SessionConfirmation>
    {completed && <JointReportResult key={completed.data.run_metadata.report_id}
      value={completed.data.json_export} capture={completed.capture} enabled={active && !pending}
      idPrefix={parent ? "joint-child" : "joint-current"} before={
        (insufficient || (reply && reply.errors.length > 0)) ?
          <p>Previous successful report — the latest attempt did not produce a new report.</p> : undefined
      } />}
  </section>;
}

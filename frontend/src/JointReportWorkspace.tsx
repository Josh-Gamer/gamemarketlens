import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { Card } from "./components/ui/surface";
import { Dialog, DialogTitle, DialogContent, DialogActions } from "./components/ui/dialog";
import { useReportWorkflow, type ReportHistoryDetail, type WorkflowReply, type ReportCapture } from "./reportWorkflow";
import type { JointIdentity, JointRunData } from "./jointReport";
import type { JointGenerationData, SteamAccessDecision } from "./jointSteamAccess";
import { SteamAccessChoice } from "./SteamAccessChoice";
import { JointCoverage } from "./JointEvidence";
import { SessionConfirmation } from "./SessionConfirmation";
import { JointReportResult } from "./JointReportResult";
import { JointSteamSupplementPanel } from "./JointSteamSupplementPanel";
import { NativeSourcePanel } from "./NativeSourcePanel";
import { needsReportStatus, ProductEnvelopeMessages as EnvelopeMessages, RegenerationReadback,
  usePendingRegeneration } from "./ProductEnvelopeMessages";
import { ResearchPreparation } from "./components/ResearchPreparation";
import { ResearchCapacityNotice } from "./ResearchCapacityNotice";
import { ReportLanguageChoice } from "./components/ReportLanguageChoice";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "./reportLanguage";
import styles from "./JointReportResult.module.css";
import { UiElement, UiText, useInterfaceLanguage, useUiCopy } from "./i18n/InterfaceLanguage";

export function JointReportWorkspace({ identity, parent, active = true, onReportAvailableChange, onIdentityChange, languageChoice }: {
  identity?: JointIdentity; parent?: Extract<ReportHistoryDetail, { kind: "protected" }>; active?: boolean;
  languageChoice?: { value: ReportLanguage | undefined; onChange: (language: ReportLanguage) => void };
  onIdentityChange?: (identity: JointIdentity) => void;
  onReportAvailableChange?: (available: boolean) => void;
}) {
  const t = useUiCopy();
  const { language: interfaceLanguage } = useInterfaceLanguage();
  const [localChosenLanguage, setLocalChosenLanguage] = useState<ReportLanguage>();
  const chosenLanguage = languageChoice ? languageChoice.value : localChosenLanguage;
  const setChosenLanguage = languageChoice?.onChange ?? setLocalChosenLanguage;
  const parentLanguage = parent?.value.json_export.schema_version === "selected_joint_game_evidence_v1"
    ? parent.value.json_export.descriptor.report_language ?? undefined : undefined;
  const reportLanguage = parent ? parentLanguage : identity?.private_access ? chosenLanguage ?? interfaceLanguage : undefined;
  const workflow = useReportWorkflow();
  const pendingTask = usePendingRegeneration(workflow, parent);
  const [pending, setPending] = useState(false);
  const [supplementBusy, setSupplementBusy] = useState(false);
  const [nativeBusy, setNativeBusy] = useState(false);
  const sameScopeUnavailable = parent?.value.json_export.schema_version === "selected_joint_game_evidence_v1" &&
    !!parent.value.json_export.descriptor.steam_supplement;
  const [confirm, setConfirm] = useState(false);
  const [confirmationClosing, setConfirmationClosing] = useState(false);
  const [reply, setReply] = useState<WorkflowReply<JointGenerationData> | null>(null);
  const [supplementOpen, setSupplementOpen] = useState(!identity?.steam_candidate);
  const generateButton = useRef<HTMLButtonElement | null>(null);
  const supplementDetails = useRef<HTMLDetailsElement | null>(null);
  const restoreGenerate = useRef(false);
  const revealSupplement = useRef(false);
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
  useLayoutEffect(() => {
    if (!active || pending || supplementBusy || !workflow.current()) return;
    if (restoreGenerate.current && !reply) {
      restoreGenerate.current = false; generateButton.current?.focus();
    }
    if (revealSupplement.current && supplementOpen) {
      revealSupplement.current = false;
      supplementDetails.current?.scrollIntoView({ block: "start", behavior: "instant" });
      supplementDetails.current?.querySelector("summary")?.focus({ preventScroll: true });
    }
  }, [active, pending, supplementBusy, reply, supplementOpen, workflow]);
  async function generate(decision?: SteamAccessDecision) {
    if (pending || supplementBusy || nativeBusy || sameScopeUnavailable || request.current || !active ||
        !workflow.canGenerate() || workflow.pendingRegeneration(parent) || (!identity && !parent) || (access && !decision)) return;
    const controller = new AbortController();
    request.current = controller;
    if (reportLanguage) setChosenLanguage(reportLanguage);
    setPending(true);
    if (confirm) setConfirmationClosing(true);
    setConfirm(false); setReply(null);
    const current = () => alive.current && !controller.signal.aborted && request.current === controller && workflow.inFlight();
    try {
      let next: WorkflowReply<JointGenerationData>;
      if (parent) {
        const intent = await workflow.createReportRegenerationIntent(parent, controller.signal);
        if (!current()) return;
        if (!intent.data) { setReply({ ...intent, data: null }); return; }
        next = await workflow.runJointContinuation(parent.value, intent.data.regeneration_intent_id, controller.signal, decision);
      } else next = await workflow.runJointReport(identity!, controller.signal, decision, reportLanguage);
      if (!current()) return;
      setReply(next);
      if (next.data && "json_export" in next.data) setCompleted({ data: next.data, capture: next.capture });
    } catch {
      if (current()) setReply({ data: null, warnings: [], errors: [{
        category: "service_unavailable", message: "The joint report did not complete. No automatic retry occurred.", field: null
      }] });
    } finally { if (current()) { request.current = null; setPending(false); } }
  }
  const status = reply?.data && "status" in reply.data ? reply.data : null;
  const insufficient = status?.status === "insufficient_evidence" ? status : null;
  const access = status?.status === "steam_access_required" ? status : null;
  return <section aria-label={t(parent ? "Joint same-scope report" : "Joint game research")}>
    <Card component="section" className={styles.result}>
      {identity ? <ResearchPreparation identity={identity} pending={pending} sourceControls={
        onIdentityChange && !completed ? <NativeSourcePanel identity={identity} active={active} locked={pending || supplementBusy}
          onBusy={setNativeBusy} onConfirmed={onIdentityChange} /> : undefined
      }>
        {identity.private_access && reportLanguage && <ReportLanguageChoice value={reportLanguage}
          disabled={!active || pending || supplementBusy || nativeBusy || !!access || !workflow.canGenerate()}
          onChange={setChosenLanguage} />}
        <Button ref={generateButton} variant="contained" disabled={!active || pending || supplementBusy || nativeBusy || !!access || !workflow.canGenerate()} onClick={() => void generate()}>
          {pending ? <UiText text={"Generating report…"} /> : <UiText text={"Generate report"} />}
        </Button>
      </ResearchPreparation> : <>
        <p className="gml-kicker"><UiText text={"A new edition of this research"} /></p><h3><UiText text={"Create a new report for this scope"} /></h3>
        <p><UiText text={"The saved parent stays unchanged. Bindings, requested streams, permissions, limits and report family remain the same."} /></p>
        {parentLanguage && <p><UiText text="Report language: {language}. Same-scope reports keep this language."
          values={{ language: REPORT_LANGUAGE_NAMES[parentLanguage] }} /></p>}
        <ResearchCapacityNotice retention />
        {sameScopeUnavailable && <p><UiText text={"This report includes one-time browser input. Select the game and explicitly prepare a new supplement to create another report."} /></p>}
        <Button ref={generateButton} variant="contained" disabled={!active || pending || !!pendingTask || supplementBusy || sameScopeUnavailable || !!access || !workflow.canGenerate()} onClick={() => setConfirm(true)}>
          {pending ? <UiText text={"Generating report…"} /> : <UiText text={"Create same-scope report"} />}
        </Button>
        {pending && <ActivityStatus compact><UiText text={"Collecting bounded evidence and preparing one joint report…"} /></ActivityStatus>}
      </>}
      {!pending && pendingTask && (!pendingTask.status ||
        !reply?.errors.some(error => error.recovery_request_id === pendingTask.requestId)) &&
        <RegenerationReadback row={pendingTask} />}
      {reply && <UiElement as={EnvelopeMessages} textProps={["label"]} label="Joint report messages" errors={reply.errors} warnings={reply.warnings} />}
      {insufficient && <UiElement as={"section"} textProps={["aria-label"]} aria-label="Insufficient evidence">
        <h4><UiText text={"Insufficient evidence"} /></h4><p><UiText text={"No substantive evidence was acquired. Model calls: 0. No report was published or saved."} /></p>
        <JointCoverage outcomes={insufficient.outcomes} />
      </UiElement>}
      {access && <SteamAccessChoice access={access}
        enabled={active && !pending && !pendingTask && !supplementBusy && !nativeBusy && !confirmationClosing && workflow.canGenerate()}
        onContinue={() => void generate("continue_without_store")}
        onCancel={() => { restoreGenerate.current = true; setReply(null); }}
        onSupplement={identity?.steam_candidate ? () => {
          if (supplementDetails.current?.open) {
            supplementDetails.current.scrollIntoView({ block: "start", behavior: "instant" });
            supplementDetails.current.querySelector("summary")?.focus({ preventScroll: true });
          } else { revealSupplement.current = true; setSupplementOpen(true); }
        } : undefined} />}
    </Card>
    {identity && !identity.trial_ends_at && <details ref={supplementDetails}
      open={supplementOpen || supplementBusy}
      onToggle={event => setSupplementOpen(event.currentTarget.open)}>
      <summary aria-disabled={supplementBusy} onClick={event => {
        if (supplementBusy) event.preventDefault();
      }}><UiText text={"Steam page access and optional supplement"} /></summary>
      <JointSteamSupplementPanel key={JSON.stringify(identity.selection)}
        identity={identity} active={active} locked={pending || nativeBusy} reportLanguage={reportLanguage}
        onIdentityConfirmed={!completed ? onIdentityChange : undefined} showSupplement={!!access}
        storeCollected={!access && completed?.data.json_export.outcomes.some(row => row.stream === "steam_store" && row.disposition === "acquired")}
        previousReportId={completed?.data.run_metadata.report_id ?? null}
        onBusy={setSupplementBusy} onResult={next => {
          setReply(next);
          if (next.data && "json_export" in next.data) setCompleted({ data: next.data, capture: next.capture });
        }} />
    </details>}
    <SessionConfirmation open={confirm} onInvalidate={() => setConfirm(false)}>
      <Dialog open={confirm && active} onClose={() => setConfirm(false)} aria-labelledby="joint-confirm-heading"
        slotProps={{ transition: { onExited: () => setConfirmationClosing(false) } }}>
        <DialogTitle id="joint-confirm-heading"><UiText text={"Generate a fresh report?"} /></DialogTitle>
        <DialogContent><UiText text={"This uses a new admitted source and model allowance and saves a separate child report. Your parent report remains unchanged."} /></DialogContent>
        <DialogActions><Button onClick={() => setConfirm(false)}><UiText text={"Cancel"} /></Button>
          <Button disabled={!workflow.canGenerate() || pending || !!pendingTask} onClick={() => void generate()}><UiText text={"Confirm new report"} /></Button></DialogActions>
      </Dialog>
    </SessionConfirmation>
    {completed && <JointReportResult key={completed.data.run_metadata.report_id}
      value={completed.data.json_export} capture={completed.capture} enabled={active && !pending}
      idPrefix={parent ? "joint-child" : "joint-current"} before={
        (insufficient || access || (reply && reply.errors.length > 0)) ?
          <p><UiText text={reply && needsReportStatus(reply.errors) ? "Previous successful result" :
            "Previous successful report — the latest attempt did not produce a new report."} /></p> : undefined
      } />}
  </section>;
}

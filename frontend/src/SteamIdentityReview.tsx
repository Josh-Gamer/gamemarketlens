import { useEffect, useId, useRef, useState } from "react";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import TextField from "./components/ui/input";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";
import type { JointIdentity } from "./jointReport";
import type { NativeReview } from "./nativeSourceReview";
import { useReportWorkflow } from "./reportWorkflow";
import { steamAppIdFromInput } from "./steamCandidates";
import type { ApiError } from "./types";
import styles from "./SteamCandidates.module.css";
import reviewStyles from "./NativeSourcePanel.module.css";

export function SteamIdentityReview({ identity, active, locked, onBusy, onConfirmed }: {
  identity: JointIdentity; active: boolean; locked: boolean;
  onBusy: (value: boolean) => void; onConfirmed: (value: JointIdentity) => void;
}) {
  const workflow = useReportWorkflow(), prefix = useId();
  const [input, setInput] = useState("");
  const [review, setReview] = useState<NativeReview | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [alreadyLinked, setAlreadyLinked] = useState(false);
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<ApiError[]>([]);
  const request = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement | null>(null);
  const inspect = useRef<HTMLButtonElement | null>(null);
  const restore = useRef(false);
  useEffect(() => { onBusy(pending || review !== null); return () => onBusy(false); }, [pending, review, onBusy]);
  useEffect(() => {
    const clear = () => {
      request.current?.abort(); request.current = null; restore.current = false;
      setPending(false); setReview(null); setConfirmed(false); setAlreadyLinked(false); setErrors([]);
    };
    const unregister = workflow.onInvalidation(clear);
    if (!active || locked) clear();
    return () => { clear(); unregister(); };
  }, [identity, active, locked, workflow]);
  useEffect(() => {
    if (review) heading.current?.focus();
    else if (restore.current && !pending) { restore.current = false; inspect.current?.focus(); }
  }, [review, pending]);
  const appId = steamAppIdFromInput(input);
  const disabled = !active || locked || pending || !workflow.current();
  async function run(confirming: boolean) {
    if (disabled || request.current || !appId || confirming && (!review || review.conflict || !confirmed)) return;
    if (!confirming && String(appId) === identity.steam_candidate?.binding.provider_id) {
      setAlreadyLinked(true); setErrors([]); return;
    }
    setAlreadyLinked(false);
    const controller = new AbortController(); request.current = controller;
    const current = () => request.current === controller && !controller.signal.aborted && workflow.current();
    setPending(true); setErrors([]);
    try {
      if (confirming && review) {
        const reply = await workflow.confirmNativeSource(identity, review.record, controller.signal);
        if (!current()) return;
        setErrors(reply.errors);
        if (reply.data) { setReview(null); setConfirmed(false); onConfirmed(reply.data); }
      } else {
        const reply = await workflow.inspectNativeSource(identity, "steam_store", String(appId), controller.signal);
        if (!current()) return;
        setErrors(reply.errors); setReview(reply.data); setConfirmed(false);
      }
    } catch {
      if (current()) setErrors([{ category: "source_unavailable", message: "The source record could not be verified. No report was generated.", field: null }]);
    } finally { if (current()) { request.current = null; setPending(false); } }
  }
  return <details className={styles.identityReview} open={identity.steam_candidate ? undefined : true}>
    <summary><UiText text={identity.steam_candidate ? "Verify another Steam link" : "Add a Steam identity"} /></summary>
    <p><UiText text={"Enter a Steam link or AppID to read its game details. Review and confirm the relationship before it is added. Existing verified IDs are not replaced by this check."} /></p>
    <form className={styles.manual} onSubmit={event => { event.preventDefault(); void run(false); }}>
      <UiElement as={TextField} textProps={["label"]} label="Steam AppID or store link" value={input}
        disabled={disabled || review !== null} onChange={event => { setInput(event.target.value); setAlreadyLinked(false); setErrors([]); }} fullWidth />
      <Button ref={inspect} type="submit" disabled={disabled || review !== null || !appId}><UiText text={"Verify Steam input"} /></Button>
    </form>
    {input.trim() && !appId && <p role="status"><UiText text={"Enter a valid Steam AppID or an HTTPS Steam store app link."} /></p>}
    {alreadyLinked ? <p role="status"><UiText text={"This Steam AppID is already linked to the selected game. No further verification is needed."} /></p> : null}
    {review ? <section aria-labelledby={prefix + "-review"} className={styles.candidate}>
      <h5 id={prefix + "-review"} ref={heading} tabIndex={-1}><UiText text={"Confirm the source record"} /></h5>
      <p><UiText text={"Selected game: {title}"} values={{ title: identity.selection.selected_title }} /></p>
      <p><a href={review.record.source_url} target="_blank" rel="noopener noreferrer">{review.record.title}</a> · Steam AppID {review.record.provider_id}</p>
      {review.conflict ? <p role="alert"><UiText text={"This Steam AppID conflicts with the existing verified identity. Keep the current binding or return to search and select the correct game."} /></p> :
        <label className={reviewStyles.confirmation}><input type="checkbox" checked={confirmed} disabled={disabled} onChange={event => setConfirmed(event.target.checked)} />
          <UiText text={"I checked the source page and confirm that this record describes the selected game."} /></label>}
      <div className={styles.actions}>
        <Button disabled={disabled || !confirmed || review.conflict !== null} onClick={() => void run(true)}><UiText text={"Confirm Steam relationship"} /></Button>
        <Button disabled={pending} onClick={() => { restore.current = true; setReview(null); setConfirmed(false); setErrors([]); }}><UiText text={"Cancel"} /></Button>
      </div>
    </section> : null}
    {pending && <ActivityStatus compact><UiText text={"Verifying source record…"} /></ActivityStatus>}
    <UiElement as={EnvelopeMessages} textProps={["label"]} label="Source verification messages" errors={errors} warnings={[]} />
  </details>;
}

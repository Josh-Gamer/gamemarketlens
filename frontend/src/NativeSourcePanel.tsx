import { useEffect, useId, useRef, useState } from "react";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import type { JointIdentity } from "./jointReport";
import { nativeProviderId, type NativeReview, type ReviewProvider } from "./nativeSourceReview";
import { useReportWorkflow } from "./reportWorkflow";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";
import type { ApiError } from "./types";
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import reviewStyles from "./NativeSourcePanel.module.css";

export function NativeSourcePanel({ identity, active, locked, onBusy, onConfirmed }: {
  identity: JointIdentity; active: boolean; locked: boolean;
  onBusy: (busy: boolean) => void; onConfirmed: (identity: JointIdentity) => void;
}) {
  const workflow = useReportWorkflow(), prefix = useId();
  const available = (["opencritic", "itad"] as const).filter(source =>
    identity.requested_streams.includes(source) && !identity.bound_streams?.includes(source));
  const [provider, setProvider] = useState<Exclude<ReviewProvider, "steam_store">>(available[0] ?? "opencritic");
  const [input, setInput] = useState("");
  const [review, setReview] = useState<NativeReview | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<ApiError[]>([]);
  const request = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement | null>(null);
  const inspectButton = useRef<HTMLButtonElement | null>(null);
  const returnFocus = useRef(false);
  const busy = pending || review !== null;
  useEffect(() => { onBusy(busy); return () => onBusy(false); }, [busy, onBusy]);
  useEffect(() => {
    const clear = () => { request.current?.abort(); request.current = null; returnFocus.current = false; setPending(false); setReview(null); setConfirmed(false); setErrors([]); };
    const unregister = workflow.onInvalidation(clear);
    if (!active || locked) clear();
    return () => { clear(); unregister(); };
  }, [identity, active, locked, workflow]);
  useEffect(() => {
    const remaining = (["opencritic", "itad"] as const).filter(source =>
      identity.requested_streams.includes(source) && !identity.bound_streams?.includes(source));
    setProvider(current => remaining.includes(current) ? current : remaining[0] ?? "opencritic");
    setInput("");
  }, [identity]);
  useEffect(() => {
    if (review) heading.current?.focus();
    else if (returnFocus.current && !pending) { returnFocus.current = false; inspectButton.current?.focus(); }
  }, [review, pending]);
  const disabled = !active || locked || pending || !workflow.current();
  async function run(confirming: boolean) {
    if (disabled || request.current || !available.includes(provider) ||
        !nativeProviderId(provider, input.trim()) || confirming && (!review || review.conflict || !confirmed)) return;
    const controller = new AbortController(); request.current = controller;
    setPending(true); setErrors([]);
    const current = () => request.current === controller && !controller.signal.aborted && workflow.current();
    try {
      if (confirming && review) {
        const reply = await workflow.confirmNativeSource(identity, review.record, controller.signal);
        if (!current()) return;
        setErrors(reply.errors);
        if (reply.data) { setReview(null); setConfirmed(false); onConfirmed(reply.data); }
      } else {
        const reply = await workflow.inspectNativeSource(identity, provider, input.trim(), controller.signal);
        if (!current()) return;
        setErrors(reply.errors); setReview(reply.data); setConfirmed(false);
      }
    } catch {
      if (current()) setErrors([{ category: "source_unavailable", message: "The source record could not be verified. No report was generated.", field: null }]);
    } finally { if (current()) { request.current = null; setPending(false); } }
  }
  if (!identity.private_access || identity.steam_edition || !available.length) return null;
  return <details className={styles.hints}>
    <summary><UiText text={"Add a missing source"} /></summary>
    <p><UiText text={"If automatic matching found no reliable link, you can inspect an exact source record and confirm that it describes the selected game. This does not generate a report."} /></p>
    <form className={styles.form} onSubmit={event => { event.preventDefault(); void run(false); }}>
      <label htmlFor={prefix + "-provider"}><UiText text={"Source"} /></label>
      <select id={prefix + "-provider"} value={provider} disabled={disabled || review !== null} onChange={event => {
        if (event.target.value === "opencritic" || event.target.value === "itad") { setProvider(event.target.value); setInput(""); setErrors([]); }
      }}>{available.map(source => <option key={source} value={source}>{source === "itad" ? "IsThereAnyDeal" : "OpenCritic"}</option>)}</select>
      <label htmlFor={prefix + "-record"}><UiText text={provider === "itad" ? "IsThereAnyDeal game UUID" : "OpenCritic game ID"} /></label>
      <input id={prefix + "-record"} value={input} disabled={disabled || review !== null} onChange={event => setInput(event.target.value)} />
      <Button ref={inspectButton} type="submit" disabled={disabled || review !== null || !nativeProviderId(provider, input.trim())}><UiText text={"Inspect source record"} /></Button>
    </form>
    {review && <section aria-labelledby={prefix + "-review"}>
      <h4 id={prefix + "-review"} ref={heading} tabIndex={-1}><UiText text={"Confirm the source record"} /></h4>
      <p><UiText text={"Selected game: {title}"} values={{ title: identity.selection.selected_title }} /></p>
      <p className={reviewStyles.record}><a href={review.record.source_url} target="_blank" rel="noopener noreferrer">{review.record.title}</a> · {review.record.provider_id}</p>
      {review.conflict ? <p role="alert"><UiText text={"This record conflicts with a verified source ID. Check the selected game and choose the correct record before continuing."} /></p> :
        <label className={reviewStyles.confirmation}><input type="checkbox" checked={confirmed} disabled={disabled} onChange={event => setConfirmed(event.target.checked)} />
          <UiText text={"I checked the source page and confirm that this record describes the selected game."} /></label>}
      <div className={styles.actions}>
        <Button disabled={disabled || !confirmed || review.conflict !== null} onClick={() => void run(true)}><UiText text={"Confirm source"} /></Button>
        <Button disabled={pending} onClick={() => { returnFocus.current = true; setReview(null); setConfirmed(false); setErrors([]); }}><UiText text={"Cancel"} /></Button>
      </div>
    </section>}
    {pending && <ActivityStatus compact><UiText text={"Verifying source record…"} /></ActivityStatus>}
    <UiElement as={EnvelopeMessages} textProps={["label"]} label="Source verification messages" errors={errors} warnings={[]} />
  </details>;
}

import { useEffect, useId, useRef, useState } from "react";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import TextField from "./components/ui/input";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import type { JointIdentity } from "./jointReport";
import { useReportWorkflow } from "./reportWorkflow";
import { purchaseUrl, type SteamPurchaseProduct } from "./steamPurchase";
import { purchaseReviewChoice, type PurchaseReview } from "./purchaseReview";
import { steamPurchaseFromInput, type SteamPurchaseSelection } from "./steamPurchaseSelection";
import { purchaseCatalogNote, purchaseOfferText } from "./presentation/steamPurchase";
import { purchaseReviewText } from "./presentation/steamPurchaseReviewCopy";
import type { ApiError } from "./types";
import styles from "./SteamCandidates.module.css";
import reviewStyles from "./NativeSourcePanel.module.css";

export function SteamPurchaseReview({ identity, active, locked, onBusy, onConfirmed }: {
  identity: JointIdentity; active: boolean; locked: boolean;
  onBusy: (value: boolean) => void; onConfirmed: (value: JointIdentity) => void;
}) {
  const workflow = useReportWorkflow(), prefix = useId();
  const { language } = useInterfaceLanguage();
  const t = (key: Parameters<typeof purchaseReviewText>[0]) => purchaseReviewText(key, language);
  const [input, setInput] = useState("");
  const [review, setReview] = useState<PurchaseReview | null>(null);
  const [choice, setChoice] = useState<SteamPurchaseSelection | null>(null);
  const [acknowledged, setAcknowledged] = useState(false);
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<ApiError[]>([]);
  const request = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement | null>(null);
  const loader = useRef<HTMLButtonElement | null>(null);
  const selectedHeading = useRef<HTMLHeadingElement | null>(null);
  const confirmedRevision = useRef<number | null>(null);
  const restore = useRef(false);
  useEffect(() => { onBusy(pending || review !== null); return () => onBusy(false); }, [pending, review, onBusy]);
  useEffect(() => {
    const clear = () => {
      request.current?.abort(); request.current = null; restore.current = false;
      setPending(false); setReview(null); setChoice(null); setAcknowledged(false); setErrors([]);
    };
    const unregister = workflow.onInvalidation(clear);
    if (!active || locked) clear();
    return () => { clear(); unregister(); };
  }, [identity, active, locked, workflow]);
  useEffect(() => {
    if (review) heading.current?.focus();
    else if (restore.current && !pending) { restore.current = false; loader.current?.focus(); }
  }, [review, pending]);
  useEffect(() => {
    if (!active || locked || !workflow.current()) confirmedRevision.current = null;
    else if (!pending && confirmedRevision.current === identity.selection.research_object_revision) {
      confirmedRevision.current = null; selectedHeading.current?.focus();
    }
  }, [identity, active, locked, pending, workflow]);
  const disabled = !active || locked || pending || !workflow.current();
  const product = steamPurchaseFromInput(input);
  async function run(confirming: boolean, requested: SteamPurchaseProduct | null = null) {
    if (disabled || request.current || confirming && (!choice || !acknowledged)) return;
    const controller = new AbortController(); request.current = controller;
    const current = () => request.current === controller && !controller.signal.aborted && workflow.current();
    setPending(true); setErrors([]);
    try {
      if (confirming && choice) {
        const reply = await workflow.confirmPurchase(identity, choice, controller.signal);
        if (!current()) return;
        setErrors(reply.errors);
        if (reply.data) {
          confirmedRevision.current = reply.data.selection.research_object_revision;
          setReview(null); setChoice(null); setAcknowledged(false); onConfirmed(reply.data);
        }
      } else {
        const reply = await workflow.inspectPurchase(identity, requested, controller.signal);
        if (!current()) return;
        setErrors(reply.errors); setReview(reply.data); setChoice(reply.data?.reviewed ?? null);
        setAcknowledged(false);
      }
    } catch {
      if (current()) setErrors([{ category: "source_unavailable", message: t("failure"), field: null }]);
    } finally { if (current()) { request.current = null; setPending(false); } }
  }
  function choose(product: SteamPurchaseProduct) {
    if (disabled || !review) return;
    setChoice(purchaseReviewChoice(review, product)); setAcknowledged(false);
  }
  return <details className={styles.identityReview}>
    <summary>{t("heading")}</summary>
    <p>{t("intro")}</p>
    {identity.purchase_selection && <section className={styles.candidate} aria-label={t("selected")}>
      <h5 ref={selectedHeading} tabIndex={-1}>{t("selected")}</h5>
      <p><a href={purchaseUrl(identity.purchase_selection.product)} target="_blank" rel="noopener noreferrer">
        {identity.purchase_selection.title}</a></p>
      <p>{t("relation")}</p>
    </section>}
    <Button ref={loader} disabled={disabled || review !== null} onClick={() => void run(false)}>{t("list")}</Button>
    <form className={styles.manual} onSubmit={event => { event.preventDefault(); if (product) void run(false, product); }}>
      <TextField label={t("link")} value={input} disabled={disabled || review !== null} fullWidth
        onChange={event => { setInput(event.target.value); setErrors([]); }} />
      <Button type="submit" disabled={disabled || review !== null || !product}>{t("inspect")}</Button>
    </form>
    {input && !product && <p role="status">{t("invalid")}</p>}
    {review && <section aria-labelledby={prefix + "-review"} className={styles.candidate}>
      <h5 id={prefix + "-review"} ref={heading} tabIndex={-1}>{t("heading")}</h5>
      <p>{purchaseCatalogNote(review.catalog, language)}</p>
      {review.requested_product && !review.reviewed && <p role="status">{t("missing")}</p>}
      {review.catalog.offers.map(offer => <article key={purchaseUrl(offer.product)} className={styles.candidate}>
        <h5><a href={purchaseUrl(offer.product)} target="_blank" rel="noopener noreferrer">{offer.title}</a></h5>
        <p>{purchaseOfferText(offer, language)}</p>
        <Button disabled={disabled || offer.membership === "unverified"}
          aria-pressed={choice?.product.kind === offer.product.kind && choice.product.product_id === offer.product.product_id}
          onClick={() => choose(offer.product)}>{t("choose")}</Button>
      </article>)}
      {choice && <>
        <p>{t("selected")}: {choice.title}</p>
        <p>{t("relation")}</p>
        <label className={reviewStyles.confirmation}><input type="checkbox" checked={acknowledged}
          disabled={disabled} onChange={event => setAcknowledged(event.target.checked)} />{t("acknowledge")}</label>
      </>}
      <div className={styles.actions}>
        <Button disabled={disabled || !choice || !acknowledged} onClick={() => void run(true)}>{t("confirm")}</Button>
        <Button disabled={pending} onClick={() => {
          restore.current = true; setReview(null); setChoice(null); setAcknowledged(false); setErrors([]);
        }}>{t("cancel")}</Button>
      </div>
    </section>}
    {pending && <ActivityStatus compact>{t("pending")}</ActivityStatus>}
    <EnvelopeMessages label={t("messages")} errors={errors} warnings={[]} />
  </details>;
}

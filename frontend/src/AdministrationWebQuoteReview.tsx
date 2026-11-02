import { useEffect, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { useAdministrationAction } from "./useAdministrationAction";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationFacts as Facts, AdministrationMoney as Money } from "./AdministrationValues";
import type { WebAccountingItem } from "./administrationWebAccountingWire";
import { webQuoteEnvelope, type WebQuoteDecision, type WebQuoteProposal, type WebQuoteResult } from "./administrationWebQuoteWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

interface Props { account: AccountSession; denied: () => void; ownerId: string; item: WebAccountingItem; back: () => void }
export function AdministrationWebQuoteReview(props: Props) {
  const { account, denied, item, ownerId, back } = props;
  const target = useMemo(() => ({ owner_user_id: ownerId, operation_id: item.operation_id, receipt_sha256: item.receipt_sha256! }), [ownerId, item]);
  const guard = useMemo(() => webQuoteEnvelope(target, item), [target, item]);
  return <div className={styles.detailSection}>
    <h5><UiText text="Review a recorded source overage" /></h5>
    <p><UiText text="The server compares this posted cost with the currently adopted supplier quote. This does not increase budgets or change the original fee record." /></p>
    <AdministrationReadPanel account={account} denied={denied} operation="administrationWebQuotePrepare"
      body={target} guard={guard} title="Saved overage review">
      {reply => reply.proposal ? <Review {...props} initial={reply.proposal} /> : <p role="status">
        <UiText text="No applicable approved price correction is available. The existing hold remains; no price or budget was changed." />
      </p>}
    </AdministrationReadPanel>
    <Button type="button" onClick={back}><UiText text="Return to source accounting" /></Button>
  </div>;
}
function Review({ account, denied, item, initial }: Props & { initial: WebQuoteProposal }) {
  const administration = useAdministrationEntry();
  const action = useAdministrationAction<WebQuoteResult>(account, denied);
  const sent = useRef(false);
  const [submitted, setSubmitted] = useState(false);
  const [result, setResult] = useState<"unknown" | "refused" | "unconfirmed" | "saved" | null>(initial.reviewed_by ? "saved" : null);
  const resultRegion = useRef<HTMLDivElement>(null);
  useEffect(() => { if (result !== null) resultRegion.current?.focus(); }, [result]);
  const decision: WebQuoteDecision = { owner_user_id: initial.request.owner_user_id, operation_id: initial.request.operation_id,
    receipt_sha256: initial.request.receipt_sha256, proposal_sha256: initial.proposal_sha256 };
  const fresh = administration?.sensitiveFresh === true;
  async function apply() {
    if (sent.current || action.busy || result === "saved") return;
    if (!fresh || !administration?.canUseSensitiveAccess()) { administration?.refreshSensitiveAccess(); return; }
    sent.current = true; setSubmitted(true);
    const reply = await action.run("administrationWebQuoteApply", webQuoteEnvelope(decision, item, decision.proposal_sha256), decision);
    const refused = reply && !reply.ok && reply.failure.status === 409 && reply.failure.code === "recovery_conflict";
    setResult(reply?.ok && reply.data.proposal?.reviewed_by ? "saved" : refused ? "refused" : "unknown");
  }
  async function read() {
    if (action.busy) return;
    const reply = await action.run("administrationWebQuoteStatus", webQuoteEnvelope(decision, item, decision.proposal_sha256), decision);
    setResult(reply?.ok ? reply.data.proposal?.reviewed_by ? "saved" : "unconfirmed" : "unknown");
  }
  return <>
    <Facts rows={[
      ["Operation reference", <code>{item.operation_id}</code>],
      ["Original reserved fees", <Money value={initial.original_reserved_usd_nano} />],
      ["Posted actual fees", <Money value={initial.actual_usd_nano} />],
      ["Adopted per-call risk bound", <Money value={initial.request.replacement_quote.reserve_usd_nano} />]
    ]} />
    <p><UiText text="Confirm only this historical correction. Future requests still require the exact reviewed quote and all existing account, source, allowance and fee protections." /></p>
    {!submitted && result !== "saved" && <Button type="button" disabled={!fresh || action.busy} onClick={() => void apply()}>
      <UiText text="Confirm recorded overage review" />
    </Button>}
    {!fresh && !submitted && result !== "saved" && <p role="status"><UiText text="Confirm your sign-in before reviewing a recorded overage." /></p>}
    {action.busy && <p role="status"><UiText text="Waiting for the saved accounting result…" /></p>}
    <div ref={resultRegion} tabIndex={-1}>
    {result === "unknown" && <p role="alert"><UiText text="The review result is not confirmed. Read its saved audit before taking further action; this review will not be submitted again automatically." /></p>}
    {result === "unconfirmed" && <p role="status"><UiText text="No matching saved review was visible. This does not prove that an in-flight review failed, or that admission is restored." /></p>}
    {result === "refused" && <p role="alert"><UiText text="The review was refused or its approved quote changed. Existing cost protections remain; read the saved result and refresh the records." /></p>}
    {result === "saved" && <p role="status"><UiText text="The historical overage review is saved. Original costs and budgets are unchanged; this review applies only to its exact approved quote." /></p>}
    </div>
    {submitted && result !== "saved" && <Button type="button" disabled={action.busy} onClick={() => void read()}>
      <UiText text="Read saved overage review" />
    </Button>}
  </>;
}

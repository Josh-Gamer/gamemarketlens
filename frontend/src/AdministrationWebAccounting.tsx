import { useEffect, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { useAdministrationAction } from "./useAdministrationAction";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationWebQuoteReview } from "./AdministrationWebQuoteReview";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationTime as Time } from "./AdministrationValues";
import { webAccountingEnvelope, webMoneyEnvelope, webMoneyLabels,
  type WebAccountingItem, type WebMoneyReceipt, type WebMoneyRequest, type WebMoneyResult } from "./administrationWebAccountingWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationWebAccounting({ account, denied, ownerId }: {
  account: AccountSession; denied: () => void; ownerId: string;
}) {
  const entry = useAdministrationEntry()?.entry;
  if (entry?.status !== "ready" || entry.access.web_accounting_enabled !== true) return null;
  return <AccountingPanel key={ownerId} account={account} denied={denied} ownerId={ownerId} />;
}
function AccountingPanel({ account, denied, ownerId }: {
  account: AccountSession; denied: () => void; ownerId: string;
}) {
  const [opened, setOpened] = useState(false);
  const [after, setAfter] = useState<string | null>(null);
  const [selected, setSelected] = useState<WebAccountingItem | null>(null);
  const [revision, setRevision] = useState(0);
  const query = useMemo(() => ({ owner_user_id: ownerId, after_operation_id: after }), [ownerId, after]);
  const guard = useMemo(() => webAccountingEnvelope(query), [query]);
  const entry = useAdministrationEntry()?.entry;
  const canRecover = entry?.status === "ready" && entry.access.capabilities.includes("manual_recovery");
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (opened) heading.current?.focus();
  }, [opened, selected, after, revision]);
  return <section className={styles.detailSection}>
    <h4 ref={heading} tabIndex={-1}><UiText text="Web source fees" /></h4>
    <p><UiText text="This reads saved accounting records only. Supplier credits and actual USD fees are separate; neither is inferred from the other." /></p>
    {!opened ? <Button type="button" onClick={() => setOpened(true)}><UiText text="Read web source fees" /></Button>
      : selected ? selected.quote_review_required
        ? <AdministrationWebQuoteReview account={account} denied={denied} ownerId={ownerId} item={selected}
          back={() => { setSelected(null); setRevision(value => value + 1); }} />
        : <ReceiptPosting account={account} denied={denied} ownerId={ownerId} item={selected}
          back={() => { setSelected(null); setRevision(value => value + 1); }} />
        : <AdministrationReadPanel key={after + ":" + revision} account={account} denied={denied}
          operation="administrationWebAccounting" guard={guard} body={query} title="Saved source accounting">
          {page => <>
            {!page.items.length && <p><UiText text="No saved web source accounting records on this page." /></p>}
            <ul className={styles.list}>{page.items.map(item => <li key={item.operation_id} className={styles.detailSection}>
              <h5><UiText text={item.source === "official_web_search" ? "Web search" : "Web page extraction"} /></h5>
              <p><Time value={item.created_at} /></p>
              <p><UiText text={webMoneyLabels[item.money_status]} /></p>
              <Facts rows={[
                ["Operation reference", <code>{item.operation_id}</code>],
                ["Original reserved fees", <Money value={item.reserved_usd_nano} />],
                ["Held fees", <Money value={item.held_usd_nano} />],
                ["Posted actual fees", <Money value={item.actual_usd_nano} />],
                ["Conservative budget consumption", <Money value={item.assessed_usd_nano} />],
                ["Verified receipt amount", <Money value={item.verified_usd_nano} />],
                ["Supplier credits used", item.actual_credits ?? <UiText text="Unknown — not zero" />],
                ["Supplier credits still reserved", item.held_credits]
              ]} />
              {item.budget_assessed_at !== null && <details>
                <summary><UiText text="Budget accounting basis" /></summary>
                <Facts rows={[
                  ["Original assessed reserve", <Money value={item.original_assessed_usd_nano} />],
                  ["Assessment recorded", <Time value={item.budget_assessed_at} />]
                ]} />
                <p><UiText text="Matched supplier logs confirmed usage within the approved bound. The full original reserve counts toward account and shared budgets; it is not an actual invoice amount." /></p>
                {item.actual_usd_nano === null
                  ? <p><UiText text="This amount no longer holds an active unknown-risk reservation. An attributable USD receipt is still required for actual-cost reconciliation; automatic completion is not promised." /></p>
                  : <p><UiText text="The posted actual amount replaced the conservative budget consumption. The original assessment remains in the audit history and is not charged twice." /></p>}
              </details>}
              {item.money_status === "released" && <p><UiText text="This request was not dispatched. Its unused reservation was released; no supplier charge is asserted." /></p>}
              {item.quote_review_required && <p><UiText text="The verified cost exceeded its original quote. The admission hold remains until the recorded overage is reviewed." /></p>}
              {canRecover && item.money_status === "posting_pending" && <Button type="button" onClick={() => setSelected(item)}>
                <UiText text="Review saved receipt" />
              </Button>}
              {canRecover && item.quote_review_required && <Button type="button" onClick={() => setSelected(item)}>
                <UiText text="Review recorded overage" />
              </Button>}
            </li>)}</ul>
            <div className={styles.pagination}>
              {after && <Button type="button" onClick={() => setAfter(null)}><UiText text="Back to first page" /></Button>}
              {page.next_operation_id && <Button type="button" onClick={() => setAfter(page.next_operation_id)}><UiText text="Next source records" /></Button>}
            </div>
          </>}
        </AdministrationReadPanel>}
  </section>;
}
function ReceiptPosting({ account, denied, ownerId, item, back }: {
  account: AccountSession; denied: () => void; ownerId: string; item: WebAccountingItem; back: () => void;
}) {
  const administration = useAdministrationEntry();
  const action = useAdministrationAction<WebMoneyResult>(account, denied);
  const submitted = useRef(false);
  const [request, setRequest] = useState<WebMoneyRequest | null>(null);
  const [result, setResult] = useState<"unknown" | "refused" | "absent" | WebMoneyReceipt | null>(null);
  const resultRegion = useRef<HTMLDivElement>(null);
  useEffect(() => { if (result !== null) resultRegion.current?.focus(); }, [result]);
  const fresh = administration?.sensitiveFresh === true;
  async function post() {
    if (submitted.current || action.busy || !item.receipt_sha256) return;
    if (!fresh || !administration?.canUseSensitiveAccess()) { administration?.refreshSensitiveAccess(); return; }
    submitted.current = true;
    const packet = { request_id: crypto.randomUUID(), owner_user_id: ownerId,
      operation_id: item.operation_id, receipt_sha256: item.receipt_sha256 };
    setRequest(packet);
    const reply = await action.run("administrationWebMoneyRecover", webMoneyEnvelope(packet, item), packet);
    const refused = reply && !reply.ok && reply.failure.status === 409 && reply.failure.code === "recovery_conflict";
    setResult(reply?.ok && reply.data.receipt ? reply.data.receipt : refused ? "refused" : "unknown");
  }
  async function read() {
    if (!request || action.busy) return;
    const reply = await action.run("administrationWebMoneyStatus", webMoneyEnvelope(request, item), request);
    setResult(reply?.ok ? reply.data.receipt ?? "absent" : "unknown");
  }
  const saved = result !== null && typeof result === "object";
  return <div className={styles.detailSection}>
    <h5><UiText text="Post a saved, verified receipt" /></h5>
    <Facts rows={[
      ["Operation reference", <code>{item.operation_id}</code>],
      ["Verified receipt amount", <Money value={item.verified_usd_nano} />],
      ["Original reserved fees", <Money value={item.reserved_usd_nano} />]
    ]} />
    <p><UiText text="Only this stored receipt will be posted with an audit record. No new supplier request, report, model call or budget increase is made." /></p>
    {!request && <Button type="button" disabled={!fresh || action.busy} onClick={() => void post()}>
      <UiText text="Post saved receipt" />
    </Button>}
    {!request && !fresh && <p role="status"><UiText text="Confirm your sign-in before posting a saved receipt." /></p>}
    {action.busy && <p role="status"><UiText text="Waiting for the saved accounting result…" /></p>}
    <div ref={resultRegion} tabIndex={-1}>
    {result === "unknown" && <p role="alert"><UiText text="The accounting result is not confirmed. Read this request's saved result before taking further action; it will not be submitted again automatically." /></p>}
    {result === "refused" && <p role="alert"><UiText text="Receipt posting was refused. Existing cost and reservation protections remain. Read the saved result and refresh the records." /></p>}
    {result === "absent" && <p role="status"><UiText text="No saved audit result was visible at this read. This does not prove that an in-flight request failed. Read again or refresh the accounting records; do not assume the cost is zero." /></p>}
    {saved && <div role="status"><p><UiText text="The verified receipt is posted and its audit record is saved." /></p>
      <p><Money value={result.actual_usd_nano} /> · <Time value={result.posted_at} /></p>
    </div>}
    </div>
    {request && <p><UiText text="Recovery request reference" />: <code>{request.request_id}</code></p>}
    {request && !saved && <Button type="button" disabled={action.busy} onClick={() => void read()}><UiText text="Read saved posting result" /></Button>}
    <Button type="button" disabled={action.busy} onClick={back}><UiText text="Return to source accounting" /></Button>
  </div>;
}

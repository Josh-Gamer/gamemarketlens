import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationTime as Time } from "./AdministrationValues";
import { riskReviewEnvelope, type RiskReviewReceipt, type RiskReviewStatus } from "./administrationRiskReviewWire";
import { useAdministrationAction } from "./useAdministrationAction";
import { useAdministrationRead } from "./useAdministrationRead";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";

const latestReview = riskReviewEnvelope();
const reviewMessages = {
  unknown: "The last change has not been confirmed. Read the saved result before continuing.",
  refused: "The manual check was refused. Read its status before leaving this view.",
  missing: "No saved receipt is visible yet. Check again before starting another verification.",
  read_failed: "The saved verification could not be read. Try reading it again.",
};

export function AdministrationRiskReview({ account, denied, refreshInventory }: {
  account: AccountSession; denied: () => void; refreshInventory: () => void;
}) {
  const admin = useAdministrationEntry();
  const latest = useAdministrationRead(account, denied, "administrationRiskReviewStatus", latestReview, {});
  const action = useAdministrationAction<RiskReviewStatus>(account, denied);
  const [receipt, setReceipt] = useState<RiskReviewReceipt | null>(null);
  const [pending, setPending] = useState<{ request_id: string; page: number;
    status: "unknown" | "refused" | "missing" | "read_failed" } | null>(null);
  const executing = useRef(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const saved = receipt ?? (latest.view.status === "ready" ? latest.view.data.receipt : null);
  const fresh = admin?.sensitiveFresh === true;

  async function verify() {
    if (executing.current || (pending && pending.status !== "missing") || latest.view.status !== "ready") return;
    if (!fresh || !admin?.canUseSensitiveAccess()) { admin?.refreshSensitiveAccess(); return; }
    executing.current = true;
    const continuing = saved?.state === "continue";
    const requestId = pending?.request_id ?? (continuing ? saved.request_id : crypto.randomUUID());
    let page = pending?.page ?? (continuing ? saved.page + 1 : 1);
    setPending(null);
    try {
      // Each acknowledged page advances a server-owned cursor. Leaving the page,
      // losing an acknowledgement or losing recent authentication stops submission.
      while (mounted.current && admin.canUseSensitiveAccess()) {
        const reply = await action.run("administrationRiskReview", riskReviewEnvelope(requestId, page),
          { request_id: requestId, page });
        if (!mounted.current) return;
        if (!reply?.ok || !reply.data.receipt) {
          const refused = reply && !reply.ok && reply.failure.status === 409 && reply.failure.code === "recovery_conflict";
          setPending({ request_id: requestId, page, status: refused ? "refused" : "unknown" });
          break;
        }
        const current = reply.data.receipt;
        setReceipt(current);
        if (current.state !== "continue") break;
        page = current.page + 1;
      }
    } finally {
      executing.current = false;
      if (mounted.current) refreshInventory();
    }
  }

  async function readSaved() {
    if (!pending || executing.current) return;
    executing.current = true;
    try {
      const reply = await action.run("administrationRiskReviewStatus", riskReviewEnvelope(pending.request_id),
        { request_id: pending.request_id });
      if (!mounted.current) return;
      if (!reply?.ok || !reply.data.receipt) {
        setPending({ ...pending, status: reply?.ok ? "missing" : "read_failed" });
        return;
      }
      setReceipt(reply.data.receipt);
      setPending(null);
      refreshInventory();
    } finally {
      executing.current = false;
    }
  }

  if (latest.view.status === "failed") return <AdministrationReadFailure failure={latest.view.failure} retry={latest.retry} />;
  return <div>
    <h2><UiText text="Reservation verification" /></h2>
    <p><UiText text="Verification checks the saved evidence. Eligible source reservations count toward the budget at their original amount. Actual charges require a matching invoice. Items without enough evidence stay reserved." /></p>
    {saved && <div aria-live="polite">
      <p><UiText text={saved.state === "ledger_conflict"
        ? "Verification stopped because the reservation totals disagree."
        : saved.state === "continue" ? "Verification has a saved checkpoint." : "Reservation verification finished."} /></p>
      <Facts rows={[
        ["Last verification", <Time value={saved.observed_at} />],
        ["Items checked", saved.reviewed], ["Reservations released", saved.posted],
        ["Amount released by this verification", <Money value={saved.released} />],
        [saved.evaluation_assessed === undefined ? "Remaining reservations" : "Risk items", saved.remaining],
        ["Still held", <Money value={saved.held} />],
        ...(saved.evaluation_assessed === undefined ? [] : [
          ["Assessed experiment risk", <Money value={saved.evaluation_assessed} />] as const,
        ]),
        ["Available shared risk", <Money value={saved.available} />],
        ...(saved.exceptions ? [["Items requiring financial review", saved.exceptions] as const] : []),
      ]} />
    </div>}
    {pending ? <div role="status">
      <p><UiText text={reviewMessages[pending.status]} /></p>
      <Button type="button" disabled={action.busy} onClick={readSaved}><UiText text="Read saved verification" /></Button>
      {pending.status === "missing" && <Button type="button" disabled={!fresh || action.busy} onClick={verify}>
        <UiText text="Retry this verification with the same reference" />
      </Button>}
    </div> : <Button type="button" disabled={!fresh || action.busy || latest.view.status !== "ready"} onClick={verify}>
      <UiText text={saved?.state === "continue" ? "Continue reservation verification" : "Verify and release eligible reservations"} />
    </Button>}
  </div>;
}

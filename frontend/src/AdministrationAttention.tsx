import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { acknowledgementEnvelope, attentionEnvelope } from "./administrationAttentionWire";
import { administrationRequest } from "./administrationRequests";
import { useAdministrationRead } from "./useAdministrationRead";
import type { BffFailure } from "./bffTransport";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationFacts as Facts, AdministrationTime as Time } from "./AdministrationValues";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationAttention({ account, denied, incidentId, ownerId, onAcknowledged }: {
  account: AccountSession; denied: () => void; incidentId: string; ownerId: string;
  onAcknowledged: (incidentId: string, revision: number) => void;
}) {
  const id = useId();
  const entry = useAdministrationEntry();
  const guard = useMemo(() => attentionEnvelope(incidentId, ownerId), [incidentId, ownerId]);
  const { view, retry } = useAdministrationRead(account, denied, "administrationAttention", guard, { incident_id: incidentId });
  const [action, setAction] = useState<"idle" | "pending" | "done" | BffFailure>("idle");
  const pending = useRef<AbortController | null>(null);
  const intent = useRef<{ incident_id: string; revision: number; attention_mask: number; request_id: string } | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  async function acknowledge() {
    if (pending.current || view.status !== "ready" || !view.data.unread) return;
    const value = view.data;
    if (intent.current?.revision !== value.revision || intent.current.attention_mask !== value.attention_mask)
      intent.current = { incident_id: incidentId, revision: value.revision, attention_mask: value.attention_mask, request_id: crypto.randomUUID() };
    const abort = new AbortController();
    pending.current = abort; setAction("pending");
    try {
      const reply = await administrationRequest(account, "administrationAcknowledge",
        acknowledgementEnvelope(incidentId, value.revision, value.attention_mask),
        { signal: abort.signal, forbidden: denied, body: intent.current });
      if (abort.signal.aborted) return;
      setAction(reply.ok ? "done" : reply.failure);
      if (reply.ok) {
        onAcknowledged(incidentId, reply.data.acknowledged_revision);
        retry(); entry?.refreshSummary();
      }
    } catch (error) {
      if (!abort.signal.aborted && !(error instanceof DOMException && error.name === "AbortError"))
        setAction({ code: "response_unavailable", status: null, outcomeUncertain: true });
    } finally { if (pending.current === abort) pending.current = null; }
  }
  return <section className={styles.detailSection} aria-labelledby={id}>
    <div className={styles.toolbar}>
      <h4 id={id}><UiText text="Attention and read status" /></h4>
      <Button type="button" disabled={view.status === "loading" || action === "pending"} onClick={() => { setAction("idle"); retry(); }}>
        <UiText text="Refresh status" />
      </Button>
    </div>
    <p><UiText text="Marking an incident as read does not restore an account or resolve its fees." /></p>
    {view.status === "loading" ? <p role="status"><UiText text="Reading management status…" /></p> :
      view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={retry} /> : <>
        <Facts rows={[
          ["Observed at", <Time value={view.data.observed_at} />],
          ["Cost basis", <UiText text={view.data.cost_state === "no_pending_cost" ? "No pending cost in the current records" :
            view.data.cost_state === "records_missing" ? "Cost records missing; uncertainty retained" : "Pending cost retained"} />],
          ["Pending since", <Time value={view.data.pending_since} />],
          ["Recent incidents for this account", view.data.recent_incidents],
          ["Read status", <UiText text={view.data.unread ? "Unread" : "Read"} />]
        ]} />
        {(view.data.attention_mask & 1) !== 0 && <p><UiText text="Cost uncertainty has persisted for at least 24 hours." /></p>}
        {(view.data.attention_mask & 2) !== 0 && <p><UiText text="This account has repeated recent incidents." /></p>}
        {view.data.unread && <Button type="button" disabled={action !== "idle"} onClick={() => void acknowledge()}>
          <UiText text={action === "pending" ? "Saving read status…" : "Mark observed updates as read"} />
        </Button>}
      </>}
    {action === "done" && <p role="status"><UiText text="Read status saved. Fees and account admission are unchanged." /></p>}
    {typeof action === "object" && <p role="alert"><UiText text={action.outcomeUncertain ?
      "The read marker may have been saved. Refresh status before deciding whether to submit it again." :
      "The read marker was not confirmed. Refresh status before trying again."} /></p>}
  </section>;
}

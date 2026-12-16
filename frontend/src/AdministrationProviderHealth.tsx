import { useState } from "react";
import type { AccountSession } from "./accountSession";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationFacts as Facts, AdministrationTime as Time } from "./AdministrationValues";
import { providerEnvelope } from "./administrationProviderWire";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationProviderHealth({ account, denied }: { account: AccountSession; denied: () => void }) {
  const [expanded, setExpanded] = useState(false);
  return <details className={styles.detailSection} onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary><UiText text="Twitch and IGDB activity" /></summary>
    {expanded && <AdministrationReadPanel account={account} denied={denied} operation="administrationProviderHealth"
      guard={providerEnvelope} body={{}} heading="h2" title="Recorded provider activity">
      {({ observed_at, scheduled, discovery, study, reviewed, disposition }) => <>
        <p className={styles.notice}><UiText text="Application capacity is unknown. These records cover discovery and experiments only. Refresh reads stored data." /></p>
        <Facts rows={[
          ["Snapshot time", <Time value={observed_at} />],
          ["Running or queued source tasks", scheduled],
          ["Open reviewed operations", reviewed.open],
          ["Unconfirmed revocations", reviewed.unreconciled],
          ["Unresolved experiment permits", study.missing_or_failed_cleanup],
        ]} />
        <h3><UiText text="Discovery permits" /></h3>
        <Facts rows={[
          ["Permits recorded", discovery.permits], ["Token requests", discovery.issue],
          ["Token checks", discovery.validate], ["Game queries", discovery.business],
          ["Revocation attempts", discovery.cleanup], ["Results missing", discovery.unobserved],
          ["Last permit", <Time value={discovery.last_permit} />],
        ]} />
        <h3><UiText text="Reviewed operations" /></h3>
        <p><UiText text="These operations overlap with discovery. Count each permit once. A cleanup attempt or local deletion does not confirm revocation." /></p>
        <Facts rows={[
          ["Registered operations", reviewed.orders], ["Withdrawn operations", reviewed.withdrawn],
          ["Unknown outcomes", reviewed.unknown], ["Confirmed revocations", reviewed.cleanup_confirmed],
          ["Local copies destroyed", reviewed.destroyed], ["Last event", <Time value={reviewed.latest} />],
          ["Experiment permits", study.permits], ["Last experiment permit", <Time value={study.last_permit} />],
        ]} />
        {disposition && <>
          <h3><UiText text="Internal risk reviews" /></h3>
          <p><UiText text="The 60-day review lifts the extra restriction for that incident. The 90-day milestone ends its internal reservation. Neither changes the original records, confirms token expiry or establishes spare capacity." /></p>
          {disposition.length === 0 && <p><UiText text="No internal review records were returned." /></p>}
          {disposition.map(item => <div key={item.kind}>
            <h4><UiText text={item.kind === "discovery" ? "Discovery cleanup unconfirmed" : "Study token issuance unknown"} /></h4>
            <Facts rows={[
              ["Internal review stage", <UiText text={item.phase === "pending" ? "Awaiting 60-day review" :
                item.phase === "reviewed" ? "60-day review complete" : "90-day internal reservation ended"} />],
              ["Original audit time", <Time value={item.started} />],
              ["Extra restriction from this incident", <UiText text={item.entries === 0 ? "Yes" : "No"} />],
              ["Individual risk reservations", item.entries < 2 ? 1 : 0],
              ["Milestones recorded", item.entries],
              ["Last milestone recorded", <Time value={item.changed} />],
              ["Next milestone due", item.next_at === null ? <UiText text="No further milestone" /> : <Time value={item.next_at} />],
              ["Internal authorization withdrawn", <UiText text={item.revoked ? "Yes" : "No"} />],
              ["Safety check blocks processing", <UiText text={item.held ? "Yes" : "No"} />],
            ]} />
          </div>)}
        </>}
      </>}
    </AdministrationReadPanel>}
  </details>;
}

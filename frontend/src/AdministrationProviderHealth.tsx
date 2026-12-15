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
      {({ observed_at, scheduled, discovery, study, reviewed }) => <>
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
      </>}
    </AdministrationReadPanel>}
  </details>;
}

import { useState } from "react";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import type { GameIdentityMatch, ProviderIdentityRecord } from "./gameIdentityMatches";
import { discoverSteamCandidates, type SteamDiscovery } from "./steamCandidates";
import styles from "./SteamCandidates.module.css";

export function SteamCandidates({ records, match, disabled, confirmable = true, onConfirm }: {
  records: readonly ProviderIdentityRecord[]; match: GameIdentityMatch;
  disabled: boolean; confirmable?: boolean; onConfirm: (appId: number, title: string) => void;
}) {
  const [discovery, setDiscovery] = useState<SteamDiscovery | null>(null);
  const [confirmed, setConfirmed] = useState<number | null>(null);
  return <Card component="section" className={styles.panel} aria-label="Steam candidates">
    <h3>Steam candidates</h3>
    <p>Find Steam links in the selected IGDB / Wikidata records. At most 10 records,
      24 external IDs each; 0 additional source requests and 0 model calls.
      Generate never performs this discovery.</p>
    <Button disabled={disabled} onClick={() => {
      setDiscovery(discoverSteamCandidates(records, match)); setConfirmed(null);
    }}>Find Steam candidates</Button>
    {discovery && <>
      <p role="status">{discovery.candidates.length === 0 ? "No grounded Steam candidate found. Use the manual AppID or Steam store-link entry below." :
        discovery.reliableUnique ? "One reliable external-ID candidate." : "Review the candidate evidence before confirming."}</p>
      {discovery.issues.length > 0 && <ul aria-label="Identity limitations">
        {discovery.issues.map(issue => <li key={issue}>{issue}</li>)}
      </ul>}
      {discovery.candidates.map(candidate => <article key={candidate.appId} className={styles.candidate}>
        <h4>{candidate.title}</h4>
        <p>Steam AppID: {candidate.appId} · <a href={candidate.storeUrl} target="_blank" rel="noreferrer">Open exact Steam store page</a></p>
        {candidate.sources.map(({ record, url, basis }) => <div key={record.record_id}>
          <p><a href={url} target="_blank" rel="noreferrer">{record.provider.toUpperCase()} source: {record.display_title}</a> · {basis}</p>
          <dl>
            <div><dt>Game / edition type</dt><dd>{record.entity_class ?? "Unknown"}</dd></div>
            <div><dt>Platform</dt><dd>{record.platforms.join(", ") || "Unknown"}</dd></div>
            <div><dt>Release year / state</dt><dd>{record.first_release_year ?? "Unknown"} / {record.entity_status ?? "Unknown"}</dd></div>
            <div><dt>Publisher</dt><dd>{record.publishers.join(", ") || "Unknown"}</dd></div>
            <div><dt>Version / parent</dt><dd>{record.provider_relation_context.version_title ??
              record.provider_relation_context.version_parent?.name ??
              record.provider_relation_context.parent_game?.name ?? "Unknown"}</dd></div>
          </dl>
        </div>)}
        <Button disabled={disabled || !confirmable || discovery.blocked || confirmed === candidate.appId}
          onClick={() => { onConfirm(candidate.appId, candidate.title); setConfirmed(candidate.appId); }}>
          {confirmed === candidate.appId ? "Steam candidate confirmed" : "Confirm Steam candidate " + candidate.appId}
        </Button>
      </article>)}
      {discovery.blocked && <p role="alert">Resolve the conflicting game selection before attaching a Steam candidate.</p>}
    </>}
  </Card>;
}

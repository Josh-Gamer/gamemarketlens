import { useState } from "react";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import type { GameIdentityMatch, ProviderIdentityRecord } from "./gameIdentityMatches";
import { discoverSteamCandidates, type SteamDiscovery } from "./steamCandidates";
import styles from "./SteamCandidates.module.css";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

export function SteamCandidates({ records, match, disabled, confirmable = true, onConfirm }: {
  records: readonly ProviderIdentityRecord[]; match: GameIdentityMatch;
  disabled: boolean; confirmable?: boolean; onConfirm: (appId: number, title: string) => void;
}) {
  const [discovery, setDiscovery] = useState<SteamDiscovery | null>(null);
  const [confirmed, setConfirmed] = useState<number | null>(null);
  return <UiElement as={Card} textProps={["aria-label"]} component="section" className={styles.panel} aria-label="Steam candidates">
    <h3><UiText text={"Steam candidates"} /></h3>
    <p><UiText text={"Find Steam links in the selected IGDB / Wikidata records. At most 10 records, 24 external IDs each; 0 additional source requests and 0 model calls. Generate never performs this discovery."} /></p>
    <Button disabled={disabled} onClick={() => {
      setDiscovery(discoverSteamCandidates(records, match)); setConfirmed(null);
    }}><UiText text={"Find Steam candidates"} /></Button>
    {discovery && <>
      <p role="status">{discovery.candidates.length === 0 ? <UiText text={"No grounded Steam candidate found. Use the manual AppID or Steam store-link entry below."} /> : discovery.reliableUnique ? <UiText text={"One reliable external-ID candidate."} /> : <UiText text={"Review the candidate evidence before confirming."} />}</p>
      {discovery.issues.length > 0 && <UiElement as={"ul"} textProps={["aria-label"]} aria-label="Identity limitations">
        {discovery.issues.map(issue => <li key={issue}><UiText text={issue} /></li>)}
      </UiElement>}
      {discovery.candidates.map(candidate => <article key={candidate.appId} className={styles.candidate}>
        <h4>{candidate.title}</h4>
        <p><UiText text={"Steam AppID: "} />{candidate.appId} · <a href={candidate.storeUrl} target="_blank" rel="noreferrer"><UiText text={"Open exact Steam store page"} /></a></p>
        {candidate.sources.map(({ record, url, basis }) => <div key={record.record_id}>
          <p><a href={url} target="_blank" rel="noreferrer">{record.provider.toUpperCase()}<UiText text={" source: "} />{record.display_title}</a> · <UiText text={basis} /></p>
          <dl>
            <div><dt><UiText text={"Game / edition type"} /></dt><dd>{record.entity_class ?? <UiText text={"Unknown"} />}</dd></div>
            <div><dt><UiText text={"Platform"} /></dt><dd>{record.platforms.join(", ") || <UiText text={"Unknown"} />}</dd></div>
            <div><dt><UiText text={"Release year / state"} /></dt><dd>{record.first_release_year ?? <UiText text={"Unknown"} />} / {record.entity_status ?? <UiText text={"Unknown"} />}</dd></div>
            <div><dt><UiText text={"Publisher"} /></dt><dd>{record.publishers.join(", ") || <UiText text={"Unknown"} />}</dd></div>
            <div><dt><UiText text={"Version / parent"} /></dt><dd>{record.provider_relation_context.version_title ??
              record.provider_relation_context.version_parent?.name ??
              record.provider_relation_context.parent_game?.name ?? <UiText text={"Unknown"} />}</dd></div>
          </dl>
        </div>)}
        <Button disabled={disabled || !confirmable || discovery.blocked || confirmed === candidate.appId}
          onClick={() => { onConfirm(candidate.appId, candidate.title); setConfirmed(candidate.appId); }}>
          {confirmed === candidate.appId ? <UiText text={"Steam candidate confirmed"} /> : <UiText text={"Confirm Steam candidate {id}"} values={{ id: candidate.appId }} />}
        </Button>
      </article>)}
      {discovery.blocked && <p role="alert"><UiText text={"Resolve the conflicting game selection before attaching a Steam candidate."} /></p>}
    </>}
  </UiElement>;
}

import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import {
  CapabilityRows,
  OriginalProviderRecord,
  ProviderStatusRows,
  capabilityLabel,
  readableCode
} from "./GameMatchTechnicalPreviewWorkspace";
import type { GameResearchDiagnosticsSnapshot } from "./gameResearchDiagnostics";
import type { GameIdentityMatch, GameIdentityMatchResolveData } from "./gameIdentityMatches";
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import cardStyles from "./styles/shared/card.module.css";

export function GameIdentityDiagnostics({
  active,
  snapshot
}: {
  active: boolean;
  snapshot: GameResearchDiagnosticsSnapshot | null;
}) {
  const result = snapshot?.result ?? null;
  return <section aria-labelledby="game-identity-diagnostics-heading" className={styles.workspace} hidden={!active}>
    <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p">Read-only ordinary-route state</Typography>
      <Typography component="h2" id="game-identity-diagnostics-heading" tabIndex={-1} variant="h2">Game identity diagnostics</Typography>
      <Typography component="p">This surface sends no search or report request and cannot select, generate, clear, or replace the ordinary Research a game state.</Typography>
    </Card>
    {!snapshot || (!snapshot.result && !snapshot.selected) ? <Card className={cardStyles.panel} component="section">
      <Typography component="p">No ordinary diagnostic state exists. Return to Research a game and run an explicit search.</Typography>
    </Card> : <>
      <Card className={cardStyles.panel} component="section">
        <Typography component="h3" variant="h3">Ordinary aggregate request</Typography>
        <dl className={styles.detailList}>
          <div><dt>Game name</dt><dd>{snapshot.request.gameName || "Empty"}</dd></div>
          <div><dt>Language</dt><dd>{snapshot.request.language}</dd></div>
          <div><dt>Platform hint</dt><dd>{snapshot.request.platform || "None"}</dd></div>
          <div><dt>Region hint</dt><dd>{snapshot.request.region || "None"}</dd></div>
          <div><dt>Release or edition hint</dt><dd>{snapshot.request.releaseOrEdition || "None"}</dd></div>
          <div><dt>Profile dispatch family</dt><dd>{snapshot.profileDispatchFamily ? readableCode(snapshot.profileDispatchFamily) : "None"}</dd></div>
          <div><dt>Steam eligible</dt><dd>{capabilityLabel(snapshot.steamEligible)}</dd></div>
        </dl>
      </Card>
      {result ? <>
        <ProviderStatusRows statuses={result.provider_statuses} />
        <section aria-labelledby="diagnostic-matches-heading" className={styles.results}>
          <Typography component="h3" id="diagnostic-matches-heading" variant="h3">Unified matches</Typography>
          <div className={styles.matchList}>{result.matches.map((match) => <DiagnosticMatchCard data={result} key={match.match_id} match={match} />)}</div>
        </section>
      </> : null}
      {snapshot.selected ? <Card className={cardStyles.panel} component="section">
        <Typography component="h3" variant="h3">Current selected identity</Typography>
        <dl className={styles.detailList}>
          <div><dt>Title</dt><dd>{snapshot.selected.displayTitle}</dd></div>
          <div><dt>Match ID</dt><dd><code>{snapshot.selected.selectedMatchId}</code></dd></div>
          <div><dt>Aggregation revision</dt><dd><code>{snapshot.selected.aggregationRevision}</code></dd></div>
          <div><dt>Selection revision</dt><dd>{snapshot.selected.selectionRevision}</dd></div>
        </dl>
      </Card> : null}
    </>}
  </section>;
}

function DiagnosticMatchCard({ data, match }: { data: GameIdentityMatchResolveData; match: GameIdentityMatch }) {
  const records = match.member_record_ids.map((recordId) =>
    data.provider_records.find((record) => record.record_id === recordId)!);
  return <Card className={[cardStyles.panel, styles.matchCard].join(" ")} component="article">
    <Typography component="h4" variant="h4">{match.display_title}</Typography>
    <ul className={styles.reasonList}>
      {match.match_explanations.map((value) => <li key={value}>{value}</li>)}
      {match.ambiguity_notes.map((value) => <li key={value}>{value}</li>)}
      {match.relation_notes.map((value) => <li key={value}>{value}</li>)}
    </ul>
    <CapabilityRows match={match} />
    <details className={styles.originalRecords}>
      <summary>Original provider records retained ({records.length})</summary>
      <div className={styles.recordGrid}>{records.map((record) => <OriginalProviderRecord key={record.record_id} record={record} />)}</div>
    </details>
  </Card>;
}

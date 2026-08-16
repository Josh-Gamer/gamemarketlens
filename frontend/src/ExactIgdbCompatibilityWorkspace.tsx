import { type FormEvent, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import { isAbortError, resolveGameIdentity, runIgdbGameProfileResearchReport } from "./api";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import type {
  SelectedIgdbAutomaticResearchReportRunData
} from "./automaticResearchReport";
import { EnvelopeMessages } from "./EnvelopeMessages";
import {
  validateGameIdentityInput,
  type GameIdentityCandidate,
  type GameIdentityResolveData
} from "./gameIdentity";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import type { ApiEnvelope } from "./types";

export function ExactIgdbCompatibilityWorkspace({ active }: { active: boolean }) {
  const [igdbId, setIgdbId] = useState("");
  const [error, setError] = useState("");
  const [candidateEnvelope, setCandidateEnvelope] =
    useState<ApiEnvelope<GameIdentityResolveData> | null>(null);
  const [selected, setSelected] = useState<GameIdentityCandidate | null>(null);
  const [result, setResult] = useState<SelectedIgdbAutomaticResearchReportRunData | null>(null);
  const [resultEnvelope, setResultEnvelope] =
    useState<ApiEnvelope<SelectedIgdbAutomaticResearchReportRunData> | null>(null);
  const [pending, setPending] = useState(false);
  const [activeTab, setActiveTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const requestRevision = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const selectionRevision = useRef(0);

  useEffect(() => () => {
    requestRevision.current += 1;
    controller.current?.abort();
  }, []);

  function invalidate(): void {
    requestRevision.current += 1;
    controller.current?.abort();
    setCandidateEnvelope(null);
    setSelected(null);
    setResult(null);
    setResultEnvelope(null);
    setPending(false);
    setInspectedClaimId(null);
  }

  async function resolveExact(event: FormEvent): Promise<void> {
    event.preventDefault();
    const validation = validateGameIdentityInput("igdb_id", {
      gameName: "", igdbId, platform: "", region: "", language: "", releaseOrEdition: ""
    });
    if (validation.request?.mode !== "igdb_id") {
      setError(validation.errors.igdbId ?? "Enter a valid exact IGDB ID.");
      return;
    }
    invalidate();
    const nextController = new AbortController();
    controller.current = nextController;
    const revision = ++requestRevision.current;
    setPending(true);
    try {
      const envelope = await resolveGameIdentity(validation.request, nextController.signal);
      if (revision !== requestRevision.current || nextController.signal.aborted) return;
      setCandidateEnvelope(envelope);
      setPending(false);
    } catch (caught) {
      if (!isAbortError(caught) && revision === requestRevision.current) setPending(false);
    }
  }

  async function generate(): Promise<void> {
    if (!selected || pending) return;
    const nextController = new AbortController();
    controller.current = nextController;
    const revision = ++requestRevision.current;
    setPending(true);
    setResultEnvelope(null);
    try {
      const envelope = await runIgdbGameProfileResearchReport({
        provider: "igdb",
        sourceGameId: selected.source_game_id,
        title: selected.canonical_title,
        selectionRevision: selectionRevision.current
      }, nextController.signal);
      if (revision !== requestRevision.current || nextController.signal.aborted) return;
      setResultEnvelope(envelope);
      if (envelope.data) setResult(envelope.data);
      setPending(false);
    } catch (caught) {
      if (!isAbortError(caught) && revision === requestRevision.current) setPending(false);
    }
  }

  const candidate = candidateEnvelope?.data?.candidates[0] ?? null;
  return <section aria-labelledby="exact-igdb-compatibility-heading" className={styles.workspace} hidden={!active}>
    <Card className={cardStyles.panel} component="section">
      <Typography component="h2" id="exact-igdb-compatibility-heading" tabIndex={-1} variant="h2">Exact-ID IGDB compatibility</Typography>
      <Typography component="p">This isolated provider-specific tool calls only the existing exact-ID IGDB resolver and optional G4 profile report. It does not read or change ordinary selection, Steam binding, diagnostics, or Manual research.</Typography>
      <form className={styles.form} onSubmit={(event) => void resolveExact(event)}>
        <label htmlFor="exact-igdb-id">Exact IGDB ID</label>
        <input id="exact-igdb-id" inputMode="numeric" onChange={(event) => { invalidate(); setError(""); setIgdbId(event.target.value); }} value={igdbId} />
        {error ? <p role="alert">{error}</p> : null}
        <Button className={buttonStyles.primary} disabled={pending} type="submit" variant="contained">Resolve exact IGDB ID</Button>
      </form>
      <EnvelopeMessages errors={candidateEnvelope?.errors ?? []} label="Exact IGDB resolve messages" warnings={candidateEnvelope?.warnings ?? []} />
      {candidate ? <Card className={cardStyles.compact} component="article">
        <Typography component="h3" variant="h3">{candidate.canonical_title}</Typography>
        <Typography component="p">IGDB ID {candidate.source_game_id}</Typography>
        {!selected ? <Button onClick={() => { selectionRevision.current += 1; setSelected(candidate); }} type="button">Select for this compatibility tool</Button> : <Button className={buttonStyles.primary} disabled={pending} onClick={() => void generate()} type="button" variant="contained">Generate profile report</Button>}
      </Card> : null}
      <EnvelopeMessages errors={resultEnvelope?.errors ?? []} label="Exact IGDB report messages" warnings={resultEnvelope?.warnings ?? []} />
    </Card>
    {result ? <AutomaticResearchReportResult activeTab={activeTab} data={result} idPrefix="exact-igdb-compatibility-report" inspectedClaimId={inspectedClaimId} onCloseInspector={() => setInspectedClaimId(null)} onInspect={(claimId) => setInspectedClaimId(claimId)} onTabChange={(tab) => { setInspectedClaimId(null); setActiveTab(tab); }} /> : null}
  </section>;
}

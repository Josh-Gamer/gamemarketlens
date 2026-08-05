import { useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import {
  isAbortError,
  listResearchReportExamples,
  runIgdbGameProfileResearchReport,
  runResearchReportExample
} from "./api";
import {
  type AutomaticReportResultData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject
} from "./automaticResearchReport";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { StatusChip } from "./components/StatusChip";
import styles from "./AutomaticResearchReportWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type { ApiEnvelope } from "./types";

type CatalogueStatus = "idle" | "loading" | "ready" | "failed";
type RunStatus = "idle" | "running" | "completed" | "failed";
export type AutomaticResearchReportSurface = "combined" | "examples" | "hidden" | "selected";

function canReceiveNavigationFocus(target: HTMLElement | null): target is HTMLElement {
  if (!target?.isConnected || target.closest("[hidden]")) return false;
  return !(target instanceof HTMLButtonElement) || !target.disabled;
}

export function AutomaticResearchReportWorkspace({
  active,
  selectedResearchObject = null,
  surface
}: {
  active?: boolean;
  selectedResearchObject?: SelectedAutomaticReportResearchObject | null;
  surface?: AutomaticResearchReportSurface;
}) {
  const resolvedSurface = surface ?? (active === false ? "hidden" : "combined");
  const showExamples = resolvedSurface === "combined" || resolvedSurface === "examples";
  const showSelected = resolvedSurface === "combined" || resolvedSurface === "selected";
  const [catalogueStatus, setCatalogueStatus] = useState<CatalogueStatus>("idle");
  const [catalogueEnvelope, setCatalogueEnvelope] = useState<ApiEnvelope<ResearchReportExamplesData> | null>(null);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<AutomaticReportResultData> | null>(null);
  const [completedResult, setCompletedResult] = useState<AutomaticReportResultData | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [activeResultTab, setActiveResultTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const catalogueSequence = useRef(0);
  const runSequence = useRef(0);
  const catalogueController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
  const runContext = useRef<{ kind: "example" | "selected"; key: string } | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);
  const mounted = useRef(true);

  const loadCatalogue = useCallback(async () => {
    catalogueController.current?.abort();
    const controller = new AbortController();
    catalogueController.current = controller;
    const sequence = ++catalogueSequence.current;
    setCatalogueStatus("loading");
    setCatalogueEnvelope(null);
    try {
      const envelope = await listResearchReportExamples(controller.signal);
      if (!mounted.current || sequence !== catalogueSequence.current) return;
      setCatalogueEnvelope(envelope);
      setCatalogueStatus(envelope.data ? "ready" : "failed");
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === catalogueSequence.current) {
        setCatalogueStatus("failed");
      }
    }
  }, []);

  useEffect(() => {
    if (showExamples && catalogueStatus === "idle") void loadCatalogue();
  }, [catalogueStatus, loadCatalogue, showExamples]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      catalogueSequence.current += 1;
      runSequence.current += 1;
      catalogueController.current?.abort();
      runController.current?.abort();
    };
  }, []);

  const runExample = useCallback(async (example: ResearchReportExampleSummary) => {
    if (runStatus === "running") return;
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    setSelectedExampleId(example.id);
    runContext.current = { kind: "example", key: example.id };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runResearchReportExample(example.id, controller.signal, example);
      if (!mounted.current || sequence !== runSequence.current) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
      } else {
        setRunStatus("failed");
      }
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === runSequence.current) {
        setRunStatus("failed");
      }
    }
  }, [runStatus]);

  const runSelectedGame = useCallback(async () => {
    if (!selectedResearchObject || runStatus === "running") return;
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    const key = `${selectedResearchObject.sourceGameId}:${selectedResearchObject.selectionRevision}:${selectedResearchObject.title}`;
    runContext.current = { kind: "selected", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runIgdbGameProfileResearchReport(
        selectedResearchObject,
        controller.signal
      );
      if (!mounted.current || sequence !== runSequence.current) return;
      setRunEnvelope(envelope);
      if (envelope.data) {
        inspectorOpener.current = null;
        setCompletedResult(envelope.data);
        setActiveResultTab("report");
        setInspectedClaimId(null);
        setRunStatus("completed");
      } else {
        setRunStatus("failed");
      }
    } catch (error) {
      if (!isAbortError(error) && mounted.current && sequence === runSequence.current) {
        setRunStatus("failed");
      }
    }
  }, [runStatus, selectedResearchObject]);

  const selectedKey = selectedResearchObject
    ? `${selectedResearchObject.sourceGameId}:${selectedResearchObject.selectionRevision}:${selectedResearchObject.title}`
    : null;
  useEffect(() => {
    if (runContext.current?.kind === "selected" && runContext.current.key !== selectedKey) {
      runSequence.current += 1;
      runController.current?.abort();
      runController.current = null;
      runContext.current = null;
      setRunEnvelope(null);
      setRunStatus((current) => current === "running" ? "idle" : current);
    }
  }, [selectedKey]);

  useEffect(() => {
    if (!completedResult || completedResult.operation !== "research_report_igdb_game_profile_run") return;
    const currentKey = `${completedResult.research_source.source_game_id}:${completedResult.json_export.research_object.revision}:${completedResult.research_source.title}`;
    if (currentKey === selectedKey) return;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab("report");
    setCompletedResult(null);
  }, [completedResult, selectedKey]);

  const inspectEvidence = useCallback((claimId: string, opener: HTMLButtonElement) => {
    inspectorOpener.current = opener;
    setInspectedClaimId(claimId);
  }, []);
  const closeInspector = useCallback(() => {
    const opener = inspectorOpener.current;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    queueMicrotask(() => {
      const fallbackTargets = [
        opener,
        document.getElementById("automatic-report-result-heading"),
        document.getElementById("automatic-report-section-index-heading"),
        document.querySelector<HTMLElement>('button[id^="automatic-report-section-index-"]')
      ];
      const target = fallbackTargets.find(canReceiveNavigationFocus);
      target?.focus({ preventScroll: true });
    });
  }, []);
  const changeResultTab = useCallback((tab: AutomaticReportResultTab) => {
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab(tab);
  }, []);

  const examples = catalogueEnvelope?.data?.examples ?? [];
  const resultIsSelected = completedResult?.operation === "research_report_igdb_game_profile_run";
  const compatibleResult = completedResult && (
    resolvedSurface === "combined" ||
    (showSelected && resultIsSelected) ||
    (showExamples && !resultIsSelected)
  ) ? completedResult : null;
  const currentRunVisible = resolvedSurface === "combined" ||
    (showSelected && runContext.current?.kind === "selected") ||
    (showExamples && runContext.current?.kind === "example");

  return <div className={styles.workspace} hidden={resolvedSurface === "hidden"}>
    {showExamples ? <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p">Technical demo</Typography>
      <Typography component="h2" id="automatic-report-demo-heading" tabIndex={-1} variant="h2">Automatic report technical demo</Typography>
      <Typography component="p">
        Run the unchanged checked-in synthetic automatic-report foundation.
      </Typography>
      <ul className={styles.boundaryList}>
        <li>Checked-in examples remain synthetic and offline by default</li>
        <li>The catalogue and each example run stay explicit</li>
        <li>Every result is current-response-only with no report history or persistence</li>
        <li>No automatic identity confirmation, fallback, or second research source</li>
      </ul>
    </Card> : null}

    {showSelected ? <Card className={[cardStyles.panel, styles.selectedGamePanel].join(" ")} component="section">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-scope-heading" tabIndex={-1} variant="h2">One-source game profile</Typography>
          {selectedResearchObject ? <>
            <Typography component="p"><strong>{selectedResearchObject.title}</strong></Typography>
            <Typography component="p">
              IGDB ID {selectedResearchObject.sourceGameId} · selection revision {selectedResearchObject.selectionRevision}
            </Typography>
            <dl className={styles.scopeGrid}>
              <div><dt>Source</dt><dd>One exact-ID IGDB game profile</dd></div>
              <div><dt>May include</dt><dd>Profile, release, platform, and core-experience facts when extracted</dd></div>
              <div><dt>Not collected</dt><dd>Player feedback, competitor research, market data, or recent announcements</dd></div>
              <div><dt>Retention</dt><dd>Current response only</dd></div>
            </dl>
            <details className={styles.technicalDetails}>
              <summary>Technical details</summary>
              <p>Generation cleans up the source token before the configured extraction and primary-selection calls. No report history is created.</p>
            </details>
          </> : <Typography component="p">
            Confirm an IGDB candidate above to make this one-source profile report eligible. Manual or Wikidata confirmation does not create a report selection.
          </Typography>}
        </div>
        <StatusChip
          label={selectedResearchObject ? "IGDB game selected" : "No selection"}
          tone={selectedResearchObject ? "success" : "neutral"}
        />
      </div>
      {selectedResearchObject ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={runStatus === "running"}
        onClick={() => void runSelectedGame()}
        type="button"
        variant="contained"
      >Generate profile report</Button> : null}
    </Card> : null}

    {showExamples ? <section aria-labelledby="automatic-report-catalogue-heading">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-catalogue-heading" variant="h2">Checked-in report examples</Typography>
          <Typography component="p">Choose and explicitly run one registry-owned synthetic example.</Typography>
        </div>
        <StatusChip
          label={catalogueStatus === "ready" ? `${examples.length} available` : catalogueStatus === "loading" ? "Loading" : catalogueStatus === "failed" ? "Unavailable" : "Not loaded"}
          tone={catalogueStatus === "failed" ? "error" : catalogueStatus === "ready" ? "success" : "neutral"}
        />
      </div>
      {catalogueStatus === "loading" ? <p aria-live="polite" role="status">Loading checked-in automatic-report catalogue.</p> : null}
      {catalogueStatus === "failed" ? <Card className={cardStyles.panel} component="section">
        <EnvelopeMessages errors={catalogueEnvelope?.errors ?? []} label="Automatic report catalogue messages" warnings={catalogueEnvelope?.warnings ?? []} />
        <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")} onClick={() => void loadCatalogue()} type="button" variant="contained">
          Retry catalogue
        </Button>
      </Card> : null}
      {catalogueStatus === "ready" ? <div className={styles.catalogue}>{examples.map((example) => <Card
        className={[cardStyles.panel, styles.exampleCard, selectedExampleId === example.id ? styles.selectedExample : ""].join(" ")}
        component="article"
        key={example.id}
      >
        <Typography component="h3" variant="h3">{example.label}</Typography>
        <Typography component="p">{example.description}</Typography>
        <Typography className={styles.disclosureText} component="p">{example.disclosure}</Typography>
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={runStatus === "running"}
          onClick={() => void runExample(example)}
          type="button"
          variant="contained"
        >Run automatic report</Button>
      </Card>)}</div> : null}
    </section> : null}

    {currentRunVisible && runStatus === "running" ? <Card className={[cardStyles.panel, styles.running].join(" ")} component="section">
      <p aria-live="polite" role="status">
        {runContext.current?.kind === "selected"
          ? `Generating one-source profile report for ${selectedResearchObject?.title ?? "the current selection"}.`
          : `Running checked-in automatic report for ${selectedExampleId}.`}
      </p>
    </Card> : null}
    {currentRunVisible && runEnvelope && (runEnvelope.errors.length > 0 || runEnvelope.warnings.length > 0) ? <Card className={cardStyles.panel} component="section">
      <EnvelopeMessages errors={runEnvelope.errors} label="Automatic report run messages" warnings={runEnvelope.warnings} />
    </Card> : null}
    {compatibleResult ? <AutomaticResearchReportResult
      activeTab={activeResultTab}
      data={compatibleResult}
      inspectedClaimId={inspectedClaimId}
      onCloseInspector={closeInspector}
      onInspect={inspectEvidence}
      onTabChange={changeResultTab}
    /> : <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <StatusChip label={runStatus === "failed" ? "Run failed" : showSelected ? "No profile report run yet" : "No technical-demo report run yet"} tone={runStatus === "failed" ? "error" : "neutral"} />
      <Typography component="p">{showSelected
        ? "Confirm an IGDB candidate and explicitly generate a profile report to review Report, Evidence, Markdown, and JSON."
        : "Explicitly run a checked-in example to review Report, Evidence, Markdown, and JSON."}</Typography>
    </Card>}
  </div>;
}

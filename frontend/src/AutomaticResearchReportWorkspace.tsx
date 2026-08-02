import { useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import {
  isAbortError,
  listResearchReportExamples,
  runResearchReportExample
} from "./api";
import {
  type AutomaticResearchReportRunData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData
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

function canReceiveNavigationFocus(target: HTMLElement | null): target is HTMLElement {
  if (!target?.isConnected || target.closest("[hidden]")) return false;
  return !(target instanceof HTMLButtonElement) || !target.disabled;
}

export function AutomaticResearchReportWorkspace({ active }: { active: boolean }) {
  const [catalogueStatus, setCatalogueStatus] = useState<CatalogueStatus>("idle");
  const [catalogueEnvelope, setCatalogueEnvelope] = useState<ApiEnvelope<ResearchReportExamplesData> | null>(null);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<AutomaticResearchReportRunData> | null>(null);
  const [completedResult, setCompletedResult] = useState<AutomaticResearchReportRunData | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [activeResultTab, setActiveResultTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const catalogueSequence = useRef(0);
  const runSequence = useRef(0);
  const catalogueController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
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
    if (active && catalogueStatus === "idle") void loadCatalogue();
  }, [active, catalogueStatus, loadCatalogue]);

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
  return <div className={styles.workspace}>
    <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p">Automatic Report</Typography>
      <Typography component="h2" variant="h2">Run the checked-in automatic-report foundation</Typography>
      <Typography component="p">
        This checked-in foundation demonstrates the automatic report and evidence contracts. It does not perform live research.
      </Typography>
      <ul className={styles.boundaryList}>
        <li>Synthetic checked-in foundation</li>
        <li>Not live research or representative market evidence</li>
        <li>No live source acquisition occurred</li>
        <li>No game-name-to-report integration or report history exists yet</li>
      </ul>
    </Card>

    <section aria-labelledby="automatic-report-catalogue-heading">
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
    </section>

    {runStatus === "running" ? <Card className={[cardStyles.panel, styles.running].join(" ")} component="section">
      <p aria-live="polite" role="status">Running checked-in automatic report for {selectedExampleId}.</p>
    </Card> : null}
    {runEnvelope && (runEnvelope.errors.length > 0 || runEnvelope.warnings.length > 0) ? <Card className={cardStyles.panel} component="section">
      <EnvelopeMessages errors={runEnvelope.errors} label="Automatic report run messages" warnings={runEnvelope.warnings} />
    </Card> : null}
    {completedResult ? <AutomaticResearchReportResult
      activeTab={activeResultTab}
      data={completedResult}
      inspectedClaimId={inspectedClaimId}
      onCloseInspector={closeInspector}
      onInspect={inspectEvidence}
      onTabChange={changeResultTab}
    /> : <Card className={[cardStyles.panel, styles.emptyResult].join(" ")} component="section">
      <StatusChip label={runStatus === "failed" ? "Run failed" : "No automatic report run yet"} tone={runStatus === "failed" ? "error" : "neutral"} />
      <Typography component="p">Run a checked-in example to review its report, evidence, Markdown, and JSON.</Typography>
    </Card>}
  </div>;
}

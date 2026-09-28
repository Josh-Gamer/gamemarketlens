import { useCallback, useEffect, useRef, useState } from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";

import { isAbortError, listResearchReportExamples, runResearchReportExample } from "./api";
import type {
  AutomaticResearchReportRunData,
  ResearchReportExampleSummary,
  ResearchReportExamplesData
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
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

type CatalogueStatus = "idle" | "loading" | "ready" | "failed";
type RunStatus = "idle" | "running" | "completed" | "failed";

function canReceiveNavigationFocus(target: HTMLElement | null): target is HTMLElement {
  if (!target?.isConnected || target.closest("[hidden]")) return false;
  return !(target instanceof HTMLButtonElement) || !target.disabled;
}

export function AutomaticReportTechnicalDemoWorkspace({
  active,
  onReportRunStart = () => undefined,
  surface
}: {
  active?: boolean;
  onReportRunStart?: () => void;
  surface?: "combined" | "examples" | "hidden" | "selected";
}) {
  const visible = surface ? surface === "combined" || surface === "examples" : active !== false;
  const [catalogueStatus, setCatalogueStatus] = useState<CatalogueStatus>("idle");
  const [catalogueEnvelope, setCatalogueEnvelope] =
    useState<ApiEnvelope<ResearchReportExamplesData> | null>(null);
  const [runStatus, setRunStatus] = useState<RunStatus>("idle");
  const [runEnvelope, setRunEnvelope] =
    useState<ApiEnvelope<AutomaticResearchReportRunData> | null>(null);
  const [completedResult, setCompletedResult] =
    useState<AutomaticResearchReportRunData | null>(null);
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
    if (visible && catalogueStatus === "idle") void loadCatalogue();
  }, [catalogueStatus, loadCatalogue, visible]);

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
    onReportRunStart();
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
  }, [onReportRunStart, runStatus]);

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
        document.getElementById("automatic-report-demo-result-heading"),
        document.getElementById("automatic-report-demo-section-index-heading"),
        document.querySelector<HTMLElement>('button[id^="automatic-report-demo-section-index-"]')
      ];
      fallbackTargets.find(canReceiveNavigationFocus)?.focus({ preventScroll: true });
    });
  }, []);

  const changeResultTab = useCallback((tab: AutomaticReportResultTab) => {
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab(tab);
  }, []);

  const examples = catalogueEnvelope?.data?.examples ?? [];
  return <div className={styles.workspace} hidden={!visible}>
    <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p"><UiText text={"Technical demo"} /></Typography>
      <Typography component="h2" id="automatic-report-demo-heading" tabIndex={-1} variant="h2"><UiText text={"Automatic report technical demo"} /></Typography>
      <Typography component="p"><UiText text={"Run the unchanged checked-in synthetic automatic-report foundation."} /></Typography>
      <ul className={styles.boundaryList}>
        <li><UiText text={"Checked-in examples remain synthetic and offline by default"} /></li>
        <li><UiText text={"The catalogue and each example run stay explicit"} /></li>
        <li><UiText text={"Every result is current-response-only with no report history or persistence"} /></li>
        <li><UiText text={"No automatic identity confirmation, fallback, or second research source"} /></li>
      </ul>
    </Card>

    <section aria-labelledby="automatic-report-catalogue-heading">
      <div className={styles.sectionHeading}>
        <div>
          <Typography component="h2" id="automatic-report-catalogue-heading" variant="h2"><UiText text={"Checked-in report examples"} /></Typography>
          <Typography component="p"><UiText text={"Choose and explicitly run one registry-owned synthetic example."} /></Typography>
        </div>
        <StatusChip
          label={catalogueStatus === "ready" ? `${examples.length} available` :
            catalogueStatus === "loading" ? "Loading" :
              catalogueStatus === "failed" ? "Unavailable" : "Not loaded"}
          tone={catalogueStatus === "failed" ? "error" :
            catalogueStatus === "ready" ? "success" : "neutral"}
        />
      </div>
      {catalogueStatus === "loading" ? <p aria-live="polite" role="status"><UiText text={"Loading checked-in automatic-report catalogue."} /></p> : null}
      {catalogueStatus === "failed" ? <Card className={cardStyles.panel} component="section">
        <UiElement as={EnvelopeMessages} textProps={["label"]}
          errors={catalogueEnvelope?.errors ?? []}
          label="Automatic report catalogue messages"
          warnings={catalogueEnvelope?.warnings ?? []}
        />
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={() => void loadCatalogue()}
          type="button"
          variant="contained"
        ><UiText text={"Retry catalogue"} /></Button>
      </Card> : null}
      {catalogueStatus === "ready" ? <div className={styles.catalogue}>
        {examples.map((example) => <Card
          className={[
            cardStyles.panel,
            styles.exampleCard,
            selectedExampleId === example.id ? styles.selectedExample : ""
          ].join(" ")}
          component="article"
          key={example.id}
        >
          <Typography component="h3" variant="h3"><UiText text={example.label} /></Typography>
          <Typography component="p"><UiText text={example.description} /></Typography>
          <Typography className={styles.disclosureText} component="p"><UiText text={example.disclosure} /></Typography>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            disabled={runStatus === "running"}
            onClick={() => void runExample(example)}
            type="button"
            variant="contained"
          ><UiText text={"Run automatic report"} /></Button>
        </Card>)}
      </div> : null}
    </section>

    {runStatus === "running" ? <Card
      className={[cardStyles.panel, styles.running].join(" ")}
      component="section"
    >
      <p aria-live="polite" role="status"><UiText text={"Running checked-in automatic report for "} />{selectedExampleId}.</p>
      {completedResult ? <Typography className={styles.disclosureText} component="p"><UiText text={"The completed report below is the previous successful result. It is not the result of the running attempt."} /></Typography> : null}
    </Card> : null}
    {runEnvelope && (runEnvelope.errors.length > 0 || runEnvelope.warnings.length > 0) ? <Card
      className={cardStyles.panel}
      component="section"
    >
      <UiElement as={EnvelopeMessages} textProps={["label"]}
        errors={runEnvelope.errors}
        label="Automatic report run messages"
        warnings={runEnvelope.warnings}
      />
    </Card> : null}
    {runStatus === "failed" ? <Card
      className={[cardStyles.panel, styles.emptyResult].join(" ")}
      component="section"
    >
      <UiElement as={StatusChip} textProps={["label"]} label="Latest attempt failed" tone="error" />
      <Typography component="p"><UiText text={"The latest checked-in automatic report attempt failed. The checked-in example remains available for another explicit attempt."} /></Typography>
      {completedResult ? <Typography className={styles.disclosureText} component="p"><UiText text={"The completed report below is the previous successful result. It does not belong to the failed latest attempt."} /></Typography> : null}
    </Card> : null}
    {completedResult ? <AutomaticResearchReportResult
      activeTab={activeResultTab}
      data={completedResult}
      idPrefix="automatic-report-demo"
      inspectedClaimId={inspectedClaimId}
      onCloseInspector={closeInspector}
      onInspect={inspectEvidence}
      onTabChange={changeResultTab}
    /> : runStatus === "running" || runStatus === "failed" ? null : <Card
      className={[cardStyles.panel, styles.emptyResult].join(" ")}
      component="section"
    >
      <UiElement as={StatusChip} textProps={["label"]} label="No completed automatic report yet" tone="neutral" />
      <Typography component="p"><UiText text={"Explicitly run a checked-in example to review Report, Evidence, Markdown, and JSON."} /></Typography>
    </Card>}
  </div>;
}

import { useCallback, useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import {
  isAbortError,
  listResearchReportExamples,
  runIgdbGameProfileResearchReport,
  runIgdbSteamStoreResearchReport,
  runResearchReportExample
} from "./api";
import {
  type AutomaticReportResultData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbSteamAutomaticReportResearchObject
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
import dialogStyles from "./styles/shared/dialog.module.css";
import type { ApiEnvelope } from "./types";

type CatalogueStatus = "idle" | "loading" | "ready" | "failed";
type RunStatus = "idle" | "running" | "completed" | "failed";
export type AutomaticResearchReportSurface = "combined" | "examples" | "hidden" | "selected";

function selectedResearchKey(value: SelectedAutomaticReportResearchObject | null): string | null {
  return value
    ? `${value.sourceGameId}:${value.selectionRevision}:${value.title}`
    : null;
}

function compositeResearchKey(
  value: SelectedIgdbSteamAutomaticReportResearchObject | null
): string | null {
  return value
    ? `${value.igdbId}:${value.selectedTitle}:${value.steamAppId}:${value.steamExpectedTitle}:${value.researchObjectRevision}`
    : null;
}

function canReceiveNavigationFocus(target: HTMLElement | null): target is HTMLElement {
  if (!target?.isConnected || target.closest("[hidden]")) return false;
  return !(target instanceof HTMLButtonElement) || !target.disabled;
}

export function AutomaticResearchReportWorkspace({
  active,
  onClearSteamBinding = () => undefined,
  onConfirmSteamBinding = () => undefined,
  selectedIgdbSteamResearchObject = null,
  selectedResearchObject = null,
  surface
}: {
  active?: boolean;
  onClearSteamBinding?: () => void;
  onConfirmSteamBinding?: (steamAppId: number, steamExpectedTitle: string) => void;
  selectedIgdbSteamResearchObject?: SelectedIgdbSteamAutomaticReportResearchObject | null;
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
  const [steamAppIdInput, setSteamAppIdInput] = useState("");
  const [steamTitleInput, setSteamTitleInput] = useState("");
  const [steamBindingError, setSteamBindingError] = useState<string | null>(null);
  const [pendingSteamReview, setPendingSteamReview] = useState<{
    steamAppId: number;
    steamExpectedTitle: string;
  } | null>(null);
  const catalogueSequence = useRef(0);
  const runSequence = useRef(0);
  const catalogueController = useRef<AbortController | null>(null);
  const runController = useRef<AbortController | null>(null);
  const runContext = useRef<{ kind: "example" | "selected" | "two_source"; key: string } | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);
  const steamReviewOpener = useRef<HTMLButtonElement | null>(null);
  const lastSelectedKey = useRef<string | null>(null);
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
    const key = selectedResearchKey(selectedResearchObject) as string;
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

  const runTwoSourceReport = useCallback(async () => {
    if (!selectedIgdbSteamResearchObject || runStatus === "running") return;
    runController.current?.abort();
    const controller = new AbortController();
    runController.current = controller;
    const sequence = ++runSequence.current;
    const key = compositeResearchKey(selectedIgdbSteamResearchObject) as string;
    runContext.current = { kind: "two_source", key };
    setRunStatus("running");
    setRunEnvelope(null);
    try {
      const envelope = await runIgdbSteamStoreResearchReport(
        selectedIgdbSteamResearchObject,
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
  }, [runStatus, selectedIgdbSteamResearchObject]);

  const selectedKey = selectedResearchKey(selectedResearchObject);
  const twoSourceKey = compositeResearchKey(selectedIgdbSteamResearchObject);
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
    if (runContext.current?.kind === "two_source" && runContext.current.key !== twoSourceKey) {
      runSequence.current += 1;
      runController.current?.abort();
      runController.current = null;
      runContext.current = null;
      setRunEnvelope(null);
      setRunStatus((current) => current === "running" ? "idle" : current);
    }
  }, [twoSourceKey]);

  useEffect(() => {
    if (lastSelectedKey.current === selectedKey) return;
    lastSelectedKey.current = selectedKey;
    setSteamAppIdInput("");
    setSteamTitleInput("");
    setSteamBindingError(null);
    setPendingSteamReview(null);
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

  useEffect(() => {
    if (!completedResult ||
        completedResult.operation !== "research_report_igdb_steam_store_profile_run") return;
    const currentKey = `${completedResult.research_sources.igdb_game_profile.source_game_id}:${completedResult.research_sources.igdb_game_profile.title}:${completedResult.research_sources.steam_store_product_page.steam_app_id}:${completedResult.research_sources.steam_store_product_page.title}:${completedResult.json_export.research_object.revision}`;
    if (currentKey === twoSourceKey) return;
    inspectorOpener.current = null;
    setInspectedClaimId(null);
    setActiveResultTab("report");
    setCompletedResult(null);
  }, [completedResult, twoSourceKey]);

  function reviewSteamBinding(opener: HTMLButtonElement): void {
    const normalizedAppId = steamAppIdInput.trim();
    const normalizedTitle = steamTitleInput.normalize("NFC").trim();
    if (!/^[1-9][0-9]{0,9}$/.test(normalizedAppId) ||
        Number(normalizedAppId) > 4_294_967_295) {
      setSteamBindingError("Enter a positive Steam AppID from 1 to 4294967295.");
      document.getElementById("steam-store-app-id")?.focus();
      return;
    }
    if (!normalizedTitle || Array.from(normalizedTitle).length > 180 ||
        new TextEncoder().encode(normalizedTitle).length > 720) {
      setSteamBindingError(
        "Enter the expected Steam display title within 180 characters and 720 UTF-8 bytes."
      );
      document.getElementById("steam-store-expected-title")?.focus();
      return;
    }
    steamReviewOpener.current = opener;
    setSteamBindingError(null);
    setPendingSteamReview({
      steamAppId: Number(normalizedAppId),
      steamExpectedTitle: normalizedTitle
    });
  }

  function cancelSteamReview(): void {
    const opener = steamReviewOpener.current;
    steamReviewOpener.current = null;
    setPendingSteamReview(null);
    queueMicrotask(() => opener?.focus());
  }

  function confirmReviewedSteamBinding(): void {
    if (!pendingSteamReview) return;
    onConfirmSteamBinding(
      pendingSteamReview.steamAppId,
      pendingSteamReview.steamExpectedTitle
    );
    setSteamAppIdInput(String(pendingSteamReview.steamAppId));
    setSteamTitleInput(pendingSteamReview.steamExpectedTitle);
    steamReviewOpener.current = null;
    setPendingSteamReview(null);
    requestAnimationFrame(() => {
      document.getElementById("generate-limited-multi-source-report")?.focus();
    });
  }

  function changeSteamBinding(): void {
    if (!selectedIgdbSteamResearchObject) return;
    setSteamAppIdInput(String(selectedIgdbSteamResearchObject.steamAppId));
    setSteamTitleInput(selectedIgdbSteamResearchObject.steamExpectedTitle);
    onClearSteamBinding();
    requestAnimationFrame(() => document.getElementById("steam-store-app-id")?.focus());
  }

  function clearSteamBinding(): void {
    setSteamAppIdInput("");
    setSteamTitleInput("");
    setSteamBindingError(null);
    onClearSteamBinding();
    requestAnimationFrame(() => document.getElementById("steam-store-app-id")?.focus());
  }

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
  const resultIsSelected = completedResult !== null &&
    completedResult.operation !== "research_report_example_run";
  const compatibleResult = completedResult && (
    resolvedSurface === "combined" ||
    (showSelected && resultIsSelected) ||
    (showExamples && !resultIsSelected)
  ) ? completedResult : null;
  const currentRunVisible = resolvedSurface === "combined" ||
    (showSelected && (runContext.current?.kind === "selected" ||
      runContext.current?.kind === "two_source")) ||
    (showExamples && runContext.current?.kind === "example");

  return <div className={styles.workspace} hidden={resolvedSurface === "hidden"}>
    {pendingSteamReview ? <Dialog
      aria-describedby="steam-binding-review-description"
      aria-labelledby="steam-binding-review-heading"
      disableRestoreFocus
      onClose={(_, reason) => { if (reason === "escapeKeyDown") cancelSteamReview(); }}
      open
      role="alertdialog"
      slotProps={{ paper: { className: dialogStyles.paper, elevation: 0 } }}
    >
      <DialogTitle className={dialogStyles.title} component="h2" id="steam-binding-review-heading">
        Confirm this Steam Store binding?
      </DialogTitle>
      <DialogContent className={dialogStyles.content}>
        <DialogContentText className={dialogStyles.description} id="steam-binding-review-description">
          No request occurs on confirmation. Generation will later require the Store page display title to match exactly.
        </DialogContentText>
        <dl className={styles.detailList}>
          <div><dt>Steam AppID</dt><dd>{pendingSteamReview.steamAppId}</dd></div>
          <div><dt>Expected display title</dt><dd>{pendingSteamReview.steamExpectedTitle}</dd></div>
        </dl>
      </DialogContent>
      <DialogActions className={dialogStyles.actions}>
        <Button
          autoFocus
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={confirmReviewedSteamBinding}
          type="button"
          variant="contained"
        >Confirm binding</Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={cancelSteamReview}
          type="button"
        >Cancel</Button>
      </DialogActions>
    </Dialog> : null}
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

    {showSelected && selectedResearchObject ? <Card
      className={[cardStyles.panel, styles.steamBindingPanel].join(" ")}
      component="section"
    >
      <div className={styles.sectionHeading}>
        <div>
          <Typography className={styles.eyebrow} component="p">Optional second source</Typography>
          <Typography component="h2" id="steam-store-binding-heading" variant="h2">
            Add a Steam Store product page
          </Typography>
          <Typography component="p">
            Bind a known Steam AppID and the exact expected Store display title. Typing, Review, and Confirm make no request.
          </Typography>
        </div>
        <StatusChip
          label={selectedIgdbSteamResearchObject ? "Steam binding confirmed" : "Steam binding required"}
          tone={selectedIgdbSteamResearchObject ? "success" : "neutral"}
        />
      </div>
      {!selectedIgdbSteamResearchObject ? <>
        <div className={styles.bindingForm}>
          <TextField
            disabled={runStatus === "running"}
            id="steam-store-app-id"
            inputMode="numeric"
            label="Steam AppID"
            onChange={(event) => {
              setSteamAppIdInput(event.target.value);
              setSteamBindingError(null);
            }}
            value={steamAppIdInput}
          />
          <TextField
            disabled={runStatus === "running"}
            id="steam-store-expected-title"
            label="Expected Steam display title"
            onChange={(event) => {
              setSteamTitleInput(event.target.value);
              setSteamBindingError(null);
            }}
            value={steamTitleInput}
          />
        </div>
        {steamBindingError ? <Typography
          className={styles.errorText}
          component="p"
          role="alert"
        >{steamBindingError}</Typography> : null}
        <Button
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          disabled={runStatus === "running"}
          onClick={(event) => reviewSteamBinding(event.currentTarget)}
          type="button"
          variant="contained"
        >Review Steam binding</Button>
      </> : <>
        <div className={styles.bindingSummary}>
          <Typography component="h3" variant="h3">Confirmed binding</Typography>
          <dl className={styles.scopeGrid}>
            <div><dt>IGDB source</dt><dd>{selectedIgdbSteamResearchObject.selectedTitle} · ID {selectedIgdbSteamResearchObject.igdbId}</dd></div>
            <div><dt>Steam Store source</dt><dd>{selectedIgdbSteamResearchObject.steamExpectedTitle} · AppID {selectedIgdbSteamResearchObject.steamAppId}</dd></div>
            <div><dt>Collected</dt><dd>Identity/profile metadata and official product description</dd></div>
            <div><dt>Not collected</dt><dd>Player feedback, competitor context, recent official developments, or commercial market context</dd></div>
            <div><dt>Retention</dt><dd>Current response only; no report history or persistence</dd></div>
            <div><dt>Independent triangulation</dt><dd>False</dd></div>
          </dl>
        </div>
        <Card className={styles.limitedScopeDisclosure} component="section">
          <Typography component="h3" variant="h3">Limited multi-source research report</Typography>
          <Typography component="p">
            The Steam Store page is Valve-hosted, but Store copy is developer/publisher-controlled marketing material—not independent verification, player sentiment, or market-performance evidence.
          </Typography>
          <Typography component="p">
            This is an experimental local HTML method. Automation/reuse terms remain unresolved, and technical availability is not Valve permission.
          </Typography>
        </Card>
        <div className={styles.bindingActions}>
          <Button
            className={[buttonStyles.button, buttonStyles.primary].join(" ")}
            disabled={runStatus === "running"}
            id="generate-limited-multi-source-report"
            onClick={() => void runTwoSourceReport()}
            type="button"
            variant="contained"
          >Generate limited report</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={changeSteamBinding}
            type="button"
          >Change binding</Button>
          <Button
            className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
            onClick={clearSteamBinding}
            type="button"
          >Clear binding</Button>
        </div>
      </>}
      <details className={styles.technicalDetails}>
        <summary>Source and method risk</summary>
        <p>Generation performs one exact-ID IGDB source lifecycle, then one exact Steam Store GET, then two configured OpenAI calls only after both sources validate. Any failure publishes no partial report.</p>
      </details>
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
          : runContext.current?.kind === "two_source"
            ? `Generating a limited IGDB plus Steam Store report for ${selectedResearchObject?.title ?? "the current selection"}.`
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

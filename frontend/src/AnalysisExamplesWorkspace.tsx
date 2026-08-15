import { useEffect, useRef, useState } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import { listExamples, runExample } from "./analysisExamplesApi";
import { CompletedResultPanel, type ResultTab } from "./CompletedResultPanel";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { StatusChip } from "./components/StatusChip";
import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import type {
  ApiEnvelope,
  ExampleRunData,
  ExampleSummary,
  ExamplesData
} from "./types";

type ExamplesCatalogueStatus = "idle" | "loading" | "ready" | "failed";
type ExampleRunStatus = "idle" | "running" | "completed" | "failed";

function exampleRunStatusLabel(status: ExampleRunStatus): string {
  if (status === "running") return "Running";
  if (status === "completed") return "Completed";
  if (status === "failed") return "Failed";
  return "Ready to run";
}

function ExampleList({ examples, selectedExampleId, status, onRun }: {
  examples: ExampleSummary[];
  selectedExampleId: string | null;
  status: ExampleRunStatus;
  onRun: (example: ExampleSummary) => void;
}) {
  return <Card aria-labelledby="examples-heading" className={cardStyles.panel} component="section">
    <div className={shellStyles.sectionHeading}>
      <Typography component="h2" id="examples-heading" tabIndex={-1} variant="h2">Analysis examples</Typography>
      <StatusChip label={String(examples.length)} tone="neutral" />
    </div>
    <div className={shellStyles.exampleList}>{examples.map((example) => <Card
      className={[
        cardStyles.panel,
        cardStyles.compact,
        shellStyles.exampleCard,
        selectedExampleId === example.id ? shellStyles.exampleCardSelected : ""
      ].join(" ")}
      component="article"
      key={example.id}
    >
      <div>
        <Typography component="h3" variant="h3">{example.label}</Typography>
        <Typography className={shellStyles.exampleDescription} component="p">{example.description}</Typography>
        <Typography className={shellStyles.servicePath} component="span">{example.service_path}</Typography>
      </div>
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={status === "running"}
        onClick={() => onRun(example)}
        type="button"
        variant="contained"
      >
        Run {example.label}
      </Button>
    </Card>)}</div>
  </Card>;
}

function ExampleResult({ catalogueStatus, runStatus, envelope, tab, setTab }: {
  catalogueStatus: ExamplesCatalogueStatus;
  runStatus: ExampleRunStatus;
  envelope: ApiEnvelope<ExampleRunData> | null;
  tab: ResultTab;
  setTab: (tab: ResultTab) => void;
}) {
  if (catalogueStatus === "loading" || runStatus === "running") {
    return <Card className={[cardStyles.panel, shellStyles.resultLoading].join(" ")} component="section">
      <Typography>{runStatus === "running" ? "Running example" : "Loading catalogue"}</Typography>
    </Card>;
  }
  if (envelope?.data) {
    const data = envelope.data;
    return <CompletedResultPanel activeTab={tab} data={data}
      errors={envelope.errors} identity={{ eyebrow: data.example.id, title: data.example.label,
        markdownFilename: `${data.example.id}-report.md`, jsonFilename: `${data.example.id}-export.json`, idPrefix: "example-result" }}
      onTabChange={setTab} warnings={envelope.warnings} />;
  }
  return <Card className={cardStyles.panel} component="section">
    <div className={shellStyles.emptyState}>
      <StatusChip
        label={catalogueStatus === "failed" ? "Catalogue unavailable" : exampleRunStatusLabel(runStatus)}
        tone={catalogueStatus === "failed" || runStatus === "failed" ? "error" : "neutral"}
      />
    </div>
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Example run messages" warnings={envelope?.warnings ?? []} />
  </Card>;
}

export function AnalysisExamplesWorkspace({ active }: { active: boolean }) {
  const [catalogueStatus, setCatalogueStatus] = useState<ExamplesCatalogueStatus>("idle");
  const [runStatus, setRunStatus] = useState<ExampleRunStatus>("idle");
  const [examplesEnvelope, setExamplesEnvelope] = useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] = useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [tab, setTab] = useState<ResultTab>("review");
  const loadStarted = useRef(false);

  useEffect(() => {
    if (!active || loadStarted.current) return;
    loadStarted.current = true;
    setCatalogueStatus("loading");
    async function loadCatalogue() {
      const catalogue = await listExamples();
      setExamplesEnvelope(catalogue);
      setCatalogueStatus(catalogue.data ? "ready" : "failed");
    }
    void loadCatalogue();
  }, [active]);

  async function handleRun(example: ExampleSummary) {
    setSelectedExampleId(example.id);
    setRunEnvelope(null);
    setTab("review");
    setRunStatus("running");
    const envelope = await runExample(example.id);
    setRunEnvelope(envelope);
    setRunStatus(envelope.data ? "completed" : "failed");
  }

  const examples = examplesEnvelope?.data?.examples ?? [];
  return <section aria-labelledby="examples-heading" hidden={!active}>
    <div className={shellStyles.layout}><aside className={shellStyles.sidebar}>
      <ExampleList examples={examples} onRun={(example) => void handleRun(example)} selectedExampleId={selectedExampleId} status={runStatus} />
      <EnvelopeMessages errors={examplesEnvelope?.errors ?? []} label="Examples catalogue messages" warnings={examplesEnvelope?.warnings ?? []} />
    </aside><ExampleResult catalogueStatus={catalogueStatus} envelope={runEnvelope} runStatus={runStatus}
      setTab={setTab} tab={tab} /></div>
  </section>;
}

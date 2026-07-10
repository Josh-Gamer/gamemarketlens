import { useEffect, useMemo, useState } from "react";

import { getHealth, listExamples, runExample } from "./api";
import type {
  ApiEnvelope,
  ApiError,
  ApiWarning,
  ExampleRunData,
  ExampleSummary,
  ExamplesData,
  HealthData
} from "./types";

type ViewStatus =
  | "idle"
  | "loading_catalogue"
  | "ready"
  | "running"
  | "completed"
  | "failed";

type ResultTab = "markdown" | "json" | "trace" | "audit" | "sources";

const RESULT_TABS: Array<{ id: ResultTab; label: string }> = [
  { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" },
  { id: "trace", label: "Trace" },
  { id: "audit", label: "Audit" },
  { id: "sources", label: "Sources" }
];

function statusLabel(status: ViewStatus): string {
  switch (status) {
    case "loading_catalogue":
      return "Loading catalogue";
    case "ready":
      return "Ready";
    case "running":
      return "Running";
    case "completed":
      return "Completed";
    case "failed":
      return "Failed";
    default:
      return "Idle";
  }
}

function formatJson(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function EnvelopeMessages({
  warnings,
  errors
}: {
  warnings: ApiWarning[];
  errors: ApiError[];
}) {
  if (warnings.length === 0 && errors.length === 0) {
    return null;
  }

  return (
    <div className="message-stack" aria-live="polite">
      {warnings.map((warning) => (
        <div className="message warning" key={`${warning.category}:${warning.message}`}>
          <strong>{warning.category}</strong>
          <span>{warning.message}</span>
        </div>
      ))}
      {errors.map((error) => (
        <div className="message error" key={`${error.category}:${error.message}`}>
          <strong>{error.category}</strong>
          <span>{error.message}</span>
          {error.field ? <code>{error.field}</code> : null}
        </div>
      ))}
    </div>
  );
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre className="json-block">{formatJson(value)}</pre>;
}

function downloadText(filename: string, contents: string, mimeType: string): void {
  const blob = new Blob([contents], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function HealthPanel({
  healthEnvelope
}: {
  healthEnvelope: ApiEnvelope<HealthData> | null;
}) {
  const health = healthEnvelope?.data;

  return (
    <section className="panel" aria-labelledby="health-heading">
      <div className="section-heading">
        <h2 id="health-heading">Backend</h2>
        <span className={health?.status === "ok" ? "pill ok" : "pill muted"}>
          {health?.status ? `Backend ${health.status}` : "Backend unavailable"}
        </span>
      </div>
      {health ? (
        <dl className="meta-list">
          <div>
            <dt>Runtime</dt>
            <dd>{health.runtime}</dd>
          </div>
          <div>
            <dt>Capabilities</dt>
            <dd>{health.capabilities.join(", ")}</dd>
          </div>
        </dl>
      ) : null}
      <EnvelopeMessages
        warnings={healthEnvelope?.warnings ?? []}
        errors={healthEnvelope?.errors ?? []}
      />
    </section>
  );
}

function ExampleList({
  examples,
  selectedExampleId,
  status,
  onRun
}: {
  examples: ExampleSummary[];
  selectedExampleId: string | null;
  status: ViewStatus;
  onRun: (example: ExampleSummary) => void;
}) {
  return (
    <section className="panel examples-panel" aria-labelledby="examples-heading">
      <div className="section-heading">
        <h2 id="examples-heading">Examples</h2>
        <span className="pill muted">{examples.length}</span>
      </div>
      <div className="example-list">
        {examples.map((example) => (
          <article
            className={
              selectedExampleId === example.id
                ? "example-card selected"
                : "example-card"
            }
            key={example.id}
          >
            <div>
              <h3>{example.label}</h3>
              <p>{example.description}</p>
              <span>{example.service_path}</span>
            </div>
            <button
              className="primary-button"
              disabled={status === "running"}
              onClick={() => onRun(example)}
              type="button"
            >
              Run {example.label}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}

function ResultHeader({ data }: { data: ExampleRunData }) {
  return (
    <div className="result-header">
      <div>
        <p className="eyebrow">{data.example.id}</p>
        <h2>{data.example.label}</h2>
      </div>
      <div className="result-actions">
        <button
          type="button"
          onClick={() =>
            downloadText(
              `${data.example.id}-report.md`,
              data.rendered_markdown,
              "text/markdown;charset=utf-8"
            )
          }
        >
          Download Markdown
        </button>
        <button
          type="button"
          onClick={() =>
            downloadText(
              `${data.example.id}-export.json`,
              formatJson(data.json_export),
              "application/json;charset=utf-8"
            )
          }
        >
          Download JSON
        </button>
      </div>
    </div>
  );
}

function RunMetadataPanel({ data }: { data: ExampleRunData }) {
  const metadata = data.run_metadata;

  return (
    <dl className="metric-grid" aria-label="Run metadata">
      <div>
        <dt>Schema</dt>
        <dd>{metadata.schema_version}</dd>
      </div>
      <div>
        <dt>Provider</dt>
        <dd>{metadata.provider ?? "Not returned"}</dd>
      </div>
      <div>
        <dt>Mode</dt>
        <dd>{metadata.provider_mode ?? "Not returned"}</dd>
      </div>
      <div>
        <dt>Generated</dt>
        <dd>{metadata.generated_at}</dd>
      </div>
    </dl>
  );
}

function ResultTabs({
  data,
  activeTab,
  onTabChange
}: {
  data: ExampleRunData;
  activeTab: ResultTab;
  onTabChange: (tab: ResultTab) => void;
}) {
  const tabContent = useMemo(() => {
    switch (activeTab) {
      case "json":
        return <JsonBlock value={data.json_export} />;
      case "trace":
        return (
          <div className="split-content">
            <section>
              <h3>Analysis Trace</h3>
              <JsonBlock value={data.analysis_trace} />
            </section>
            <section>
              <h3>Executive Snapshot</h3>
              <JsonBlock value={data.executive_snapshot} />
            </section>
          </div>
        );
      case "audit":
        return <JsonBlock value={data.evidence_audit} />;
      case "sources":
        return <JsonBlock value={data.source_register} />;
      default:
        return <pre className="markdown-block">{data.rendered_markdown}</pre>;
    }
  }, [activeTab, data]);

  return (
    <section className="result-tabs">
      <div aria-label="Result views" className="tab-list" role="tablist">
        {RESULT_TABS.map((tab) => (
          <button
            aria-selected={activeTab === tab.id}
            className={activeTab === tab.id ? "tab active" : "tab"}
            key={tab.id}
            onClick={() => onTabChange(tab.id)}
            role="tab"
            type="button"
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="tab-panel" role="tabpanel">
        {tabContent}
      </div>
    </section>
  );
}

function ResultPanel({
  status,
  runEnvelope,
  activeTab,
  onTabChange
}: {
  status: ViewStatus;
  runEnvelope: ApiEnvelope<ExampleRunData> | null;
  activeTab: ResultTab;
  onTabChange: (tab: ResultTab) => void;
}) {
  const data = runEnvelope?.data;

  if (status === "loading_catalogue") {
    return <section className="panel result-panel">Loading catalogue</section>;
  }

  if (status === "running") {
    return <section className="panel result-panel">Running example</section>;
  }

  if (!data) {
    return (
      <section className="panel result-panel">
        <div className="empty-state">
          <span className={status === "failed" ? "pill danger" : "pill muted"}>
            {statusLabel(status)}
          </span>
        </div>
        <EnvelopeMessages
          warnings={runEnvelope?.warnings ?? []}
          errors={runEnvelope?.errors ?? []}
        />
      </section>
    );
  }

  return (
    <section className="panel result-panel">
      <div className="section-heading">
        <span className="pill ok">{statusLabel(status)}</span>
      </div>
      <EnvelopeMessages
        warnings={runEnvelope?.warnings ?? []}
        errors={runEnvelope?.errors ?? []}
      />
      <ResultHeader data={data} />
      <RunMetadataPanel data={data} />
      <ResultTabs data={data} activeTab={activeTab} onTabChange={onTabChange} />
    </section>
  );
}

export default function App() {
  const [status, setStatus] = useState<ViewStatus>("idle");
  const [healthEnvelope, setHealthEnvelope] =
    useState<ApiEnvelope<HealthData> | null>(null);
  const [examplesEnvelope, setExamplesEnvelope] =
    useState<ApiEnvelope<ExamplesData> | null>(null);
  const [runEnvelope, setRunEnvelope] =
    useState<ApiEnvelope<ExampleRunData> | null>(null);
  const [selectedExampleId, setSelectedExampleId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<ResultTab>("markdown");

  useEffect(() => {
    let isCurrent = true;

    async function loadInitialState(): Promise<void> {
      setStatus("loading_catalogue");
      const [health, catalogue] = await Promise.all([getHealth(), listExamples()]);

      if (!isCurrent) {
        return;
      }

      setHealthEnvelope(health);
      setExamplesEnvelope(catalogue);
      setStatus(catalogue.data ? "ready" : "failed");
    }

    void loadInitialState();

    return () => {
      isCurrent = false;
    };
  }, []);

  const examples = examplesEnvelope?.data?.examples ?? [];

  async function handleRun(example: ExampleSummary): Promise<void> {
    setSelectedExampleId(example.id);
    setRunEnvelope(null);
    setActiveTab("markdown");
    setStatus("running");

    const envelope = await runExample(example.id);
    setRunEnvelope(envelope);
    setStatus(envelope.data ? "completed" : "failed");
  }

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">Local examples shell</p>
          <h1>Game Market Intelligence</h1>
        </div>
        <span className={status === "failed" ? "pill danger" : "pill ok"}>
          {statusLabel(status)}
        </span>
      </header>
      <div className="layout">
        <aside className="sidebar">
          <HealthPanel healthEnvelope={healthEnvelope} />
          <ExampleList
            examples={examples}
            selectedExampleId={selectedExampleId}
            status={status}
            onRun={(example) => {
              void handleRun(example);
            }}
          />
          <EnvelopeMessages
            warnings={examplesEnvelope?.warnings ?? []}
            errors={examplesEnvelope?.errors ?? []}
          />
        </aside>
        <ResultPanel
          status={status}
          runEnvelope={runEnvelope}
          activeTab={activeTab}
          onTabChange={setActiveTab}
        />
      </div>
    </main>
  );
}

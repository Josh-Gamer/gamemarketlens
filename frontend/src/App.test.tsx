import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import App from "./App";
import type {
  ApiEnvelope,
  ExampleRunData,
  ExamplesData,
  HealthData,
  JsonObject
} from "./types";

const healthEnvelope: ApiEnvelope<HealthData> = {
  data: {
    status: "ok",
    runtime: "local-only",
    capabilities: ["examples_catalogue", "example_run", "custom_preview", "custom_run"]
  },
  warnings: [],
  errors: []
};

const examplesEnvelope: ApiEnvelope<ExamplesData> = {
  data: {
    examples: [
      {
        id: "hades",
        label: "Hades bundled sample",
        description: "Bundled offline sample.",
        service_path: "sample"
      },
      {
        id: "trails-first-chapter",
        label: "Trails in the Sky 1st Chapter offline example pack",
        description: "Checked-in illustrative offline CSV/TXT example pack.",
        service_path: "custom"
      }
    ]
  },
  warnings: [],
  errors: []
};

const jsonExport: JsonObject = {
  schema_version: "3c.3",
  generated_at: "2026-07-10T00:00:00Z",
  provider_metadata: {
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    mode: "offline"
  },
  markdown: "# Hades report"
};

const runData: ExampleRunData = {
  example: examplesEnvelope.data!.examples[0],
  rendered_markdown: "# Hades report\n\nEvidence-backed summary.",
  json_export: jsonExport,
  run_metadata: {
    schema_version: "3c.3",
    generated_at: "2026-07-10T00:00:00Z",
    provider: "mock",
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    provider_mode: "offline"
  },
  analysis_trace: {
    provider: "mock",
    model: "deterministic-mock-v1"
  },
  executive_snapshot: {
    classification: "analysis/inference"
  },
  evidence_audit: [
    {
      item: "summary",
      resolved_evidence_ids: ["cmp-hades"]
    }
  ],
  source_register: [
    {
      source_label: "sample",
      evidence_ids: ["cmp-hades"]
    }
  ]
};

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

function installFetchMock(
  runEnvelope: ApiEnvelope<ExampleRunData> = {
    data: runData,
    warnings: [],
    errors: []
  },
  health: ApiEnvelope<HealthData> = healthEnvelope,
  examples: ApiEnvelope<ExamplesData> = examplesEnvelope
): void {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const path = String(input);

      if (path === "/api/health") {
        return Promise.resolve(jsonResponse(health));
      }

      if (path === "/api/examples") {
        return Promise.resolve(jsonResponse(examples));
      }

      if (path === "/api/examples/hades/run") {
        return Promise.resolve(
          jsonResponse(runEnvelope, runEnvelope.data ? 200 : 500)
        );
      }

      if (path === "/api/examples/trails-first-chapter/run") {
        const data = runEnvelope.data ? {
          ...runEnvelope.data,
          example: examplesEnvelope.data!.examples[1],
          rendered_markdown: "# Trails report\n\nEvidence-backed Trails summary."
        } : null;
        return Promise.resolve(
          jsonResponse({ ...runEnvelope, data }, data ? 200 : 500)
        );
      }

      return Promise.resolve(
        jsonResponse(
          {
            data: null,
            warnings: [],
            errors: [
              {
                category: "unknown_example_id",
                message: "Unknown example ID.",
                field: "example_id"
              }
            ]
          },
          404
        )
      );
    })
  );
}

async function renderCompletedHadesExample(): Promise<void> {
  installFetchMock();
  render(<App />);
  fireEvent.click(
    await screen.findByRole("button", { name: /run hades bundled sample/i })
  );
  expect(await screen.findAllByText("Completed")).not.toHaveLength(0);
}

// Focused runs stay well below this limit; the suite budget only absorbs observed
// Windows full-parallel worker and heavy-DOM scheduling delay without changing
// assertions, production behavior, or parallel configuration.
describe("App", { timeout: 15_000 }, () => {
  it("renders backend health success and the examples catalogue", async () => {
    installFetchMock();

    render(<App />);

    expect(await screen.findByText("Backend ok")).toBeInTheDocument();
    expect(screen.getByText("Hades bundled sample")).toBeInTheDocument();
    expect(screen.getByText(
      "examples_catalogue, example_run, custom_preview, custom_run"
    )).toBeInTheDocument();
    expect(
      screen.getByText("Trails in the Sky 1st Chapter offline example pack")
    ).toBeInTheDocument();
  });

  it("renders a safe backend health failure state", async () => {
    installFetchMock(
      { data: runData, warnings: [], errors: [] },
      {
        data: null,
        warnings: [],
        errors: [
          {
            category: "network_error",
            message: "The local backend is unavailable.",
            field: null
          }
        ]
      }
    );

    render(<App />);

    expect(
      await screen.findByText("The local backend is unavailable.")
    ).toBeInTheDocument();
    expect(screen.getByText("Backend unavailable")).toBeInTheDocument();
  });

  it("renders successful example metadata and JSON export", async () => {
    await renderCompletedHadesExample();

    const metadata = screen.getByLabelText("Run metadata");
    expect(within(metadata).getByText("Schema")).toBeInTheDocument();
    expect(within(metadata).getByText("3c.3")).toBeInTheDocument();
    expect(within(metadata).getByText("mock")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "JSON" }));
    expect(screen.getByText(/"schema_version": "3c.3"/)).toBeInTheDocument();
    expect(screen.getAllByRole("tab", { name: /Markdown|JSON|Trace|Audit|Sources/ })).toHaveLength(5);
    expect(screen.queryByRole("tab", { name: "Executive Snapshot" })).not.toBeInTheDocument();
  });

  it("renders successful example trace, audit, and sources", async () => {
    await renderCompletedHadesExample();

    fireEvent.click(screen.getByRole("tab", { name: "Trace" }));
    expect(screen.getByRole("heading", { name: "Analysis Trace" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Executive Snapshot" })).toBeInTheDocument();
    expect(screen.getByText(/"provider": "mock"/)).toBeInTheDocument();
    expect(screen.getByText(/"classification": "analysis\/inference"/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Audit" }));
    expect(screen.getByText(/"resolved_evidence_ids"/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Sources" }));
    expect(screen.getByText(/"source_label": "sample"/)).toBeInTheDocument();
  });

  it("renders warning envelopes from example runs", async () => {
    installFetchMock({

      data: runData,
      warnings: [
        {
          category: "review_note",
          message: "Check citation coverage."
        }
      ],
      errors: []
    });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: /run hades bundled sample/i })
    );

    expect(await screen.findByText("review_note")).toBeInTheDocument();
    expect(screen.getByText("Check citation coverage.")).toBeInTheDocument();
  });

  it("runs the Trails example through the existing Examples flow", async () => {
    installFetchMock();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", {
      name: /run trails in the sky 1st chapter offline example pack/i
    }));
    expect(await screen.findByRole("heading", {
      name: "Trails in the Sky 1st Chapter offline example pack"
    })).toBeInTheDocument();
    expect(screen.getByText(/Evidence-backed Trails summary/)).toBeInTheDocument();
  });

  it("clears a completed Example result while a rerun is pending", async () => {
    let runCount = 0;
    let resolveRerun!: (response: Response) => void;
    const rerun = new Promise<Response>((resolve) => { resolveRerun = resolve; });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/health") return Promise.resolve(jsonResponse(healthEnvelope));
      if (path === "/api/examples") return Promise.resolve(jsonResponse(examplesEnvelope));
      if (path === "/api/examples/hades/run") {
        runCount += 1;
        if (runCount === 1) {
          return Promise.resolve(jsonResponse({ data: runData, warnings: [], errors: [] }));
        }
        return rerun;
      }
      return Promise.resolve(jsonResponse({ data: null, warnings: [], errors: [] }, 404));
    }));
    render(<App />);
    const runButton = await screen.findByRole("button", { name: /run hades bundled sample/i });
    fireEvent.click(runButton);
    expect(await screen.findByText(/Evidence-backed summary/)).toBeInTheDocument();
    fireEvent.click(runButton);
    expect(await screen.findByText("Running example")).toBeInTheDocument();
    expect(screen.queryByText(/Evidence-backed summary/)).not.toBeInTheDocument();
    await act(async () => {
      resolveRerun(jsonResponse({ data: runData, warnings: [], errors: [] }));
    });
    expect(await screen.findByText(/Evidence-backed summary/)).toBeInTheDocument();
  });

  it("renders failed example envelopes without unsafe details", async () => {
    installFetchMock({
      data: null,
      warnings: [],
      errors: [
        {
          category: "analysis_failed",
          message: "The selected example could not be analyzed.",
          field: "example_id"
        }
      ]
    });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: /run hades bundled sample/i })
    );

    expect(await screen.findAllByText("Failed")).not.toHaveLength(0);
    expect(
      screen.getByText("The selected example could not be analyzed.")
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Traceback");
    expect(document.body.textContent).not.toContain("OPENAI_API_KEY");
  });

  it("provides accessible four-mode keyboard navigation without unapproved controls", async () => {
    installFetchMock();

    render(<App />);

    await screen.findByText("Hades bundled sample");
    const examplesTab = screen.getByRole("tab", { name: "Examples" });
    const customTab = screen.getByRole("tab", { name: "Custom Analysis" });
    const manualTab = screen.getByRole("tab", { name: "Manual Intake" });
    const projectsTab = screen.getByRole("tab", { name: "Project Records" });
    expect(examplesTab).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(examplesTab, { key: "End" });
    expect(projectsTab).toHaveAttribute("aria-selected", "true");
    expect(projectsTab).toHaveFocus();
    fireEvent.keyDown(projectsTab, { key: "ArrowLeft" });
    expect(manualTab).toHaveAttribute("aria-selected", "true");
    expect(manualTab).toHaveFocus();
    fireEvent.keyDown(manualTab, { key: "ArrowLeft" });
    expect(customTab).toHaveAttribute("aria-selected", "true");
    expect(customTab).toHaveFocus();
    expect(screen.queryByText(/run history/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/snapshot retention/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/save current run/i)).not.toBeInTheDocument();
  });
});

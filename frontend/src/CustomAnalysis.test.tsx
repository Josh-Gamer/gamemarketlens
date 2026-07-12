import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import type {
  ApiEnvelope, CustomPreviewData, CustomRunData, ExamplesData, HealthData
} from "./types";

const health: ApiEnvelope<HealthData> = {
  data: { status: "ok", runtime: "local-only", capabilities: ["examples_catalogue", "example_run", "custom_preview", "custom_run"] },
  warnings: [], errors: []
};
const examples: ApiEnvelope<ExamplesData> = {
  data: { examples: [{ id: "hades", label: "Hades bundled sample", description: "Offline sample.", service_path: "sample" }] },
  warnings: [], errors: []
};
const previewData: CustomPreviewData = {
  operation: "custom_preview",
  input_review: {
    project_title: "Custom test",
    competitor: {
      display_label: "competitors.csv", input_kind: "CSV", record_count: 2,
      required_columns: { present: ["name", "genre"], missing: [] },
      source_label_coverage: { present_count: 2, total_count: 2 },
      source_metadata: { source_type_column_present: true, source_type_values_present: true, status: "Present" }
    },
    feedback: {
      display_label: "feedback.txt", input_kind: "TXT", record_count: 3,
      source_label_coverage: { present_count: 3, total_count: 3 },
      source_metadata: { columns_recognized: [], values_present: false, status: "Not applicable for TXT input" }
    },
    context: {
      fields: [{ label: "Target market", value: "North America", supplied: true }],
      supplied_fields: ["Target market"], missing_fields: ["Genre", "Audience"]
    }
  },
  metadata: { upload_lifecycle: "request_scoped", analysis_executed: false, provider_called: false, persistence: "none" }
};
const runData: CustomRunData = {
  operation: "custom_run", rendered_markdown: "# Custom completed\n\nSERVER_RETURNED_SENTINEL",
  json_export: { schema_version: "3c.3", markdown: "# Custom completed\n\nSERVER_RETURNED_SENTINEL" },
  run_metadata: { schema_version: "3c.3", generated_at: "2026-07-11T00:00:00Z", provider: "mock", model: "mock", prompt_version: "v1", provider_mode: "offline" },
  analysis_trace: { provider: "mock" }, executive_snapshot: { classification: "analysis/inference" },
  evidence_audit: [], source_register: []
};
function response(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}
type FetchHandler = (init: RequestInit) => Promise<Response>;
interface FetchHandlers { preview?: FetchHandler; run?: FetchHandler }
function installFetch(
  preview: ApiEnvelope<CustomPreviewData> = { data: previewData, warnings: [], errors: [] },
  run: ApiEnvelope<CustomRunData> = { data: runData, warnings: [], errors: [] },
  handlers: FetchHandlers = {}
) {
  const mock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/health") return Promise.resolve(response(health));
    if (path === "/api/examples") return Promise.resolve(response(examples));
    if (path === "/api/custom/preview") {
      return handlers.preview?.(init ?? {}) ?? Promise.resolve(response(preview, preview.data ? 200 : 400));
    }
    if (path === "/api/custom/run") {
      return handlers.run?.(init ?? {}) ?? Promise.resolve(response(run, run.data ? 200 : 500));
    }
    return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}
async function openCustom() {
  await screen.findByText("Backend ok");
  fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
}
function files(raw = "BROWSER_RAW_SENTINEL") {
  const competitors = new File([raw], "competitors.csv");
  const feedback = new File([raw], "feedback.txt");
  fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [competitors] } });
  fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [feedback] } });
  return { competitors, feedback };
}

function fillRequired(): void {
  fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
  files();
}
function fillAllFields(): void {
  fillRequired();
  for (const [label, value] of [
    ["Target market", "North America"], ["Platforms", "PC"], ["Genre", "Action"],
    ["Audience", "Core"], ["Business question", "Should we launch?"]
  ]) fireEvent.change(screen.getByLabelText(label), { target: { value } });
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((onResolve, onReject) => {
    resolve = onResolve; reject = onReject;
  });
  return { promise, resolve, reject };
}
describe("Custom Analysis workflow", () => {
  it("preserves draft state and sends only declared FormData with exact Files", async () => {
    const fetchMock = installFetch(); render(<App />); await openCustom();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
    fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "North America" } });
    const selected = files();
    fireEvent.click(screen.getByRole("tab", { name: "Examples" }));
    fireEvent.click(screen.getByRole("tab", { name: "Custom Analysis" }));
    expect(screen.getByLabelText("Title")).toHaveValue("Custom test");
    expect(document.body.textContent).not.toContain("BROWSER_RAW_SENTINEL");
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(await screen.findByText("Current preview")).toBeInTheDocument();
    expect(screen.getByText(/factual input recognition only/i)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([path]) => String(path) === "/api/custom/preview");
    const init = call?.[1] as RequestInit; const form = init.body as FormData;
    expect([...form.keys()]).toEqual(["title", "competitors", "feedback", "target_market"]);
    expect(form.get("competitors")).toBe(selected.competitors);
    expect(form.get("feedback")).toBe(selected.feedback);
    expect(new Headers(init.headers).has("Content-Type")).toBe(false);
  });
  it("makes edit then revert stale, runs reviewed snapshot, preserves result, and resets", async () => {
    installFetch(); render(<App />); await openCustom();
    const title = screen.getByLabelText("Title");
    fireEvent.change(title, { target: { value: "Custom test" } }); files();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.change(title, { target: { value: "Changed" } }); fireEvent.change(title, { target: { value: "Custom test" } });
    expect(screen.getByText("Inputs changed — review again")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs again" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    expect(await screen.findByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();
    fireEvent.change(title, { target: { value: "New draft" } });
    expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    expect(title).toHaveValue(""); expect(screen.queryByText("SERVER_RETURNED_SENTINEL")).not.toBeInTheDocument();
  });
  it("supports feedback CSV field errors and metadata-only local limits", async () => {
    installFetch({ data: null, warnings: [], errors: [{ category: "input_validation", message: "Feedback structure is invalid.", field: "feedback" }] });
    render(<App />); await openCustom();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Custom test" } });
    fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "x".repeat(501) } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File([], "empty.csv")] } });
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [new File(["x"], "feedback.csv")] } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(screen.getByText("501/500")).toHaveClass("over");
    expect(screen.getByText("Use 500 characters or fewer.")).toBeInTheDocument();
    expect(screen.getByText("The selected file is empty.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "North America" } });
    fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File(["x"], "competitors.csv")] } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    const fieldAlert = await screen.findByRole("alert");
    expect(fieldAlert).toHaveTextContent("Feedback structure is invalid.");
    expect(screen.getByText("input_validation")).toBeInTheDocument();
  });
  it("shows missing required metadata errors without creating a preview request", async () => {
    const fetchMock = installFetch(); render(<App />); await openCustom();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(screen.getByText("Title is required.")).toBeInTheDocument();
    expect(screen.getByText("Choose a competitor CSV.")).toBeInTheDocument();
    expect(screen.getByText("Choose a feedback TXT or CSV.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/custom/preview")).toBe(false);
  });

  const staleEdits: Array<[string, () => void]> = [
    ["title", () => fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Changed" } })],
    ["target_market", () => fireEvent.change(screen.getByLabelText("Target market"), { target: { value: "Europe" } })],
    ["platforms", () => fireEvent.change(screen.getByLabelText("Platforms"), { target: { value: "Switch" } })],
    ["genre", () => fireEvent.change(screen.getByLabelText("Genre"), { target: { value: "RPG" } })],
    ["audience", () => fireEvent.change(screen.getByLabelText("Audience"), { target: { value: "Broad" } })],
    ["business_question", () => fireEvent.change(screen.getByLabelText("Business question"), { target: { value: "How?" } })],
    ["competitor replacement", () => fireEvent.change(screen.getByLabelText("Competitor CSV"), { target: { files: [new File(["new"], "replacement.csv")] } })],
    ["feedback replacement", () => fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), { target: { files: [new File(["new"], "replacement.txt")] } })],
    ["competitor removal", () => fireEvent.click(screen.getByRole("button", { name: "Remove competitor file" }))],
    ["feedback removal", () => fireEvent.click(screen.getByRole("button", { name: "Remove feedback file" }))]
  ];

  it.each(staleEdits)("invalidates the current preview after %s", async (_name, mutate) => {
    installFetch(); render(<App />); await openCustom(); fillAllFields();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await screen.findByText("Current preview");
    mutate();
    expect(screen.getByText("Inputs changed — review again")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a replaced preview and restores readiness only from the newer preview", async () => {
    const first = deferred<Response>();
    const second = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { preview: async () => {
      calls += 1; return calls === 1 ? first.promise : second.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Newer title" } });
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    await act(async () => { second.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(await screen.findByText("Current preview")).toBeInTheDocument();
    await act(async () => { first.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(screen.getByText("Current preview")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeEnabled();
  });

  it("ignores a late preview after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({ data: previewData, warnings: [], errors: [] })); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a late preview backend error envelope after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({
      data: null,
      warnings: [{ category: "stale_preview_warning", message: "Old preview warning." }],
      errors: [
        { category: "input_validation", message: "Old preview title error.", field: "title" },
        { category: "preview_failed", message: "Old preview operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old preview|stale_preview_warning|preview_failed/)).not.toBeInTheDocument();
    expect(screen.queryByText(/network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("ignores a late ordinary preview exception after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { preview: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.reject(new Error("Old preview network failure.")); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old preview|network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it("cancels a pending review without surfacing its intentional abort", async () => {
    const pending = deferred<Response>();
    let signal: AbortSignal | undefined;
    installFetch(undefined, undefined, { preview: async (init) => {
      signal = init.signal as AbortSignal; return pending.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel review" }));
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.reject(new DOMException("cancelled", "AbortError")); });
    expect(screen.queryByText(/network_error|invalid_backend_response/)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Current preview")).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByLabelText("Title")).toHaveValue("Custom test");
    expect(screen.getByText(/competitors\.csv —/)).toBeInTheDocument();
    expect(screen.getByText(/feedback\.txt —/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Review inputs" })).toBeEnabled();
  });

  it("keeps run B active when run A abort arrives late and prevents double submit", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    const fetchMock = installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.reject(new DOMException("cancelled", "AbortError")); });
    const running = screen.getByRole("button", { name: "Running…" });
    expect(running).toBeDisabled();
    fireEvent.click(running);
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/custom/run")).toHaveLength(2);
    await act(async () => { runB.resolve(response({ data: runData, warnings: [], errors: [] })); });
    expect(await screen.findByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();
  });

  it("keeps run B authoritative when run A succeeds late", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    const staleA = {
      ...runData,
      rendered_markdown: "# Stale A\n\nRUN_A_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Stale A\n\nRUN_A_SENTINEL" }
    };
    const currentB = {
      ...runData,
      rendered_markdown: "# Current B\n\nRUN_B_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Current B\n\nRUN_B_SENTINEL" }
    };
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.resolve(response({
      data: staleA,
      warnings: [{ category: "stale_run_warning", message: "Old run warning." }],
      errors: []
    })); });
    expect(screen.queryByText(/RUN_A_SENTINEL|Old run warning|stale_run_warning/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    expect(screen.getByLabelText("Title")).toBeDisabled();
    await act(async () => { runB.resolve(response({ data: currentB, warnings: [], errors: [] })); });
    expect(await screen.findByText(/RUN_B_SENTINEL/)).toBeInTheDocument();
    expect(screen.queryByText(/RUN_A_SENTINEL|Old run warning/)).not.toBeInTheDocument();
  });

  it("keeps run B authoritative when run A returns a backend error late", async () => {
    const runA = deferred<Response>(); const runB = deferred<Response>();
    let calls = 0;
    installFetch(undefined, undefined, { run: async () => {
      calls += 1; return calls === 1 ? runA.promise : runB.promise;
    }});
    const currentB = {
      ...runData,
      rendered_markdown: "# Current B\n\nRUN_B_ERROR_CASE_SENTINEL",
      json_export: { ...runData.json_export, markdown: "# Current B\n\nRUN_B_ERROR_CASE_SENTINEL" }
    };
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(await screen.findByRole("button", { name: "Cancel run" }));
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await act(async () => { runA.resolve(response({
      data: null,
      warnings: [{ category: "stale_run_warning", message: "Old run warning." }],
      errors: [
        { category: "input_validation", message: "Old run title error.", field: "title" },
        { category: "run_failed", message: "Old run operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.queryByText(/Old run|stale_run_warning|run_failed/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel run" })).toBeEnabled();
    expect(screen.getByText("Preview: current. Run: running.")).toBeInTheDocument();
    await act(async () => { runB.resolve(response({ data: currentB, warnings: [], errors: [] })); });
    expect(await screen.findByText(/RUN_B_ERROR_CASE_SENTINEL/)).toBeInTheDocument();
    expect(screen.queryByText(/Old run title error|Old run operation error/)).not.toBeInTheDocument();
  });

  it.each(["success", "error"])("ignores late run %s after reset", async (outcome) => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { run: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => {
      if (outcome === "success") pending.resolve(response({ data: runData, warnings: [], errors: [] }));
      else pending.reject(new Error("raw path C:\\secret"));
    });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL/)).not.toBeInTheDocument();
    expect(screen.queryByText(/network_error|C:\\secret/)).not.toBeInTheDocument();
  });

  it("ignores a late run backend error envelope after reset", async () => {
    const pending = deferred<Response>();
    installFetch(undefined, undefined, { run: async () => pending.promise });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    fireEvent.click(screen.getByRole("button", { name: "Start new analysis" }));
    await act(async () => { pending.resolve(response({
      data: null,
      warnings: [{ category: "stale_run_warning", message: "Old reset run warning." }],
      errors: [
        { category: "input_validation", message: "Old reset title error.", field: "title" },
        { category: "run_failed", message: "Old reset operation error.", field: null }
      ]
    }, 400)); });
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.queryByText(/competitors\.csv —|feedback\.txt —/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old reset|stale_run_warning|run_failed/)).not.toBeInTheDocument();
    expect(screen.queryByText(/SERVER_RETURNED_SENTINEL|Current preview/)).not.toBeInTheDocument();
    expect(screen.getByText("Preview: idle. Run: idle.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  });

  it.each(["preview", "run"])("aborts pending %s on unmount without rendering an error", async (kind) => {
    const pending = deferred<Response>();
    let signal: AbortSignal | undefined;
    const handler: FetchHandler = async (init) => {
      signal = init.signal as AbortSignal; return pending.promise;
    };
    installFetch(undefined, undefined, kind === "preview" ? { preview: handler } : { run: handler });
    const view = render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    if (kind === "run") {
      await screen.findByText("Current preview");
      fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    }
    view.unmount();
    expect(signal?.aborted).toBe(true);
    await act(async () => { pending.reject(new DOMException("cancelled", "AbortError")); });
    expect(document.body).toHaveTextContent("");
  });

  it("clears old preview field errors when the file changes", async () => {
    installFetch({ data: null, warnings: [], errors: [
      { category: "input_validation", message: "Old feedback error.", field: "feedback" }
    ] });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    const previewAlert = await screen.findByRole("alert");
    expect(previewAlert).toHaveTextContent("Old feedback error.");
    fireEvent.change(screen.getByLabelText("Player feedback TXT or CSV"), {
      target: { files: [new File(["new"], "replacement.txt")] }
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("preserves the completed result while clearing a later run error on edit and re-preview", async () => {
    let calls = 0;
    const completedWarning = { category: "review_note", message: "Completed warning." };
    const failure = { data: null, warnings: [], errors: [
      { category: "input_validation", message: "Old run title error.", field: "title" }
    ] };
    installFetch(undefined, undefined, { run: async () => {
      calls += 1;
      return calls === 1
        ? response({ data: runData, warnings: [completedWarning], errors: [] })
        : response(failure, 400);
    }});
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    expect(await screen.findByText(/SERVER_RETURNED_SENTINEL/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    const runAlert = await screen.findByRole("alert");
    expect(runAlert).toHaveTextContent("Old run title error.");
    expect(screen.getByText("Completed warning.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Revised draft" } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument();
    expect(screen.getByText("Completed warning.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs again" }));
    await screen.findByText("Current preview");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("renders an unknown Custom category safely", async () => {
    installFetch({ data: null, warnings: [], errors: [
      { category: "future_safe_category", message: "Safe future message.", field: null }
    ] });
    render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" }));
    expect(await screen.findByText("future_safe_category")).toBeInTheDocument();
    expect(screen.getByText("Safe future message.")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Traceback");
  });

  it("does not read File contents, use browser storage, or call unapproved endpoints", async () => {
    const fileReader = vi.fn(); vi.stubGlobal("FileReader", fileReader);
    const text = vi.fn(); const arrayBuffer = vi.fn();
    Object.defineProperty(File.prototype, "text", { configurable: true, value: text });
    Object.defineProperty(File.prototype, "arrayBuffer", { configurable: true, value: arrayBuffer });
    const storageGet = vi.spyOn(Storage.prototype, "getItem");
    const storageSet = vi.spyOn(Storage.prototype, "setItem");
    const indexedOpen = vi.fn(); vi.stubGlobal("indexedDB", { open: indexedOpen });
    const fetchMock = installFetch(); render(<App />); await openCustom(); fillRequired();
    fireEvent.click(screen.getByRole("button", { name: "Review inputs" })); await screen.findByText("Current preview");
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" })); await screen.findByText(/SERVER_RETURNED_SENTINEL/);
    expect(fileReader).not.toHaveBeenCalled(); expect(text).not.toHaveBeenCalled(); expect(arrayBuffer).not.toHaveBeenCalled();
    expect(storageGet).not.toHaveBeenCalled(); expect(storageSet).not.toHaveBeenCalled(); expect(indexedOpen).not.toHaveBeenCalled();
    const allowed = new Set(["/api/health", "/api/examples", "/api/custom/preview", "/api/custom/run"]);
    expect(fetchMock.mock.calls.every(([path]) => allowed.has(String(path)))).toBe(true);
    expect(screen.getByRole("tab", { name: "Project Records" })).toBeInTheDocument();
    for (const name of [/run history/i, /provider selector/i, /model selector/i, /api key/i, /connector/i]) {
      expect(screen.queryByText(name)).not.toBeInTheDocument();
    }
    await waitFor(() => expect(screen.getByRole("heading", { name: "Custom test" })).toBeInTheDocument());
    delete (File.prototype as unknown as { text?: unknown }).text;
    delete (File.prototype as unknown as { arrayBuffer?: unknown }).arrayBuffer;
  });
});

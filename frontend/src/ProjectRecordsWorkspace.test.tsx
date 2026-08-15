import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
import type {
  ApiEnvelope,
  ProjectDecisionContextData,
  ProjectListData,
  ProjectShowData
} from "./types";

function response(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { headers: { "Content-Type": "application/json" }, status });
}

function envelope<T>(data: T): ApiEnvelope<T> {
  return { data, warnings: [], errors: [] };
}

const projects: ProjectListData = {
  operation: "project_list",
  projects: [
    { project_id: "project-alpha", title: "Project Alpha", created_at: "2026-07-12T09:00:00Z", updated_at: "2026-07-12T10:00:00Z", run_count: 1 },
    { project_id: "project-beta", title: "Project Beta", created_at: "2026-07-12T08:00:00Z", updated_at: "2026-07-12T11:00:00Z", run_count: 1 }
  ]
};

function showData(projectId = "project-alpha", title = "Project Alpha", withReview = true): ProjectShowData {
  return {
    operation: "project_show",
    project: {
      project_id: projectId, title, created_at: "2026-07-12T09:00:00Z", updated_at: "2026-07-12T10:00:00Z",
      context: { target_market: "North America", platforms: ["PC"], genre: "Action", audience: "Core players", business_question: "What should be reviewed?" },
      inputs: [{ reference_id: "competitors", kind: "competitor_csv", display_label: "Competitor CSV upload", last_known_safe_metadata: { extension: ".csv" } }],
      runs: [{
        run_id: `run-${projectId}`, created_at: "2026-07-12T10:00:00Z", provider_mode: "offline", public_json_schema_version: "3c.3",
        provider: "mock", model: "deterministic-mock-v1", prompt_version: "mock-competitor-summary-v1",
        decision_continuity_available: false,
        input_review_metadata: withReview ? {
          competitor_input_kind: "CSV", feedback_input_kind: "TXT", competitor_record_count: 2, feedback_record_count: 4,
          required_competitor_columns_present: ["name"], required_competitor_columns_missing: [], competitor_source_type_status: "not_supplied",
          competitor_source_label_coverage: { present_count: 2, total_count: 2 }, feedback_source_metadata_columns_present: [],
          feedback_source_metadata_status: "not_applicable_for_txt", feedback_source_label_coverage: { present_count: 4, total_count: 4 },
          supplied_project_context_fields: ["Target market"], missing_project_context_fields: ["Genre"]
        } : null
      }]
    }
  };
}

function decisionData(
  projectId = "project-alpha",
  title = "Project Alpha",
  runId = `run-${projectId}`
): ProjectDecisionContextData {
  const trace = {
    generated_at: "2026-07-12T10:00:00Z",
    provider: "mock" as const,
    model: "deterministic-mock-v1",
    prompt_version: "mock-competitor-summary-v1",
    feedback_analyzer_version: "deterministic-keyword-rules-v1",
    opportunity_risk_analyzer_version: "deterministic-opportunity-risk-rules-v1",
    recommendation_candidate_analyzer_version: "deterministic-recommendation-candidate-rules-v1",
    executive_snapshot_analyzer_version: "deterministic-executive-snapshot-v1"
  };
  const run = {
    ...showData(projectId, title).project.runs[0],
    run_id: runId,
    decision_continuity_available: true
  };
  return {
    operation: "project_run_decision_context",
    project: { project_id: projectId, title },
    run,
    snapshot: {
      snapshot_version: 1,
      snapshot_id: `snapshot-${projectId}`,
      project_id: projectId,
      run_id: runId,
      projection_kind: "decision_context_v1",
      captured_at: "2026-07-12T10:05:00Z",
      analysis_generated_at: "2026-07-12T10:00:00Z",
      source_public_json_schema_version: "3c.3",
      safe_analysis_trace: trace,
      scope_summary: {
        project_name: title,
        target_market: "North America",
        platforms: ["PC"],
        genre: "Action",
        audience: "Core players",
        business_question: "What should be reviewed?",
        competitor_count: 1,
        feedback_count: 1,
        game_source_label: "Supplied brief"
      },
      opportunities: [{
        item_key: "opportunity:0",
        family: "opportunity",
        original_index: 0,
        title: "Duplicate historical title",
        analysis: "Historical generated analysis sentinel",
        evidence_ids: ["cmp-111111111111", "fb-222222222222"]
      }],
      risks: [],
      recommendations: [{
        item_key: "recommendation:0",
        family: "recommendation",
        original_index: 0,
        title: "Duplicate historical title",
        recommendation_type: "research_followup_candidate",
        rationale: "Historical rationale",
        caveat: "Historical caveat",
        supporting_evidence_ids: ["fb-222222222222"],
        derived_from: ["Generated context only"]
      }],
      competitor_evidence: [{
        evidence_id: "cmp-111111111111",
        name: "Historical competitor",
        genre: "Action",
        platforms: ["PC"],
        positioning: "Fast runs",
        differentiators: ["Variety"],
        source_label: "Competitor CSV",
        source_url: "https://example.invalid/competitor",
        source_type: "store page"
      }],
      feedback_evidence: [{
        evidence_id: "fb-222222222222",
        text: "Historical feedback evidence sentinel",
        source_label: "Feedback TXT",
        source_url: null,
        source_type: null
      }]
    },
    decision: {
      decision_version: 1,
      decision_id: `decision-${projectId}`,
      snapshot_id: `snapshot-${projectId}`,
      revision: 1,
      items: [
        { item_key: "opportunity:0", disposition: "advance", note: "  Historical note sentinel\n" },
        { item_key: "recommendation:0", disposition: "not_assessed", note: "" }
      ]
    },
    retention: {
      storage_format: "plaintext_json",
      application_layer_encryption: false,
      sensitive_contents: ["analyst_notes", "referenced_normalized_evidence"],
      retained_until: "explicit_project_or_internal_run_deletion",
      automatic_ttl: false,
      backup_or_cloud_sync_outside_application_control: true,
      secure_erase_guaranteed: false,
      raw_upload_files_stored: false,
      full_report_exports_stored: false
    }
  };
}

function installHappyFetch(withReview = true) {
  const mock = vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
    if (path === "/api/projects/project-alpha") return Promise.resolve(response(envelope(showData("project-alpha", "Project Alpha", withReview))));
    if (path === "/api/projects/project-beta") return Promise.resolve(response(envelope(showData("project-beta", "Project Beta"))));
    return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

describe("Project Records workspace", () => {
  it("renders root-not-configured and empty states safely", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({
      data: null, warnings: [], errors: [{ category: "persistence_root", message: "Restart the local backend with an explicit project storage root.", field: null }]
    }, 503)));
    const view = render(<ProjectRecordsWorkspace />);
    expect(await screen.findByText("Restart the local backend with an explicit project storage root.")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/C:\\|storage_internal_reference|\.codex/i);
    view.unmount();

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(envelope({ operation: "project_list", projects: [] }))));
    render(<ProjectRecordsWorkspace />);
    expect(await screen.findByText("No Custom Analysis records were found.")).toBeInTheDocument();
  });

  it("loads guarded detail and hands off that exact safe record without a second request", async () => {
    const fetchMock = installHappyFetch();
    const onHandoff = vi.fn();
    render(<ProjectRecordsWorkspace onRequestContextHandoff={onHandoff} />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    expect(await screen.findByRole("heading", { name: "Project Alpha" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Open saved decision/ }))
      .not.toBeInTheDocument();
    expect(screen.getByText("North America")).toBeInTheDocument();
    expect(screen.getByText("Competitor CSV upload")).toBeInTheDocument();
    expect(screen.getByText("Public JSON schema")).toBeInTheDocument();
    expect(screen.getByText("Input review metadata")).toBeInTheDocument();
    expect(screen.getByText("Competitors: 2 CSV records")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Use context in Custom Analysis" }));
    expect(onHandoff).toHaveBeenCalledOnce();
    expect(onHandoff).toHaveBeenCalledWith(showData().project);
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/projects/project-alpha")).toHaveLength(1);
    for (const forbidden of ["storage_internal_reference", "save current", "download snapshot", "localStorage"]) {
      expect(document.body.textContent).not.toContain(forbidden);
    }
  });

  it("disables saved-context handoff while another metadata save is pending", async () => {
    installHappyFetch(); const onHandoff = vi.fn();
    render(<ProjectRecordsWorkspace handoffDisabled handoffDisabledReason="Finish the metadata save first."
      onRequestContextHandoff={onHandoff} />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    await screen.findByRole("heading", { name: "Project Alpha" });
    const handoff = screen.getByRole("button", { name: "Use context in Custom Analysis" });
    expect(handoff).toBeDisabled();
    expect(screen.getByText("Finish the metadata save first.")).toBeInTheDocument();
    fireEvent.click(handoff);
    expect(onHandoff).not.toHaveBeenCalled();
  });

  it("renders the older-record not-stored fallback", async () => {
    installHappyFetch(false);
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    expect(await screen.findByText("Input review metadata was not stored for this older record.")).toBeInTheDocument();
  });

  it("rejects invalid backend project payloads and keeps private fields out of the DOM", async () => {
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      if (String(input) === "/api/projects") return Promise.resolve(response(envelope(projects)));
      const unsafe = showData();
      return Promise.resolve(response(envelope({ ...unsafe, project: { ...unsafe.project, storage_internal_reference: "C:\\private\\record.json" } })));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    expect(await screen.findByText("The local backend returned an unreadable response.")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("C:\\private");
  });

  it("renders a safe network error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Traceback C:\\private\\secret.env")));
    render(<ProjectRecordsWorkspace />);
    expect(await screen.findByText("The local backend is unavailable. Start the local backend and try again.")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Traceback");
  });

  it("keeps handoff unavailable while pending and ignores late detail A after B", async () => {
    const alpha = deferred<Response>();
    const beta = deferred<Response>();
    const onHandoff = vi.fn();
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path.endsWith("project-alpha")) return alpha.promise;
      return beta.promise;
    }));
    render(<ProjectRecordsWorkspace onRequestContextHandoff={onHandoff} />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    expect(screen.queryByRole("button", { name: "Use context in Custom Analysis" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Project Beta/ }));
    beta.resolve(response(envelope(showData("project-beta", "Project Beta"))));
    expect(await screen.findByRole("heading", { name: "Project Beta" })).toBeInTheDocument();
    alpha.resolve(response(envelope(showData("project-alpha", "Project Alpha"))));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Project Beta" })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Use context in Custom Analysis" }));
    expect(onHandoff).toHaveBeenCalledWith(showData("project-beta", "Project Beta").project);
  });

  it("aborts the pending list request on unmount", async () => {
    let signal: AbortSignal | null = null;
    vi.stubGlobal("fetch", vi.fn((_input: RequestInfo | URL, init?: RequestInit) => {
      signal = init?.signal as AbortSignal;
      return new Promise<Response>(() => undefined);
    }));
    const view = render(<ProjectRecordsWorkspace />);
    await waitFor(() => expect(signal).not.toBeNull());
    view.unmount();
    expect(signal!.aborted).toBe(true);
  });

  it("requires confirmation, deletes, refreshes, and clears selection", async () => {
    let listCalls = 0;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/projects") {
        listCalls += 1;
        return Promise.resolve(response(envelope(listCalls === 1 ? projects : { operation: "project_list", projects: [] })));
      }
      if (path.endsWith("project-alpha") && init?.method === "DELETE") return Promise.resolve(response(envelope({
        operation: "project_delete", project_id: "project-alpha", deleted: true,
        deleted_scope: "storage_owned_project_run_and_decision_context_records"
      })));
      if (path.endsWith("/decision-context")) {
        return Promise.resolve(response(envelope(decisionData())));
      }
      const detail = showData();
      detail.project.runs[0].decision_continuity_available = true;
      return Promise.resolve(response(envelope(detail)));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Open saved decision/ }));
    expect(await screen.findByText("Historical feedback evidence sentinel")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("searchbox", { name: "Find within saved decision context" }), {
      target: { value: "Historical note sentinel" }
    });
    const deleteButton = await screen.findByRole("button", { name: "Delete Custom Analysis record" });
    expect(deleteButton).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /Confirm deletion/ }));
    expect(deleteButton).toBeEnabled();
    fireEvent.click(deleteButton);
    expect(await screen.findByText("No Custom Analysis records were found.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Project Alpha" })).not.toBeInTheDocument();
    expect(screen.queryByRole("searchbox", { name: "Find within saved decision context" }))
      .not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("heading", { name: "Custom Analysis records" })).toHaveFocus());
  });

  it("keeps the selected project visible after a failed delete", async () => {
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (init?.method === "DELETE") return Promise.resolve(response({
        data: null, warnings: [], errors: [{ category: "project_record", message: "The project record could not be deleted safely.", field: "project_id" }]
      }, 500));
      return Promise.resolve(response(envelope(showData())));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    await screen.findByRole("heading", { name: "Project Alpha" });
    fireEvent.click(screen.getByRole("checkbox", { name: /Confirm deletion/ }));
    fireEvent.click(screen.getByRole("button", { name: "Delete Custom Analysis record" }));
    expect(await screen.findByText("The project record could not be deleted safely.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Project Alpha" })).toBeInTheDocument();
  });

  it("reads sensitive context only after explicit open and renders a separate read-only view", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        return Promise.resolve(response(envelope(detail)));
      }
      if (path.endsWith("/decision-context")) {
        return Promise.resolve(response(envelope(decisionData())));
      }
      return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    const open = await screen.findByRole("button", {
      name: "Open saved decision for run run-project-alpha"
    });
    expect(screen.getByText("Saved decision available")).toBeInTheDocument();
    expect(screen.queryByText("Historical feedback evidence sentinel")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path).endsWith("/decision-context")))
      .toBe(false);

    fireEvent.click(open);
    expect(await screen.findByText("Historical feedback evidence sentinel")).toBeInTheDocument();
    expect(screen.getByText(/historical saved context, not current analysis/i)).toBeInTheDocument();
    expect(screen.getByText("Historical generated analysis sentinel")).toBeInTheDocument();
    expect(screen.getByText("Historical rationale")).toBeInTheDocument();
    expect(screen.getByText(/Historical note sentinel/)).toBeInTheDocument();
    expect(screen.getByText(/No rerun occurred/)).toBeInTheDocument();
    const historicalHeading = screen.getAllByRole("heading", { name: "Project Alpha" }).at(-1);
    await waitFor(() => expect(historicalHeading).toHaveFocus());
    const findInput = screen.getByRole("searchbox", { name: "Find within saved decision context" });
    const decisionRequestCount = fetchMock.mock.calls.filter(([path]) =>
      String(path).endsWith("/decision-context")).length;
    fireEvent.change(findInput, { target: { value: "Historical note sentinel" } });
    expect(screen.getByText("1 of 2 saved decision cards · 0 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    const scopeIndex = screen.getByRole("button", { name: "Scope and capture metadata" });
    fireEvent.click(scopeIndex);
    const scopeHeading = screen.getByRole("heading", { name: "Scope and capture metadata" });
    expect(scopeHeading).toHaveFocus();
    fireEvent.click(within(scopeHeading.closest("section")!).getByRole("button", {
      name: "Back to historical context index"
    }));
    expect(scopeIndex).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(findInput).toHaveValue("");
    expect(findInput).toHaveFocus();
    expect(screen.getByText("2 of 2 saved decision cards · 2 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("/decision-context")))
      .toHaveLength(decisionRequestCount);
    expect(decisionRequestCount).toBe(1);
    expect(fetchMock.mock.calls.some(([path]) => /preview|custom\/run|examples\/.+\/run/.test(String(path))))
      .toBe(false);
    expect(screen.queryByRole("button", {
      name: /edit|download|rerun|resave|compare|raw tab|restore live triage/i
    })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Back to project record" }));
    await waitFor(() => expect(open).toHaveFocus());
    expect(screen.queryByText("Historical feedback evidence sentinel")).not.toBeInTheDocument();
    fireEvent.click(open);
    const reopenedInput = await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    });
    expect(reopenedInput).toHaveValue("");
    expect(screen.getByText("2 of 2 saved decision cards · 2 of 2 referenced evidence cards"))
      .toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("/decision-context")))
      .toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "Back to project record" }));
    await waitFor(() => expect(open).toHaveFocus());
  }, 10_000);

  it("clears the local find query when another saved run opens and the selected project changes", async () => {
    const secondRun = decisionData("project-alpha", "Project Alpha", "run-alpha-second");
    secondRun.snapshot.opportunities[0].analysis = "Second run historical analysis";
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        detail.project.runs.push({
          ...detail.project.runs[0],
          run_id: "run-alpha-second",
          decision_continuity_available: true
        });
        return Promise.resolve(response(envelope(detail)));
      }
      if (path === "/api/projects/project-beta") {
        const detail = showData("project-beta", "Project Beta");
        detail.project.runs[0].decision_continuity_available = true;
        return Promise.resolve(response(envelope(detail)));
      }
      if (path.endsWith("/run-project-alpha/decision-context")) {
        return Promise.resolve(response(envelope(decisionData())));
      }
      if (path.endsWith("/run-alpha-second/decision-context")) {
        return Promise.resolve(response(envelope(secondRun)));
      }
      if (path.includes("project-beta") && path.endsWith("/decision-context")) {
        return Promise.resolve(response(envelope(decisionData("project-beta", "Project Beta"))));
      }
      return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-project-alpha"
    }));
    const firstFind = await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    });
    fireEvent.change(firstFind, { target: { value: "Historical note sentinel" } });
    fireEvent.click(screen.getByRole("button", {
      name: "Open saved decision for run run-alpha-second"
    }));
    expect(await screen.findByText("Second run historical analysis")).toBeInTheDocument();
    const secondFind = screen.getByRole("searchbox", {
      name: "Find within saved decision context"
    });
    expect(secondFind).toHaveValue("");
    fireEvent.change(secondFind, { target: { value: "Second run historical analysis" } });
    fireEvent.click(screen.getByRole("button", { name: /Project Beta/ }));
    await screen.findByRole("heading", { name: "Project Beta" });
    expect(screen.queryByRole("searchbox", { name: "Find within saved decision context" }))
      .not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-project-beta"
    }));
    expect(await screen.findByRole("searchbox", {
      name: "Find within saved decision context"
    })).toHaveValue("");
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("/decision-context")))
      .toHaveLength(3);
  });

  it("keeps ordinary metadata usable after a safe decision read failure", async () => {
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        return Promise.resolve(response(envelope(detail)));
      }
      return Promise.resolve(response({
        data: null,
        warnings: [],
        errors: [{ category: "project_record", message: "The requested project record is invalid or unsupported.", field: null }]
      }, 422));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Open saved decision/ }));
    expect(await screen.findByText("The requested project record is invalid or unsupported.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Project Alpha" })).toBeInTheDocument();
    expect(screen.getByText("North America")).toBeInTheDocument();
    expect(screen.queryByText("Historical feedback evidence sentinel")).not.toBeInTheDocument();
  });

  it("aborts a pending run read and ignores its late response when another run opens", async () => {
    const lateFirstRun = deferred<Response>();
    let firstRunSignal: AbortSignal | null = null;
    const secondRun = decisionData("project-alpha", "Project Alpha", "run-alpha-second");
    secondRun.snapshot.opportunities[0].analysis = "Second run historical analysis";
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        detail.project.runs.push({
          ...detail.project.runs[0],
          run_id: "run-alpha-second",
          decision_continuity_available: true
        });
        return Promise.resolve(response(envelope(detail)));
      }
      if (path.endsWith("/run-project-alpha/decision-context")) {
        firstRunSignal = init?.signal as AbortSignal;
        return lateFirstRun.promise;
      }
      if (path.endsWith("/run-alpha-second/decision-context")) {
        return Promise.resolve(response(envelope(secondRun)));
      }
      return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", {
      name: "Open saved decision for run run-project-alpha"
    }));
    await waitFor(() => expect(firstRunSignal).not.toBeNull());
    const secondOpen = screen.getByRole("button", {
      name: "Open saved decision for run run-alpha-second"
    });
    expect(secondOpen).toBeEnabled();
    fireEvent.click(secondOpen);
    expect(firstRunSignal!.aborted).toBe(true);
    expect(await screen.findByText("Second run historical analysis")).toBeInTheDocument();
    const firstRun = decisionData();
    firstRun.snapshot.opportunities[0].analysis = "Late first run analysis";
    lateFirstRun.resolve(response(envelope(firstRun)));
    await waitFor(() => expect(screen.queryByText("Late first run analysis"))
      .not.toBeInTheDocument());
  });

  it("aborts a pending decision read on unmount", async () => {
    let decisionSignal: AbortSignal | null = null;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        return Promise.resolve(response(envelope(detail)));
      }
      decisionSignal = init?.signal as AbortSignal;
      return new Promise<Response>(() => undefined);
    }));
    const view = render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Open saved decision/ }));
    await waitFor(() => expect(decisionSignal).not.toBeNull());
    view.unmount();
    expect(decisionSignal!.aborted).toBe(true);
  });

  it("invalidates an aborted late decision response when the project changes", async () => {
    const lateDecision = deferred<Response>();
    let decisionSignal: AbortSignal | null = null;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/projects") return Promise.resolve(response(envelope(projects)));
      if (path === "/api/projects/project-alpha") {
        const detail = showData();
        detail.project.runs[0].decision_continuity_available = true;
        return Promise.resolve(response(envelope(detail)));
      }
      if (path === "/api/projects/project-beta") {
        return Promise.resolve(response(envelope(showData("project-beta", "Project Beta"))));
      }
      if (path.endsWith("/decision-context")) {
        decisionSignal = init?.signal as AbortSignal;
        return lateDecision.promise;
      }
      return Promise.resolve(response({ data: null, warnings: [], errors: [] }, 404));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Open saved decision/ }));
    await waitFor(() => expect(decisionSignal).not.toBeNull());
    fireEvent.click(screen.getByRole("button", { name: /Project Beta/ }));
    expect(decisionSignal!.aborted).toBe(true);
    expect(await screen.findByRole("heading", { name: "Project Beta" })).toBeInTheDocument();
    lateDecision.resolve(response(envelope(decisionData())));
    await waitFor(() => expect(screen.queryByText("Historical feedback evidence sentinel"))
      .not.toBeInTheDocument());
  });
});

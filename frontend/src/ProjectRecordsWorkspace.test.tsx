import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectRecordsWorkspace } from "./ProjectRecordsWorkspace";
import type { ApiEnvelope, ProjectListData, ProjectShowData } from "./types";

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
    expect(await screen.findByText("No saved project metadata records were found.")).toBeInTheDocument();
  });

  it("loads guarded detail and hands off that exact safe record without a second request", async () => {
    const fetchMock = installHappyFetch();
    const onHandoff = vi.fn();
    render(<ProjectRecordsWorkspace onRequestContextHandoff={onHandoff} />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    expect(await screen.findByRole("heading", { name: "Project Alpha" })).toBeInTheDocument();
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
        deleted_scope: "storage_owned_project_metadata_and_run_records_only"
      })));
      return Promise.resolve(response(envelope(showData())));
    }));
    render(<ProjectRecordsWorkspace />);
    fireEvent.click(await screen.findByRole("button", { name: /Project Alpha/ }));
    const deleteButton = await screen.findByRole("button", { name: "Delete project metadata" });
    expect(deleteButton).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /Confirm deletion/ }));
    expect(deleteButton).toBeEnabled();
    fireEvent.click(deleteButton);
    expect(await screen.findByText("No saved project metadata records were found.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Project Alpha" })).not.toBeInTheDocument();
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
    fireEvent.click(screen.getByRole("button", { name: "Delete project metadata" }));
    expect(await screen.findByText("The project record could not be deleted safely.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Project Alpha" })).toBeInTheDocument();
  });
});

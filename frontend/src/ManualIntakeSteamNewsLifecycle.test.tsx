import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createCompetitorCandidate } from "./manualIntake";
import {
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  createFirstManualIntakeDraft
} from "./manualIntakeDraft";
import { ManualIntakeWorkspace } from "./ManualIntakeWorkspace";
import type {
  ApiEnvelope,
  SteamNewsCandidateFetchData,
  SteamNewsSourceCandidate
} from "./types";

vi.mock("./ProgressiveGameIdentityPanel", () => ({
  ProgressiveGameIdentityPanel: () => null
}));

function candidate(appId: number, suffix = "1", ordinal = 1): SteamNewsSourceCandidate {
  return {
    candidate_id: `steam-news-${appId}-${ordinal}`,
    source_contract: "steam_news_candidate_v1",
    source_family: "official_steam_news",
    collection_method: "official_public_api",
    app_id: appId,
    news_gid: `gid-${suffix}`,
    title: `News title ${suffix}`,
    source_url: `https://store.steampowered.com/news/app/${appId}/view/${suffix}`,
    is_external_url: false,
    feed_label: "Community Announcements",
    feed_name: "steam_community_announcements",
    published_at_unix: 1_700_000_000,
    published_at_utc: "2023-11-14T22:13:20Z",
    fetched_at_utc: "2026-07-26T18:00:00Z",
    source_excerpt: `[b]Raw excerpt ${suffix}[/b]`,
    tags: ["patchnotes"]
  };
}

function sourceData(appId = 440, suffix = "1"): SteamNewsCandidateFetchData {
  const item = candidate(appId, suffix);
  return {
    operation: "steam_news_candidate_fetch",
    source_contract: "steam_news_candidate_v1",
    requested_app_ids: [appId],
    fetched_at_utc: item.fetched_at_utc,
    app_results: [{ app_id: appId, candidate_count: 1, candidates: [item] }],
    total_candidate_count: 1
  };
}

function partialSourceData(appId = 440): SteamNewsCandidateFetchData {
  const candidates = [
    candidate(appId, "gap-two", 2),
    candidate(appId, "gap-four", 4)
  ];
  return {
    operation: "steam_news_candidate_fetch",
    source_contract: "steam_news_candidate_v1",
    requested_app_ids: [appId],
    fetched_at_utc: candidates[0].fetched_at_utc,
    app_results: [{ app_id: appId, candidate_count: 2, candidates }],
    total_candidate_count: 2
  };
}

function envelope(
  data: SteamNewsCandidateFetchData | null,
  errors: ApiEnvelope<SteamNewsCandidateFetchData>["errors"] = [],
  warnings: ApiEnvelope<SteamNewsCandidateFetchData>["warnings"] = []
): ApiEnvelope<SteamNewsCandidateFetchData> {
  return { data, warnings, errors };
}

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
    status
  });
}

function renderWorkspace() {
  const result = render(<ManualIntakeWorkspace onRequestHandoff={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Open manual research tools" }));
  fireEvent.click(screen.getByRole("button", { name: "Save or recover workspace" }));
  return result;
}

async function fetchSource(appId = "440"): Promise<void> {
  fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: appId } });
  fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
  await screen.findByRole("heading", { name: `AppID ${Number(appId)}` });
}

function savedDraft(name: string, id: string, revisionTime: string): string {
  const competitor = {
    ...createCompetitorCandidate(id),
    name,
    genre: "Action",
    platforms: "PC",
    positioning: "Fast runs",
    differentiators: "Responsive combat",
    source_label: "Saved source",
    source_url: "https://example.com/saved"
  };
  const result = createFirstManualIntakeDraft(
    {
      next_competitor_sequence: Number(id.split("-")[1]) + 1,
      next_feedback_sequence: 1,
      competitors: [competitor],
      feedback: []
    },
    { now: () => revisionTime, randomUUID: () => `00000000-0000-4000-8000-${id.split("-")[1].padStart(12, "0")}` }
  );
  if (!result.ok) throw new Error("Test draft creation failed.");
  return result.serialized;
}

describe("Manual Intake Steam News lifecycle", { timeout: 60_000 }, () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("validates locally, sends the exact body, and creates only metadata fields", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope(sourceData())));
    vi.stubGlobal("fetch", fetchMock);
    renderWorkspace();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "440,,570" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    expect(await screen.findByText("Remove empty AppID entries.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Steam AppIDs")).toHaveFocus();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "440, 570" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    await screen.findByText("News title 1");

    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/source-candidates/steam-news/fetch");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ app_ids: [440, 570] }));
    expect(init.signal).toBeInstanceOf(AbortSignal);

    fireEvent.click(screen.getByRole("button", { name: "Defer" }));
    fireEvent.click(screen.getByRole("button", { name: "Create competitor candidate draft" }));
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("Mappings are not associated with a confirmed game.");

    for (const label of [
      "Competitor candidate 1 name",
      "Competitor candidate 1 genre",
      "Competitor candidate 1 platforms",
      "Competitor candidate 1 positioning",
      "Competitor candidate 1 differentiators"
    ]) {
      expect(screen.getByLabelText(label)).toHaveValue("");
    }
    expect(screen.getByLabelText("Competitor candidate 1 source label")).toHaveValue(
      "Steam News · AppID 440 · Community Announcements"
    );
    expect(screen.getByLabelText("Competitor candidate 1 source URL")).toHaveValue(
      "https://store.steampowered.com/news/app/440/view/1"
    );
    expect(screen.getByLabelText("Competitor candidate 1 source type")).toHaveValue(
      "official Steam news"
    );
    expect(screen.getByLabelText("Competitor candidate 1 provenance note")).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 review state")).toHaveTextContent("Candidate");
    expect(fetchMock).toHaveBeenCalledOnce();

    expect(screen.getByRole("button", { name: "Created competitor candidate 1" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Remove competitor candidate 1" }));
    expect(screen.getByRole("status", { name: "Manual Intake workspace scope" }))
      .toHaveTextContent("No mapping candidates yet.");
    expect(screen.getByRole("button", { name: "Create competitor candidate draft" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Create competitor candidate draft" }));
    expect(await screen.findByLabelText("Competitor candidate 1 name")).toHaveAttribute(
      "id",
      "competitor-2-name"
    );
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("accepts partial success with stable gapped review and mapping state", async () => {
    const warning = {
      category: "source_partial",
      message: "1 item was excluded; 1 excerpt was shortened."
    };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(envelope(sourceData(440, "old"))))
      .mockResolvedValueOnce(jsonResponse(envelope(partialSourceData(), [], [warning])));
    vi.stubGlobal("fetch", fetchMock);
    renderWorkspace();

    await fetchSource("440");
    expect(screen.getByText("News title old")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    await screen.findByText("News title gap-two");

    expect(screen.queryByText("News title old")).not.toBeInTheDocument();
    expect(screen.getByText("News title gap-four")).toBeInTheDocument();
    expect(screen.getByText(warning.message)).toBeInTheDocument();
    const secondActions = screen.getByRole("group", {
      name: "Review actions for News title gap-two"
    });
    const fourthActions = screen.getByRole("group", {
      name: "Review actions for News title gap-four"
    });
    fireEvent.click(within(secondActions).getByRole("button", { name: "Defer" }));
    fireEvent.click(within(fourthActions).getByRole("button", { name: "Exclude" }));
    expect(within(secondActions).getByRole("button", { name: "Defer" })).toBeDisabled();
    expect(within(fourthActions).getByRole("button", { name: "Exclude" })).toBeDisabled();
    fireEvent.click(within(secondActions).getByRole("button", { name: "Candidate" }));
    expect(within(secondActions).getByRole("button", { name: "Candidate" })).toBeDisabled();
    expect(within(fourthActions).getByRole("button", { name: "Exclude" })).toBeDisabled();

    fireEvent.click(within(secondActions).getByRole("button", {
      name: "Create competitor candidate draft"
    }));
    await waitFor(() => expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveFocus());
    expect(screen.getByLabelText("Competitor candidate 1 name")).toHaveValue("");
    expect(screen.getByLabelText("Competitor candidate 1 source label")).toHaveValue(
      "Steam News · AppID 440 · Community Announcements"
    );
    expect(screen.getByLabelText("Competitor candidate 1 source URL")).toHaveValue(
      "https://store.steampowered.com/news/app/440/view/gap-two"
    );
    expect(screen.getByLabelText("Competitor candidate 1 source type")).toHaveValue(
      "official Steam news"
    );
    expect(screen.getByLabelText("Competitor candidate 1 provenance note")).toHaveValue("");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("preserves an old response on all-failed, rejects late cancelled data, and replaces atomically", async () => {
    let resolveLate: ((response: Response) => void) | undefined;
    const late = new Promise<Response>((resolve) => { resolveLate = resolve; });
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(envelope(sourceData(440, "old"))))
      .mockReturnValueOnce(late)
      .mockResolvedValueOnce(jsonResponse(envelope(null, [{
        category: "source_upstream",
        message: "Safe upstream error.",
        field: "app_ids[0]"
      }]), 502))
      .mockResolvedValueOnce(jsonResponse(envelope(sourceData(730, "new"))))
      .mockResolvedValueOnce(jsonResponse(envelope({
        ...sourceData(10, "empty"),
        app_results: [{ app_id: 10, candidate_count: 0, candidates: [] }],
        total_candidate_count: 0
      })));
    vi.stubGlobal("fetch", fetchMock);
    renderWorkspace();

    await fetchSource("440");
    expect(screen.getByText("News title old")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "570" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    expect(screen.getByRole("button", { name: "Fetch news candidates" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel fetch" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Cancel fetch" }));
    resolveLate?.(jsonResponse(envelope(sourceData(570, "late"))));
    await waitFor(() => expect(screen.getByText(/fetch cancelled/i)).toBeInTheDocument());
    expect(screen.getByText("News title old")).toBeInTheDocument();
    expect(screen.queryByText("News title late")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Steam AppIDs")).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    expect(await screen.findByText("Safe upstream error.")).toBeInTheDocument();
    expect(screen.getByText("News title old")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "730" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    expect(await screen.findByText("News title new")).toBeInTheDocument();
    expect(screen.queryByText("News title old")).not.toBeInTheDocument();
    expect(screen.queryByText("Safe upstream error.")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    expect(await screen.findByRole("heading", { name: "AppID 10" })).toBeInTheDocument();
    expect(screen.getByText("No validated news items were returned for this AppID.")).toBeInTheDocument();
    expect(screen.queryByText("News title new")).not.toBeInTheDocument();
  });

  it("keeps source state outside C1 and applies Clear, Restore, and Reset lifecycle boundaries", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(envelope(sourceData()))));
    renderWorkspace();
    await fetchSource();
    fireEvent.click(screen.getByRole("button", { name: "Create competitor candidate draft" }));
    await screen.findByLabelText("Competitor candidate 1 name");

    fireEvent.click(screen.getByRole("button", { name: "Save browser draft" }));
    const saveDialog = screen.getByRole("alertdialog", { name: "Save a Manual Intake browser draft?" });
    fireEvent.click(within(saveDialog).getByRole("button", { name: "Save browser draft" }));
    const raw = localStorage.getItem(MANUAL_INTAKE_DRAFT_STORAGE_KEY) ?? "";
    expect(raw).toContain("official Steam news");
    expect(raw).not.toContain("News title 1");
    expect(raw).not.toContain("Raw excerpt 1");
    expect(raw).not.toContain("steam-news-440-1");
    expect(screen.getByText("News title 1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear saved draft" }));
    const clearDialog = screen.getByRole("alertdialog", { name: "Clear the saved browser draft?" });
    fireEvent.click(within(clearDialog).getByRole("button", { name: "Clear saved draft" }));
    expect(screen.getByText("News title 1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reset Manual Intake" }));
    expect(screen.queryByText("News title 1")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Competitor candidate 1 name")).not.toBeInTheDocument();
  });

  it("clears on successful Restore but preserves on a confirm-time Restore conflict", async () => {
    localStorage.setItem(
      MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      savedDraft("Saved competitor", "competitor-3", "2026-07-26T18:00:00.000Z")
    );
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() =>
      Promise.resolve(jsonResponse(envelope(sourceData())))
    ));
    const first = renderWorkspace();
    await fetchSource();

    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    await screen.findByDisplayValue("Saved competitor");
    expect(screen.queryByText("News title 1")).not.toBeInTheDocument();
    first.unmount();

    localStorage.setItem(
      MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      savedDraft("Conflict target", "competitor-5", "2026-07-26T19:00:00.000Z")
    );
    renderWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Add competitor candidate" }));
    await fetchSource();
    fireEvent.click(screen.getByRole("button", { name: "Restore saved draft" }));
    const restoreDialog = screen.getByRole("alertdialog", { name: "Restore the saved browser draft?" });
    localStorage.setItem(
      MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      savedDraft("Moved target", "competitor-7", "2026-07-26T20:00:00.000Z")
    );
    fireEvent.click(within(restoreDialog).getByRole("button", { name: "Restore saved draft" }));

    expect(await screen.findByText("News title 1")).toBeInTheDocument();
    expect(screen.getByText(/Restore stopped because the saved target changed/)).toBeInTheDocument();
  });

  it("reports safe source URL copy success and failure without changing source state", async () => {
    const writeText = vi.fn()
      .mockResolvedValueOnce(undefined)
      .mockRejectedValueOnce(new Error("private clipboard detail"));
    vi.stubGlobal("navigator", { ...window.navigator, clipboard: { writeText } });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(envelope(sourceData()))));
    renderWorkspace();
    await fetchSource();

    fireEvent.click(screen.getByRole("button", { name: "Copy source URL" }));
    await waitFor(() => expect(screen.getByText(/Source URL copied/)).toBeInTheDocument());
    expect(writeText).toHaveBeenCalledWith(
      "https://store.steampowered.com/news/app/440/view/1"
    );
    fireEvent.click(screen.getByRole("button", { name: "Copy source URL" }));
    await waitFor(() => expect(screen.getByText(/could not be copied/)).toBeInTheDocument());
    expect(screen.getByText("News title 1")).toBeInTheDocument();
    expect(screen.queryByText(/private clipboard detail/i)).not.toBeInTheDocument();
  });

  it("aborts the active request on unmount", async () => {
    const captured: { signal?: AbortSignal } = {};
    vi.stubGlobal("fetch", vi.fn((_url: string, init: RequestInit) => {
      captured.signal = init.signal as AbortSignal;
      return new Promise<Response>(() => undefined);
    }));
    const view = renderWorkspace();

    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "440" } });
    fireEvent.click(screen.getByRole("button", { name: "Fetch news candidates" }));
    await waitFor(() => expect(captured.signal).toBeDefined());
    view.unmount();

    expect(captured.signal?.aborted).toBe(true);
  });
});

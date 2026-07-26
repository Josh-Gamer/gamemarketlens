import { fireEvent, render, screen, within } from "@testing-library/react";
import { createRef } from "react";
import { describe, expect, it, vi } from "vitest";

import { SteamNewsSourceCandidatePanel } from "./SteamNewsSourceCandidatePanel";
import type { SteamNewsCandidateFetchData } from "./types";

const data: SteamNewsCandidateFetchData = {
  operation: "steam_news_candidate_fetch",
  source_contract: "steam_news_candidate_v1",
  requested_app_ids: [440],
  fetched_at_utc: "2026-07-26T18:00:00Z",
  app_results: [{
    app_id: 440,
    candidate_count: 1,
    candidates: [{
      candidate_id: "steam-news-440-1",
      source_contract: "steam_news_candidate_v1",
      source_family: "official_steam_news",
      collection_method: "official_public_api",
      app_id: 440,
      news_gid: "gid-1",
      title: "<script>not executed</script> [b]Patch[/b]",
      source_url: "https://store.steampowered.com/news/app/440/view/1",
      is_external_url: false,
      feed_label: "Community Announcements",
      feed_name: "steam_community_announcements",
      published_at_unix: 1_700_000_000,
      published_at_utc: "2023-11-14T22:13:20Z",
      fetched_at_utc: "2026-07-26T18:00:00Z",
      source_excerpt: "[b]Raw[/b]\n<script>still text</script>",
      tags: ["patchnotes", "update"]
    }]
  }],
  total_candidate_count: 1
};

function props() {
  return {
    appIdInput: "440",
    inputError: "",
    loading: false,
    data,
    warnings: [],
    errors: [],
    reviewStates: { "steam-news-440-1": "candidate" as const },
    linkedCompetitors: {},
    statusMessage: "Fetched one candidate.",
    inputRef: createRef<HTMLInputElement>(),
    onInputChange: vi.fn(),
    onFetch: vi.fn(),
    onCancel: vi.fn(),
    onClear: vi.fn(),
    onReviewState: vi.fn(),
    onCreateCompetitor: vi.fn(),
    onCopySourceUrl: vi.fn()
  };
}

describe("SteamNewsSourceCandidatePanel", () => {
  it("renders ordered provenance as plain text with an explicit external link", () => {
    const view = render(<SteamNewsSourceCandidatePanel {...props()} />);

    expect(screen.getByRole("heading", { name: "AppID 440" })).toBeInTheDocument();
    expect(screen.getByText("<script>not executed</script> [b]Patch[/b]")).toBeInTheDocument();
    expect(screen.getByText(/\[b\]Raw\[\/b\]/)).toHaveTextContent(
      "[b]Raw[/b] <script>still text</script>"
    );
    expect(view.container.querySelector("script")).toBeNull();
    expect(view.container.querySelector("b")).toBeNull();
    const source = screen.getByRole("link", { name: "Open source" });
    expect(source).toHaveAttribute("target", "_blank");
    expect(source).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByText("Opens an external site and leaves the local app.")).toBeInTheDocument();
    expect(screen.getByText(/collection time, not source freshness or verification/i)).toBeInTheDocument();
  });

  it("routes keyboard-native review, copy, create, fetch, cancel, and clear actions", () => {
    const panelProps = props();
    render(<SteamNewsSourceCandidatePanel {...panelProps} />);

    fireEvent.click(screen.getByRole("button", { name: "Defer" }));
    fireEvent.click(screen.getByRole("button", { name: "Exclude" }));
    fireEvent.click(screen.getByRole("button", { name: "Copy source URL" }));
    fireEvent.click(screen.getByRole("button", { name: "Create competitor candidate draft" }));
    fireEvent.change(screen.getByLabelText("Steam AppIDs"), { target: { value: "570" } });
    fireEvent.submit(screen.getByLabelText("Steam AppIDs").closest("form") as HTMLFormElement);
    fireEvent.click(screen.getByRole("button", { name: "Clear fetched sources" }));

    expect(panelProps.onReviewState).toHaveBeenNthCalledWith(1, "steam-news-440-1", "deferred");
    expect(panelProps.onReviewState).toHaveBeenNthCalledWith(2, "steam-news-440-1", "excluded");
    expect(panelProps.onCopySourceUrl).toHaveBeenCalledWith(data.app_results[0].candidates[0]);
    expect(panelProps.onCreateCompetitor).toHaveBeenCalledWith(data.app_results[0].candidates[0]);
    expect(panelProps.onInputChange).toHaveBeenCalledWith("570");
    expect(panelProps.onFetch).toHaveBeenCalledOnce();
    expect(panelProps.onClear).toHaveBeenCalledOnce();
  });

  it("disables mutation and double-submit actions while loading", () => {
    const panelProps = props();
    render(<SteamNewsSourceCandidatePanel {...panelProps} loading />);

    expect(screen.getByLabelText("Steam AppIDs")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Fetch news candidates" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel fetch" })).toBeEnabled();
    const actions = screen.getByRole("group", {
      name: "Review actions for <script>not executed</script> [b]Patch[/b]"
    });
    for (const button of within(actions).getAllByRole("button")) {
      expect(button).toBeDisabled();
    }
    expect(within(actions).getByText("Open source").closest("a"))
      .toHaveAttribute("aria-disabled", "true");
    expect(screen.getByText(/Review and mapping actions are temporarily disabled/)).toBeInTheDocument();
  });

  it("renders source_partial beside an original-ordinal-gap candidate", () => {
    const gapCandidate = {
      ...data.app_results[0].candidates[0],
      candidate_id: "steam-news-440-2"
    };
    const gapData: SteamNewsCandidateFetchData = {
      ...data,
      app_results: [{ app_id: 440, candidate_count: 1, candidates: [gapCandidate] }]
    };
    const panelProps = props();
    render(<SteamNewsSourceCandidatePanel
      {...panelProps}
      data={gapData}
      reviewStates={{ "steam-news-440-2": "candidate" }}
      warnings={[{
        category: "source_partial",
        message: "1 item was excluded; 1 excerpt was shortened."
      }]}
    />);

    expect(screen.getByText("1 item was excluded; 1 excerpt was shortened.")).toBeInTheDocument();
    expect(screen.getByText("<script>not executed</script> [b]Patch[/b]")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Defer" }));
    fireEvent.click(screen.getByRole("button", { name: "Exclude" }));
    fireEvent.click(screen.getByRole("button", { name: "Copy source URL" }));
    fireEvent.click(screen.getByRole("button", { name: "Create competitor candidate draft" }));

    expect(panelProps.onReviewState).toHaveBeenNthCalledWith(1, "steam-news-440-2", "deferred");
    expect(panelProps.onReviewState).toHaveBeenNthCalledWith(2, "steam-news-440-2", "excluded");
    expect(panelProps.onCopySourceUrl).toHaveBeenCalledWith(gapCandidate);
    expect(panelProps.onCreateCompetitor).toHaveBeenCalledWith(gapCandidate);
  });

  it("renders partial errors and valid empty groups without inventing evidence", () => {
    const emptyData: SteamNewsCandidateFetchData = {
      ...data,
      app_results: [{ app_id: 440, candidate_count: 0, candidates: [] }],
      total_candidate_count: 0
    };
    render(<SteamNewsSourceCandidatePanel
      {...props()}
      data={emptyData}
      errors={[{ category: "source_timeout", message: "Safe timeout.", field: "app_ids[1]" }]}
      warnings={[{ category: "source_empty", message: "No items." }]}
    />);

    expect(screen.getByText("No validated news items were returned for this AppID.")).toBeInTheDocument();
    expect(screen.getByText("No items.")).toBeInTheDocument();
    expect(screen.getByText("Safe timeout.")).toBeInTheDocument();
    expect(screen.queryByText(/accepted evidence/i)).not.toBeInTheDocument();
  });

  it("shows a linked authoritative row number and disables duplicate conversion", () => {
    render(<SteamNewsSourceCandidatePanel
      {...props()}
      linkedCompetitors={{
        "steam-news-440-1": { competitorId: "competitor-4", candidateNumber: 4 }
      }}
    />);

    expect(screen.getByRole("button", { name: "Created competitor candidate 4" })).toBeDisabled();
    expect(screen.getByText("Linked to current authoritative competitor candidate 4.")).toBeInTheDocument();
  });
});

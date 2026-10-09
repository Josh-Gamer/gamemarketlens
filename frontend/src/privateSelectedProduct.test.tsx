import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { createProductRequests } from "./researchProductRequests";

const workflow = vi.hoisted(() => ({
  kind: "protected", current: () => true, canGenerate: () => true,
  onInvalidation: () => () => undefined,
  products: null as unknown as ReturnType<typeof createProductRequests>,
  resolveGameIdentityMatches: vi.fn(), prepareTrial: vi.fn()
}));
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => workflow }));

function searchFixture(kind: string, edition = false) {
  const data = createGameIdentityMatchResolveData();
  data.requested_language = "en";
  const record = data.provider_records.find(row => row.provider === "igdb")!;
  record.entity_class = kind;
  record.provider_relation_context = {
    parent_game: kind === "main/base game" && !edition ? null : { provider_record_id: 99, name: "Original Game" },
    version_title: edition ? "Deluxe" : null,
    version_parent: edition ? { provider_record_id: 99, name: "Original Game" } : null
  };
  return { operation: "trial_game_search", matches: data, ends_at: null };
}
async function search(kind: string, edition = false, chinese = false, steam?: string) {
  const data = searchFixture(kind, edition);
  data.matches.requested_language = chinese ? "zh-Hans" : "en";
  if (steam !== undefined) data.matches.provider_records.find(row => row.provider === "igdb")!
    .external_identifiers.push({ source: "Steam", uid: steam, name: null });
  workflow.resolveGameIdentityMatches.mockResolvedValue({
    data, warnings: [], errors: []
  });
  render(<InterfaceLanguageProvider initialLanguage={chinese ? "zh-CN" : "en"}>
    <GameResearchWorkspace active />
  </InterfaceLanguageProvider>);
  fireEvent.change(screen.getByLabelText(chinese ? "游戏名称" : "Game name"), {
    target: { value: "Synthetic Lantern" }
  });
  fireEvent.click(screen.getByRole("button", { name: chinese ? "搜索游戏" : "Search games" }));
  return screen.findByRole("button", { name: /^(Select |选择 )Synthetic Lantern$/ });
}
beforeEach(() => {
  vi.clearAllMocks();
  workflow.products = createProductRequests(async () => {
    throw new Error("Search scope must not read a product request.");
  }, () => true, () => true, null);
  workflow.prepareTrial.mockResolvedValue({ data: null, warnings: [], errors: [{
    category: "selection_not_supported",
    message: "This game type or edition is not supported by the current research scope. You can inspect the search result, but cannot generate a report for it.",
    field: null
  }] });
});
describe("private selected product scope", () => {
  it("preserves completed search status while verifying and cancels only verification", async () => {
    let finish!: (value: unknown) => void;
    workflow.prepareTrial.mockReturnValue(new Promise(resolve => { finish = resolve; }));
    const select = await search("main/base game");
    expect(select).toBeEnabled();
    fireEvent.click(select);
    await waitFor(() => expect(workflow.prepareTrial).toHaveBeenCalledTimes(1));
    expect(screen.getByText("Verifying the selected game and its source bindings.")).toBeVisible();
    expect(screen.getByText("Provider status")).toBeVisible();
    expect(screen.queryByText("Current provider status")).not.toBeInTheDocument();
    expect(screen.queryByText(/Previous completed result remains reviewable/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search games" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Cancel game search" })).not.toBeInTheDocument();
    const signal = workflow.prepareTrial.mock.calls[0]![1] as AbortSignal;
    fireEvent.click(screen.getByRole("button", { name: "Cancel game verification" }));
    expect(signal.aborted).toBe(true);
    await act(async () => finish({ data: null, errors: [], warnings: [] }));
    expect(screen.getByText("Game verification canceled. Search results remain available.")).toBeVisible();
    expect(workflow.resolveGameIdentityMatches).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Select Synthetic Lantern" })).toBeEnabled();
  });
  it("explains a malformed Steam bundle beside its control in Chinese", async () => {
    const select = await search("bundle", false, true, "0");
    expect(select).toBeDisabled();
    expect(select).toHaveAccessibleDescription(/暂不可研究。此捆绑包的搜索结果缺少唯一有效的 Steam 应用身份/);
    expect(screen.getByText("游戏身份已匹配")).toBeVisible();
    expect(workflow.prepareTrial).not.toHaveBeenCalled();
  });
  it.each(["remake", "remaster", "port", "expanded game", "standalone expansion", "DLC", "expansion", "episode", "version/edition"])(
    "prepares %s by its own ID even with a parent relation", async kind => {
      const select = await search(kind);
      expect(select).toBeEnabled();
      expect(screen.getByText("Pending verification")).toBeVisible();
      fireEvent.click(select);
      await waitFor(() => expect(workflow.prepareTrial).toHaveBeenCalledTimes(1));
      expect(workflow.prepareTrial.mock.calls[0]![0]).toEqual({
        igdb_id: 101, selected_title: "Synthetic Lantern", language: "en", wikidata_qid: "Q101"
      });
      expect(workflow.resolveGameIdentityMatches).toHaveBeenCalledTimes(1);
    }
  );
  it.each([undefined, "123456"])("verifies bundle Steam ID %s and displays a scope refusal without calling it an outage", async steam => {
    const select = await search("bundle", false, false, steam);
    expect(select).toBeEnabled();
    expect(screen.getByText("Select to verify that this product contains one game and its own add-ons. Multi-game collections cannot generate reports.")).toBeVisible();
    fireEvent.click(select);
    await waitFor(() => expect(workflow.prepareTrial).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("This game type or edition is not supported by the current research scope. You can inspect the search result, but cannot generate a report for it.")).toBeVisible();
    expect(screen.queryByText("SERVICE_UNAVAILABLE")).not.toBeInTheDocument();
  });
  it.each(["0", "4294967296", "123 or 999"])("does not prepare an invalid Steam bundle %s", async steam => {
    const select = await search("bundle", false, false, steam);
    expect(select).toBeDisabled();
    expect(select).toHaveAccessibleDescription(/no single valid Steam app identity/);
    expect(workflow.prepareTrial).not.toHaveBeenCalled();
  });
  it("preserves a separately identified Main Game edition", async () => {
    const select = await search("main/base game", true);
    expect(select).toBeEnabled();
    fireEvent.click(select);
    await waitFor(() => expect(workflow.prepareTrial).toHaveBeenCalledTimes(1));
    expect(workflow.prepareTrial.mock.calls[0]![0].igdb_id).toBe(101);
  });
  it.each(["pack", "mod", "update", "season", "fork"])(
    "keeps %s inspectable without starting preparation", async kind => {
      const select = await search(kind);
      expect(select).toBeDisabled();
      fireEvent.click(select);
      expect(workflow.prepareTrial).not.toHaveBeenCalled();
      expect(screen.getByText("This game type or edition is not supported by the current research scope. You can inspect the search result, but cannot generate a report for it.")).toBeVisible();
      fireEvent.click(screen.getByText("Original provider records retained (", { exact: false }));
      const original = screen.getByRole("heading", { name: "IGDB original record" }).closest("article")!;
      expect(within(original).getByText("101")).toBeVisible();
      expect(within(original).getByText(kind)).toBeVisible();
    }
  );
});

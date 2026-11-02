/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportResult } from "./JointReportResult";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { type ArtworkState } from "./reportArtwork";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { historyPage, testRetention } from "./test/pagedHistoryFixture";

const report = jointFixture(), id = report.report.report_id;
report.reader_language = "en";
const base = "/api/v1/reports/" + id, csrf = "c1.test." + "a".repeat(43);
const accounts: AccountSession[] = [];
const json = (data: unknown, status = 200, errors: unknown[] = []) => new Response(
  JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
const failed = (code: string, status = 404) => json(null, status, [{ code }]);
function image(kind = "screenshot") {
  return new Response(new Uint8Array([255, 216, 255, 217]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
    "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": kind, "X-GML-Image-Synthetic": "true",
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().slice(0, 19) + "Z"
  } });
}
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  vi.restoreAllMocks(); vi.unstubAllGlobals();
});
async function setup(initial: ArtworkState = "ready", language: InterfaceLanguage = "en", isolated = false) {
  const remote = { state: initial, legacy: false,
    next: async (_view: string) => image(_view === "hero" ? "cover" : "screenshot") };
  const calls: { path: string; init: RequestInit }[] = [];
  const now = Date.now();
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const path = String(input);
    if (path === "/api/v1/session") return json({ authenticated: true, csrf_token: csrf, session: {
      session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
      last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
      absolute_expires_at: new Date(now + 3600000).toISOString()
    } });
    if (path === "/api/v1/reports") return json(historyPage([jointDetail(report)]));
    if (path === "/api/v1/reports?view=capacity") return json({ active_count: 1, retention: testRetention });
    if (path === base + "/strategy") return json({ report_id: id, original_sha256: "b".repeat(64),
      state: "failed", attempt_id: null, saved_attempt_id: null, execution_available: false, analysis: null, cost: null });
    if (path === base + "/news") return json({ report_id: id, original_sha256: "b".repeat(64), news: null });
    if (path === base + "/commercial") return json({ report_id: id, original_sha256: "b".repeat(64), commercial: null });
    calls.push({ path, init });
    if (path === base + "/artwork") {
      if (init.method === "POST") { expect(init.body).toBe(JSON.stringify({ use: "web" })); remote.state = "ready"; }
      const use = { state: remote.legacy ? "unavailable" : remote.state, can_prepare: !remote.legacy && remote.state === "not_started" };
      return json({ enabled: !remote.legacy, web: use, pdf: use });
    }
    expect(path.startsWith(base + "/presentation?read=saved")).toBe(true);
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
    const view = new URL(path, window.location.origin).searchParams.get("view") ?? "hero";
    return remote.next(view);
  }));
  let serial = 0;
  const create = vi.fn(() => "blob:" + window.location.origin + "/section-" + ++serial), revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const recovered = vi.fn(() => true);
  const tree = (mounted = true, revision = 0) => <StrictMode><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}>{mounted && (isolated ?
      <PrivateGameVisual title="Saved game" reportId={id} section="positioning" enabled initial
        readRevision={revision} takeRecoveredArtwork={recovered} /> :
      <JointReportResult value={report} saved={jointDetail(report)} />)}
    </AccountSessionProvider></InterfaceLanguageProvider></StrictMode>;
  return { remote, calls, account, create, revoke, recovered, tree };
}

it.each(["positioning", "experience"] as const)("only permits saved %s reads through the transport", async view => {
  const fetcher = vi.fn(async () => image()); vi.stubGlobal("fetch", fetcher);
  const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
  const permit = { current: () => true, csrf };
  expect((await transport.presentation(id, permit, undefined, view)).ok).toBe(true);
  expect(fetcher.mock.calls).toHaveLength(1);
  await expect(transport.presentation(id, permit, undefined, view, "initial")).rejects.toThrow();
  expect(fetcher.mock.calls).toHaveLength(1);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("places saved screenshots in the real report and clears revocation in %s", async language => {
  const { tree, calls, remote, revoke } = await setup("ready", language);
  const view = render(tree());
  await waitFor(() => expect(view.container.querySelectorAll(".gml-section-visual img")).toHaveLength(2));
  for (const section of ["product_positioning", "core_experience_and_differentiation"]) {
    const element = view.container.querySelector("#joint-" + section)!;
    expect(element.querySelectorAll(".gml-section-visual img")).toHaveLength(1);
  }
  expect(calls.filter(call => call.path.includes("/presentation"))).toHaveLength(3);
  expect(calls.some(call => call.path.endsWith("/artwork") && call.init.method === "POST")).toBe(false);
  remote.state = "revoked";
  const label = { en: "Check artwork status", "zh-CN": "检查图片状态", "zh-TW": "檢查圖片狀態" }[language];
  fireEvent.click(screen.getByRole("button", { name: label }));
  await waitFor(() => expect(view.container.querySelectorAll(".gml-private-visual img")).toHaveLength(0));
  expect(revoke).toHaveBeenCalledTimes(3);
});
it("reads body images after explicit unused-allowance recovery and after reopening without acquisition", async () => {
  const { tree, calls } = await setup("not_started");
  const view = render(tree());
  const prepare = await within(view.container.querySelector(".gml-report-artwork")!).findByRole("button", { name: "Prepare Web artwork" });
  expect(view.container.querySelectorAll(".gml-section-visual")).toHaveLength(0);
  fireEvent.click(prepare);
  await waitFor(() => expect(view.container.querySelectorAll(".gml-section-visual img")).toHaveLength(2));
  view.rerender(tree(false)); view.rerender(tree());
  await waitFor(() => expect(view.container.querySelectorAll(".gml-section-visual img")).toHaveLength(2));
  expect(calls.filter(call => call.path.endsWith("/artwork") && call.init.method === "POST")).toHaveLength(1);
});
it("does not create a large empty image card or a false all-artwork warning for an absent optional screenshot", async () => {
  const { remote, tree } = await setup();
  remote.next = async view => view === "experience" ? failed("image_not_saved") : image(view === "hero" ? "cover" : "screenshot");
  const page = render(tree());
  await waitFor(() => expect(page.container.querySelectorAll(".gml-section-visual img")).toHaveLength(1));
  await waitFor(() => expect(page.container.querySelectorAll(".gml-section-visual[aria-busy]")).toHaveLength(0));
  expect(page.container.querySelector("#joint-core_experience_and_differentiation .gml-section-visual")).toBeNull();
  expect(screen.queryByText("No saved artwork is available. The report remains readable.")).not.toBeInTheDocument();
});
it("retries an interrupted section read explicitly without recovering acquisition intent", async () => {
  const { remote, tree, calls, recovered } = await setup("ready", "en", true);
  remote.next = async () => failed("image_read_unavailable", 503);
  const page = render(tree());
  const retry = await screen.findByRole("button", { name: "Retry artwork reading" });
  expect(page.container.querySelector(".gml-game-visual-empty")).toBeNull();
  remote.next = async () => image(); retry.focus(); fireEvent.click(retry);
  await screen.findByRole("img", { name: "Saved game · screenshot" });
  expect(screen.getByRole("group")).toHaveFocus();
  expect(calls.map(call => call.path)).toEqual([base + "/presentation?read=saved&view=positioning", base + "/presentation?read=saved&view=positioning"]);
  expect(recovered).not.toHaveBeenCalled();
});
it("discards a section response after account invalidation", async () => {
  const { remote, tree, calls, account, create } = await setup("ready", "en", true);
  let finish!: (response: Response) => void;
  remote.next = () => new Promise(resolve => { finish = resolve; });
  render(tree()); await waitFor(() => expect(calls).toHaveLength(1));
  act(() => account.invalidate());
  expect(calls[0].init.signal?.aborted).toBe(true);
  await act(async () => finish(image()));
  expect(create).not.toHaveBeenCalled();
});
it("rejects a non-screenshot response in a body slot", async () => {
  const { remote, tree, create } = await setup("ready", "en", true);
  remote.next = async () => image("cover"); render(tree());
  await screen.findByText("The saved artwork could not be displayed safely. You can retry reading it.");
  expect(create).not.toHaveBeenCalled();
  expect(within(screen.getByRole("group")).queryByRole("img")).not.toBeInTheDocument();
});

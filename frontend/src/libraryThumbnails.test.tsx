/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { LibraryReportRow } from "./components/LibraryReportRow";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { protectedReportSummary } from "./reportWorkflow";
import { jointDetail, jointFixture } from "./test/jointFixture";

const report = protectedReportSummary(jointDetail(jointFixture()).summary);
const thumbnail = `/api/v1/reports/${report.id}/presentation?read=saved&view=thumbnail`;
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
function image(kind: "cover" | "artwork") {
  return new Response(new Uint8Array([0xff, 0xd8, 0xff, 0xd9]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
    "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": kind, "X-GML-Image-Synthetic": "true",
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().replace(/\.\d{3}Z$/, "Z")
  } });
}
async function setup(reply: () => Promise<Response>, initiallyVisible = true) {
  const now = Date.now();
  const fetcher = vi.fn((input: RequestInfo | URL) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(json({
      authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
        last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
        absolute_expires_at: new Date(now + 3600000).toISOString()
      }
    }));
    expect([thumbnail, `/api/v1/reports/${report.id}/presentation?read=saved`]).toContain(String(input));
    return reply();
  });
  vi.stubGlobal("fetch", fetcher);
  const url = `blob:${window.location.origin}/library-cover`;
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => url });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const onOpen = vi.fn(), onDelete = vi.fn();
  const tree = (disabled = false, hero = false, visualsActive = initiallyVisible) => <StrictMode><AccountSessionProvider account={account}>
    <LibraryReportRow report={report} selected={false} disabled={disabled} visualsActive={visualsActive} onOpen={onOpen} onDelete={onDelete} registerOpener={() => undefined} />
    {hero && <PrivateGameVisual title={report.title} reportId={report.id} enabled />}
  </AccountSessionProvider></StrictMode>;
  const view = render(tree());
  return { account, fetcher, revoke, url, view, tree, onOpen, onDelete };
}

it.each(["cover", "artwork"] as const)("loads an old report's %s without reading or regenerating its report", async kind => {
  const { account, fetcher, revoke, url, view, tree, onOpen } = await setup(async () => image(kind));
  const img = await screen.findByRole("img", { name: `${report.title} · ${kind}` });
  expect(img).toHaveAttribute("src", url);
  fireEvent.click(screen.getByText("Dates & report lineage"));
  expect(img.closest("figure")).toHaveClass("gml-game-visual-compact");
  view.rerender(tree(true));
  expect(img).toBeInTheDocument(); expect(revoke).not.toHaveBeenCalled();
  await act(async () => account.check());
  expect(img).toBeInTheDocument();
  view.rerender(tree(false));
  fireEvent.click(screen.getByRole("button", { name: `Open saved report: ${report.title}` }));
  expect(onOpen).toHaveBeenCalledOnce();
  expect(fetcher.mock.calls.filter(([path]) => String(path) !== "/api/v1/session").map(([path]) => path)).toEqual([thumbnail]);
  act(() => account.invalidate());
  expect(revoke).toHaveBeenCalledWith(url);
  expect(screen.queryByAltText(`${report.title} · ${kind}`)).not.toBeInTheDocument();
  await act(async () => account.check());
  await screen.findByRole("img", { name: `${report.title} · ${kind}` });
  revoke.mockClear();
  act(() => account.invalidate());
  expect(revoke).toHaveBeenCalledWith(url);
  expect(screen.queryByRole("img", { name: `${report.title} · ${kind}` })).not.toBeInTheDocument();
});

it("keeps a failed thumbnail local and allows the separate report hero to load", async () => {
  let available = false;
  const { fetcher, view, tree } = await setup(async () => available ? image("artwork") :
    new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
  await waitFor(() => expect(fetcher.mock.calls.some(([path]) => path === thumbnail)).toBe(true));
  expect(screen.getByRole("img", { name: "Image unavailable" })).toBeVisible();
  expect(document.querySelector(".gml-game-monogram")).toBeNull();
  expect(screen.queryByText(/No permitted artwork/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: `Open saved report: ${report.title}` })).toBeEnabled();
  available = true; view.rerender(tree(false, true));
  await screen.findByRole("img", { name: `${report.title} · artwork` });
  expect(fetcher.mock.calls.filter(([path]) => String(path) !== "/api/v1/session").map(([path]) => path))
    .toEqual([thumbnail, `/api/v1/reports/${report.id}/presentation?read=saved`]);
});

it("waits for a visible library and clears hidden thumbnail bytes", async () => {
  const { fetcher, revoke, url, view, tree } = await setup(async () => image("cover"), false);
  await act(async () => {});
  expect(fetcher.mock.calls.filter(([path]) => String(path) !== "/api/v1/session")).toHaveLength(0);
  view.rerender(tree(false, false, true));
  await screen.findByRole("img", { name: `${report.title} · cover` });
  expect(fetcher.mock.calls.filter(([path]) => path === thumbnail)).toHaveLength(1);
  view.rerender(tree(false, false, false));
  expect(revoke).toHaveBeenCalledWith(url);
  expect(screen.queryByAltText(`${report.title} · cover`)).not.toBeInTheDocument();
  view.rerender(tree(false, false, true));
  await screen.findByRole("img", { name: `${report.title} · cover` });
  expect(fetcher.mock.calls.filter(([path]) => path === thumbnail)).toHaveLength(2);
});

it("reenters with a saved-only read after an interrupted thumbnail request", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  let first = true;
  const { fetcher, view, tree } = await setup(() => {
    if (first) { first = false; return pending; }
    return Promise.resolve(image("cover"));
  });
  await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => path === thumbnail)).toHaveLength(1));
  view.rerender(tree(false, false, false));
  await act(async () => { finish(image("cover")); });
  view.rerender(tree(false, false, true));
  await act(async () => {});
  expect(fetcher.mock.calls.filter(([path]) => path === thumbnail)).toHaveLength(2);
  expect(await screen.findByAltText(`${report.title} · cover`)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Retry artwork reading" })).not.toBeInTheDocument();
});

it("shows the same compact fallback when browser image decoding fails", async () => {
  await setup(async () => image("cover"));
  fireEvent.error(await screen.findByRole("img", { name: `${report.title} · cover` }));
  expect(screen.getByRole("img", { name: "Image unavailable" })).toBeVisible();
  expect(document.querySelector(".gml-game-monogram")).toBeNull();
});

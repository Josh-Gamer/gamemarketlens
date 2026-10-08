/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { acquirePresentationTurn } from "./presentationScheduling";

const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const ids = [1, 2, 3, 4, 5].map(n => "report-" + n.toString().padStart(12, "0"));
function image() {
  return new Response(new Uint8Array([0xff, 0xd8, 0xff, 0xd9]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
    "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": "cover", "X-GML-Image-Synthetic": "true",
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().replace(/\.\d{3}Z$/, "Z")
  } });
}
async function setup() {
  const pending: Array<{ path: string; finish: (response: Response) => void }> = [];
  const now = Date.now();
  const fetcher = vi.fn((input: RequestInfo | URL) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(new Response(JSON.stringify({
      data: { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
        last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
        absolute_expires_at: new Date(now + 3600000).toISOString()
      } }, warnings: [], errors: []
    }), { headers: { "Content-Type": "application/json" } }));
    expect(String(input)).toMatch(/^\/api\/v1\/reports\/report-\d{12}\/presentation\?read=saved(?:&view=thumbnail)?$/);
    return new Promise<Response>(finish => pending.push({ path: String(input), finish }));
  });
  vi.stubGlobal("fetch", fetcher);
  let serial = 0;
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => "blob:" + window.location.origin + "/queued-" + ++serial });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const tree = (visible = true, selected = ids) => <StrictMode><AccountSessionProvider account={account}>
    {selected.map(id => <PrivateGameVisual key={id} title={id} reportId={id} enabled={visible} compact />)}
  </AccountSessionProvider></StrictMode>;
  return { account, pending, fetcher, revoke, tree };
}

it("bounds a visible five-row image burst to one request while retaining every row", async () => {
  const { pending, tree } = await setup();
  render(tree());
  await act(async () => {});
  expect(pending).toHaveLength(1);
  for (let index = 0; index < ids.length; index++) {
    expect(pending[index].path).toBe("/api/v1/reports/" + ids[index] + "/presentation?read=saved&view=thumbnail");
    await act(async () => pending[index].finish(image()));
    await screen.findByRole("img", { name: ids[index] + " · cover" });
    if (index + 1 < ids.length) await waitFor(() => expect(pending).toHaveLength(index + 2));
  }
  expect(pending).toHaveLength(5);
  expect(screen.getAllByRole("img", { name: / · cover$/ })).toHaveLength(5);
});

it("cancels hidden rows and schedules bounded saved-only reads on reentry", async () => {
  const { pending, tree } = await setup();
  const view = render(tree());
  await act(async () => {});
  expect(pending).toHaveLength(1);
  view.rerender(tree(false));
  await act(async () => pending[0].finish(image()));
  expect(pending).toHaveLength(1);
  view.rerender(tree());
  await waitFor(() => expect(pending).toHaveLength(2));
  expect(pending[1].path).toContain(ids[0]);
  for (let index = 0; index < ids.length; index++) {
    expect(pending[index + 1].path).toContain("?read=saved&view=thumbnail");
    await act(async () => pending[index + 1].finish(image()));
    await screen.findByRole("img", { name: ids[index] + " · cover" });
    if (index + 1 < ids.length) await waitFor(() => expect(pending).toHaveLength(index + 3));
  }
  expect(pending.filter(item => item.path.includes(ids[0]))).toHaveLength(2);
  expect(screen.getAllByRole("img", { name: / · cover$/ })).toHaveLength(5);
});

it("releases scheduling after a failed response without automatically retrying it", async () => {
  const { pending, tree } = await setup();
  const view = render(tree(true, ids.slice(0, 2)));
  await act(async () => {});
  await act(async () => pending[0].finish(new Response(JSON.stringify({
    data: null, warnings: [], errors: [{ code: "service_unavailable" }]
  }), { status: 503, headers: { "Content-Type": "application/json" } })));
  await waitFor(() => expect(pending).toHaveLength(2));
  await act(async () => pending[1].finish(image()));
  await screen.findByRole("img", { name: ids[1] + " · cover" });
  view.rerender(tree(false, ids.slice(0, 1)));
  view.rerender(tree(true, ids.slice(0, 1)));
  await act(async () => {});
  expect(pending).toHaveLength(3);
  expect(pending[2].path).toContain("?read=saved&view=thumbnail");
  await act(async () => pending[2].finish(image()));
  expect(await screen.findByRole("img", { name: ids[0] + " · cover" })).toBeVisible();
  expect(pending).toHaveLength(3);
});

it("invalidates queued work and private resources without dispatching another image", async () => {
  const { account, pending, tree, revoke } = await setup();
  render(tree());
  await act(async () => {});
  await act(async () => pending[0].finish(image()));
  await screen.findByRole("img", { name: ids[0] + " · cover" });
  expect(pending).toHaveLength(2);
  act(() => account.invalidate());
  await act(async () => pending[1].finish(image()));
  expect(pending).toHaveLength(2);
  expect(screen.queryByRole("img", { name: / · cover$/ })).not.toBeInTheDocument();
  expect(revoke).toHaveBeenCalledOnce();
});

it("does not serialize independent account sessions behind one global image slot", async () => {
  const { pending, tree } = await setup();
  const other = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(other); await other.check();
  render(<>{tree(true, ids.slice(0, 1))}<AccountSessionProvider account={other}>
    <PrivateGameVisual title={ids[4]} reportId={ids[4]} enabled compact />
  </AccountSessionProvider></>);
  await act(async () => {});
  expect(pending.map(item => item.path)).toEqual([
    "/api/v1/reports/" + ids[0] + "/presentation?read=saved&view=thumbnail",
    "/api/v1/reports/" + ids[4] + "/presentation?read=saved&view=thumbnail"
  ]);
  await act(async () => { pending.forEach(item => item.finish(image())); });
  expect(await screen.findAllByRole("img", { name: / · cover$/ })).toHaveLength(2);
});

it("prioritizes the selected hero, keeps thumbnail FIFO and makes release idempotent", async () => {
  const { account } = await setup();
  const signal = new AbortController().signal;
  const first = await acquirePresentationTurn(account, signal, "thumbnail", ids[0]);
  const order: string[] = [];
  const second = acquirePresentationTurn(account, signal, "thumbnail", ids[1]).then(release => { order.push("second"); return release; });
  const third = acquirePresentationTurn(account, signal, "thumbnail", ids[2]).then(release => { order.push("third"); return release; });
  const hero = acquirePresentationTurn(account, signal, "hero", ids[3]).then(release => { order.push("hero"); return release; });
  first(); first();
  const releaseHero = await hero;
  expect(order).toEqual(["hero"]);
  releaseHero();
  const releaseSecond = await second;
  expect(order).toEqual(["hero", "second"]);
  releaseSecond();
  (await third)();
  expect(order).toEqual(["hero", "second", "third"]);
});

it("bounds pending work and waiting time without starting or recording a server attempt", async () => {
  const { account, pending } = await setup();
  vi.useFakeTimers();
  try {
    const signal = new AbortController().signal;
    const first = await acquirePresentationTurn(account, signal, "thumbnail", ids[0]);
    const waiting = Array.from({ length: 16 }, (_, n) =>
      acquirePresentationTurn(account, signal, "thumbnail", "queued-" + n).catch(() => "expired"));
    await expect(acquirePresentationTurn(account, signal, "hero", "overflow")).rejects.toThrow("full");
    await vi.advanceTimersByTimeAsync(29_999);
    expect(pending).toHaveLength(0);
    await vi.advanceTimersByTimeAsync(1);
    expect(await Promise.all(waiting)).toEqual(Array(16).fill("expired"));
    first();
    (await acquirePresentationTurn(account, signal, "hero", ids[1]))();
    expect(pending).toHaveLength(0);
  } finally { vi.useRealTimers(); }
});

it("rejects duplicate queued or active image work and aborts pending items", async () => {
  const { account } = await setup();
  const controller = new AbortController();
  const first = await acquirePresentationTurn(account, controller.signal, "thumbnail", ids[0]);
  await expect(acquirePresentationTurn(account, controller.signal, "thumbnail", ids[0])).rejects.toThrow("already");
  const queued = acquirePresentationTurn(account, controller.signal, "thumbnail", ids[1]).catch(() => "cancelled");
  await expect(acquirePresentationTurn(account, controller.signal, "thumbnail", ids[1])).rejects.toThrow("already");
  controller.abort();
  expect(await queued).toBe("cancelled");
  await expect(acquirePresentationTurn(account, controller.signal, "hero", ids[2])).rejects.toThrow("cancelled");
  first();
});

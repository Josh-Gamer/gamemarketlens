/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";
import { ReportArtwork } from "./components/ReportArtwork";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { artworkCopy, isArtworkData, type ArtworkData, type ArtworkState } from "./reportArtwork";

const id = "report-0123456789ab", path = `/api/v1/reports/${id}/artwork`;
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(a => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } });
const failure = (code: string) => new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code }] }), { status: 409, headers: { "Content-Type": "application/json" } });
const state = (value: ArtworkState) => ({ state: value, can_prepare: value === "not_started" });
const artwork = (value: ArtworkState = "not_started"): ArtworkData => ({ enabled: true, web: state(value), pdf: state(value) });
function image() {
  return new Response(new Uint8Array([255, 216, 255, 217]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
    "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": "cover", "X-GML-Image-Synthetic": "true",
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().slice(0, 19) + "Z"
  } });
}
async function setup(initial = artwork(), language: "en" | "zh-CN" | "zh-TW" = "en") {
  const now = Date.now();
  const session = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
    last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
    absolute_expires_at: new Date(now + 3600000).toISOString()
  } };
  const remote = { data: initial, get: undefined as (() => Promise<Response>) | undefined,
    post: async (_init: RequestInit) => json(artwork("ready")) };
  const calls: { path: string; method: string; body?: BodyInit | null }[] = [];
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init: RequestInit = {}) => {
    const target = String(input);
    if (target === "/api/v1/session") return Promise.resolve(json(session));
    calls.push({ path: target, method: init.method ?? "GET", body: init.body });
    if (target === path) return init.method === "POST" ? remote.post(init) : remote.get?.() ?? Promise.resolve(json(remote.data));
    expect(target.startsWith(`/api/v1/reports/${id}/presentation`)).toBe(true);
    return Promise.resolve(image());
  }));
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => "blob:" + window.location.origin + "/artwork-test" });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const recovered = vi.fn(() => true);
  const tree = (visible = true) => <StrictMode><InterfaceLanguageProvider initialLanguage={language}><AccountSessionProvider account={account}>
    {visible && <ReportArtwork title="Synthetic game" reportId={id} enabled initial version="original" takeRecoveredArtwork={recovered} />}
    <p>Saved report body stays readable.</p>
  </AccountSessionProvider></InterfaceLanguageProvider></StrictMode>;
  const view = render(tree());
  await waitFor(() => expect(calls.some(c => c.path === path)).toBe(true));
  return { remote, calls, account, view, tree, revoke, recovered };
}

it("does not prepare on open, rerender, or recovered first-result intent", async () => {
  const { calls, recovered, tree, view } = await setup();
  await screen.findByRole("button", { name: "Prepare Web artwork" });
  view.rerender(tree()); view.rerender(tree());
  expect(calls.filter(c => c.method === "POST" && c.path === path)).toEqual([]);
  expect(calls.filter(c => c.path.includes("presentation")).map(c => c.path)).toEqual([`/api/v1/reports/${id}/presentation?read=saved`]);
  expect(recovered).not.toHaveBeenCalled();
});

it("prepares only the explicitly selected allowance once, then reads saved state after remount", async () => {
  const { calls, remote, view, tree } = await setup();
  let finish!: (value: Response) => void;
  remote.post = () => new Promise(resolve => { finish = resolve; });
  const button = await screen.findByRole("button", { name: "Prepare Web artwork" });
  fireEvent.click(button); fireEvent.click(button);
  await waitFor(() => expect(calls.filter(c => c.method === "POST" && c.path === path)).toHaveLength(1));
  expect(calls.find(c => c.method === "POST" && c.path === path)?.body).toBe(JSON.stringify({ use: "web" }));
  view.rerender(tree(false)); remote.data = { ...artwork(), web: state("ready") };
  await act(async () => { finish(json(remote.data)); });
  view.rerender(tree());
  await screen.findByText("Artwork is saved.");
  expect(screen.queryByRole("button", { name: "Prepare Web artwork" })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Prepare PDF artwork" })).toBeVisible();
  expect(calls.filter(c => c.method === "POST" && c.path === path)).toHaveLength(1);
});

it.each(["preparing", "unknown", "fetch_failed", "save_failed", "no_suitable_image", "expired", "revoked"] as const)("shows %s without offering an acquisition retry", async value => {
  const { calls } = await setup(artwork(value));
  await waitFor(() => expect(screen.getAllByText(artworkCopy[value])).toHaveLength(2));
  expect(screen.queryByRole("button", { name: /Prepare (Web|PDF) artwork/ })).not.toBeInTheDocument();
  expect(calls.filter(c => c.method === "POST" && c.path === path)).toEqual([]);
  expect(screen.getByText("Saved report body stays readable.")).toBeVisible();
});

it("clears already displayed bytes when a status check proves revocation", async () => {
  const { remote, revoke } = await setup(artwork("ready"));
  await screen.findByAltText("Synthetic game · cover");
  remote.data = artwork("revoked");
  fireEvent.click(screen.getByRole("button", { name: "Check artwork status" }));
  await waitFor(() => expect(screen.queryByAltText("Synthetic game · cover")).not.toBeInTheDocument());
  expect(revoke).toHaveBeenCalled();
});

it("keeps the status control and keyboard focus while recovering from a failed read", async () => {
  const { remote, calls } = await setup(artwork("ready"));
  remote.get = async () => failure("service_unavailable");
  const refresh = await screen.findByRole("button", { name: "Check artwork status" });
  fireEvent.click(refresh);
  await screen.findByText("Artwork status cannot be confirmed right now. Check status before attempting preparation again.", { exact: false });
  let finish!: (value: Response) => void;
  remote.get = () => new Promise(resolve => { finish = resolve; });
  refresh.focus();
  expect(refresh).toHaveFocus();
  fireEvent.click(refresh);
  await waitFor(() => expect(finish).toBeTypeOf("function"));
  expect(refresh).toBeInTheDocument();
  expect(refresh).toHaveFocus();
  expect(refresh).toHaveAttribute("aria-disabled", "true");
  const reads = calls.filter(c => c.path === path).length;
  fireEvent.click(refresh);
  expect(calls.filter(c => c.path === path)).toHaveLength(reads);
  await act(async () => { finish(json(artwork("ready"))); });
  expect(screen.getByRole("button", { name: "Check artwork status" })).toBe(refresh);
  expect(refresh).toHaveFocus();
  expect(refresh).not.toHaveAttribute("aria-disabled", "true");
  expect(screen.getAllByText("Artwork is saved.")).toHaveLength(2);
  expect(calls.filter(c => c.method === "POST" && c.path === path)).toEqual([]);
});

it("clears state on account invalidation and ignores a late preparation response", async () => {
  const { remote, account } = await setup();
  let finish!: (value: Response) => void;
  remote.post = () => new Promise(resolve => { finish = resolve; });
  fireEvent.click(await screen.findByRole("button", { name: "Prepare Web artwork" }));
  await waitFor(() => expect(finish).toBeTypeOf("function"));
  act(() => account.invalidate());
  await act(async () => { finish(json(artwork("ready"))); });
  expect(screen.queryByText("Artwork is saved.")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Prepare PDF artwork" })).not.toBeInTheDocument();
});

it.each(["image_denied", "image_changed"])("accepts the bounded %s refusal envelope", code => {
  const guard = envelopeGuard(isArtworkData, [...HISTORY_ERRORS, "image_denied", "image_changed"]);
  expect(guard({ data: null, warnings: [], errors: [{ code }] })).toBe(true);
  expect(guard({ data: null, warnings: [], errors: [{ code: "unexpected" }] })).toBe(false);
});

it("does not retry a server refusal or an ambiguous response automatically", async () => {
  const { remote, calls } = await setup();
  remote.post = async () => failure("image_denied");
  fireEvent.click(await screen.findByRole("button", { name: "Prepare Web artwork" }));
  await screen.findByText("This artwork allowance is unavailable for preparation. Check its saved status.", { exact: false });
  expect(calls.filter(c => c.method === "POST" && c.path === path)).toHaveLength(1);
  expect(screen.queryByRole("button", { name: "Prepare PDF artwork" })).not.toBeInTheDocument();
});

it.each(["en", "zh-CN", "zh-TW"] as const)("renders status copy in %s", async language => {
  await setup(artwork("ready"), language);
  const messages = { en: "Artwork is saved.", "zh-CN": "图片已保存。", "zh-TW": "圖片已儲存。" };
  await waitFor(() => expect(screen.getAllByText(messages[language])).toHaveLength(2));
});

it("rejects extra fields and a consumed state that falsely offers another preparation", () => {
  expect(isArtworkData(artwork())).toBe(true);
  expect(isArtworkData({ ...artwork(), token: "not-allowed" })).toBe(false);
  expect(isArtworkData({ ...artwork(), web: { state: "unknown", can_prepare: true } })).toBe(false);
  expect(isArtworkData({ ...artwork(), web: { state: "bogus", can_prepare: false } })).toBe(false);
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";

const id = "report-0123456789ab";
const csrf = "c1.test." + "a".repeat(43);
const permit = { current: () => true, csrf };
const bytes = new Uint8Array([0xff, 0xd8, 0xff, 0xd9]);
const headers = { Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4", "X-Content-Type-Options": "nosniff",
  "X-GML-Image-Kind": "artwork", "X-GML-Image-Synthetic": "true", "Cache-Control": "no-store",
  "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
  "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().replace(/\.\d{3}Z$/, "Z") };
const transport = () => new BffTransport({ kind: "protected", origin: window.location.origin });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it("posts one CSRF-bound private image preparation without a provider URL, key or model call", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(bytes, { headers })); vi.stubGlobal("fetch", fetcher);
  const reply = await transport().presentation(id, permit);
  expect(reply.ok && reply.data).toMatchObject({ bytes, kind: "artwork", synthetic: true });
  expect(fetcher.mock.calls).toHaveLength(1);
  expect(fetcher.mock.calls[0]).toMatchObject([`/api/v1/reports/${id}/presentation`, {
    method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store", headers: { Accept: "image/jpeg", "Content-Type": "application/json", "X-GMI-CSRF": csrf }
  }]);
  expect(fetcher.mock.calls[0][1].body).toBe("{}");
  expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("Authorization");
  await expect(transport().presentation("../arbitrary", permit)).rejects.toThrow();
  expect(fetcher.mock.calls).toHaveLength(1);
});
it.each(Object.keys(headers))("rejects malformed or cacheable image header %s", async name => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(bytes, { headers: { ...headers, [name]: "invalid" } })));
  expect(await transport().presentation(id, permit)).toMatchObject({ ok: false });
});
it("bounds image bytes before releasing a Blob and never retries", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(bytes, { headers: { ...headers, "Content-Length": String(3 * 1024 * 1024 + 1) } }));
  vi.stubGlobal("fetch", fetcher);
  expect(await transport().presentation(id, permit)).toMatchObject({ ok: false });
  expect(fetcher).toHaveBeenCalledTimes(1);
});

async function mountImage(next: () => Promise<Response>, language: InterfaceLanguage = "en") {
  const now = Date.now();
  const data = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
    last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 299000).toISOString(),
    absolute_expires_at: new Date(now + 299000).toISOString()
  } };
  const fetcher = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(new Response(JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    expect(String(input)).toBe(`/api/v1/reports/${id}/presentation`);
    return next();
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(transport()); accounts.push(account); await account.check();
  const tree = (enabled: boolean, mounted = true) => <StrictMode><InterfaceLanguageProvider initialLanguage={language}><AccountSessionBoundary account={account}>{mounted && <PrivateGameVisual title="Synthetic garden" reportId={id} enabled={enabled} />}</AccountSessionBoundary></InterfaceLanguageProvider></StrictMode>;
  const view = render(tree(true));
  await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1));
  return { account, fetcher, view, tree };
}

it.each(["invalidation", "route"])("automatically authorizes once under StrictMode and revokes its image on %s", async reason => {
  const url = `blob:${window.location.origin}/synthetic-image`;
  const create = vi.fn(() => url), revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  let done!: (response: Response) => void;
  const { account, fetcher, view, tree } = await mountImage(() => new Promise(resolve => { done = resolve; }));
  const button = screen.getByRole("button", { name: "Loading permitted artwork…" });
  expect(button).toHaveAttribute("aria-disabled", "true"); fireEvent.click(button); fireEvent.click(button);
  view.rerender(tree(true));
  await act(async () => done(new Response(bytes, { headers })));
  expect(await screen.findByRole("img", { name: "Synthetic garden · artwork" })).toHaveAttribute("src", url);
  expect(screen.getByText("Synthetic demonstration artwork")).toBeVisible();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1);
  if (reason === "invalidation") act(() => account.invalidate());
  else view.rerender(tree(false));
  await waitFor(() => expect(revoke).toHaveBeenCalledWith(url));
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});
it("discards a late image after a hard boundary without creating any Blob", async () => {
  const create = vi.fn(); Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  let done!: (response: Response) => void;
  const { account, fetcher } = await mountImage(() => new Promise(resolve => { done = resolve; }));
  act(() => account.invalidate());
  expect(fetcher.mock.calls.find(([path]) => String(path).endsWith("/presentation"))![1]!.signal!.aborted).toBe(true);
  await act(async () => done(new Response(bytes, { headers })));
  expect(create).not.toHaveBeenCalled();
});
it.each([
  ["en", "No permitted artwork is available. The complete report remains readable."],
  ["zh-CN", "没有可用的获准图片，仍可完整阅读报告。"],
  ["zh-TW", "沒有可用的獲準圖片，仍可完整閱讀報告。"]
] as const)("keeps validated unavailable artwork distinct after remount in %s", async (language, message) => {
  const { account, fetcher, view, tree } = await mountImage(async () => new Response(JSON.stringify({
    data: null, warnings: [], errors: [{ code: "report_not_found" }]
  }), { status: 404, headers: { "Content-Type": "application/json" } }), language);
  expect(await screen.findByText(message)).toBeVisible();
  expect(screen.getByText(message).closest(".gml-private-visual")!.querySelector("button")).toBeNull();
  view.rerender(tree(true, false)); view.rerender(tree(true));
  expect(await screen.findByText(message)).toBeVisible();
  expect(screen.getByText(message).closest(".gml-private-visual")!.querySelector("button")).toBeNull();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1);
  act(() => account.invalidate());
  expect(screen.queryByText(message)).not.toBeInTheDocument();
  await act(async () => { await account.check(); });
  expect(await screen.findByText(message)).toBeVisible();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(2);
});
it.each([
  ["en", "Artwork availability could not be confirmed. You can retry manually.", "Check artwork availability"],
  ["zh-CN", "暂时无法确认图片是否可用，你可以手动重试。", "检查图片是否可用"],
  ["zh-TW", "暫時無法確認圖片是否可用，你可以手動重試。", "檢查圖片是否可用"]
] as const)("offers an explicit availability check after a temporary failure in %s", async (language, message, action) => {
  const { fetcher, view, tree } = await mountImage(async () => new Response(JSON.stringify({
    data: null, warnings: [], errors: [{ code: "service_unavailable" }]
  }), { status: 503, headers: { "Content-Type": "application/json" } }), language);
  expect(await screen.findByText(message)).toBeVisible();
  view.rerender(tree(false)); view.rerender(tree(true));
  const button = await screen.findByRole("button", { name: action });
  expect(button).toBeEnabled();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1);
  button.focus();
  fireEvent.click(button); fireEvent.click(button);
  await waitFor(() => expect(button).not.toHaveAttribute("aria-disabled", "true"));
  expect(button).toHaveFocus();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(2);
});
it("does not treat an unvalidated 404 response as confirmed unavailable", async () => {
  const { fetcher } = await mountImage(async () => new Response("not a valid envelope", {
    status: 404, headers: { "Content-Type": "application/json" }
  }));
  expect(await screen.findByText("The response failed validation and was not displayed. No automatic retry was made.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Check artwork availability" })).toBeEnabled();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1);
});
it("requests server reauthorization on a ready remount and stops automatic replay after a cache miss", async () => {
  const url = `blob:${window.location.origin}/cached-image`;
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => url });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  let available = true;
  const { fetcher, view, tree } = await mountImage(async () => available
    ? new Response(bytes, { headers })
    : new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "report_not_found" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
  await screen.findByRole("img");
  view.rerender(tree(false));
  expect(revoke).toHaveBeenCalledWith(url);
  view.rerender(tree(true));
  await screen.findByRole("img");
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(2);
  available = false; view.rerender(tree(false)); view.rerender(tree(true));
  const message = "No permitted artwork is available. The complete report remains readable.";
  await screen.findByText(message);
  expect(screen.getByText(message).closest(".gml-private-visual")!.querySelector("button")).toBeNull();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(3);
  view.rerender(tree(false)); view.rerender(tree(true));
  await screen.findByText(message);
  expect(screen.getByText(message).closest(".gml-private-visual")!.querySelector("button")).toBeNull();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(3);
});
it("releases the Blob at the server cutoff without a new request", async () => {
  const url = `blob:${window.location.origin}/expiry-image`;
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => url });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const cutoff = new Date(Date.now() + 10000).toISOString().replace(/\.\d{3}Z$/, "Z");
  let done!: (response: Response) => void;
  const { fetcher, view, tree } = await mountImage(() => new Promise(resolve => { done = resolve; }));
  vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
  await act(async () => done(new Response(bytes, { headers: { ...headers, Date: new Date().toUTCString(), "X-GML-Image-Expires": cutoff } })));
  expect(screen.getByRole("img", { name: "Synthetic garden · artwork" })).toHaveAttribute("src", url);
  view.rerender(tree(true)); fireEvent.mouseEnter(screen.getByRole("img"));
  await act(async () => { vi.advanceTimersByTime(10001); });
  expect(screen.getByText("This image display has expired. You can check whether artwork is still available.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Check artwork availability" })).toBeEnabled();
  expect(revoke).toHaveBeenCalledWith(url);
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/presentation"))).toHaveLength(1);
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { presentationOutcome } from "./presentationAttempts";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";

const id = "report-0123456789ab";
const path = "/api/v1/reports/" + id + "/presentation";
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } });
const failure = (code: string, status: number) => new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code }] }), { status, headers: { "Content-Type": "application/json" } });
function image() {
  return new Response(new Uint8Array([0xff, 0xd8, 0xff, 0xd9]), { headers: {
    Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
    "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": "cover", "X-GML-Image-Synthetic": "true",
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Image-Expires": new Date(Date.now() + 300000).toISOString().replace(/\.\d{3}Z$/, "Z")
  } });
}
async function setup(next: () => Promise<Response>, initial = false, compact = false) {
  const now = Date.now();
  const session = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-4000-8000-000000000001", created_at: new Date(now - 1000).toISOString(),
    last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 300000).toISOString(),
    absolute_expires_at: new Date(now + 3600000).toISOString()
  } };
  const sessionReply = { current: () => Promise.resolve(json(session)) };
  const requests: string[] = [];
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    if (String(input) === "/api/v1/session") return sessionReply.current();
    expect([path, path + "?read=saved", path + "?read=saved&view=thumbnail"]).toContain(String(input));
    requests.push(String(input));
    return next();
  }));
  let serial = 0;
  const revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: () => "blob:" + window.location.origin + "/saved-" + ++serial });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const tree = (enabled = true, version = "original", visible = true, readRevision = 0) => <StrictMode><InterfaceLanguageProvider initialLanguage="en"><AccountSessionProvider account={account}>
    {visible && <PrivateGameVisual title="Original synthetic game" reportId={id} enabled={enabled} version={version} initial={initial} compact={compact} readRevision={readRevision} />}
    <p>Report body and Evidence remain readable.</p>
  </AccountSessionProvider></InterfaceLanguageProvider></StrictMode>;
  const view = render(tree());
  return { account, requests, revoke, view, tree, sessionReply, session };
}

it.each([false, true])("recovers a generic 404 locally using only saved reads (thumbnail %s)", async compact => {
  let available = false;
  const { account, requests, tree, view } = await setup(async () => available ? image() : failure("report_not_found", 404), false, compact);
  const retry = await screen.findByRole("button", { name: "Retry artwork reading" });
  expect(screen.getByText("Report body and Evidence remain readable.")).toBeVisible();
  for (let n = 0; n < 3; n++) view.rerender(tree());
  expect(requests).toHaveLength(1);
  available = true; retry.focus(); fireEvent.click(retry); fireEvent.click(retry);
  expect(await screen.findByAltText("Original synthetic game · cover")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Retry artwork reading" })).not.toBeInTheDocument();
  expect(screen.queryByText(/could not be accessed for artwork/)).not.toBeInTheDocument();
  expect(screen.getByRole("group", { name: "Original synthetic game · Presentation image" })).toHaveFocus();
  expect(requests).toEqual(Array(2).fill(path + (compact ? "?read=saved&view=thumbnail" : "?read=saved")));
  expect(presentationOutcome(account, `${compact ? "thumbnail" : "hero"}:${id}:original`)).toBeUndefined();
});

it.each([
  ["image_not_saved", 404, "No saved artwork is available. The report remains readable."],
  ["image_expired", 410, "The saved artwork display period has ended. The report remains readable."],
  ["image_denied", 409, "Permission to display this artwork is no longer available."],
  ["image_changed", 409, "The saved report version changed. Reopen the report to read its artwork."]
] as const)("distinguishes %s without invalidating the readable report", async (code, status, message) => {
  const { account, requests } = await setup(async () => failure(code, status));
  expect(await screen.findByText(message)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Retry artwork reading" })).not.toBeInTheDocument();
  expect(account.snapshot().status).toBe("authenticated");
  expect(requests).toEqual([path + "?read=saved"]);
});

it("rechecks failed images once per explicit refresh and retains valid bytes on later refreshes", async () => {
  let available = false;
  const { requests, revoke, tree, view } = await setup(async () => available ? image() : failure("image_read_unavailable", 503));
  await screen.findByRole("button", { name: "Retry artwork reading" });
  view.rerender(tree(true, "original", true, 1));
  await waitFor(() => expect(requests).toHaveLength(2));
  await screen.findByRole("button", { name: "Retry artwork reading" });
  view.rerender(tree(true, "original", true, 1));
  expect(requests).toHaveLength(2);
  available = true;
  view.rerender(tree(true, "original", true, 2));
  const img = await screen.findByAltText("Original synthetic game · cover");
  view.rerender(tree(true, "original", true, 3));
  expect(img).toBeVisible(); expect(revoke).not.toHaveBeenCalled();
  expect(requests).toEqual(Array(3).fill(path + "?read=saved"));
});

it("keeps first acquisition separate and makes its recovery saved-only", async () => {
  let available = false;
  const { account, requests, tree, view } = await setup(async () => available ? image() : failure("service_unavailable", 503), true);
  fireEvent.click(await screen.findByRole("button", { name: "Retry artwork reading" }));
  await waitFor(() => expect(requests).toHaveLength(2));
  expect(requests).toEqual([path, path + "?read=saved"]);
  available = true; view.rerender(tree(true, "original", false)); view.rerender(tree());
  await screen.findByAltText("Original synthetic game · cover");
  expect(requests).toEqual([path, path + "?read=saved", path + "?read=saved"]);
  expect(presentationOutcome(account, `hero:${id}:original`)).toBe("pending");
});

it("retains a valid image during a same-account check, then clears it on hard invalidation", async () => {
  const { account, requests, revoke, tree, view, sessionReply, session } = await setup(async () => image());
  const img = await screen.findByAltText("Original synthetic game · cover");
  let finish!: (response: Response) => void;
  sessionReply.current = () => new Promise(resolve => { finish = resolve; });
  let checking!: Promise<void>;
  act(() => { checking = account.check(); });
  view.rerender(tree(false));
  expect(img).toBeVisible(); expect(revoke).not.toHaveBeenCalled();
  await act(async () => { finish(json(session)); await checking; });
  view.rerender(tree());
  expect(await screen.findByAltText("Original synthetic game · cover")).toHaveAttribute("src", img.getAttribute("src"));
  expect(requests).toHaveLength(1);
  act(() => account.invalidate());
  expect(revoke).toHaveBeenCalledOnce();
  expect(screen.queryByAltText("Original synthetic game · cover")).not.toBeInTheDocument();
});

it("clears stale version bytes and recovers a browser decode failure with a fresh URL", async () => {
  const { requests, revoke, tree, view } = await setup(async () => image());
  const old = (await screen.findByAltText("Original synthetic game · cover")).getAttribute("src");
  view.rerender(tree(true, "new-version"));
  await waitFor(() => expect(requests).toHaveLength(2));
  const current = await screen.findByAltText("Original synthetic game · cover");
  expect(current.getAttribute("src")).not.toBe(old);
  expect(revoke).toHaveBeenCalledWith(old);
  fireEvent.error(current);
  expect(screen.queryByAltText("Original synthetic game · cover")).not.toBeInTheDocument();
  fireEvent.click(await screen.findByRole("button", { name: "Retry artwork reading" }));
  expect(await screen.findByAltText("Original synthetic game · cover")).toBeVisible();
  expect(requests).toHaveLength(3);
  expect(screen.queryByText(/could not be displayed safely/)).not.toBeInTheDocument();
});
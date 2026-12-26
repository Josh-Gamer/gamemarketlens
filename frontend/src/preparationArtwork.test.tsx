/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createHash, webcrypto } from "node:crypto";
import { Blob as BinaryBlob } from "node:buffer";
import { canRequestPresentation, presentationOutcome } from "./presentationAttempts";
import { currentPreview } from "./standingDelivery";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { ResearchPreparation } from "./components/ResearchPreparation";
import type { JointIdentity } from "./jointReport";

const path = "/api/v1/game-identities/trial/presentation";
const csrf = "c1.test." + "a".repeat(43);
const bytes = new Uint8Array([0xff, 0xd8, 0xff, 0xd9]);
const now = Date.now();
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { canonical_source: "Wikidata", canonical_source_id: "Q42",
    selected_title: "Synthetic orchard", research_object_revision: 1 },
  requested_streams: ["wikidata", "igdb"], bound_streams: ["wikidata", "igdb"],
  private_access: true, fresh_source_requests: 1, report_generated: false,
  verified_at: new Date(now - 1000).toISOString(), expires_at: new Date(now + 3600000).toISOString()
};
const headers = {
  Date: new Date().toUTCString(), "Content-Type": "image/jpeg", "Content-Length": "4",
  "X-Content-Type-Options": "nosniff", "X-GML-Image-Kind": "artwork", "X-GML-Image-Synthetic": "true",
  "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
  "X-GML-Image-Expires": new Date(now + 300000).toISOString().replace(/\.\d{3}Z$/, "Z")
};
const accounts: AccountSession[] = [];
beforeEach(() => {
  // The jsdom Blob implementation lacks the browser's arrayBuffer method.
  vi.stubGlobal("Blob", BinaryBlob);
});
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

async function mount(next: () => Promise<Response>, initial = identity,
  confirm?: (init: RequestInit) => Promise<Response>) {
  const data = { authenticated: true, csrf_token: csrf, session: {
    session_id: "00000000-0000-0000-0000-000000000001",
    created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
    idle_expires_at: new Date(now + 3500000).toISOString(), absolute_expires_at: new Date(now + 3500000).toISOString()
  } };
  const fetcher = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(new Response(
      JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    if (String(input) === preparation && confirm && _init) return confirm(_init);
    expect(String(input)).toBe(path);
    return next();
  });
  vi.stubGlobal("fetch", fetcher);
  const url = `blob:${window.location.origin}/prepared-image`;
  const create = vi.fn(() => url), revoke = vi.fn();
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const tree = (selected: JointIdentity = initial) => <StrictMode><AccountSessionBoundary account={account}>
    <ResearchPreparation identity={selected} pending={false}><button>Generate report</button></ResearchPreparation>
  </AccountSessionBoundary></StrictMode>;
  const view = render(tree());
  return { account, view, tree, create, revoke, url, fetcher,
    imageCalls: () => fetcher.mock.calls.filter(([input]) => String(input) === path) };
}

const challenge = "3" + "a".repeat(63);
const preparation = "/api/v1/game-identities/trial/prepare";
const selection = { igdb_id: 1950, selected_title: "Clockwork Orchard", research_object_revision: 1 };
const standing: JointIdentity = { ...identity, selection, bound_streams: ["igdb"],
  requested_streams: ["igdb", "wikidata", "steam_store", "steam_reviews", "opencritic", "itad"],
  fresh_source_requests: 4, binding_exclusions: [], trial_ends_at: null };
const attempt = ["preparation", "IGDB", "1950", 1, standing.verified_at].join(":");
const pinned = { ...headers, "X-GML-Result-Challenge": challenge, "X-GML-Image-Synthetic": "false",
  "X-GML-Image-Expires": new Date(Date.parse(standing.verified_at) + 900_000).toISOString().slice(0, 19) + "Z" };

function acknowledgement(pin = challenge) {
  return new Response(JSON.stringify({ data: { action: "confirm_delivery", challenge: pin },
    warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } });
}

function decoded(image: HTMLElement) {
  Object.defineProperties(image, {
    currentSrc: { value: image.getAttribute("src") }, complete: { value: true },
    naturalWidth: { value: 900 }, naturalHeight: { value: 500 }
  });
  fireEvent.load(image);
}

it("binds a single acknowledgement to the exact prepared JPEG after an attached image loads", async () => {
  vi.stubGlobal("crypto", webcrypto);
  const confirm = vi.fn(async (_init: RequestInit) => acknowledgement());
  const state = await mount(async () => new Response(bytes, { headers: pinned }), standing, confirm);
  const image = await screen.findByRole("img");
  expect(presentationOutcome(state.account, attempt)).toBe("pending");
  fireEvent.load(image);
  expect(confirm).not.toHaveBeenCalled();
  decoded(image);
  fireEvent.load(image);
  await waitFor(() => expect(presentationOutcome(state.account, attempt)).toBe("confirmed"));
  const hash = (value: Uint8Array | string) => createHash("sha256").update(value).digest("hex");
  const receipt = hash(JSON.stringify(["gml-client-preview-v1", challenge,
    { igdb_id: 1950, research_object_revision: 1, selected_title: "Clockwork Orchard" },
    "artwork", bytes.length, hash(bytes)]));
  expect(confirm).toHaveBeenCalledTimes(1);
  expect(JSON.parse(String(confirm.mock.calls[0][0].body))).toEqual({ action: "confirm_delivery", challenge, receipt });
  expect(canRequestPresentation(state.account, attempt)).toBe(false);
  expect(state.imageCalls()).toHaveLength(1);
  act(() => state.account.invalidate());
  expect(state.revoke).toHaveBeenCalledWith(state.url);
});

it.each(["decode", "lost", "mismatch", "logout", "expired"])(
  "never repeats or credits a prepared receipt after %s", async fault => {
    vi.stubGlobal("crypto", webcrypto);
    const confirm = vi.fn(async () => {
      if (fault === "lost") throw Error("Lost acknowledgement");
      return acknowledgement("3" + "b".repeat(63));
    });
    const state = await mount(async () => new Response(bytes, { headers: pinned }), standing, confirm);
    const image = await screen.findByRole("img");
    if (fault === "logout") {
      act(() => state.account.invalidate());
      decoded(image);
    } else {
      if (fault === "decode") fireEvent.error(image);
      else {
        if (fault === "expired") vi.spyOn(Date, "now").mockReturnValue(Date.parse(standing.expires_at));
        decoded(image);
      }
      await waitFor(() => expect(presentationOutcome(state.account, attempt)).toBe("failed"));
      state.view.rerender(state.tree({ ...standing }));
    }
    expect(state.revoke).toHaveBeenCalledWith(state.url);
    expect(confirm).toHaveBeenCalledTimes(["lost", "mismatch"].includes(fault) ? 1 : 0);
    expect(state.imageCalls()).toHaveLength(1);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  }
);

it.each(["identity", "synthetic", "lane", "malformed"])(
  "refuses an inapplicable preview challenge before display for %s", async fault => {
    const confirm = vi.fn(async () => acknowledgement());
    const state = await mount(async () => new Response(bytes, { headers: {
      ...pinned, "X-GML-Image-Synthetic": fault === "synthetic" ? "true" : "false",
      "X-GML-Result-Challenge": fault === "lane" ? "2" + "b".repeat(63) : fault === "malformed" ? "" : challenge
    } }), fault === "identity" ? identity : standing, confirm);
    await screen.findByText("Artwork is unavailable. You can still generate your report.");
    expect(state.create).not.toHaveBeenCalled();
    expect(confirm).not.toHaveBeenCalled();
    expect(state.imageCalls()).toHaveLength(1);
  }
);

it("keeps an unchallenged cached release available across a remount before the lazy image loads", async () => {
  const state = await mount(async () => new Response(bytes, { headers }));
  expect(await screen.findByRole("img")).toHaveAttribute("loading", "lazy");
  state.view.rerender(state.tree({ ...identity, bound_streams: ["wikidata"] }));
  await waitFor(() => expect(state.revoke).toHaveBeenCalledWith(state.url));
  state.view.rerender(state.tree());
  await screen.findByRole("img");
  expect(state.imageCalls()).toHaveLength(2);
});

it("keeps the confirmed receipt after its display permission expires", async () => {
  vi.stubGlobal("crypto", webcrypto);
  let release!: (response: Response) => void;
  const confirm = vi.fn(async () => acknowledgement());
  const state = await mount(() => new Promise(resolve => { release = resolve; }), standing, confirm);
  await waitFor(() => expect(state.imageCalls()).toHaveLength(1));
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  await act(async () => release(new Response(bytes, { headers: pinned })));
  decoded(screen.getByRole("img"));
  await vi.waitFor(() => expect(presentationOutcome(state.account, attempt)).toBe("confirmed"));
  await act(async () => { vi.advanceTimersByTime(900_000); });
  expect(state.revoke).toHaveBeenCalledWith(state.url);
  expect(presentationOutcome(state.account, attempt)).toBe("confirmed");
  expect(canRequestPresentation(state.account, attempt)).toBe(false);
  expect(confirm).toHaveBeenCalledTimes(1);
});

it("honors the earlier manifest deadline without rounding a fractional second up", async () => {
  const early = { ...standing, expires_at: new Date(now + 300_987).toISOString() };
  const expires = early.expires_at.slice(0, 19) + "Z";
  expect(currentPreview(early, expires)).toBe(true);
  expect(currentPreview(early, new Date(Date.parse(expires) + 1000).toISOString())).toBe(false);
  expect(currentPreview(early, pinned["X-GML-Image-Expires"])).toBe(false);
  expect(currentPreview(standing, new Date(now + 901_000).toISOString())).toBe(false);
});

it("automatically loads once after selection, keeps exact native identity and permits generation", async () => {
  const state = await mount(async () => new Response(bytes, { headers }));
  expect(await screen.findByRole("img", { name: "Synthetic orchard · artwork" })).toHaveAttribute("src", state.url);
  state.view.rerender(state.tree());
  expect(state.imageCalls()).toHaveLength(1);
  const init = state.imageCalls()[0][1]!;
  expect(JSON.parse(String(init.body))).toEqual(identity.selection);
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store",
    headers: { "X-GMI-CSRF": csrf } });
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  act(() => state.account.invalidate());
  expect(state.revoke).toHaveBeenCalledWith(state.url);
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});

it.each([404, 503])("keeps generation available after image error %s without replay", async status => {
  const state = await mount(async () => new Response(JSON.stringify({
    data: null, warnings: [], errors: [{ code: status === 404 ? "source_unavailable" : "service_unavailable" }]
  }), { status, headers: { "Content-Type": "application/json" } }));
  await screen.findByText("Artwork is unavailable. You can still generate your report.");
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  state.view.rerender(state.tree({ ...identity }));
  await act(async () => { await state.account.check(); });
  expect(state.imageCalls()).toHaveLength(1);
  expect(state.create).not.toHaveBeenCalled();
});

it("does not request an image without an admitted IGDB binding", async () => {
  const state = await mount(async () => { throw new Error("Unexpected artwork request"); },
    { ...identity, bound_streams: ["wikidata"] });
  await act(async () => { await Promise.resolve(); });
  expect(state.imageCalls()).toHaveLength(0);
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
});

it("discards late bytes after switching games without creating a Blob", async () => {
  let finish!: (response: Response) => void;
  const state = await mount(() => new Promise(resolve => { finish = resolve; }));
  await waitFor(() => expect(state.imageCalls()).toHaveLength(1));
  state.view.rerender(state.tree({ ...identity, bound_streams: ["wikidata"],
    selection: { ...identity.selection, selected_title: "Another game" } }));
  await act(async () => finish(new Response(bytes, { headers })));
  expect(state.create).not.toHaveBeenCalled();
  expect(state.imageCalls()[0][1]!.signal!.aborted).toBe(true);
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});

it("preserves loaded artwork through a same-session check and clears it on unmount", async () => {
  const state = await mount(async () => new Response(bytes, { headers }));
  await screen.findByRole("img");
  await act(async () => { await state.account.check(); });
  expect(screen.getByRole("img")).toHaveAttribute("src", state.url);
  expect(state.imageCalls()).toHaveLength(1);
  state.view.unmount();
  expect(state.revoke).toHaveBeenCalledWith(state.url);
});

it("rejects an already expired image before creating any browser URL", async () => {
  const state = await mount(async () => new Response(bytes, { headers: { ...headers,
    "X-GML-Image-Expires": new Date(now - 1000).toISOString().replace(/\.\d{3}Z$/, "Z") } }));
  await screen.findByText("Artwork is unavailable. You can still generate your report.");
  expect(state.create).not.toHaveBeenCalled();
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(state.imageCalls()).toHaveLength(1);
});

it("removes expired bytes without starting another image request", async () => {
  let finish!: (response: Response) => void;
  const state = await mount(() => new Promise(resolve => { finish = resolve; }));
  await waitFor(() => expect(state.imageCalls()).toHaveLength(1));
  vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
  await act(async () => finish(new Response(bytes, { headers: { ...headers, Date: new Date().toUTCString(),
    "X-GML-Image-Expires": new Date(Date.now() + 10000).toISOString().replace(/\.\d{3}Z$/, "Z") } })));
  expect(screen.getByRole("img")).toBeVisible();
  await act(async () => { vi.advanceTimersByTime(10001); });
  expect(state.revoke).toHaveBeenCalledWith(state.url);
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
  expect(state.imageCalls()).toHaveLength(1);
});

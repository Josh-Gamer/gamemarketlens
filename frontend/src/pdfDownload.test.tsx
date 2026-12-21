/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportResult } from "./JointReportResult";
import { jointDetail, jointFixture } from "./test/jointFixture";
import { completedLanguage, languageRevision } from "./test/reportLanguageVersionsFixture";
import { historyPage, testRetention } from "./test/pagedHistoryFixture";

const value = jointFixture(), saved = jointDetail(value), id = saved.summary.report_id;
const bytes = new TextEncoder().encode("%PDF-1.7 synthetic boundary fixture");
const headers = { "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
  "Content-Disposition": `attachment; filename="GameMarketLens-${id}.pdf"`,
  "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store" };
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const transport = () => new BffTransport({ kind: "protected", origin: window.location.origin });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((a) => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });

it("requests only the fixed CSRF-protected PDF operation and preserves exact bytes", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(bytes, { headers })); vi.stubGlobal("fetch", fetcher);
  const result = await transport().pdf(id, permit());
  expect(result.ok && Array.from(result.data.bytes)).toEqual(Array.from(bytes));
  expect(result.ok && result.data.filename).toBeNull();
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect(fetcher.mock.calls[0]).toMatchObject([`/api/v1/reports/${id}/pdf`, {
    method: "POST", body: "{}", credentials: "same-origin", cache: "no-store", redirect: "error",
    headers: { "X-GMI-CSRF": permit().csrf, Accept: "application/pdf" }
  }]);
});

it.each([null, "a".repeat(64)])("binds an independently saved C revision %s without another model request", async hash => {
  const bound = { ...headers, "X-GML-News-SHA256": hash ?? "none" };
  const fetcher = vi.fn().mockResolvedValueOnce(new Response(bytes, { headers: bound }))
    .mockResolvedValueOnce(new Response(bytes, { headers }))
    .mockResolvedValueOnce(new Response(bytes, { headers: { ...bound, "X-GML-News-SHA256": "b".repeat(64) } }));
  vi.stubGlobal("fetch", fetcher);
  expect((await transport().pdf(id, permit(), undefined, undefined, undefined, hash)).ok).toBe(true);
  expect(fetcher.mock.calls[0][1].headers["X-GML-News-SHA256"]).toBe(hash ?? "none");
  expect((await transport().pdf(id, permit(), undefined, undefined, undefined, hash)).ok).toBe(false);
  expect((await transport().pdf(id, permit(), undefined, undefined, undefined, hash)).ok).toBe(false);
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual(Array(3).fill('/api/v1/reports/' + id + '/pdf'));
});

it.each(Object.keys(headers))("rejects a PDF with invalid %s", async (name) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(bytes, { headers: { ...headers, [name]: "invalid" } })));
  expect(await transport().pdf(id, permit())).toMatchObject({ ok: false });
});

it("discards a late PDF after the account epoch changes without replay", async () => {
  let done!: (r: Response) => void; let current = true;
  const fetcher = vi.fn(() => new Promise<Response>((r) => { done = r; })); vi.stubGlobal("fetch", fetcher);
  const result = transport().pdf(id, { ...permit(), current: () => current });
  current = false; done(new Response(bytes, { headers }));
  await expect(result).rejects.toHaveProperty("name", "AbortError"); expect(fetcher).toHaveBeenCalledTimes(1);
});

async function mountPdf(next: () => Promise<Response>) {
  const now = Date.now();
  const data = { authenticated: true, csrf_token: permit().csrf, session: {
    session_id: "00000000-0000-0000-0000-000000000001", created_at: new Date(now - 1000).toISOString(),
    last_seen_at: new Date(now).toISOString(), idle_expires_at: new Date(now + 299000).toISOString(),
    absolute_expires_at: new Date(now + 299000).toISOString()
  } };
  const json = (data: unknown) => Promise.resolve(new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } }));
  const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input) === "/api/v1/reports") return json(historyPage([saved]));
    if (String(input) === "/api/v1/reports?view=capacity") return json({ active_count: 1, retention: testRetention });
    if (String(input) === "/api/v1/reports/" + id + "/artwork") {
      expect(init?.method).toBe("GET"); expect(init?.body).toBeUndefined();
      return json({ enabled: false, web: { state: "unavailable", can_prepare: false },
        pdf: { state: "unavailable", can_prepare: false } });
    }
    if (String(input) === "/api/v1/reports/" + id + "/commercial") return Promise.resolve(new Response(
      JSON.stringify({ data: { report_id: id, original_sha256: saved.artifacts.json.sha256, commercial: null },
        warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    if (String(input) === "/api/v1/reports/" + id + "/news") return Promise.resolve(new Response(
      JSON.stringify({ data: { report_id: id, original_sha256: saved.artifacts.json.sha256, news: null },
        warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    if (String(input) === "/api/v1/reports/" + id + "/strategy") return Promise.resolve(new Response(
      JSON.stringify({ data: { report_id: id, original_sha256: saved.artifacts.json.sha256,
        state: "closed", attempt_id: null, saved_attempt_id: null, execution_available: false,
        analysis: null, cost: null }, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    if (String(input) === "/api/v1/session") return Promise.resolve(new Response(
      JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    if (String(input) === `/api/v1/reports/${id}/presentation?read=saved`) return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "image_not_saved" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }));
    if (String(input) === `/api/v1/reports/${id}/translation?language=en`) {
      const language = completedLanguage("en");
      return Promise.resolve(new Response(JSON.stringify({ data: { ...language,
        report: { ...value, reader_language: "en", presentation: language.report!.presentation }
      }, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } }));
    }
    expect(String(input)).toBe(`/api/v1/reports/${id}/pdf?language=en&revision=` + languageRevision(1));
    return next().then(response => {
      if (response.status === 200) {
        response.headers.set("X-GML-Strategy-SHA256", "none");
        response.headers.set("X-GML-News-SHA256", "none");
        response.headers.set("X-GML-Commercial-Selection", "none");
      }
      return response;
    });
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(transport()); accounts.push(account); await account.check();
  const view = render(<AccountSessionBoundary account={account}><JointReportResult value={value} saved={saved} /></AccountSessionBoundary>);
  const header = view.container.querySelector("header");
  expect(header).not.toBeNull();
  const controls = within(header!);
  const artworkStatus = await controls.findByText("No saved artwork is available. The report remains readable.",
    {}, { timeout: 3000 });
  expect(artworkStatus).toHaveAttribute("role", "status");
  expect(controls.queryByRole("button", { name: "Check artwork availability" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation"))
    .map(([path]) => String(path))).toEqual([`/api/v1/reports/${id}/presentation?read=saved`]);
  const button = controls.getByRole("button", { name: "Download PDF" });
  await waitFor(() => expect(button).toBeEnabled());
  return { account, fetcher, button };
}

function pdfStatus(message: string) {
  const result = screen.getByText(message).closest('[role="status"]')!;
  expect(result).toHaveTextContent(message);
  const header = result.closest("header")!;
  expect(header).toContainElement(within(header).getByRole("button", { name: /Download.*PDF/ }));
  const report = result.closest("section[aria-labelledby]");
  expect(report).toHaveRole("region");
  expect(report).toHaveAccessibleName(value.report.research_object.title);
  expect(result).toHaveAttribute("role", "status");
  return result;
}

it.each(["origin", "cloudflare"])("%s: debounces report clicks and releases the exact private PDF Blob", async (boundary) => {
  let done!: (r: Response) => void;
  const replyHeaders = new Headers(headers);
  if (boundary === "cloudflare") {
    replyHeaders.delete("Cloudflare-CDN-Cache-Control");
    replyHeaders.set("CF-Cache-Status", "DYNAMIC");
  }
  const create = vi.fn(() => "blob:synthetic-pdf"), revoke = vi.fn(), click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const { account, fetcher, button } = await mountPdf(() => new Promise<Response>((r) => { done = r; }));
  fireEvent.click(button); fireEvent.click(button);
  expect(button).toBeDisabled(); expect(screen.getByText("Preparing GameMarketLens PDF…")).toBeVisible();
  await act(async () => { done(new Response(bytes, { headers: replyHeaders })); });
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/pdf?"))).toHaveLength(1);
  expect(click).toHaveBeenCalledTimes(1); expect(create).toHaveBeenCalledTimes(1);
  const anchor = click.mock.instances[0];
  if (!(anchor instanceof HTMLAnchorElement)) throw new Error("Expected PDF download anchor");
  const date = new Date(value.report.generated_at).toISOString().slice(0, 10);
  expect(anchor.download).toBe(`GameMarketLens-${value.report.research_object.title}-English-${date}.pdf`);
  expect(pdfStatus("PDF download requested; check your browser's download list to confirm it was saved.")).toHaveTextContent("download requested");
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation"))
    .map(([path]) => String(path))).toEqual([`/api/v1/reports/${id}/presentation?read=saved`]);
  const advanced = screen.getByText("Advanced downloads · Canonical originals");
  fireEvent.click(advanced);
  const downloads = within(advanced.closest("details")!);
  expect(downloads.getByRole("button", { name: "Download original JSON" })).toBeVisible();
  expect(downloads.getByRole("button", { name: "Download original Markdown" })).toBeVisible();
  act(() => account.dispose()); expect(revoke).toHaveBeenCalledWith("blob:synthetic-pdf");
});

it("uses the actual exported language when translation completes after the visible report loaded", async () => {
  const date = new Date(value.report.generated_at).toISOString().slice(0, 10);
  const name = `GameMarketLens-${value.report.research_object.title}-繁體中文-${date}.pdf`;
  const replyHeaders = { ...headers, "Content-Disposition": headers["Content-Disposition"] +
    "; filename*=UTF-8''" + encodeURIComponent(name) };
  const create = vi.fn(() => "blob:actual-language");
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  const { button } = await mountPdf(async () => new Response(bytes, { headers: replyHeaders }));
  fireEvent.click(button);
  await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
  const anchor = click.mock.instances[0];
  expect(anchor).toBeInstanceOf(HTMLAnchorElement);
  expect((anchor as HTMLAnchorElement).download).toBe(name);
});

it("aborts pending PDF on invalidation without creating a Blob from the old response", async () => {
  let done!: (r: Response) => void;
  const create = vi.fn(); Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
  const { account, fetcher, button } = await mountPdf(() => new Promise<Response>((r) => { done = r; }));
  fireEvent.click(button); act(() => account.dispose());
  expect(fetcher.mock.calls.find(([path]) => String(path).includes("/pdf?"))![1]!.signal!.aborted).toBe(true);
  await act(async () => { done(new Response(bytes, { headers })); });
  expect(create).not.toHaveBeenCalled();
});

it("shows a bounded busy failure without automatic retries", async () => {
  const { fetcher, button } = await mountPdf(async () => new Response(JSON.stringify({ data: null, warnings: [],
    errors: [{ code: "pdf_busy" }] }),
    { status: 409, headers: { "Content-Type": "application/json" } }));
  fireEvent.click(button);
  await waitFor(() => expect(pdfStatus("Another PDF is being prepared. Try again after it finishes.")).toHaveTextContent("Another PDF"));
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/pdf?"))).toHaveLength(1);
  expect(fetcher.mock.calls.filter(([path]) => String(path).includes("/presentation"))
    .map(([path]) => String(path))).toEqual([`/api/v1/reports/${id}/presentation?read=saved`]);
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { webcrypto } from "node:crypto";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router";
import App from "./App";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { JOINT_SECTIONS } from "./jointReport";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";
import QualityStudy from "./QualityStudy";
import StudyCommands from "./StudyCommands";
import StudyReader, { ScopedStudyReader, StudyRedelivery } from "./StudyReader";
import type { ReportLanguage } from "./reportLanguage";
import { STUDY_REDELIVERY_DIGEST, type StudyArm } from "./reportLanguageSelection";
import { studyReadingGuard, type StudyReading } from "./studyReading";
import { followupOutcome } from "./pairedStudyOutcome";

const csrf = "c1.test." + "a".repeat(43), report = "report-0123456789ab";
const caches = { "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store" };
const arms = ["baseline", "candidate"] as const, languages = ["en", "zh-CN", "zh-TW"] as const;
const sampleText = { en: "One player reported lag.", "zh-CN": "一位玩家遇到了卡顿。", "zh-TW": "一位玩家遇到了卡頓。" };
const downloadName = { en: "Download this edition as PDF", "zh-CN": "下载此版本的 PDF", "zh-TW": "下載此版本的 PDF" };
function reading(arm: StudyArm, language: ReportLanguage): StudyReading {
  return {
    report_id: report, game_title: "Synthetic game", language, arm,
    edition_sha256: String(1 + arms.indexOf(arm) * 3 + languages.indexOf(language)).repeat(64),
    sections: JOINT_SECTIONS.map(key => ({ key, title: key, paragraphs: key === "player_feedback_themes" ? [{
      unit_id: "claim-player", text: sampleText[language], credit: "Steam",
      details: [{ label: "Scope", text: "One player" }], supporting: ["fact-player"], opposing: [],
    }] : [] })),
    evidence: [{ key: "fact-player", source_id: "steam-review", source_name: "Steam", source_url: "https://example.com/review",
      locator: "/comment", text: "My game lagged.", retrieved_at: "2026-11-30T00:00:00Z", qualifications: ["One Steam account"] }],
  };
}
function jsonReply(data: unknown, expiresAt?: unknown) {
  return new Response(JSON.stringify({ data, errors: [], warnings: [], expires_at: expiresAt }),
    { headers: { ...caches, "Content-Type": "application/json" } });
}
function sessionReply() {
  const date = (offset: number) => new Date(Date.now() + offset).toISOString();
  return jsonReply({ authenticated: true, csrf_token: csrf, session: {
    session_id: "00000000-0000-0000-0000-000000000001", created_at: date(-1000),
    last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000),
  } });
}
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.splice(0).forEach(a => a.dispose())); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

it.each(["matching", "subject", "position", "edition", "file", "export-subject", "export-position"])(
  "binds the closed study to its first visible edition and one download (%s)", async scenario => {
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
    accounts.push(account);
    vi.stubGlobal("crypto", webcrypto);
    vi.stubGlobal("URL", class extends URL { static createObjectURL = () => "blob:controlled"; static revokeObjectURL = vi.fn(); });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const registration = "1".repeat(64), expected = "a".repeat(64);
    const binding = { experiment: "controlled-pair-v1", registration, expected, lane: "2", language: "zh-TW", arm: "candidate" };
    const value = reading("candidate", "zh-TW");
    const requests: string[] = [];
    vi.stubGlobal("fetch", async (route: string, init: RequestInit) => {
      if (route === "/api/v1/session") return sessionReply();
      expect(route).toBe("/api/v1/quality-study");
      expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
      const body = JSON.parse(String(init.body));
      requests.push(body.action ?? body.view);
      if (body.action === "read") return jsonReply({ status: "complete", lane: 0, cursor: expected, subjects: 2,
        head: "c".repeat(64), ticket: "00000000-0000-0000-0000-000000000001", contacts: 45 });
      const headers = { "X-GML-Study-Lane": "2", "X-GML-Study-Position": expected, "X-GML-Reviewed-Edition": value.edition_sha256 };
      if (body.view === "reading") {
        expect(body).toEqual({ ...binding, view: "reading" });
        const response = jsonReply(value, new Date(Date.now() + 60_000).toISOString());
        for (const [key, v] of Object.entries(headers)) response.headers.set(key, v);
        if (scenario === "subject") response.headers.set("X-GML-Study-Lane", "1");
        if (scenario === "position") response.headers.set("X-GML-Study-Position", "c".repeat(64));
        if (scenario === "edition") response.headers.set("X-GML-Reviewed-Edition", expected);
        return response;
      }
      expect(body).toEqual({ ...binding, view: "pdf", edition_sha256: value.edition_sha256 });
      const bytes = new TextEncoder().encode("%PDF-1.7 Synthetic");
      const digest = Buffer.from(await webcrypto.subtle.digest("SHA-256", bytes)).toString("hex");
      if (scenario === "export-subject") headers["X-GML-Study-Lane"] = "1";
      if (scenario === "export-position") headers["X-GML-Study-Position"] = "d".repeat(64);
      return new Response(bytes, { headers: { ...caches, ...headers, "Content-Type": "application/pdf",
        "Content-Length": String(bytes.length), "Content-Disposition": 'attachment; filename="GameMarketLens-' + report + '.pdf"',
        "X-GML-PDF-SHA256": scenario === "file" ? expected : digest } });
    });
    await act(async () => {
      render(<AccountSessionProvider account={account}><StudyCommands account={account} /></AccountSessionProvider>);
    });
    fireEvent.change(screen.getByRole("textbox"), { target: { value: registration } });
    fireEvent.click(screen.getByText("Check status"));
    fireEvent.change(await screen.findByLabelText("Study sample"), { target: { value: "2" } });
    fireEvent.change(screen.getByLabelText("Edition"), { target: { value: "candidate" } });
    fireEvent.change(screen.getByLabelText("Report language"), { target: { value: "zh-TW" } });
    expect(requests).toEqual(["read"]);
    fireEvent.click(screen.getByText("Open edition"));
    if (["subject", "position", "edition"].includes(scenario)) {
      await screen.findByText("暫時無法開啟此版本。");
      expect(screen.queryByText(sampleText["zh-TW"])).toBeNull();
      expect(requests).toEqual(["read", "reading"]);
      return;
    }
    const cite = await screen.findByRole("button", { name: "來源 1 · Steam" });
    fireEvent.click(cite);
    expect(await screen.findByText("My game lagged.")).toBeVisible();
    fireEvent.click(screen.getByText("返回正文"));
    expect(cite).toHaveFocus();
    const download = screen.getByText(downloadName["zh-TW"]).closest("button")!;
    fireEvent.click(download);
    fireEvent.click(download);
    await screen.findByText(scenario === "matching" ? /Download requested/ : /could not be delivered/);
    expect(download).toBeDisabled();
    expect(click).toHaveBeenCalledTimes(scenario === "matching" ? 1 : 0);
    expect(requests).toEqual(["read", "reading", "pdf"]);
    fireEvent.change(screen.getByLabelText("Study sample"), { target: { value: "1" } });
    expect(screen.queryByText(sampleText["zh-TW"])).toBeNull();
    expect(requests).toHaveLength(3);
  }
);

it("keeps the preflight separate from the six bounded stages", () => {
  const operation = "2f12984b-c5de-5d89-88e1-27577e1eddac", request = "7".repeat(64);
  const preview = { state: "prepared", ordinal: 100, operation, request_sha256: request,
    parent_sha256: "95343ca2dddc2d6dd8bc7c2fae3b62712ae9d548d5ac19ec4099bb3d9102c1a7" };
  expect(followupOutcome(preview)).toBe(true);
  expect(followupOutcome({ ...preview, parent_sha256: request })).toBe(false);
  const first = { ordinal: 94, operation, request_sha256: request, state: "settled", verdict: "usable",
    parsed_sha256: request, response_sha256: request, next_ordinal: 95, actual_nano_usd: 236_644_000 };
  expect(followupOutcome(first)).toBe(true);
  expect(followupOutcome({ ...first, actual_nano_usd: 236_644_001 })).toBe(false);
  expect(followupOutcome({ ...first, next_ordinal: 98 })).toBe(false);
  expect(followupOutcome({ ...first, ordinal: 95 })).toBe(false);
  const open = { ordinal: 94, operation, request_sha256: request };
  for (const state of ["reserved", "bound", "already_invoked", "unknown_dispatch", "usage_unknown", "unattributed_response"]) {
    expect(followupOutcome({ ...open, state })).toBe(true);
    expect(followupOutcome({ ...open, state, editions: {} })).toBe(false);
  }
  const closed = { state: "closed", ordinal: 94, operation };
  expect(followupOutcome(closed)).toBe(true);
  expect(followupOutcome({ ...closed, provider_payload: {} })).toBe(false);
  expect(followupOutcome({ ...preview, editions: {} })).toBe(false);
});

it("accepts the bounded final-stage status without exposing study material", () => {
  const hash = "7".repeat(64);
  const operations = ["a6979695-6900-5f55-92d9-12e689809ace", "d478688e-4a26-55c6-b558-d7aba87aa4d1",
    "efcc6da0-2af7-598c-a3e3-62c29f749352"];
  for (const [i, operation] of operations.entries()) {
    const ordinal = 97 + i;
    const saved = { ordinal, operation, state: "settled", verdict: "usable", response_sha256: hash, parsed_sha256: hash,
      next_ordinal: ordinal === 99 ? null : ordinal + 1 };
    const receipt = { ...saved, request_sha256: hash, actual_nano_usd: 100, provider_status: "completed" };
    expect(followupOutcome(receipt)).toBe(true);
    expect(followupOutcome({ ...receipt, language_final: {} })).toBe(false);
    expect(followupOutcome({ ...receipt, editions: {}, review: {} })).toBe(false);
    expect(followupOutcome({ ...receipt, verdict: "invalid", next_ordinal: null })).toBe(true);
    expect(followupOutcome({ ...receipt, verdict: "invalid", next_ordinal: null, partial_editions: {} })).toBe(false);
    expect(followupOutcome({ ...receipt, next_ordinal: 100 })).toBe(false);
    expect(followupOutcome(saved)).toBe(ordinal === 99);
    expect(followupOutcome({ ...saved, parsed_sha256: null })).toBe(false);
  }
});

it("does not accept the wrong arm, language, duplicate citations, or a changed source target", () => {
  const verified = studyReadingGuard("candidate", "en");
  const value = reading("candidate", "en");
  expect(verified(value)).toBe(true);
  expect(verified({ ...value, language: "zh-TW" })).toBe(false);
  expect(verified({ ...value, arm: "baseline" })).toBe(false);
  const source = value.evidence[0];
  expect(verified({ ...value, evidence: [{ ...source, source_url: "javascript:alert(1)" }] })).toBe(false);
  expect(verified({ ...value, evidence: [{ ...source, key: "fact-other" }] })).toBe(false);
  expect(verified({ ...value, evidence: [source, source] })).toBe(false);
  expect(verified({ ...value, evidence: [{ ...source, source_url: "", locator: "" }] })).toBe(true);
});

it.each(languages)("opens both %s editions, follows the citation and downloads their matching PDFs", async language => {
  const payloads: unknown[] = [], clicks: string[] = [];
  const download = vi.fn(() => "blob:verified-study-pdf");
  vi.stubGlobal("URL", class extends URL { static createObjectURL = download; static revokeObjectURL = vi.fn(); });
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function(this: HTMLAnchorElement) { clicks.push(this.download); });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    if (url === "/api/v1/session") return sessionReply();
    expect(url).toBe("/api/v1/quality-study");
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
    const body = JSON.parse(String(init.body));
    payloads.push(body);
    const value = reading(body.arm, body.language);
    if (body.view === "reading") return jsonReply(value, new Date(Date.now() + 60_000).toISOString());
    expect(body).toEqual({ view: "pdf", arm: value.arm, language: value.language, edition_sha256: value.edition_sha256 });
    const bytes = new TextEncoder().encode("%PDF-1.7 example");
    return new Response(bytes, { headers: { ...caches, "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
      "Content-Disposition": `attachment; filename="GameMarketLens-${report}.pdf"`, "X-GML-Reviewed-Edition": value.edition_sha256 } });
  });
  render(<AccountSessionProvider account={account}><QualityStudy account={account} followup /></AccountSessionProvider>);
  await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
  fireEvent.change(screen.getByLabelText("Review stage"), { target: { value: "94" } });
  expect(screen.getByRole("button", { name: "Reserve or retrieve this case" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: downloadName.en })).not.toBeInTheDocument();
  expect(payloads).toEqual([]);
  fireEvent.change(screen.getByLabelText("Report language"), { target: { value: language } });
  fireEvent.click(screen.getByRole("button", { name: "Open edition" }));
  const sequence = ["candidate", "baseline"] as const;
  for (const [index, arm] of sequence.entries()) {
    if (index) fireEvent.change(screen.getByLabelText("Edition"), { target: { value: arm } });
    expect(await screen.findByText(sampleText[language])).toBeInTheDocument();
    const citation = screen.getByRole("button", { name: /1 · Steam/ });
    fireEvent.click(citation);
    expect(screen.getByRole("heading", { name: "Steam" })).toHaveFocus();
    expect(screen.getByText("My game lagged.")).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute("href", "https://example.com/review");
    fireEvent.click(screen.getByRole("button", { name: /Return to passage|返回正文/ }));
    expect(citation).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: downloadName[language] }));
    await waitFor(() => expect(clicks).toHaveLength(index + 1));
    expect(payloads.at(-2)).toEqual({ view: "reading", arm, language });
  }
  expect(payloads).toHaveLength(4);
  expect(download).toHaveBeenCalledTimes(2);
});

it.each([undefined, "not a date", "2026-02-30T00:00:00Z", "2020-01-01T00:00:00Z"])(
  "refuses a reading without a valid future expiry (%s)", async expiresAt => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonReply(reading("candidate", "en"), expiresAt)));
    const transport = new BffTransport({ kind: "protected", origin: location.origin });
    const result = await transport.request("studyReading", envelopeGuard(studyReadingGuard("candidate", "en"), HISTORY_ERRORS),
      { current: () => true, csrf }, { body: { view: "reading", arm: "candidate", language: "en" } });
    expect(result.ok).toBe(false);
  },
);

it.each(["matching", "first-edition", "candidate-only", "attribution", "remaining-editions", "farm-repair", "hike", "cities", "hike-repair", "cities-repair", "hike-scope", "different-report", "different-web-edition", "different-file"] as const)(
  "binds a limited paired reading and its actual PDF bytes (%s)", async scenario => {
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
    accounts.push(account);
    vi.stubGlobal("crypto", webcrypto);
    vi.stubGlobal("URL", class extends URL { static createObjectURL = () => "blob:scoped-edition"; static revokeObjectURL = vi.fn(); });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const calls: { view: string; ordinal: string; confirmation: string }[] = [];
    const repaired = scenario === "hike-scope" || scenario === "hike-repair" || scenario === "cities-repair";
    const pairedId = scenario.startsWith("hike") ? "report-257baab15975" : scenario.startsWith("cities") ? "report-dc0326dd4fd6" :
      ["remaining-editions", "farm-repair"].includes(scenario) ? "report-1416c415a7e5" : "report-cb609f31f15f";
    const edition = { ...reading("candidate", "zh-TW"), report_id: pairedId };
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      if (url === "/api/v1/session") return sessionReply();
      expect(url).toBe("/api/v1/quality-study");
      const body = JSON.parse(String(init.body));
      calls.push(body);
      const expectedOrdinal = { "hike-scope": "224", "hike-repair": "212", "cities-repair": "218", hike: "200", cities: "208", "first-edition": "132", "candidate-only": "122", attribution: "150", "remaining-editions": "168", "farm-repair": "175" };
      expect(body).toMatchObject({ ordinal: Object.hasOwn(expectedOrdinal, scenario) ? expectedOrdinal[scenario as keyof typeof expectedOrdinal] : "114", language: "zh-TW", arm: "candidate" });
      if (scenario === "attribution") expect(body.wording).toBe("Fixture rationale\nFixture translated comment");
      expect(body.confirmation).toMatch(/^[0-9a-f-]{36}$/);
      if (body.view === "reading") {
        const reply = jsonReply({ ...edition, report_id: scenario === "different-report" ? report : pairedId },
          new Date(Date.now() + 90000).toISOString());
        reply.headers.set("X-GML-Reviewed-Edition", scenario === "different-web-edition" ? "a".repeat(64) : edition.edition_sha256);
        return reply;
      }
      expect(body).toMatchObject({ view: "pdf", confirmation: calls[0].confirmation, edition_sha256: edition.edition_sha256 });
      const bytes = new TextEncoder().encode("%PDF-1.7 scoped");
      const digest = Buffer.from(await webcrypto.subtle.digest("SHA-256", bytes)).toString("hex");
      return new Response(bytes, { headers: { ...caches, "Content-Type": "application/pdf", "Content-Length": String(bytes.length + 4),
        "Content-Disposition": 'attachment; filename="GameMarketLens-' + pairedId + '.pdf"',
        "Content-Encoding": "gzip", "X-GML-Reviewed-Edition": edition.edition_sha256,
        "X-GML-PDF-SHA256": scenario === "different-file" ? "a".repeat(64) : digest } });
    });
    await act(async () => {
      render(<AccountSessionProvider account={account}><ScopedStudyReader account={account} candidateOnly={repaired || ["candidate-only", "attribution", "remaining-editions", "farm-repair"].includes(scenario)} remainingEditionsOnly={repaired || ["remaining-editions", "farm-repair"].includes(scenario)} firstEditions={["first-edition", "hike", "cities"].includes(scenario)} attribution={scenario === "attribution"} /></AccountSessionProvider>);
    });
    fireEvent.change(screen.getByLabelText("Report language"), { target: { value: scenario === "hike-scope" ? "13" : scenario === "hike-repair" ? "9" : scenario === "cities-repair" ? "12" : scenario === "hike" ? "11" : scenario === "cities" ? "14" : scenario === "farm-repair" ? "8" : scenario === "remaining-editions" ? "5" : ["first-edition", "attribution"].includes(scenario) ? "2" : "3" } });
    if (scenario === "attribution") {
      expect(screen.getByRole("button", { name: "Open edition" })).toBeDisabled();
      fireEvent.change(screen.getByLabelText(/Approved wording/), { target: { value: "Fixture rationale\nFixture translated comment" } });
    }
    if (repaired || ["candidate-only", "attribution", "remaining-editions", "farm-repair"].includes(scenario)) {
      expect(screen.getByLabelText("Edition")).toBeDisabled();
      expect(screen.getByLabelText("Edition").querySelector('option[value="baseline"]')).toBeNull();
    } else fireEvent.change(screen.getByLabelText("Edition"), { target: { value: "candidate" } });
    expect(calls).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Open edition" }));
    if (scenario === "different-report" || scenario === "different-web-edition") {
      expect(await screen.findByRole("button", { name: "重試" })).toBeEnabled();
      expect(screen.queryByText(sampleText["zh-TW"])).toBeNull();
      expect(calls).toHaveLength(1);
      return;
    }
    fireEvent.click(await screen.findByRole("button", { name: /來源 1/ }));
    expect(screen.getByText("My game lagged.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: downloadName["zh-TW"] }));
    await waitFor(() => expect(calls).toHaveLength(2));
    await waitFor(() => expect(screen.getByRole("button", { name: downloadName["zh-TW"] })).toBeEnabled());
    expect(click).toHaveBeenCalledTimes(["matching", "first-edition", "candidate-only", "attribution", "remaining-editions", "farm-repair", "hike", "cities", "hike-repair", "cities-repair", "hike-scope"].includes(scenario) ? 1 : 0);
  },
);

it.each(["timer", "visibilitychange", "pageshow"])(
  "clears an expired passage, citation and pending download on %s", async trigger => {
  vi.useFakeTimers();
  const start = Date.now(), expires = start + 10_000;
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  const calls: string[] = [];
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  let pdfSignal: AbortSignal | null | undefined;
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    if (url === "/api/v1/session") return sessionReply();
    const { view } = JSON.parse(String(init.body));
    calls.push(view);
    if (view === "reading") return jsonReply(reading("candidate", "en"), new Date(expires).toISOString());
    pdfSignal = init.signal;
    return new Promise<Response>((_, reject) => init.signal?.addEventListener("abort", () => reject(new Error("Test download cancelled"))));
  });
  await act(async () => { render(<AccountSessionProvider account={account}><StudyReader account={account} /></AccountSessionProvider>); });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Open edition" })); });
  fireEvent.click(screen.getByRole("button", { name: /Source 1/ }));
  fireEvent.click(screen.getByRole("button", { name: downloadName.en }));
  expect(screen.getByRole("heading", { name: "Steam" })).toBeInTheDocument();
  if (trigger === "timer") {
    act(() => vi.advanceTimersByTime(9_999));
    expect(screen.getByText(sampleText.en)).toBeInTheDocument();
    await act(async () => { vi.advanceTimersByTime(1); });
  } else {
    vi.setSystemTime(expires);
    await act(async () => { (trigger === "pageshow" ? window : document).dispatchEvent(new Event(trigger)); });
  }
  expect(screen.getByText("The reading window has ended.")).toHaveFocus();
  expect(screen.queryByText(sampleText.en)).not.toBeInTheDocument();
  expect(screen.queryByText("My game lagged.")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: downloadName.en })).not.toBeInTheDocument();
  expect(pdfSignal?.aborted).toBe(true);
  expect(calls).toEqual(["reading", "pdf"]);
  expect(click).not.toHaveBeenCalled();
});

it.each(languages)("shows the fixed redelivery entry in %s without opening or dispatching", async language => {
  let studyCount = 0;
  vi.stubGlobal("fetch", async (url: string) => {
    if (url === "/api/v1/session") return sessionReply();
    if (url === "/api/v1/quality-study") studyCount++;
    return new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "unavailable", message: "Unavailable." }] }),
      { status: 503, headers: { "Content-Type": "application/json" } });
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  render(<MemoryRouter initialEntries={["/account?quality-study=redelivery"]}><InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionProvider account={account}><App /></AccountSessionProvider>
  </InterfaceLanguageProvider></MemoryRouter>);
  const label = { en: "Open for download", "zh-CN": "打开并准备下载", "zh-TW": "開啟並準備下載" };
  expect(await screen.findByRole("button", { name: label[language] })).toBeEnabled();
  expect(studyCount).toBe(0);
});

it.each(["complete", "pdf-mismatch", "body-mismatch", "header-missing", "expired"] as const)(
  "pins the redelivery edition and handles %s", async scenario => {
    const calls: unknown[] = [];
    const download = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.stubGlobal("URL", class extends URL { static createObjectURL = () => "blob:single-pdf"; static revokeObjectURL = vi.fn(); });
    let releasePdf: (() => void) | undefined;
    const pending = new Promise<void>(resolve => { releasePdf = resolve; });
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
    accounts.push(account);
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      if (url === "/api/v1/session") return sessionReply();
      expect(url).toBe("/api/v1/quality-study");
      const body = JSON.parse(String(init.body));
      calls.push(body);
      const selectors = { arm: "baseline", language: "zh-CN", redelivery: true };
      if (body.view === "reading") {
        expect(body).toEqual({ view: "reading", ...selectors });
        const data = reading("baseline", "zh-CN");
        data.edition_sha256 = scenario === "body-mismatch" ? "f".repeat(64) : STUDY_REDELIVERY_DIGEST;
        const response = jsonReply(data, new Date(Date.now() + 300_000).toISOString());
        if (scenario !== "header-missing") response.headers.set("X-GML-Reviewed-Edition", STUDY_REDELIVERY_DIGEST);
        return response;
      }
      expect(body).toEqual({ view: "pdf", ...selectors, edition_sha256: STUDY_REDELIVERY_DIGEST });
      await pending;
      const bytes = new TextEncoder().encode("%PDF-1.7 verified");
      return new Response(bytes, { headers: { ...caches, "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
        "Content-Disposition": `attachment; filename="GameMarketLens-${report}.pdf"`,
        "X-GML-Reviewed-Edition": scenario === "pdf-mismatch" ? "f".repeat(64) : STUDY_REDELIVERY_DIGEST } });
    });
    render(<AccountSessionProvider account={account}><StudyRedelivery account={account} /></AccountSessionProvider>);
    await waitFor(() => expect(account.snapshot().status).toBe("authenticated"));
    expect(calls).toEqual([]);
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open for download" }));
    if (scenario === "body-mismatch" || scenario === "header-missing") {
      expect(await screen.findByText("暂时无法打开此版本。")).toBeInTheDocument();
      expect(screen.queryByText(sampleText["zh-CN"])).not.toBeInTheDocument();
      expect(screen.queryByRole("button")).not.toBeInTheDocument();
      expect(calls).toHaveLength(1);
      return;
    }
    const button = await screen.findByRole("button", { name: downloadName["zh-CN"] });
    fireEvent.click(button);
    expect(button).toBeDisabled();
    expect(screen.getByText("Downloading the PDF. Keep this page open.")).toBeInTheDocument();
    fireEvent.click(button);
    if (scenario === "expired") {
      vi.spyOn(Date, "now").mockReturnValue(Date.now() + 600_000);
      fireEvent(window, new Event("pageshow"));
      expect(screen.getByText("本次阅读时间已结束。")).toHaveFocus();
    }
    await act(async () => { releasePdf!(); });
    expect(calls).toHaveLength(2);
    if (scenario === "expired") {
      expect(screen.queryByText(sampleText["zh-CN"])).not.toBeInTheDocument();
      expect(download).not.toHaveBeenCalled();
      return;
    }
    expect(await screen.findByText(scenario === "complete" ? /Download requested/ : "The file could not be delivered.")).toBeInTheDocument();
    expect(download).toHaveBeenCalledTimes(scenario === "complete" ? 1 : 0);
    expect(button).toBeDisabled();
  },
);

it.each([
  ["complete", "en"], ["compressed", "zh-CN"], ["wrong-bytes", "zh-TW"],
  ["streamed", "zh-TW"], ["missing-digest", "en"], ["wrong-edition", "zh-CN"], ["wrong-report", "zh-TW"],
] as const)("delivers the fixed PDF directly from the account page (%s, %s)", async (scenario, language) => {
    vi.stubGlobal("crypto", webcrypto);
    const bytes = new TextEncoder().encode("%PDF-1.7 fixture");
    const checksum = Array.from(new Uint8Array(await webcrypto.subtle.digest("SHA-256", bytes)),
      byte => byte.toString(16).padStart(2, "0")).join("");
    const onDownload = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.stubGlobal("URL", class extends URL { static createObjectURL = () => "blob:verified-pdf"; static revokeObjectURL = vi.fn(); });
    let finishResponse!: () => void;
    const pending = new Promise<void>(resolve => { finishResponse = resolve; });
    const posted: RequestInit[] = [];
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      if (url === "/api/v1/session") return sessionReply();
      expect(url).toBe("/api/v1/quality-study");
      posted.push(init);
      await pending;
      const headers = new Headers({ ...caches, "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
        "Content-Disposition": `attachment; filename="GameMarketLens-${scenario === "wrong-report" ? report : "report-1416c415a7e5"}.pdf"`,
        "X-GML-Reviewed-Edition": scenario === "wrong-edition" ? "f".repeat(64) : STUDY_REDELIVERY_DIGEST });
      if (scenario !== "missing-digest") headers.set("X-GML-PDF-SHA256", scenario === "wrong-bytes" ? "f".repeat(64) : checksum);
      if (scenario === "compressed") { headers.set("Content-Encoding", "gzip"); headers.set("Content-Length", "11"); }
      if (scenario === "streamed") headers.delete("Content-Length");
      return new Response(bytes, { status: 200, headers });
    });
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
    accounts.push(account);
    render(<MemoryRouter initialEntries={["/account?quality-study=pdf-only"]}><InterfaceLanguageProvider initialLanguage={language}>
      <AccountSessionProvider account={account}><App /></AccountSessionProvider>
    </InterfaceLanguageProvider></MemoryRouter>);
    const button = await screen.findByRole("button", { name: downloadName[language] });
    const heading = { en: "Simplified Chinese five-stage PDF", "zh-CN": "简体中文五阶段 PDF", "zh-TW": "簡體中文五階段 PDF" };
    expect(screen.getByRole("heading", { name: heading[language] })).toBeVisible();
    expect(posted).toEqual([]);
    fireEvent.click(button);
    fireEvent.click(button);
    expect(button).toBeDisabled();
    expect(onDownload).not.toHaveBeenCalled();
    expect(posted).toHaveLength(1);
    expect(JSON.parse(String(posted[0].body))).toEqual({ view: "redelivery_pdf_only", arm: "baseline",
      language: "zh-CN", edition_sha256: STUDY_REDELIVERY_DIGEST });
    const headers = new Headers(posted[0].headers);
    expect(headers.get("X-GML-Request-ID")).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(headers.get("X-GMI-CSRF")).toBe(csrf);
    await act(async () => { finishResponse(); });
    const accepted = scenario === "complete" || scenario === "compressed" || scenario === "streamed";
    const result = accepted
      ? { en: /Check your browser’s downloads/, "zh-CN": /请在浏览器下载列表中确认/, "zh-TW": /請在瀏覽器下載清單中確認/ }
      : { en: /The file could not be delivered/, "zh-CN": /本次未能交付文件/, "zh-TW": /這次未能交付檔案/ };
    expect(await screen.findByText(result[language])).toBeVisible();
    expect(onDownload).toHaveBeenCalledTimes(accepted ? 1 : 0);
    expect(posted).toHaveLength(1);
    expect(button).toBeDisabled();
  },
);

it("rejects a mismatched edition on the normal PDF route", async () => {
  const data = reading("candidate", "en"), bytes = new TextEncoder().encode("%PDF-1.7");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(bytes, { headers: {
    ...caches, "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
    "Content-Disposition": `attachment; filename="GameMarketLens-${report}.pdf"`, "X-GML-Reviewed-Edition": "f".repeat(64),
  } })));
  const transport = new BffTransport({ kind: "protected", origin: location.origin });
  const result = await transport.pdf(report, { current: () => true, csrf }, undefined,
    { study: data.arm, language: data.language, reportId: report, digest: data.edition_sha256 });
  expect(result.ok).toBe(false);
});

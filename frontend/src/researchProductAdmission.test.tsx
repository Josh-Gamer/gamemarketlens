/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS, keys } from "./bffWire";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { InterfaceLanguageProvider, translateUi } from "./i18n/InterfaceLanguage";
import { PRODUCT_ADMISSION_MESSAGES } from "./researchProductAdmission";
import { createProductRequests, PRODUCT_JOURNAL_KEY } from "./researchProductRequests";

const ID = "10000000-0000-4000-8000-000000000001";
const RESET = "2026-10-09T00:00:00Z";
const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
const permit = { current: () => true, csrf: "c1.test." + "a".repeat(43) };
const ordinary = envelopeGuard((value): value is { saved: true } => keys(value, ["saved"]) && value.saved === true, HISTORY_ERRORS);
const refusal = (code: string, resets_at: unknown) => ({ data: null, warnings: [], errors: [{ code, resets_at }] });
const response = (body: unknown, status: number) => new Response(JSON.stringify(body), {
  status, headers: { "Content-Type": "application/json" }
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); sessionStorage.removeItem(PRODUCT_JOURNAL_KEY); });

describe("definite pre-dispatch admission refusal", () => {
  it.each([
    ["research_daily_reports", RESET, 429],
    ["research_daily_attempts", RESET, 429],
    ["research_daily_risk", RESET, 429],
    ["research_daily_policy_unavailable", null, 503]
  ] as const)("keeps %s separate from uncertain execution on every paid entry", async (code, resets_at, status) => {
    const fetcher = vi.fn().mockImplementation(() => Promise.resolve(response(refusal(code, resets_at), status)));
    vi.stubGlobal("fetch", fetcher);
    for (const operation of ["available", "runIntent", "translateReport", "executeStrategy"] as const) {
      const id = operation === "translateReport" || operation === "executeStrategy" ? "report-0123456789ab" : undefined;
      const reply = await transport.request(operation, ordinary, permit, { id, productRequestId: ID, body: {} });
      expect(reply).toMatchObject({ ok: false, failure: {
        code, status, outcomeUncertain: false, admission: { code, resets_at }
      } });
    }
    expect(fetcher).toHaveBeenCalledTimes(4);
    expect(fetcher.mock.calls.every(([, init]) => init.method === "POST")).toBe(true);
  });
  it.each([
    [refusal("research_daily_reports", RESET), 503],
    [refusal("research_daily_policy_unavailable", null), 429],
    [refusal("research_daily_policy_unavailable", RESET), 503],
    [refusal("research_daily_reports", null), 429],
    [refusal("research_daily_reports", "2026-10-09T00:00:00"), 429],
    [refusal("research_daily_reports", "2026-02-30T00:00:00Z"), 429],
    [refusal("research_daily_unknown", RESET), 429],
    [{ ...refusal("research_daily_reports", RESET), private: "unexpected" }, 429],
    [{ data: null, warnings: [], errors: [{ code: "research_daily_reports" }] }, 429],
    [{ data: null, warnings: [], errors: [{ code: "service_unavailable" }] }, 503]
  ])("does not infer no dispatch from malformed or generic failure %#", async (body, status) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(body, status as number)));
    const reply = await transport.request("available", ordinary, permit, { productRequestId: ID, body: {} });
    expect(reply).toMatchObject({ ok: false, failure: { outcomeUncertain: true } });
    if (!reply.ok) expect(reply.failure.admission).toBeUndefined();
  });
  it("clears only a proven refusal without status reads and permits a later explicit submission", async () => {
    const fetcher = vi.fn().mockImplementation(() => Promise.resolve(response(refusal("research_daily_reports", RESET), 429)));
    vi.stubGlobal("fetch", fetcher);
    const read = vi.fn(), store = createProductRequests(read, () => true, () => true, sessionStorage);
    const send = (id: string) => transport.request("available", ordinary, permit, { productRequestId: id, body: {} });
    await store.execute("same permitted input", send);
    await store.ensure(); await store.poll();
    expect(store.snapshot()).toEqual([]);
    expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
    expect(read).not.toHaveBeenCalled();
    await store.execute("same permitted input", send);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls[0][1].headers["Idempotency-Key"]).not.toBe(fetcher.mock.calls[1][1].headers["Idempotency-Key"]);
  });
  it.each(["en", "zh-CN", "zh-TW"] as const)("presents the exact server reset and reason in %s", language => {
    const message = PRODUCT_ADMISSION_MESSAGES.research_daily_risk;
    render(<InterfaceLanguageProvider initialLanguage={language}><EnvelopeMessages warnings={[]} errors={[{
      category: "research_daily_risk", message, field: null, resets_at: RESET
    }]} /></InterfaceLanguageProvider>);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(translateUi("Daily cost allowance", language));
    expect(alert).toHaveTextContent(translateUi(message, language));
    expect(alert).toHaveTextContent(translateUi("Daily allowance resets at:", language));
    const time = alert.querySelector("time");
    expect(time).toHaveAttribute("dateTime", RESET); expect(time).toHaveAttribute("title", RESET);
    expect(time?.textContent).toMatch(/GMT/);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    if (language !== "en") expect(alert).not.toHaveTextContent(message);
  });
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { RESEARCH_ERROR_MESSAGES, researchEnvelopeGuard } from "./bffWire";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { InterfaceLanguageProvider, translateUi } from "./i18n/InterfaceLanguage";
import { JOB_ADMISSION_MESSAGES, PRODUCT_ADMISSION_TITLES } from "./researchProductAdmission";

const cases = [
  ["research_entry_account_busy", 409],
  ["research_entry_account_rate_limited", 429]
] as const;
const guard = researchEnvelopeGuard((_value: unknown): _value is never => false);
const envelope = (code: string) => ({
  data: null, warnings: [], errors: [{ code, message: RESEARCH_ERROR_MESSAGES[code][0] }]
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("account-fair report entry", () => {
  it.each(["en", "zh-CN", "zh-TW"] as const)("explains ingress overload separately in %s", language => {
    const code = "research_submission_busy", message = JOB_ADMISSION_MESSAGES[code];
    render(<InterfaceLanguageProvider initialLanguage={language}>
      <EnvelopeMessages warnings={[]} errors={[{ category: code, message, field: null }]} />
    </InterfaceLanguageProvider>);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(translateUi(PRODUCT_ADMISSION_TITLES[code], language));
    expect(alert).toHaveTextContent(translateUi(message, language));
    expect(alert).not.toHaveTextContent(code);
    if (language !== "en") expect(alert).not.toHaveTextContent(message);
  });
  it.each(cases)("accepts only the safe %s message", code => {
    expect(guard(envelope(code))).toBe(true);
    expect(guard({ ...envelope(code), errors: [{ code, message: "private unexpected text" }] })).toBe(false);
    expect(guard({ ...envelope(code), errors: [{ ...envelope(code).errors[0], owner: "other" }] })).toBe(false);
  });
  it.each(cases)("preserves %s and request identity without automatic resubmission", async (code, status) => {
    const fetcher = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify(envelope(code)), {
      status, headers: { "Content-Type": "application/json" }
    })));
    vi.stubGlobal("fetch", fetcher);
    const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
    const id = "10000000-0000-4000-8000-000000000001";
    for (const operation of ["igdb", "available", "steamBrowser", "runIntent"] as const) {
      const reply = await transport.request(operation, guard, {
        current: () => true, csrf: "c1.test." + "a".repeat(43)
      }, { body: {}, productRequestId: id });
      expect(reply).toMatchObject({ ok: false, failure: { code, status } });
    }
    expect(fetcher).toHaveBeenCalledTimes(4);
    expect(fetcher.mock.calls.every(([, init]) => init.headers["Idempotency-Key"] === id)).toBe(true);
  });
  it.each(["en", "zh-CN", "zh-TW"] as const)("explains the affected account in %s", language => {
    for (const [code] of cases) {
      const message = RESEARCH_ERROR_MESSAGES[code][0];
      const { unmount } = render(<InterfaceLanguageProvider initialLanguage={language}>
        <EnvelopeMessages warnings={[]} errors={[{ category: code, message, field: null }]} />
      </InterfaceLanguageProvider>);
      const alert = screen.getByRole("alert");
      expect(alert).toHaveTextContent(translateUi(PRODUCT_ADMISSION_TITLES[code], language));
      expect(alert).toHaveTextContent(translateUi(message, language));
      expect(alert).not.toHaveTextContent(code);
      expect(screen.queryByRole("button")).not.toBeInTheDocument();
      if (language !== "en") expect(alert).not.toHaveTextContent(message);
      unmount();
    }
  });
});

/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { envelopeGuard, isSessionData, RESEARCH_ERROR_MESSAGES, SESSION_ERRORS } from "./bffWire";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";

afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it.each(["en", "zh-CN", "zh-TW"] as const)("explains identity admission outcomes in %s", language => {
  for (const code of ["identity_queue_full", "identity_queue_duplicate", "identity_queue_expired",
    "source_queue_busy", "source_wait_expired"]) {
    const message = RESEARCH_ERROR_MESSAGES[code][0];
    const view = render(<InterfaceLanguageProvider initialLanguage={language}>
      <EnvelopeMessages warnings={[]} errors={[{ category: code, message, field: null }]} />
    </InterfaceLanguageProvider>);
    expect(screen.getByText(formatUi(message, language))).toBeVisible();
    if (language !== "en") expect(formatUi(message, language)).not.toBe(message);
    view.unmount();
  }
});

it.each(["search", "prepareTrial"] as const)("allows a bounded wait before %s without replay", async operation => {
  vi.useFakeTimers();
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  const fetcher = vi.fn(() => new Promise<Response>(() => undefined));
  vi.stubGlobal("fetch", fetcher);
  const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
  let completed = false;
  const pending = transport.request(operation, envelopeGuard(isSessionData, SESSION_ERRORS),
    { current: () => true, csrf: "c1.test." + "a".repeat(43) }, { body: {} })
    .then(reply => { completed = true; return reply; });
  const serverBudget = operation === "search" ? 120_000 : 300_000;
  await vi.advanceTimersByTimeAsync(serverBudget);
  expect(completed).toBe(false);
  await vi.advanceTimersByTimeAsync(14_999);
  expect(completed).toBe(false);
  await vi.advanceTimersByTimeAsync(1);
  expect(await pending).toMatchObject({
    ok: false, failure: { code: "response_timeout", diagnostic: { operation, deadlineMs: serverBudget + 15_000 } }
  });
  expect(fetcher).toHaveBeenCalledTimes(1);
});

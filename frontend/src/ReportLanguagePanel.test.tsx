import { useEffect, useSyncExternalStore } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ReportLanguagePanel } from "./ReportLanguagePanel";
import { RESEARCH_ERROR_MESSAGES } from "./bffWire";
import { PRODUCT_REQUEST_MESSAGES } from "./researchProductStatus";
import { JOB_ADMISSION_MESSAGES } from "./researchProductAdmission";
import { createReportLanguageStore } from "./reportLanguageStore";
import type { ReportLanguageData } from "./reportLanguageVersions";
import type { BffReply } from "./bffTransport";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import { languageOriginal, completedLanguage, pendingLanguage, languageRevision, revisionMetadata } from "./test/reportLanguageVersionsFixture";

const original = languageOriginal();
type Store = ReturnType<typeof createReportLanguageStore>;
const ok = (data: ReportLanguageData): BffReply<ReportLanguageData> => ({ ok: true, data, warnings: [] });
function Harness({ store, enabled = true }: { store: Store; enabled?: boolean }) {
  useSyncExternalStore(store.subscribe, store.snapshot);
  useEffect(() => { if (enabled) store.ensure(original); }, [store, enabled]);
  return <ReportLanguagePanel original={original} store={store} enabled={enabled} idPrefix="test" />;
}
afterEach(cleanup);

it.each(["en", "zh-CN", "zh-TW"] as const)("distinguishes accepted translation from a full queue in %s", async ui => {
  for (const code of ["research_product_queued", "research_job_queue_full", "research_submission_busy"]) {
    const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage())).mockResolvedValueOnce({
      ok: false, failure: { code, status: code === "research_product_queued" ? 202 : 429,
        outcomeUncertain: code === "research_product_queued" }
    });
    const store = createReportLanguageStore(send, () => true);
    const view = render(<InterfaceLanguageProvider initialLanguage={ui}><Harness store={store} /></InterfaceLanguageProvider>);
    fireEvent.click(await screen.findByRole("button", { name: formatUi("Add language version", ui) }));
    expect(await screen.findByText(formatUi(PRODUCT_REQUEST_MESSAGES[code] ?? JOB_ADMISSION_MESSAGES[code], ui))).toBeVisible();
    expect(screen.getByRole("button", { name: formatUi("Add language version", ui) })).toBeDisabled();
    expect(send).toHaveBeenCalledTimes(2);
    view.unmount();
  }
});

it.each(["en", "zh-CN", "zh-TW"] as const)("explains isolated and shared risk in %s without losing saved content", async ui => {
  for (const code of ["research_owner_risk_pending", "research_risk_capacity",
    "research_owner_risk_cooldown",
    "research_owner_risk_rate_limit",
    "research_risk_cooldown",
    "research_risk_budget",
    "research_queue_full", "research_queue_duplicate", "research_queue_expired"]) {
    const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage())).mockResolvedValueOnce({
      ok: false, failure: { code, status: 409, outcomeUncertain: false,
        diagnostic: { requestId: "11111111-1111-4111-8111-111111111111" } }
    });
    const store = createReportLanguageStore(send, () => true);
    const view = render(<InterfaceLanguageProvider initialLanguage={ui}><Harness store={store} /></InterfaceLanguageProvider>);
    await screen.findByText(formatUi("Saved language version ready.", ui));
    fireEvent.click(screen.getByText(formatUi("Saved translations and retranslation", ui)));
    const button = screen.getByRole("button", { name: formatUi("Retranslate this language", ui) });
    button.focus(); fireEvent.click(button);
    await screen.findByText(formatUi(RESEARCH_ERROR_MESSAGES[code][0], ui));
    expect(screen.getByRole("status")).toHaveFocus();
    expect(screen.getByText(/11111111-1111-4111-8111-111111111111/)).toBeVisible();
    expect(store.get(original)?.data?.selected_revision).toBe(languageRevision(1));
    expect(send).toHaveBeenCalledTimes(2);
    view.unmount();
  }
});

it.each(["en", "zh-CN", "zh-TW"] as const)("keeps pending work accurate and finishes without losing focus in %s", async ui => {
  const moved = ui === "zh-TW";
  let finish!: (reply: BffReply<ReportLanguageData>) => void;
  const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage())).mockImplementationOnce(
    () => new Promise<BffReply<ReportLanguageData>>(resolve => { finish = resolve; }));
  const store = createReportLanguageStore(send, () => true);
  render(<InterfaceLanguageProvider initialLanguage={ui}><Harness store={store} /></InterfaceLanguageProvider>);
  const add = await screen.findByRole("button", { name: formatUi("Add language version", ui) });
  add.focus(); fireEvent.click(add);
  await waitFor(() => expect(send).toHaveBeenCalledTimes(2));
  expect(screen.getByRole("status")).toHaveTextContent(formatUi("Translation request in progress; waiting for the server to confirm the result. Saved versions remain available.", ui));
  expect(add).toBeDisabled();
  expect(screen.getByRole("button", { name: formatUi("Check translation status", ui) })).toBeDisabled();
  const language = screen.getByRole("button", { name: "English" });
  if (moved) language.focus();
  await act(async () => { finish(ok(completedLanguage())); });
  expect(screen.queryByRole("button", { name: formatUi("Add language version", ui) })).not.toBeInTheDocument();
  expect(moved ? language : screen.getByRole("status")).toHaveFocus();
});

it.each(["en", "zh-CN", "zh-TW"] as const)("shows explicit language actions in %s without translating on a read", async ui => {
  const send = vi.fn().mockResolvedValue(ok(pendingLanguage()));
  const store = createReportLanguageStore(send, () => true);
  render(<InterfaceLanguageProvider initialLanguage={ui}><Harness store={store} /></InterfaceLanguageProvider>);
  await screen.findByRole("button", { name: formatUi("Add language version", ui) });
  expect(send).toHaveBeenCalledTimes(1);
  expect(send.mock.calls[0][0]).toBe("reportTranslation");
  expect(screen.getByRole("group", { name: formatUi("Report language", ui) })).toBeVisible();
  expect(screen.getByRole("button", { name: "简体中文" })).toHaveAttribute("aria-pressed", "true");
  send.mockResolvedValueOnce(ok(completedLanguage()));
  fireEvent.click(screen.getByRole("button", { name: formatUi("Add language version", ui) }));
  await screen.findByText(formatUi("Saved language version ready.", ui));
  expect(send.mock.calls[1][2]).toEqual({ mode: "add", prior_attempt: null });
  expect(screen.getByRole("button", { name: formatUi("Retranslate this language", ui), hidden: true })).not.toBeVisible();
  fireEvent.click(screen.getByText(formatUi("Saved translations and retranslation", ui)));
  expect(screen.getByRole("button", { name: formatUi("Retranslate this language", ui) })).toBeVisible();
});

it.each(["en", "zh-CN", "zh-TW"] as const)("offers an isolated replacement in %s only after an explicit action", async ui => {
  const unknown: ReportLanguageData = { ...completedLanguage(), state: "uncertain",
    attempt_id: languageRevision(2), retranslate_allowed: false, retry_allowed: true, blocked_by: null };
  const send = vi.fn().mockResolvedValueOnce(ok(unknown)).mockResolvedValueOnce(ok(completedLanguage("zh-CN", 3)));
  const store = createReportLanguageStore(send, () => true);
  render(<InterfaceLanguageProvider initialLanguage={ui}><Harness store={store} /></InterfaceLanguageProvider>);
  const button = await screen.findByRole("button", { name: formatUi("Start a new translation", ui) });
  expect(screen.getByRole("status")).toHaveTextContent(formatUi("The previous translation remains unresolved and its cost stays reserved. Isolation has ended. You may explicitly start a new translation within the shared budget; no retry is automatic.", ui));
  expect(store.get(original)?.data?.selected_revision).toBe(languageRevision(1));
  expect(send).toHaveBeenCalledTimes(1);
  button.focus(); fireEvent.click(button);
  await screen.findByText(formatUi("Saved language version ready.", ui));
  expect(send).toHaveBeenCalledTimes(2);
  expect(send.mock.calls[1][2]).toEqual({ mode: "retry", prior_attempt: languageRevision(2) });
  expect(screen.getByRole("status")).toHaveFocus();
});

it("keeps a previous version and its language usable after retranslation fails", async () => {
  const failed: ReportLanguageData = { ...completedLanguage(), state: "failed_after_settlement",
    attempt_id: languageRevision(2), retranslate_allowed: false, retry_allowed: true };
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage()))
    .mockResolvedValueOnce(ok(failed)).mockResolvedValueOnce(ok(completedLanguage("zh-TW", 3)));
  const store = createReportLanguageStore(send, () => true);
  render(<Harness store={store} />);
  await screen.findByText("Saved language version ready.");
  fireEvent.click(screen.getByText("Saved translations and retranslation"));
  fireEvent.click(screen.getByRole("button", { name: "Retranslate this language" }));
  await screen.findByText("The latest translation failed. Any earlier saved version remains available.");
  expect(store.get(original)?.data?.selected_revision).toBe(languageRevision(1));
  expect(screen.getByRole("button", { name: "Retry translation" })).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "繁體中文" }));
  await screen.findByText("Saved language version ready.");
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "translateReport", "reportTranslation"]);
  expect(send.mock.calls[2][4]).toEqual({ language: "zh-TW" });
});

it("loads a selected historical revision with a read and retains it on remount", async () => {
  const current = completedLanguage("zh-CN", 2);
  current.revisions.push(revisionMetadata(1));
  const earlier: ReportLanguageData = { ...current, selected_revision: languageRevision(1),
    report: completedLanguage("zh-CN", 1).report };
  const send = vi.fn().mockResolvedValueOnce(ok(current)).mockResolvedValueOnce(ok(earlier));
  const store = createReportLanguageStore(send, () => true);
  const view = render(<Harness store={store} />);
  await screen.findByText("Saved language version ready.");
  fireEvent.click(screen.getByText("Saved translations and retranslation"));
  const read = screen.getByRole("button", { name: "Read this version" });
  read.focus(); fireEvent.click(read);
  await screen.findByText("You are reading an earlier saved translation. PDF export uses this version.");
  expect(screen.getByRole("status")).toHaveFocus();
  expect(send.mock.calls[1][4]).toEqual({ language: "zh-CN", revision: languageRevision(1) });
  view.unmount(); render(<Harness store={store} />);
  expect(screen.getByText("You are reading an earlier saved translation. PDF export uses this version.")).toBeVisible();
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "reportTranslation"]);
});

it("disables mutations while an outcome is unconfirmed and clears visible history at invalidation", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage())).mockResolvedValueOnce({
    ok: false, failure: { code: "response_timeout", status: null, outcomeUncertain: true }
  });
  const store = createReportLanguageStore(send, () => true);
  const view = render(<Harness store={store} />);
  await screen.findByText("Saved language version ready.");
  fireEvent.click(screen.getByText("Saved translations and retranslation"));
  fireEvent.click(screen.getByRole("button", { name: "Retranslate this language" }));
  await screen.findByText("The latest status could not be confirmed. Saved versions remain available.");
  expect(screen.getByRole("button", { name: "Retranslate this language" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Check translation status" })).toBeEnabled();
  view.rerender(<Harness store={store} enabled={false} />);
  act(() => store.clear());
  await waitFor(() => expect(screen.queryByText("Saved translations and retranslation")).not.toBeInTheDocument());
  expect(send).toHaveBeenCalledTimes(2);
});

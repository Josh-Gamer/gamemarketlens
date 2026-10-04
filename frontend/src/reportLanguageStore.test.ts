import { expect, it, vi } from "vitest";
import { createReportLanguageStore } from "./reportLanguageStore";
import type { BffReply } from "./bffTransport";
import type { ReportLanguageData } from "./reportLanguageVersions";
import { languageOriginal, completedLanguage, pendingLanguage, languageRevision } from "./test/reportLanguageVersionsFixture";

const ok = (data: ReportLanguageData): BffReply<ReportLanguageData> => ({ ok: true, data, warnings: [] });

it("reads and switches saved languages without a model call or remount request", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage())).mockResolvedValueOnce(ok(completedLanguage("zh-TW")));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value);
  store.ensure(value); store.ensure(structuredClone(value));
  store.select(value, "zh-TW");
  await store.read(value, { language: "zh-TW" }); // Shares the pending read.
  store.select(value, "zh-CN"); store.select(value, "zh-TW");
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "reportTranslation"]);
  expect(send.mock.calls.map(row => row[4])).toEqual([{ language: "zh-CN" }, { language: "zh-TW" }]);
  expect(store.get(value)?.data?.language).toBe("zh-TW");
});

it("an explicit generation starts the initial missing translation only once; reopening only reads", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage())).mockResolvedValueOnce(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  store.afterGeneration(value); store.afterGeneration(structuredClone(value)); store.ensure(value);
  await vi.waitFor(() => expect(store.get(value)?.data?.state).toBe("completed"));
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "translateReport"]);
  expect(send.mock.calls[1][2]).toEqual({ mode: "add", prior_attempt: null });
  store.afterGeneration(value); store.ensure(value);
  expect(send).toHaveBeenCalledTimes(2);
  const reopen = vi.fn().mockResolvedValue(ok(completedLanguage()));
  await createReportLanguageStore(reopen, () => true).read(value);
  expect(reopen.mock.calls[0][0]).toBe("reportTranslation");
});

it("does not translate again when generation's initial read already has a saved version", async () => {
  const send = vi.fn().mockResolvedValue(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  store.afterGeneration(value);
  await vi.waitFor(() => expect(store.get(value)?.busy).toBeNull());
  expect(send).toHaveBeenCalledTimes(1);
});

it("success can be explicitly retranslated; a failed replacement preserves its old version", async () => {
  const failed = { ...completedLanguage(), state: "failed_after_settlement" as const,
    attempt_id: languageRevision(2), retranslate_allowed: false, retry_allowed: true };
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage()))
    .mockResolvedValueOnce(ok(failed)).mockResolvedValueOnce(ok(completedLanguage("zh-CN", 3)));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value);
  expect(store.canExecute(value, "retranslate")).toBe(true);
  await store.execute(value, "retranslate");
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(1));
  expect(store.get(value)?.data?.report).toEqual(completedLanguage().report);
  expect(store.canExecute(value, "retry")).toBe(true);
  await store.execute(value, "retry");
  expect(send.mock.calls.slice(1).map(row => row[2])).toEqual([
    { mode: "retranslate", prior_attempt: languageRevision(1) },
    { mode: "retry", prior_attempt: languageRevision(2) }
  ]);
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(3));
});

it("one pending translation blocks duplicate clicks and another language but not saved reading", async () => {
  let finish!: (reply: BffReply<ReportLanguageData>) => void;
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage()))
    .mockResolvedValueOnce(ok(pendingLanguage("zh-TW")))
    .mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value); await store.read(value, { language: "zh-TW" });
  const first = store.execute(value, "retranslate"), duplicate = store.execute(value, "retranslate");
  store.select(value, "zh-TW");
  expect(store.canExecute(value, "add")).toBe(false);
  await store.execute(value, "add");
  await Promise.resolve();
  expect(send).toHaveBeenCalledTimes(3);
  store.select(value, "zh-CN");
  expect(store.get(value)?.data?.report).toEqual(completedLanguage().report);
  finish(ok(completedLanguage("zh-CN", 2))); await Promise.all([first, duplicate]);
});

it("unknown transport outcomes require reconciliation and retain all old readable content", async () => {
  const unknown = { ...completedLanguage(), state: "uncertain" as const,
    attempt_id: languageRevision(2), retranslate_allowed: false,
    blocked_by: { language: "zh-CN" as const, state: "uncertain" as const, attempt_id: languageRevision(2) } };
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage())).mockResolvedValueOnce({
    ok: false, failure: { code: "response_timeout", status: null, outcomeUncertain: true }
  }).mockResolvedValueOnce(ok(unknown));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value); await store.execute(value, "retranslate");
  expect(store.unconfirmed(value)).toBe("zh-CN");
  expect(store.get(value)?.data?.report).toEqual(completedLanguage().report);
  await store.execute(value, "retranslate");
  expect(send).toHaveBeenCalledTimes(2);
  await store.read(value);
  expect(store.unconfirmed(value)).toBeNull();
  expect(store.blocker(value)?.state).toBe("uncertain");
  expect(store.canExecute(value, "retranslate")).toBe(false);
  await store.execute(value, "retry");
  expect(send).toHaveBeenCalledTimes(3);
});

it.each(["clear", "remove"] as const)("drops a late private result after %s", async action => {
  let finish!: (reply: BffReply<ReportLanguageData>) => void;
  const send = vi.fn(() => new Promise<BffReply<ReportLanguageData>>(resolve => { finish = resolve; }));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  const pending = store.read(value);
  await Promise.resolve();
  if (action === "clear") store.clear(); else store.remove(value.report.report_id);
  finish(ok(completedLanguage())); await pending;
  expect(store.get(value)).toBeUndefined();
});

it("preserves saved reading when a refresh is cancelled before dispatch", async () => {
  let current = true;
  const send = vi.fn().mockResolvedValue(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => current, () => true), value = languageOriginal();
  await store.read(value);
  const refresh = store.read(value); current = false; await refresh;
  expect(send).toHaveBeenCalledTimes(1);
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(1));
  expect(store.get(value)?.busy).toBeNull();
});

it("paging older revisions does not replace the historical version being read", async () => {
  const selected = { ...completedLanguage(), current_revision: languageRevision(30) };
  const page = completedLanguage("zh-CN", 30);
  const send = vi.fn().mockResolvedValueOnce(ok(selected)).mockResolvedValueOnce(ok(page));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value, { language: "zh-CN", revision: languageRevision(1) });
  await store.read(value, { language: "zh-CN", before: languageRevision(11) });
  expect(store.get(value)?.data?.report).toEqual(selected.report);
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(1));
  expect(store.get(value)?.data?.revisions).toEqual(page.revisions);
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "reportTranslation"]);
});

it("rechecks authority before dispatch and permits a read after synchronous transport failure", async () => {
  let current = true;
  const send = vi.fn().mockImplementationOnce(() => { throw new Error("dispatch rejected"); })
    .mockResolvedValueOnce(ok(pendingLanguage()));
  const store = createReportLanguageStore(send, () => current, () => true), value = languageOriginal();
  const queued = store.read(value); current = false; await queued;
  expect(send).not.toHaveBeenCalled();
  current = true; await store.read(value);
  expect(store.get(value)?.busy).toBeNull();
  expect(store.get(value)?.failure).not.toBeNull();
  await store.read(value);
  expect(store.canExecute(value, "add")).toBe(true);
});

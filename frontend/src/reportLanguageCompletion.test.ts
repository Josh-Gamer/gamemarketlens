import { expect, it, vi } from "vitest";
import { createReportLanguageStore } from "./reportLanguageStore";
import type { BffReply } from "./bffTransport";
import type { ReportLanguageData } from "./reportLanguageVersions";
import { languageOriginal, completedLanguage, pendingLanguage, languageRevision } from "./test/reportLanguageVersionsFixture";
const ok = (data: ReportLanguageData): BffReply<ReportLanguageData> => ({ ok: true, data, warnings: [] });

it("replaces an early not-generated result once after terminal completion without any model request", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage())).mockResolvedValue(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value);
  expect(store.get(value)?.data?.availability).toBe("not_generated");
  await store.afterCompletion(value, "owned-task:closed");
  await store.afterCompletion(value, "owned-task:closed");
  store.ensure(structuredClone(value)); // Reopening the same workflow cannot resurrect its early cache.
  expect(store.get(value)?.data?.state).toBe("completed");
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "reportTranslation"]);
});
it("waits for an in-flight early read before fetching its saved terminal result", async () => {
  let finish!: (value: BffReply<ReportLanguageData>) => void;
  const send = vi.fn().mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  const early = store.read(value); await Promise.resolve();
  const complete = store.afterCompletion(value, "owned-task:closed");
  expect(send).toHaveBeenCalledTimes(1);
  finish(ok(pendingLanguage())); await Promise.all([early, complete]);
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(1));
  expect(send).toHaveBeenCalledTimes(2);
});
it("keeps an explicitly selected historical revision during completion refresh", async () => {
  const send = vi.fn().mockResolvedValue(ok(completedLanguage("zh-CN", 1)));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value, { language: "zh-CN", revision: languageRevision(1) });
  await store.afterCompletion(value, "owned-task:closed");
  expect(send.mock.calls[1][4]).toEqual({ language: "zh-CN", revision: languageRevision(1) });
});
it.each(["clear", "remove"] as const)("does not dispatch a queued terminal read after %s", async action => {
  let finish!: (value: BffReply<ReportLanguageData>) => void;
  const send = vi.fn(() => new Promise<BffReply<ReportLanguageData>>(resolve => { finish = resolve; }));
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  const early = store.read(value); await Promise.resolve();
  const complete = store.afterCompletion(value, "owned-task:closed");
  if (action === "clear") store.clear(); else store.remove(value.report.report_id);
  finish(ok(pendingLanguage())); await Promise.all([early, complete]);
  expect(send).toHaveBeenCalledTimes(1);
  expect(store.get(value)).toBeUndefined();
});
it("recovers the saved edition after authentication pauses during the terminal read", async () => {
  let authenticated = true;
  let finish!: (reply: BffReply<ReportLanguageData>) => void;
  const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage()))
    .mockImplementationOnce(() => new Promise<BffReply<ReportLanguageData>>(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => authenticated, () => true);
  const value = languageOriginal();
  await store.read(value);
  const refresh = store.afterCompletion(value, "same-task:closed");
  await vi.waitFor(() => expect(send).toHaveBeenCalledTimes(2));
  authenticated = false;
  finish(ok(completedLanguage()));
  await refresh;
  expect(store.get(value)?.data?.availability).toBe("not_generated");
  authenticated = true;
  await store.afterCompletion(value, "same-task:closed");
  await store.afterCompletion(value, "same-task:closed");
  expect(store.get(value)?.data?.selected_revision).toBe(languageRevision(1));
  expect(send.mock.calls.map(call => call[0])).toEqual(Array(3).fill("reportTranslation"));
});

it("keeps a transport failure unknown until an explicit status read", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(pendingLanguage())).mockResolvedValue({
    ok: false, failure: { code: "network_unavailable", status: null, outcomeUncertain: false }
  });
  const store = createReportLanguageStore(send, () => true), value = languageOriginal();
  await store.read(value); await store.afterCompletion(value, "owned-task:closed");
  await store.afterCompletion(value, "owned-task:closed");
  expect(send).toHaveBeenCalledTimes(2);
  expect(store.get(value)?.failure?.code).toBe("network_unavailable");
  expect(store.get(value)?.data?.availability).toBe("not_generated");
});

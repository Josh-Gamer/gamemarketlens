/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { createTranslationStore, translationGuard, type SavedTranslationData } from "./savedReportTranslation";
import { jointFixture } from "./test/jointFixture";
import { translationSources } from "./reportLanguage";
import { BffTransport, type BffReply } from "./bffTransport";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";

const original = () => {
  const report = jointFixture();
  report.descriptor.report_language = "zh-CN";
  return report;
};
const attempt = "00000000-0000-0000-0000-000000000001";
function status(state: SavedTranslationData["state"] = "pending"): SavedTranslationData {
  return { report_id: original().report.report_id, language: "zh-CN", state,
    attempt_id: state === "pending" ? null : attempt,
    retry_allowed: state === "failed_before_dispatch" || state === "failed_after_settlement", report: null };
}
function completed(): SavedTranslationData {
  const report = original(), units = translationSources(report);
  report.presentation = { version: "joint-report-translation-v2", language: "zh-CN",
    translations: units.filter(row => row.modelEligible).map(row => ({
      unit_id: row.unitId, original_sha256: "a".repeat(64), text: "译文：" + row.original
    })), untranslated_unit_ids: units.filter(row => !row.modelEligible).map(row => row.unitId),
    coverage: units.some(row => !row.modelEligible) ? "partial" : "complete" };
  return { ...status("completed"), report };
}
const ok = (data: SavedTranslationData): BffReply<SavedTranslationData> => ({ ok: true, data, warnings: [] });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it("accepts only a translation of this exact saved original and coherent receipt", () => {
  const guard = translationGuard(original()), valid = completed();
  expect(guard(valid)).toBe(true);
  for (const change of [
    { report_id: "report-ffffffffffff" }, { language: "en" }, { attempt_id: null },
    { retry_allowed: true }, { state: "reserved" }, { report: null }, { extra: "unknown" }
  ]) expect(guard({ ...valid, ...change })).toBe(false);
  const modified = structuredClone(valid);
  modified.report!.markdown += "\nAnother report";
  expect(guard(modified)).toBe(false);
  expect(guard(status("pending"))).toBe(true);
  expect(guard({ ...status("pending"), attempt_id: attempt })).toBe(false);
  expect(guard({ ...status("uncertain"), retry_allowed: true })).toBe(true);
  expect(guard({ ...status("uncertain"), retry_allowed: "true" })).toBe(false);
});

it("starts once after generation and survives remount reads without a second request", async () => {
  let finish!: (reply: BffReply<SavedTranslationData>) => void;
  const send = vi.fn(() => new Promise<BffReply<SavedTranslationData>>(resolve => { finish = resolve; }));
  const store = createTranslationStore(send, () => true), value = original();
  store.afterGeneration(value); store.afterGeneration(structuredClone(value)); store.ensure(value);
  expect(store.get(value)?.busy).toBe("execute");
  expect(send).toHaveBeenCalledTimes(1);
  expect(send.mock.calls[0]).toEqual(["translateReport", expect.any(Function), { prior_attempt: null }, value.report.report_id]);
  finish(ok(completed()));
  await vi.waitFor(() => expect(store.get(value)?.data?.state).toBe("completed"));
  store.ensure(structuredClone(value)); store.afterGeneration(value); await store.execute(value);
  expect(send).toHaveBeenCalledTimes(1);
  expect(value.presentation).toBeUndefined();
});

it("reopen only reads, and known failure needs one explicit retry bound to the prior attempt", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(status("failed_after_settlement"))).mockResolvedValueOnce(ok(completed()));
  const store = createTranslationStore(send, () => true), value = original();
  store.ensure(value);
  await vi.waitFor(() => expect(store.get(value)?.data?.retry_allowed).toBe(true));
  store.ensure(value); store.afterGeneration(value);
  expect(send).toHaveBeenCalledTimes(1);
  await store.execute(value);
  expect(send.mock.calls.map(row => row[0])).toEqual(["reportTranslation", "translateReport"]);
  expect(send.mock.calls[1][2]).toEqual({ prior_attempt: attempt });
  expect(store.get(value)?.data?.state).toBe("completed");
});

it("an interrupted response permits a status check, never a blind retry", async () => {
  const send = vi.fn().mockResolvedValueOnce({ ok: false, failure: {
    code: "response_timeout", status: null, outcomeUncertain: true
  } }).mockResolvedValueOnce(ok(status("uncertain")));
  const store = createTranslationStore(send, () => true), value = original();
  store.afterGeneration(value);
  await vi.waitFor(() => expect(store.get(value)?.failure).not.toBeNull());
  await store.execute(value); store.afterGeneration(value);
  expect(send).toHaveBeenCalledTimes(1);
  await store.read(value);
  await store.execute(value);
  expect(send.mock.calls.map(row => row[0])).toEqual(["translateReport", "reportTranslation"]);
  expect(store.get(value)?.data?.state).toBe("uncertain");
});

it.each(["clear", "remove"] as const)("drops a late private response after %s", async action => {
  let finish!: (reply: BffReply<SavedTranslationData>) => void;
  const send = vi.fn(() => new Promise<BffReply<SavedTranslationData>>(resolve => { finish = resolve; }));
  const store = createTranslationStore(send, () => true), value = original();
  const pending = store.read(value);
  if (action === "clear") store.clear(); else store.remove(value.report.report_id);
  finish(ok(completed())); await pending;
  expect(store.get(value)).toBeUndefined();
});

it("does not issue translation for a legacy report or inactive session", async () => {
  const send = vi.fn(), legacy = jointFixture(), value = original();
  const store = createTranslationStore(send, () => false);
  store.afterGeneration(value); store.ensure(value); await store.execute(value);
  createTranslationStore(send, () => true).afterGeneration(legacy);
  expect(send).not.toHaveBeenCalled();
});

it("uses fixed protected translation routes and mutation CSRF without a GET body", async () => {
  const network = vi.fn(async () => new Response(JSON.stringify({ data: status(), warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", network);
  const transport = new BffTransport({ kind: "protected", origin: window.location.origin });
  const permit = { current: () => true, csrf: "c1.test." + "a".repeat(43) };
  const value = original(), guard = envelopeGuard(translationGuard(value), HISTORY_ERRORS);
  expect((await transport.request("reportTranslation", guard, permit, { id: value.report.report_id })).ok).toBe(true);
  expect((await transport.request("translateReport", guard, permit,
    { id: value.report.report_id, body: { prior_attempt: null } })).ok).toBe(true);
  const calls = vi.mocked(fetch).mock.calls;
  expect(calls.map(row => row[0])).toEqual(Array(2).fill("/api/v1/reports/" + value.report.report_id + "/translation"));
  expect(calls[0][1]?.method).toBe("GET");
  expect(calls[0][1]?.body).toBeUndefined();
  expect(calls[1][1]?.method).toBe("POST");
  expect(calls[1][1]?.headers).toMatchObject({ "X-GMI-CSRF": permit.csrf });
});

/** Immutable saved translations, owned by one authenticated workflow epoch. */
import { envelopeGuard, HISTORY_ERRORS, keys, uuid, type BffEnvelope, type Guard } from "./bffWire";
import { isJointReport, type JointReportExport } from "./jointReport";
import { same } from "./jointSchema";
import type { BffFailure, BffOperation, BffReply } from "./bffTransport";
import type { ReportLanguage } from "./reportLanguage";

export type TranslationState = "pending" | "not_requested" | "reserved" | "dispatched" | "settled" |
  "completed" | "failed_before_dispatch" | "failed_after_settlement" | "uncertain";
export interface SavedTranslationData {
  report_id: string; language: ReportLanguage | null; state: TranslationState;
  attempt_id: string | null; retry_allowed: boolean; report: JointReportExport | null;
}
export function translationGuard(original: JointReportExport): Guard<SavedTranslationData> {
  return (value): value is SavedTranslationData => {
    if (!keys(value, ["report_id", "language", "state", "attempt_id", "retry_allowed", "report"]) ||
        value.report_id !== original.report.report_id ||
        value.language !== (original.descriptor.report_language ?? null)) return false;
    const empty = value.state === "pending" || value.state === "not_requested";
    const failed = value.state === "failed_before_dispatch" || value.state === "failed_after_settlement";
    if (!["pending", "not_requested", "reserved", "dispatched", "settled", "completed",
      "failed_before_dispatch", "failed_after_settlement", "uncertain"].includes(value.state as string) ||
        (empty ? value.attempt_id !== null : !uuid(value.attempt_id)) ||
        (value.state === "uncertain" ? typeof value.retry_allowed !== "boolean" : value.retry_allowed !== failed) ||
        (value.state === "not_requested") !== (value.language === null)) return false;
    if (value.state !== "completed") return value.report === null;
    if (!isJointReport(value.report) || !value.report.presentation) return false;
    const { presentation: _savedPresentation, ...source } = original;
    const { presentation: _translation, ...translatedSource } = value.report;
    return same(source, translatedSource);
  };
}
export interface TranslationSnapshot {
  original: JointReportExport;
  busy: "read" | "execute" | null;
  data: SavedTranslationData | null;
  failure: BffFailure | null;
}
type Send = (operation: BffOperation, guard: Guard<BffEnvelope<SavedTranslationData>>,
  body: unknown, id: string) => Promise<BffReply<SavedTranslationData>>;

/** Generation alone starts a call automatically. Reads, remounts and refreshes never do. */
export function createTranslationStore(send: Send, current: () => boolean) {
  const records = new Map<string, TranslationSnapshot>();
  const listeners = new Set<() => void>();
  let revision = 0;
  const publish = () => { ++revision; listeners.forEach(notify => notify()); };
  const get = (original: JointReportExport) => {
    const record = records.get(original.report.report_id);
    return record && same(record.original, original) ? record : undefined;
  };
  async function run(original: JointReportExport, execute: boolean, fromGeneration = false) {
    if (!current() || !original.descriptor.report_language || original.presentation) return;
    const id = original.report.report_id, previous = get(original);
    if (previous?.busy || records.has(id) && !previous) return;
    if (execute) {
      if (previous?.data?.state === "completed" || previous?.failure ||
          previous && !previous.data) return;
      if (previous?.data && previous.data.state !== "pending" && !previous.data.retry_allowed) return;
      if (!previous && !fromGeneration) return; // A reopened report must first be read.
    }
    const entry: TranslationSnapshot = { original, busy: execute ? "execute" : "read",
      data: previous?.data ?? null, failure: null };
    records.set(id, entry); publish();
    try {
      const reply = await send(execute ? "translateReport" : "reportTranslation",
        envelopeGuard(translationGuard(original), HISTORY_ERRORS),
        execute ? { prior_attempt: previous?.data?.retry_allowed ? previous.data.attempt_id : null } : undefined, id);
      if (!current() || records.get(id) !== entry) return;
      records.set(id, { original, busy: null, data: reply.ok ? reply.data : previous?.data ?? null,
        failure: reply.ok ? null : reply.failure });
      publish();
    } catch {
      if (!current() || records.get(id) !== entry) return;
      records.set(id, { original, busy: null, data: previous?.data ?? null,
        failure: { code: "response_unavailable", status: null, outcomeUncertain: execute } });
      publish();
    }
  }
  return {
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; },
    snapshot: () => revision, get,
    ensure: (original: JointReportExport) => { if (!get(original)) void run(original, false); },
    read: (original: JointReportExport) => run(original, false),
    execute: (original: JointReportExport) => run(original, true),
    afterGeneration: (original: JointReportExport) => { if (!get(original)) void run(original, true, true); },
    clear: () => { records.clear(); publish(); },
    remove: (id: string) => { if (records.delete(id)) publish(); }
  };
}

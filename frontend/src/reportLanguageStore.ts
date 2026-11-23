/** In-memory language versions belong to one authenticated workflow epoch. */
import { envelopeGuard, HISTORY_ERRORS, type BffEnvelope, type Guard } from "./bffWire";
import type { BffFailure, BffReply } from "./bffTransport";
import type { JointReportExport } from "./jointReport";
import { same } from "./jointSchema";
import type { ReportLanguage } from "./reportLanguage";
import type { ReportLanguageSelection } from "./reportLanguageSelection";
import { reportLanguageGuard, type ReportLanguageData, type TranslationMode } from "./reportLanguageVersions";

export interface LanguageEntry {
  busy: "read" | "execute" | null;
  data: ReportLanguageData | null;
  failure: BffFailure | null;
}
interface ReportRecord {
  original: JointReportExport;
  language: ReportLanguage;
  entries: Map<ReportLanguage, LanguageEntry>;
  jobs: Map<ReportLanguage, Promise<void>>;
  unconfirmed: ReportLanguage | null;
  blocker: ReportLanguageData["blocked_by"];
  generated: boolean;
  completion?: string;
}
type Send = (operation: "reportTranslation" | "translateReport",
  guard: Guard<BffEnvelope<ReportLanguageData>>, body: unknown, id: string,
  selection: ReportLanguageSelection) => Promise<BffReply<ReportLanguageData>>;

export function createReportLanguageStore(send: Send, current: () => boolean,
  alive: () => boolean = current) {
  const records = new Map<string, ReportRecord>();
  const listeners = new Set<() => void>();
  let revision = 0;
  const publish = () => { ++revision; listeners.forEach(notify => notify()); };
  function record(original: JointReportExport, create = false): ReportRecord | undefined {
    const id = original.report.report_id, found = records.get(id);
    if (found) return same(found.original, original) ? found : undefined;
    if (!create || !current() || original.presentation || original.reader_language) return undefined;
    const next: ReportRecord = { original, language: original.descriptor.report_language ?? "en",
      entries: new Map(), jobs: new Map(), unconfirmed: null, blocker: null, generated: false };
    records.set(id, next);
    return next;
  }
  const isCurrent = (row: ReportRecord) => alive() && records.get(row.original.report.report_id) === row;
  const mutationBusy = (row: ReportRecord) => [...row.entries.values()].some(entry => entry.busy === "execute");
  function allowed(row: ReportRecord, entry: LanguageEntry | undefined, mode: TranslationMode): boolean {
    return current() && !row.unconfirmed && !row.blocker && !mutationBusy(row) && !entry?.busy && !entry?.failure &&
      entry?.data?.[mode === "add" ? "add_allowed" : mode === "retry" ? "retry_allowed" : "retranslate_allowed"] === true;
  }
  function run(original: JointReportExport, selection: ReportLanguageSelection,
    mode?: TranslationMode): Promise<void> {
    const row = record(original, true);
    if (!row || !current()) return Promise.resolve();
    const language = selection.language, previous = row.entries.get(language);
    const pending = row.jobs.get(language);
    if (pending) return pending;
    if (mode && !allowed(row, previous, mode)) return Promise.resolve();
    const entry: LanguageEntry = { busy: mode ? "execute" : "read",
      data: previous?.data ?? null, failure: null };
    row.entries.set(language, entry);
    if (mode) row.unconfirmed = language;
    publish();
    const job = (async () => {
      await Promise.resolve(); // Register the job before a synchronous dispatch failure.
      try {
        if (!current() || !isCurrent(row)) {
          if (!mode) {
            // A read cancelled before dispatch can start after session confirmation.
            if (isCurrent(row) && row.entries.get(language) === entry) {
              if (previous) row.entries.set(language, previous);
              else row.entries.delete(language);
            }
            return;
          }
          throw new Error("Report scope changed before dispatch.");
        }
        const reply = await send(mode ? "translateReport" : "reportTranslation",
          envelopeGuard(reportLanguageGuard(original, selection), HISTORY_ERRORS),
          mode ? { mode, prior_attempt: previous?.data?.attempt_id ?? null } : undefined,
          original.report.report_id, selection);
        if (!isCurrent(row) || row.entries.get(language) !== entry) return;
        if (!current()) {
          row.entries.set(language, { ...entry, busy: null,
            failure: { code: "response_unavailable", status: null, outcomeUncertain: !!mode } });
        } else {
          const received = reply.ok ? reply.data : null;
          // Paging history must not silently replace the version being read.
          const data = received && selection.before && previous?.data?.report
            ? { ...received, report: previous.data.report, source: previous.data.source,
              availability: previous.data.availability, selected_revision: previous.data.selected_revision }
            : received ?? previous?.data ?? null;
          row.entries.set(language, { busy: null, data, failure: reply.ok ? null : reply.failure });
          if (reply.ok) {
            row.blocker = reply.data.blocked_by;
            if (row.unconfirmed === language) row.unconfirmed = null;
          }
        }
      } catch {
        if (!isCurrent(row) || row.entries.get(language) !== entry) return;
        row.entries.set(language, { busy: null, data: previous?.data ?? null,
          failure: { code: "response_unavailable", status: null, outcomeUncertain: !!mode } });
      } finally {
        if (isCurrent(row)) { row.jobs.delete(language); publish(); }
      }
    })();
    row.jobs.set(language, job);
    return job;
  }
  function get(original: JointReportExport, language?: ReportLanguage): LanguageEntry | undefined {
    const row = record(original);
    return row?.entries.get(language ?? row.language);
  }
  function ensure(original: JointReportExport, language?: ReportLanguage): void {
    const row = record(original, true);
    if (row && !row.entries.has(language ?? row.language)) void run(original, { language: language ?? row.language });
  }
  function read(original: JointReportExport, selection?: ReportLanguageSelection): Promise<void> {
    const row = record(original, true);
    return row ? run(original, selection ?? { language: row.language }) : Promise.resolve();
  }
  function execute(original: JointReportExport, mode: TranslationMode,
    language?: ReportLanguage): Promise<void> {
    const row = record(original);
    return row ? run(original, { language: language ?? row.language }, mode) : Promise.resolve();
  }
  return {
    subscribe: (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; },
    snapshot: () => revision,
    get, ensure, read, execute,
    afterCompletion: (original: JointReportExport, completion: string): Promise<void> => {
      const row = record(original, true);
      if (!row || !current() || !completion || row.completion === completion) return Promise.resolve();
      row.completion = completion;
      // Wait for any earlier read so its pre-publication reply cannot overwrite this one.
      return Promise.all([...row.jobs.values()]).then(async () => {
        const languages = new Set([row.language, original.descriptor.report_language ?? "en", ...row.entries.keys()]);
        for (const language of languages) {
          if (!current() || !isCurrent(row) || row.completion !== completion) return;
          const revision = row.entries.get(language)?.data?.selected_revision;
          // Refresh status without moving a reader off an already selected saved revision.
          await read(original, { language, ...(revision ? { revision } : {}) });
        }
      }).finally(() => {
        // A read interrupted by a same-account session check may still be needed on return.
        if (isCurrent(row) && !current() && row.completion === completion) {
          row.completion = undefined;
          publish();
        }
      });
    },
    language: (original: JointReportExport) => record(original)?.language ?? original.descriptor.report_language ?? "en",
    select: (original: JointReportExport, language: ReportLanguage, revision?: string) => {
      const row = record(original, true);
      if (!row || !current()) return;
      row.language = language; publish();
      if (revision && row.entries.get(language)?.data?.selected_revision !== revision) {
        void run(original, { language, revision });
      } else ensure(original, language);
    },
    canExecute: (original: JointReportExport, mode: TranslationMode) => {
      const row = record(original);
      return !!row && allowed(row, row.entries.get(row.language), mode);
    },
    unconfirmed: (original: JointReportExport) => record(original)?.unconfirmed ?? null,
    blocker: (original: JointReportExport) => record(original)?.blocker ?? null,
    afterGeneration: (original: JointReportExport) => {
      if (!original.descriptor.report_language) return;
      const row = record(original, true);
      if (!row || row.generated) return;
      row.generated = true;
      const language = original.descriptor.report_language;
      // Generation owns the initial language on the server. A response/reopen
      // only reads its outcome; it never dispatches or retries paid work.
      void read(original, { language });
    },
    clear: () => { records.clear(); publish(); },
    remove: (id: string) => { if (records.delete(id)) publish(); }
  };
}

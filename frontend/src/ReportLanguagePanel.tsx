import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { useRef } from "react";
import { RequestReference } from "./components/RequestReference";
import { RESEARCH_ERROR_MESSAGES } from "./bffWire";
import { PRODUCT_REQUEST_MESSAGES } from "./researchProductStatus";
import { JOB_ADMISSION_MESSAGES } from "./researchProductAdmission";
import type { JointReportExport } from "./jointReport";
import type { createReportLanguageStore } from "./reportLanguageStore";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "./reportLanguage";
import { useInterfaceLanguage, useUiCopy, UiText } from "./i18n/InterfaceLanguage";
import styles from "./ReportLanguagePanel.module.css";

type Store = ReturnType<typeof createReportLanguageStore>;
const languages: ReportLanguage[] = ["en", "zh-CN", "zh-TW"];

export function ReportLanguagePanel({ original, store, enabled, idPrefix }: {
  original: JointReportExport; store: Store; enabled: boolean; idPrefix: string;
}) {
  const t = useUiCopy(), ui = useInterfaceLanguage().language;
  const panel = useRef<HTMLElement>(null), active = useRef(enabled);
  active.current = enabled;
  const language = store.language(original), entry = store.get(original), data = entry?.data;
  async function perform(action: () => Promise<void>, trigger: HTMLButtonElement) {
    const hadFocus = document.activeElement === trigger;
    await action();
    if (!hadFocus || !active.current || !panel.current || store.language(original) !== language) return;
    if (document.activeElement !== document.body && document.activeElement !== trigger) return;
    if (trigger.isConnected && !trigger.disabled) trigger.focus();
    else panel.current.querySelector<HTMLElement>('[role="status"]')?.focus();
  }
  const blocker = store.blocker(original), unconfirmed = store.unconfirmed(original);
  const activeLanguage = unconfirmed ?? blocker?.language;
  const checking = !!entry?.busy || !!activeLanguage && !!store.get(original, activeLanguage)?.busy;
  const status = entry?.busy === "execute" ? "Translation request in progress; waiting for the server to confirm the result. Saved versions remain available."
    : entry?.busy === "read" ? "Loading the saved language version…"
    : entry?.failure ? PRODUCT_REQUEST_MESSAGES[entry.failure.code] ?? JOB_ADMISSION_MESSAGES[entry.failure.code] ??
      RESEARCH_ERROR_MESSAGES[entry.failure.code]?.[0] ?? "The latest status could not be confirmed. Saved versions remain available."
    : data?.state === "uncertain" && data.retry_allowed
      ? "The previous translation remains unresolved and its cost stays reserved. Isolation has ended. You may explicitly start a new translation within the shared budget; no retry is automatic."
    : blocker?.state === "uncertain" ? "A translation outcome is unknown. Check its status before starting another translation."
    : activeLanguage ? "A translation is in progress or awaiting confirmation. Saved versions remain available."
    : data?.state === "failed_after_settlement" || data?.state === "failed_before_dispatch"
      ? "The latest translation failed. Any earlier saved version remains available."
    : data?.availability === "partial" ? "This saved version is ready to read. Some passages remain in the original language; see the reading notes below."
    : data?.source === "original" ? "The saved original already provides this language. No translation was needed."
    : data?.availability === "complete" ? "Saved language version ready."
    : "This language has not been added. Showing the saved original below.";
  const historical = !!data?.selected_revision && data.selected_revision !== data.current_revision;
  const time = (value: string) => new Intl.DateTimeFormat(ui, {
    dateStyle: "medium", timeStyle: "medium", timeZone: "UTC"
  }).format(new Date(value)) + " UTC";
  async function refresh() {
    if (!enabled || checking) return;
    if (activeLanguage && activeLanguage !== language) await store.read(original, { language: activeLanguage });
    await store.read(original, { language });
  }
  return <section ref={panel} className={styles.panel} aria-labelledby={idPrefix + "-language-title"}>
    <h3 id={idPrefix + "-language-title"}><UiText text="Report language" /></h3>
    <div className={styles.languages} role="group" aria-label={t("Report language")}>
      {languages.map(option => <Button key={option} type="button" disabled={!enabled}
        aria-pressed={option === language} onClick={() => store.select(original, option)}
        variant={option === language ? "secondary" : "outline"}>
        <span lang={option}>{REPORT_LANGUAGE_NAMES[option]}</span>
      </Button>)}
    </div>
    <p className={styles.explanation}><UiText text="All language versions use the same saved research and count as one report. Switching a saved version does not call the model." /></p>
    <ActivityStatus compact busy={checking} tabIndex={-1}><UiText text={status} />
      {entry?.failure && <RequestReference id={entry.failure.diagnostic?.requestId} />}
    </ActivityStatus>
    {historical && <p><UiText text="You are reading an earlier saved translation. PDF export uses this version." /></p>}
    <div className={styles.actions}>
      {data?.add_allowed && <Button type="button" variant="contained"
        disabled={!enabled || !store.canExecute(original, "add")} onClick={event => void perform(() => store.execute(original, "add"), event.currentTarget)}>
        <UiText text="Add language version" />
      </Button>}
      {data?.retry_allowed && <Button type="button" variant="contained"
        disabled={!enabled || !store.canExecute(original, "retry")} onClick={event => void perform(() => store.execute(original, "retry"), event.currentTarget)}>
        <UiText text={data.state === "uncertain" ? "Start a new translation" : "Retry translation"} />
      </Button>}
      <Button type="button" disabled={!enabled || checking} onClick={event => void perform(refresh, event.currentTarget)}>
        <UiText text="Check translation status" />
      </Button>
    </div>
    {(data?.add_allowed || data?.retry_allowed) && <p className={styles.explanation}>
      <UiText text="Translation uses the saved permitted text in a separate model request. It does not refresh sources or create another research report." />
    </p>}
    {!!data?.revisions.length && <details className={styles.history}>
      <summary><UiText text="Saved translations and retranslation" /></summary>
      <p><UiText text="Retranslating runs the model again and keeps earlier saved versions. It does not update the research date or sources." /></p>
      {data.retranslate_allowed && <Button type="button" disabled={!enabled || !store.canExecute(original, "retranslate")}
        onClick={event => void perform(() => store.execute(original, "retranslate"), event.currentTarget)}><UiText text="Retranslate this language" /></Button>}
      <ul>{data.revisions.map(revision => <li key={revision.revision_id}>
        <time dateTime={revision.completed_at}>{time(revision.completed_at)}</time>
        {revision.revision_id === data.current_revision && <span><UiText text="Current version" /></span>}
        <Button type="button" disabled={!enabled || !!entry?.busy || revision.revision_id === data.selected_revision}
          onClick={event => void perform(() => store.read(original, { language, revision: revision.revision_id }), event.currentTarget)}>
          <UiText text={revision.revision_id === data.selected_revision ? "Viewing this version" : "Read this version"} />
        </Button>
      </li>)}</ul>
      <div className={styles.actions}>
        <Button type="button" disabled={!enabled || !!entry?.busy}
          onClick={event => void perform(() => store.read(original, { language }), event.currentTarget)}><UiText text="Show current version" /></Button>
        {data.next_before && <Button type="button" disabled={!enabled || !!entry?.busy}
          onClick={event => void perform(() => store.read(original, { language, before: data.next_before! }), event.currentTarget)}>
          <UiText text="Load earlier translations" />
        </Button>}
      </div>
    </details>}
  </section>;
}

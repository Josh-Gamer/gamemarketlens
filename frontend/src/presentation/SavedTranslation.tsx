import type { JointReportExport } from "../jointReport";
import { formatUi } from "../i18n/InterfaceLanguage";
import { matchingLanguageUnits, missingReaderTranslations } from "../reportLanguage";
import styles from "./SavedTranslation.module.css";

/** A saved presentation is read without dispatching work or rewriting the original. */
export function SavedTranslation({ value, unitId, original, originalLanguage }: {
  value: JointReportExport; unitId: string; original: string; originalLanguage?: string | null;
}) {
  const presentation = value.presentation;
  const translation = presentation?.translations.find(row => row.unit_id === unitId);
  const copy = (text: string) => formatUi(text, presentation?.language ?? "en");
  const sourceLanguage = originalLanguage === "english" ? "en" :
    originalLanguage === "schinese" ? "zh-CN" : originalLanguage ?? "";
  if (presentation && matchingLanguageUnits(value, presentation.language).has(unitId)) {
    return <span lang={sourceLanguage || presentation.language}>{original}</span>;
  }
  const missing = !translation && missingReaderTranslations(value).find(row => row.unitId === unitId);
  if (!translation) return <>
    <span lang={sourceLanguage}>{original}</span>
    {missing && <small className={styles.notice}>{copy(!missing.modelEligible
      ? "Original text · translation is unavailable for this source."
      : presentation?.version === "joint-report-translation-v3"
        ? "Original text · this passage or a supporting translation could not be verified."
        : "Original text · omitted from this older saved translation.")}</small>}
  </>;
  return <div className={styles.translation} lang={presentation!.language}>
    <p>{translation.text}</p>
    <small className={styles.notice}>{copy("AI translation · check the original when precision matters.")}</small>
    <details><summary>{copy("Read original text")}</summary>
      <p lang={sourceLanguage}>{original}</p>
    </details>
  </div>;
}

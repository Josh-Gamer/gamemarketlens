import type { JointReportExport } from "../jointReport";
import { formatUi } from "../i18n/InterfaceLanguage";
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
  if (!translation) return <>
    <span lang={sourceLanguage}>{original}</span>
    {presentation?.untranslated_unit_ids.includes(unitId) &&
      <small className={styles.notice}>{copy("Original text · translation is unavailable for this source.")}</small>}
  </>;
  return <div className={styles.translation} lang={presentation!.language}>
    <p>{translation.text}</p>
    <small className={styles.notice}>{copy("AI translation · check the original when precision matters.")}</small>
    <details><summary>{copy("Read original text")}</summary>
      <p lang={sourceLanguage}>{original}</p>
    </details>
  </div>;
}

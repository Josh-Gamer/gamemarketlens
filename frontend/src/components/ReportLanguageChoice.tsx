import { useId } from "react";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "../reportLanguage";
import { UiText } from "../i18n/InterfaceLanguage";
import styles from "./ReportLanguageChoice.module.css";

export function ReportLanguageChoice({ value, disabled, onChange }: {
  value: ReportLanguage; disabled: boolean; onChange: (language: ReportLanguage) => void;
}) {
  const id = useId();
  return <div className={styles.choice}>
    <label htmlFor={id}><UiText text="Report language" /></label>
    <select id={id} value={value} disabled={disabled} aria-describedby={id + "-help"}
      onChange={event => {
        const language = event.currentTarget.value;
        if (language === "en" || language === "zh-CN" || language === "zh-TW") onChange(language);
      }}>
      {Object.entries(REPORT_LANGUAGE_NAMES).map(([language, name]) =>
        <option key={language} value={language} lang={language}>{name}</option>)}
    </select>
    <p id={id + "-help"}><UiText text="Generate in one language. AI translations keep the original text and citations available." /></p>
  </div>;
}

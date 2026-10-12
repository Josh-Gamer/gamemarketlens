import { UiText, useInterfaceLanguage } from "../i18n/InterfaceLanguage";
import { libraryTimeLabel, utcTimeLabel } from "./format";

/** Readable display only; preserve the exact stored instant for inspection. */
export function ReportTime({ value, empty = "Unknown" }: { value?: string | null; empty?: string }) {
  return value ? <time dateTime={value} title={value}>{utcTimeLabel(value)}</time> : <UiText text={empty} />;
}
export function LibraryTime({ value }: { value: string }) {
  const { language } = useInterfaceLanguage();
  return <time dateTime={value} title={value}>{libraryTimeLabel(value, language, true)}</time>;
}

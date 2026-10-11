import type { ReactNode } from "react";
import { UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationTime({ value }: { value: string | null }) {
  const language = useWebsiteLanguage();
  return value === null ? <UiText text="Not recorded" /> : <time dateTime={value}>
    {new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "medium", timeZone: "UTC" }).format(new Date(value))} UTC
  </time>;
}
export function AdministrationMoney({ value }: { value: number | null }) {
  if (value === null) return <UiText text="Unknown — not zero" />;
  const units = BigInt(value);
  const fraction = (units % 1_000_000_000n).toString().padStart(9, "0").replace(/0+$/, "");
  return <span>USD {(units / 1_000_000_000n).toString()}{fraction ? "." + fraction : ".00"}</span>;
}
export function AdministrationFacts({ rows }: { rows: readonly (readonly [string, ReactNode])[] }) {
  return <dl className={styles.metadata}>{rows.map(([label, value]) =>
    <div key={label}><dt><UiText text={label} /></dt><dd>{value}</dd></div>)}</dl>;
}
export const administrationStateLabels: Record<string, string> = {
  research: "Research", translation: "Translation", strategy: "Strategic analysis", report: "Report",
  extraction: "Evidence extraction", synthesis: "Synthesis",
  reserved: "Reserved", dispatched: "Dispatched", settled: "Settled", released: "Released",
  completed: "Completed", failed_before_dispatch: "Failed before dispatch",
  failed_after_settlement: "Failed after settlement", uncertain: "Uncertain",
  waiting: "Waiting", ready: "Ready", running: "Running", recovering: "Recovering",
  finished: "Finished", cancelled: "Cancelled", expired: "Expired",
  unknown: "Unknown", queued: "Queued", in_progress: "In progress", failed: "Failed", incomplete: "Incomplete"
};
export function AdministrationState({ value }: { value: string }) {
  return <UiText text={administrationStateLabels[value] ?? value} />;
}

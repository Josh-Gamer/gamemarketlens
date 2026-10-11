import type { BffFailure } from "./bffTransport";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function administrationReadMessage(failure: BffFailure): string {
  if (failure.status === 403) return "This management request was refused. Your normal account access is unchanged.";
  if (failure.status === 429) return "Management reads are temporarily limited. Wait a moment before retrying.";
  if (failure.code === "response_timeout") return "This management read timed out. No change was submitted.";
  if (failure.code === "network_unavailable") return "The connection interrupted this management read. No change was submitted.";
  if (failure.code === "invalid_response") return "The management response failed validation and was not displayed.";
  return "Management information could not be read. No change was submitted.";
}
export function AdministrationReadFailure({ failure, retry }: { failure: BffFailure; retry: () => void }) {
  return <div className={styles.notice} role="status">
    <p><UiText text={administrationReadMessage(failure)} /></p>
    <Button type="button" onClick={retry}><UiText text="Retry read" /></Button>
  </div>;
}

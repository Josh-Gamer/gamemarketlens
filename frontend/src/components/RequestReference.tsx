import { UiText } from "../i18n/InterfaceLanguage";
import { isRequestId } from "../transportDiagnostics";
import styles from "../styles/shared/alert.module.css";

export function RequestReference({ id }: { id?: string }) {
  return isRequestId(id ?? null)
    ? <span className={styles.reference}><UiText text="Diagnostic reference: {id}" values={{ id: id! }} /></span>
    : null;
}

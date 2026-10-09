import Alert from "./components/ui/alert";
import { AccountTime } from "./AccountPresentation";
import { PRODUCT_ADMISSION_TITLES } from "./researchProductAdmission";
import { RequestReference } from "./components/RequestReference";
import { UNCERTAIN_REPORT } from "./transportDiagnostics";

import type { ApiError, ApiWarning } from "./types";
import alertStyles from "./styles/shared/alert.module.css";
import { UiText } from "./i18n/InterfaceLanguage";

export function EnvelopeMessages({
  warnings,
  errors,
  label
}: {
  warnings: ApiWarning[];
  errors: ApiError[];
  label?: string;
}) {
  if (warnings.length === 0 && errors.length === 0) return null;
  return (
    <div
      aria-label={label}
      aria-live="polite"
      className={alertStyles.stack}
      role={errors.length ? "alert" : "status"}
    >
      {warnings.map((item, index) => (
        <Alert
          className={[alertStyles.alert, alertStyles.warning].join(" ")}
          data-category={item.category}
          key={`${item.category}:${index}`}
          role="none"
          severity="warning"
        >
          <strong className={alertStyles.category}><UiText text={item.category} /></strong>
          <span className={alertStyles.message}><UiText text={item.message} /></span>
        </Alert>
      ))}
      {errors.map((item, index) => (
        <Alert
          className={[alertStyles.alert, alertStyles.error].join(" ")}
          data-category={item.category}
          key={`${item.category}:${item.field}:${index}`}
          role="none"
          severity="error"
        >
          <strong className={alertStyles.category}><UiText text={PRODUCT_ADMISSION_TITLES[item.category] ?? item.category} /></strong>
          <span className={alertStyles.message}><UiText text={item.message} /></span>
          {item.field ? <code>{item.field}</code> : null}
          {item.resets_at && <span className={alertStyles.message}>
            <UiText text="Daily allowance resets at:" /> <AccountTime value={item.resets_at} />
          </span>}
          {item.check_library && <span className={alertStyles.message}><UiText text={UNCERTAIN_REPORT} /></span>}
          <RequestReference id={item.request_id} />
        </Alert>
      ))}
    </div>
  );
}

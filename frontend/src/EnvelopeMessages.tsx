import Alert from "./components/ui/alert";

import type { ApiError, ApiWarning } from "./types";
import alertStyles from "./styles/shared/alert.module.css";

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
          <strong className={alertStyles.category}>{item.category}</strong>
          <span className={alertStyles.message}>{item.message}</span>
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
          <strong className={alertStyles.category}>{item.category}</strong>
          <span className={alertStyles.message}>{item.message}</span>
          {item.field ? <code>{item.field}</code> : null}
        </Alert>
      ))}
    </div>
  );
}

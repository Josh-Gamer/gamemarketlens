import type { ApiError, ApiWarning } from "./types";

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
    <div aria-label={label} aria-live="polite" className="message-stack" role={errors.length ? "alert" : "status"}>
      {warnings.map((item, index) => (
        <div className="message warning" key={`${item.category}:${index}`}>
          <strong>{item.category}</strong><span>{item.message}</span>
        </div>
      ))}
      {errors.map((item, index) => (
        <div className={`message error category-${item.category}`} key={`${item.category}:${item.field}:${index}`}>
          <strong>{item.category}</strong><span>{item.message}</span>
          {item.field ? <code>{item.field}</code> : null}
        </div>
      ))}
    </div>
  );
}

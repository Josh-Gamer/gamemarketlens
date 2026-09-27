import { useId, type InputHTMLAttributes, type ReactNode } from "react";
import { cn } from "./utils";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: ReactNode; helperText?: ReactNode; fullWidth?: boolean; error?: boolean };
export function TextField({ id, label, helperText, fullWidth: _fullWidth, error, className, ...props }: Props) {
  const generated = useId();
  const fieldId = id ?? generated;
  return <div className={cn("gml-field", className)}>
    <label htmlFor={fieldId}>{label}</label>
    <input {...props} id={fieldId} aria-invalid={error || props["aria-invalid"]}
      aria-describedby={[props["aria-describedby"], helperText ? fieldId + "-help" : null].filter(Boolean).join(" ") || undefined} />
    {helperText && <p id={fieldId + "-help"} className="gml-field-help">{helperText}</p>}
  </div>;
}
export default TextField;

import type { HTMLAttributes, ReactNode } from "react";
import { AlertCircle, CircleCheck, Info, TriangleAlert } from "lucide-react";
import { cn } from "./utils";

type Severity = "error" | "warning" | "info" | "success";
export default function Alert({ severity = "info", className, children, role = "status", ...props }: HTMLAttributes<HTMLDivElement> & { severity?: Severity; children: ReactNode }) {
  const Icon = { error: AlertCircle, warning: TriangleAlert, info: Info, success: CircleCheck }[severity];
  return <div {...props} role={role} className={cn("gml-notice", "gml-notice-" + severity, className)}>
    <Icon size={19} aria-hidden="true" /><div>{children}</div>
  </div>;
}

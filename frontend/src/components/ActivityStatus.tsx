import type { ReactNode, Ref } from "react";
import { Info, LoaderCircle } from "lucide-react";
import styles from "./ActivityStatus.module.css";

/** Decorative only: the surrounding status owns the accessible announcement. */
export function ActivityIndicator() {
  return <LoaderCircle className={styles.indicator} size={20} aria-hidden="true" />;
}

export function ActivityStatus({ children, busy = true, compact = false, id, tabIndex, ref }: {
  children: ReactNode; busy?: boolean; compact?: boolean; id?: string; tabIndex?: -1; ref?: Ref<HTMLDivElement>;
}) {
  return <div ref={ref} id={id} tabIndex={tabIndex} role="status" aria-live="polite" aria-atomic="true" aria-busy={busy}
    className={compact ? styles.compact : styles.card}>
    {busy ? <ActivityIndicator /> : <Info className={styles.info} size={20} aria-hidden="true" />}
    <div className={styles.content}>{children}</div>
  </div>;
}

import styles from "../styles/shared/chip.module.css";

export type StatusChipTone = "success" | "warning" | "error" | "info" | "neutral";

export function StatusChip({
  label,
  tone = "neutral"
}: {
  label: string;
  tone?: StatusChipTone;
}) {
  return (
    <span className={["gml-status-chip", styles.chip, styles[tone]].join(" ")}>{label}</span>
  );
}

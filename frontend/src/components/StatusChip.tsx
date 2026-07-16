import Chip from "@mui/material/Chip";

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
    <Chip className={[styles.chip, styles[tone]].join(" ")} label={label} />
  );
}

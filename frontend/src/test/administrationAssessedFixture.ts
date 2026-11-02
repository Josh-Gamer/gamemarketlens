/** Synthetic accounting metadata only. */
import type { AdmissionState } from "../administrationAdmissionWire";
import { adminAdmission } from "./administrationFixtures";

export function assessedAdmission(amount = 8_000_000): AdmissionState {
  const value = structuredClone(adminAdmission);
  value.budget_accounting_version = "separate-assessed-v1";
  value.owner_budget!.assessed_units = amount;
  value.platform_budget!.assessed_units = amount;
  value.daily.assessed_units = amount;
  value.daily.usage = {
    owner_user_id: value.owner_user_id, window: value.daily.window,
    successful_reports: 0, reserved_reports: 0, paid_attempts: 1, reserved_attempts: 0,
    spent_units: 0, held_units: 0, ...(amount ? { assessed_units: amount } : {})
  };
  return value;
}

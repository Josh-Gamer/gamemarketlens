import type { AllowanceValues } from "./administrationAllowanceWire";
import { AdministrationFacts as Facts, AdministrationMoney as Money } from "./AdministrationValues";
export function AllowanceNumbers({ value, feeLabel = "Fee risk limit" }: {
  value: AllowanceValues; feeLabel?: "Fee risk limit" | "Fees used or reserved" | "Remaining fee risk allowance";
}) {
  return <Facts rows={[
    ["Complete reports", value.successful_reports], ["Dispatched product requests", value.paid_attempts],
    [feeLabel, <Money value={value.risk_units} />]
  ]} />;
}

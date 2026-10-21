import { SavedReportCapacity } from "../SavedReportCapacity";
import { ResearchProductRecovery } from "../ResearchProductRecovery";

export default function CapacityEntry({ active = true, showCapacity = true, ...props }: {
  active?: boolean; showCapacity?: boolean; managing?: boolean; onManage: () => void;
}) {
  return <>{showCapacity && <SavedReportCapacity {...props} />}<ResearchProductRecovery active={active} /></>;
}

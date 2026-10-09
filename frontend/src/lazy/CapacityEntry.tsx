import { SavedReportCapacity } from "../SavedReportCapacity";
import { ResearchProductRecovery } from "../ResearchProductRecovery";

export default function CapacityEntry({ active = true, ...props }: {
  active?: boolean; managing?: boolean; onManage: () => void;
}) {
  return <><SavedReportCapacity {...props} /><ResearchProductRecovery active={active} /></>;
}

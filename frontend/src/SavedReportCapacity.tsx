import Button from "./components/ui/button";
import { useReportWorkflow } from "./reportWorkflow";

export function SavedReportCapacity({ onManage }: { onManage: () => void }) {
  const workflow = useReportWorkflow();
  if (workflow.kind !== "protected") return null;
  const capacity = workflow.capacityStore.snapshot();
  const message = capacity.status === "ready"
    ? `Saved reports: ${capacity.count}/5.${capacity.count === 4 ? " You have space for one more report."
      : capacity.count === 5 ? " Delete a saved report before creating a new one." : ""}`
    : capacity.status === "loading" || capacity.status === "idle"
      ? "Checking saved report capacity…"
      : "Saved report capacity could not be confirmed. Refresh before creating a report.";
  return (
    <section aria-label="Saved report capacity" className="gml-capacity-strip">
      <p role="status" aria-live="polite">{message}</p>
      <div className="gml-action-row"><Button type="button" disabled={!workflow.current() || capacity.status === "loading"}
        onClick={() => workflow.refreshCapacity()}>Refresh saved reports</Button>
      <Button type="button" disabled={!workflow.current()} onClick={onManage}>Manage saved reports</Button></div>
    </section>
  );
}

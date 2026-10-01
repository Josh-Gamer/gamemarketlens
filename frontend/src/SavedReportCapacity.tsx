import Button from "./components/ui/button";
import { useReportWorkflow } from "./reportWorkflow";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

export function SavedReportCapacity({ onManage, managing = false }: { onManage: () => void; managing?: boolean }) {
  const workflow = useReportWorkflow();
  if (workflow.kind !== "protected") return null;
  const capacity = workflow.capacityStore.snapshot();
  const message = capacity.status === "loading" || capacity.status === "idle"
    ? "Checking saved report capacity…"
    : "Saved report capacity could not be confirmed. Refresh before creating a report.";
  return (
    <UiElement as={"section"} textProps={["aria-label"]} aria-label="Saved report capacity" className="gml-capacity-strip">
      <p role="status" aria-live="polite">{capacity.status === "ready" && capacity.count !== null ? <>
        <UiText text={"Saved reports: {count}/5."} values={{ count: capacity.count }} />
        {capacity.count === 4 && <UiText text={" You have space for one more report."} />}
        {capacity.count === 5 && <UiText text={" Delete a saved report before creating a new one."} />}
      </> : <UiText text={message} />}</p>
      <div className="gml-action-row"><Button type="button" disabled={!workflow.current() || capacity.status === "loading"}
        onClick={() => workflow.refreshCapacity()}><UiText text={"Refresh saved reports"} /></Button>
      <Button type="button" disabled={!workflow.current()} aria-pressed={managing} onClick={onManage}><UiText text={managing ? "Done managing" : "Manage saved reports"} /></Button></div>
    </UiElement>
  );
}

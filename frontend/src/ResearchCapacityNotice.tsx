import { useReportWorkflow } from "./reportWorkflow";
import { UiText } from "./i18n/InterfaceLanguage";

/** Presentation follows the current server capacity result, never an email list. */
export function ResearchCapacityNotice({ limitedEvidence = false, retention = false }: {
  limitedEvidence?: boolean; retention?: boolean;
}) {
  const workflow = useReportWorkflow();
  const capacity = workflow.capacityStore.snapshot();
  const confirmed = workflow.kind !== "protected" || (workflow.current() && capacity.status === "ready");
  const exempt = workflow.kind === "protected" && confirmed && capacity.limit === null;
  return <>
    <p><UiText text={confirmed && !exempt
      ? limitedEvidence
        ? "A fresh run uses admitted source and model allowances and can occupy one of your five saved slots. One substantive stream can support a limited report."
        : "A fresh run uses admitted source and model allowances and can occupy one of your five saved slots."
      : limitedEvidence
        ? "A fresh run uses admitted source and model allowances. One substantive stream can support a limited report."
        : "A fresh run uses admitted source and model allowances."} /></p>
    {!confirmed ? <p className="gml-preparation-retention"><UiText text="Saved report capacity has not been confirmed for this account." /></p>
      : exempt ? <p className="gml-preparation-retention"><UiText text="This account has no report storage limit. Reports are kept until you delete them. Source and service limits still apply." /></p>
        : retention ? <p className="gml-preparation-retention"><UiText text="Save up to five reports per account, kept until you delete them." /></p> : null}
  </>;
}

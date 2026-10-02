import type { ReactNode } from "react";
import { Check, FileText, ShieldCheck } from "lucide-react";
import { JOINT_STREAMS, type JointIdentity } from "../jointReport";
import { selectionSource, selectionId } from "../jointSelection";
import { sourceNames } from "../presentation/sourceNames";
import { sourceFailureLabel } from "../presentation/sourceFailure";
import { PreparedGameVisual } from "./PreparedGameVisual";
import "../styles/research-preparation.css";
import { UiText } from "../i18n/InterfaceLanguage";

export function ResearchPreparation({ identity, pending, children, sourceControls }: {
  identity: JointIdentity; pending: boolean; children: ReactNode; sourceControls?: ReactNode;
}) {
  return <div className="gml-preparation">
    <header className="gml-preparation-header"><PreparedGameVisual key={JSON.stringify([identity.selection, identity.verified_at])} identity={identity} />
      <div><p className="gml-kicker"><UiText text={"02 / Prepare your research"} /></p><h3 id={identity.private_access || identity.trial_ends_at ? "trial-preparation-heading" : undefined} tabIndex={-1}>{identity.selection.selected_title}</h3>
        <p className="gml-preparation-verified"><ShieldCheck size={16} aria-hidden="true" /><UiText text={identity.private_access || identity.trial_ends_at ? " Game identity verified" : " Previously verified identity"} /></p>
        <p><UiText text={"Review the scope before starting. Sources are requested here; the server checks each permission and allowance at execution."} /></p>
        {identity.edition_base && <p className="gml-status-banner"><UiText text={"Selected edition: {edition}. Verified base game: {base}. Shared evidence is labelled by game; a base-game price is not this edition’s price."} values={{ edition: identity.selection.selected_title, base: identity.edition_base.title }} /></p>}
        {identity.steam_edition && <p><UiText text={"Verified Steam edition: {title}. Store information, player reviews and prices will describe this edition; available media reviews will describe the selected game."} values={{ title: identity.steam_edition.title }} /></p>}
        <details><summary><UiText text={"Identity verification details"} /></summary><dl><dt>{selectionSource(identity.selection)} ID</dt><dd>{selectionId(identity.selection)}</dd><dt><UiText text={"Verified"} /></dt><dd>{identity.verified_at}</dd><dt><UiText text={"Identity verification valid until"} /></dt><dd>{identity.expires_at}</dd></dl><p>{identity.fresh_source_requests > 0 ? <UiText text={"The selected game was freshly verified. No report has been generated."} /> : <UiText text={"This lookup made no fresh source request and generated no report."} />}</p></details>
      </div></header>
    <div className="gml-preparation-scope"><div><h4><UiText text={"Requested evidence"} /></h4><p><UiText text={"Five provider groups, six evidence streams. Missing sources stay explicit in the report."} /></p></div>
      <ul>{JOINT_STREAMS.map(stream => {
        const exclusion = identity.binding_exclusions?.find(e => e.stream === stream);
        return <li key={stream}><span><UiText text={sourceNames[stream]} /></span><span>{exclusion ? <UiText text={sourceFailureLabel(exclusion.reason)} /> : identity.bound_streams ? <UiText text={identity.bound_streams.includes(stream) ? "Identity matched" : "No verified binding"} /> : identity.requested_streams.includes(stream) ? <><Check size={14} aria-hidden="true" /><UiText text={" Requested"} /></> : <UiText text={"Not requested"} />}</span></li>;
      })}</ul>
    </div>
    {sourceControls}
    <div className="gml-preparation-run"><div><p className="gml-preparation-output"><FileText size={18} aria-hidden="true" /><UiText text={" One report. Fourteen sections."} /></p><p><UiText text={"A fresh run uses admitted source and model allowances and can occupy one of your five saved slots. One substantive stream can support a limited report."} /></p>{identity.private_access && <p className="gml-preparation-retention"><UiText text={"Save up to five reports per account, kept until you delete them."} /></p>}</div><div className="gml-preparation-action">{children}</div></div>
    {pending && <div className="gml-research-progress" role="status"><span aria-hidden="true" /><div><strong><UiText text={"Research is in progress."} /></strong><p><UiText text={"Collecting bounded evidence and preparing one joint report. A saved result will be confirmed separately. Leaving this view stops waiting; it does not undo dispatched work or its cost."} /></p></div></div>}
  </div>;
}

import type { ReactNode } from "react";
import { Check, FileText, ShieldCheck } from "lucide-react";
import { JOINT_STREAMS, type JointIdentity } from "../jointReport";
import { sourceNames } from "../presentation/sourceNames";
import { dateLabel } from "../presentation/format";
import { GameVisual } from "./GameVisual";
import "../styles/research-preparation.css";

export function ResearchPreparation({ identity, pending, children }: { identity: JointIdentity; pending: boolean; children: ReactNode }) {
  return <div className="gml-preparation">
    <header className="gml-preparation-header"><GameVisual title={identity.selection.selected_title} compact />
      <div><p className="gml-kicker">02 / Prepare your research</p><h3>{identity.selection.selected_title}</h3>
        <p className="gml-preparation-verified"><ShieldCheck size={16} aria-hidden="true" /> Previously verified identity</p>
        <p>Review the scope before starting. Sources are requested here; the server checks each permission and allowance at execution.</p>
        <details><summary>Identity verification details</summary><dl><dt>IGDB ID</dt><dd>{identity.selection.igdb_id}</dd><dt>Verified</dt><dd>{identity.verified_at}</dd><dt>Expires</dt><dd>{identity.expires_at}</dd></dl><p>This lookup made no fresh source request and generated no report.</p></details>
      </div></header>
    <div className="gml-preparation-scope"><div><h4>Requested evidence</h4><p>Five provider groups, six evidence streams. Missing sources stay explicit in the report.</p></div>
      <ul>{JOINT_STREAMS.map(stream => <li key={stream}><span>{sourceNames[stream]}</span><span>{identity.requested_streams.includes(stream) ? <><Check size={14} aria-hidden="true" /> Requested</> : "Not requested"}</span></li>)}</ul>
    </div>
    <div className="gml-preparation-run"><div><p className="gml-preparation-output"><FileText size={18} aria-hidden="true" /> One report. Fourteen sections.</p><p>A fresh run uses admitted source and model allowances and can occupy one of your five saved slots. One substantive stream can support a limited report.</p><p className="gml-preparation-expiry">Identity valid through {dateLabel(identity.expires_at)}.</p></div><div className="gml-preparation-action">{children}</div></div>
    {pending && <div className="gml-research-progress" role="status"><span aria-hidden="true" /><div><strong>Research is in progress.</strong><p>Collecting bounded evidence and preparing one joint report. A saved result will be confirmed separately. Leaving this view stops waiting; it does not undo dispatched work or its cost.</p></div></div>}
  </div>;
}

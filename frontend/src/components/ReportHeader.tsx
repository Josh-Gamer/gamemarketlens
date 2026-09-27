import { CalendarDays, FileText, Layers3 } from "lucide-react";
import type { ReactNode } from "react";
import type { JointReportExport } from "../jointReport";
import { dateLabel } from "../presentation/format";
import { PrivateGameVisual } from "./PrivateGameVisual";
import "../styles/report-reader.css";

export function ReportHeader({ value, saved, headingId, children, reportId, enabled }: {
  value: JointReportExport; saved: boolean; headingId: string; children: ReactNode; reportId?: string; enabled: boolean;
}) {
  const r = value.report;
  return <header className="gml-report-header">
    <PrivateGameVisual title={r.research_object.title} reportId={reportId} enabled={enabled} />
    <div className="gml-report-identity"><p className="gml-kicker">{saved ? "Saved research · Read-only" : "Game research"}</p>
      <h2 id={headingId} tabIndex={-1}>{r.research_object.title}</h2>
      <div className="gml-report-meta"><span><CalendarDays size={15} aria-hidden="true" /> {dateLabel(r.generated_at)}</span><span><FileText size={15} aria-hidden="true" /> 14 sections</span><span><Layers3 size={15} aria-hidden="true" /> {value.coverage} coverage</span></div>
      <p className="gml-report-provenance">{r.provider_metadata.provider === "mock" ? "Synthetic demonstration — invented sources and model response." : "Evidence-backed report from the admitted sources."}</p>
      {children}
    </div>
  </header>;
}

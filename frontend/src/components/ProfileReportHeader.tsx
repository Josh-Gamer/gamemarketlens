import { CalendarDays, Files, FileText } from "lucide-react";
import type { ReactNode } from "react";
import type { AutomaticResearchReportExport } from "../automaticResearchReport";
import { dateLabel } from "../presentation/format";
import { GameVisual } from "./GameVisual";
import "../styles/report-reader.css";

export function ProfileReportHeader({ report, eyebrow, label, headingId, children }: {
  report: AutomaticResearchReportExport; eyebrow: string; label: string;
  headingId: string; children: ReactNode;
}) {
  return <header className="gml-report-header">
    <GameVisual title={report.research_object.title} />
    <div className="gml-report-identity">
      <p className="gml-kicker">{eyebrow}</p>
      <h2 id={headingId} tabIndex={-1}>{label}</h2>
      <div className="gml-report-meta">
        <span><CalendarDays size={15} aria-hidden="true" /><time dateTime={report.generated_at}>{dateLabel(report.generated_at)}</time></span>
        <span><FileText size={15} aria-hidden="true" />{report.sections.length} sections</span>
        <span><Files size={15} aria-hidden="true" />{report.source_records.length} narrative sources</span>
      </div>
      <p className="gml-report-provenance">{report.provider_metadata.provider === "mock"
        ? "Synthetic demonstration — invented evidence and model response."
        : "An attributed research record. Source scope and limitations remain part of the report."}</p>
      {children}
      <p className="gml-report-download-note">Original downloads preserve the research record. PDF editions currently support saved joint reports.</p>
    </div>
  </header>;
}

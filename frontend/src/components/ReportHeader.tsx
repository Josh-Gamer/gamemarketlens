import { CalendarDays, FileText, Layers3 } from "lucide-react";
import { useCallback, type ReactNode } from "react";
import { useReportWorkflow } from "../reportWorkflow";
import type { JointReportExport } from "../jointReport";
import { dateLabel } from "../presentation/format";
import { ReportArtwork } from "./ReportArtwork";
import "../styles/report-reader.css";
import { UiText, useUiCopy } from "../i18n/InterfaceLanguage";

export function ReportHeader({ value, saved, headingId, children, reportId, enabled, sectionCount, onSavedArtworkRead }: {
  value: JointReportExport; saved: boolean; headingId: string; children: ReactNode; reportId?: string; enabled: boolean; sectionCount?: number;
  onSavedArtworkRead?: (ready: boolean, revision: number) => void;
}) {
  const t = useUiCopy(), workflow = useReportWorkflow();
  const takeRecoveredArtwork = useCallback(() => reportId !== undefined &&
    workflow.products.takeRecoveredArtwork(reportId), [reportId, workflow.products]);
  const r = value.report;
  return <header className="gml-report-header">
    <ReportArtwork key={`${reportId}:${r.generated_at}`} title={r.research_object.title} reportId={reportId} enabled={enabled} initial={!saved}
      takeRecoveredArtwork={takeRecoveredArtwork} version={r.generated_at} onSavedReadState={onSavedArtworkRead} />
    <div className="gml-report-identity"><p className="gml-kicker">{saved ? <UiText text={"Saved research · Read-only"} /> : <UiText text={"Game research"} />}</p>
      <h2 id={headingId} tabIndex={-1}>{r.research_object.title}</h2>
      <div className="gml-report-meta"><span><CalendarDays size={15} aria-hidden="true" /> {dateLabel(r.generated_at)}</span><span><FileText size={15} aria-hidden="true" /><UiText text="{count} sections" values={{ count: sectionCount ?? r.sections.length }} /></span><span><Layers3 size={15} aria-hidden="true" /> <UiText text="{coverage} coverage" values={{ coverage: t(value.coverage) }} /></span></div>
      <p className="gml-report-provenance">{r.provider_metadata.provider === "mock" ? <UiText text={"Synthetic demonstration — invented sources and model response."} /> : <UiText text={"Evidence-backed report from the admitted sources."} />}</p>
      {value.descriptor.scope.edition_base && <p className="gml-status-banner"><UiText text={"Selected edition: {edition}. Verified base game: {base}. Shared evidence is labelled by game; a base-game price is not this edition’s price."} values={{ edition: r.research_object.title, base: value.descriptor.scope.edition_base.title }} /></p>}
      {children}
    </div>
  </header>;
}

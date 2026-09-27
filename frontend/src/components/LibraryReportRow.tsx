import { ArrowUpRight, GitBranch } from "lucide-react";
import type { ReportSummaryPresentation } from "../reportWorkflow";
import { AUTOMATIC_REPORT_FAMILY_LABELS } from "../automaticReportHistory";
import { dateLabel } from "../presentation/format";
import { GameVisual } from "./GameVisual";
import Button from "./ui/button";
import "../styles/library.css";

export function LibraryReportRow({ report, selected, disabled, onOpen, registerOpener }: {
  report: ReportSummaryPresentation; selected: boolean; disabled: boolean;
  onOpen: (report: ReportSummaryPresentation, opener: HTMLButtonElement) => void;
  registerOpener: (element: HTMLButtonElement | null) => void;
}) {
  return <article className="gml-library-row" data-selected={selected || undefined}>
    <GameVisual title={report.title} compact />
    <div className="gml-library-row-copy">
      <p className="gml-kicker">{report.family === "joint_game_evidence" ? "Joint game evidence · 14 sections" : AUTOMATIC_REPORT_FAMILY_LABELS[report.family]}</p>
      <h3>{report.title}</h3>
      <div className="gml-library-row-meta"><time dateTime={report.savedAt}>Saved {dateLabel(report.savedAt)}</time><span><GitBranch size={14} aria-hidden="true" />{report.parentId ? "Child report · Generation " + report.generation : "Original report"}</span>{selected && <span>Opened</span>}</div>
      <details><summary>Dates &amp; report lineage</summary><dl>
        <dt>Saved</dt><dd><time dateTime={report.savedAt}>{report.savedAt.replace("T", " ").replace("Z", " UTC")}</time></dd><dt>Generated</dt><dd><time dateTime={report.generatedAt}>{report.generatedAt.replace("T", " ").replace("Z", " UTC")}</time></dd>
        <dt>Report ID</dt><dd>{report.id}</dd><dt>Root report</dt><dd>{report.rootId}</dd>
        {report.parentId && <><dt>Parent report</dt><dd>{report.parentId}</dd></>}<dt>Generation</dt><dd>{report.generation}</dd>
      </dl></details>
    </div>
    <Button ref={registerOpener} aria-current={selected ? "true" : undefined} aria-label={"Open saved report: " + report.title} disabled={disabled} onClick={event => onOpen(report, event.currentTarget)}>Open report <ArrowUpRight aria-hidden="true" /></Button>
  </article>;
}

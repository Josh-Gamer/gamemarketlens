import { ArrowUpRight, GitBranch } from "lucide-react";
import type { ReportSummaryPresentation } from "../reportWorkflow";
import { AUTOMATIC_REPORT_FAMILY_LABELS } from "../automaticReportHistory";
import { dateLabel } from "../presentation/format";
import { GameVisual } from "./GameVisual";
import Button from "./ui/button";
import "../styles/library.css";
import { useUiCopy, UiText } from "../i18n/InterfaceLanguage";

export function LibraryReportRow({ report, selected, disabled, onOpen, registerOpener }: {
  report: ReportSummaryPresentation; selected: boolean; disabled: boolean;
  onOpen: (report: ReportSummaryPresentation, opener: HTMLButtonElement) => void;
  registerOpener: (element: HTMLButtonElement | null) => void;
}) {
  const t = useUiCopy();
  return <article className="gml-library-row" data-selected={selected || undefined}>
    <GameVisual title={report.title} compact />
    <div className="gml-library-row-copy">
      <p className="gml-kicker">{report.family === "joint_game_evidence" ? <UiText text={"Joint game evidence · 14 sections"} /> : <UiText text={AUTOMATIC_REPORT_FAMILY_LABELS[report.family]} />}</p>
      <h3>{report.title}</h3>
      <div className="gml-library-row-meta"><time dateTime={report.savedAt}><UiText text={"Saved "} />{dateLabel(report.savedAt)}</time><span><GitBranch size={14} aria-hidden="true" />{report.parentId ? <UiText text={"Child report · Generation {generation}"} values={{ generation: report.generation }} /> : <UiText text={"Original report"} />}</span>{selected && <span><UiText text={"Opened"} /></span>}</div>
      <details><summary><UiText text={"Dates & report lineage"} /></summary><dl>
        <dt><UiText text={"Saved"} /></dt><dd><time dateTime={report.savedAt}>{report.savedAt.replace("T", " ").replace("Z", " UTC")}</time></dd><dt><UiText text={"Generated"} /></dt><dd><time dateTime={report.generatedAt}>{report.generatedAt.replace("T", " ").replace("Z", " UTC")}</time></dd>
        <dt><UiText text={"Report ID"} /></dt><dd>{report.id}</dd><dt><UiText text={"Root report"} /></dt><dd>{report.rootId}</dd>
        {report.parentId && <><dt><UiText text={"Parent report"} /></dt><dd>{report.parentId}</dd></>}<dt><UiText text={"Generation"} /></dt><dd>{report.generation}</dd>
      </dl></details>
    </div>
    <Button ref={registerOpener} aria-current={selected ? "true" : undefined} aria-label={t("Open saved report: {value1}", { value1: report.title })} disabled={disabled} onClick={event => onOpen(report, event.currentTarget)}><UiText text={"Open report "} /><ArrowUpRight aria-hidden="true" /></Button>
  </article>;
}

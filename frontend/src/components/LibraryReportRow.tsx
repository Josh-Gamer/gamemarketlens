import { ArrowUpRight, GitBranch } from "lucide-react";
import type { ReportSummaryPresentation } from "../reportWorkflow";
import { AUTOMATIC_REPORT_FAMILY_LABELS } from "../automaticReportHistory";
import { libraryTimeLabel } from "../presentation/format";
import { PrivateGameVisual } from "./PrivateGameVisual";
import Button from "./ui/button";
import "../styles/library.css";
import { useInterfaceLanguage, useUiCopy, UiText } from "../i18n/InterfaceLanguage";

export function LibraryReportRow({ report, selected, disabled, onOpen, onDelete, registerOpener, visualsActive = true, hideThumbnail = false, imageReadRevision = 0 }: {
  report: ReportSummaryPresentation; selected: boolean; disabled: boolean; visualsActive?: boolean; hideThumbnail?: boolean; imageReadRevision?: number;
  onOpen: (report: ReportSummaryPresentation, opener: HTMLButtonElement) => void;
  registerOpener: (element: HTMLButtonElement | null) => void;
  onDelete?: (report: ReportSummaryPresentation, opener: HTMLButtonElement) => void;
}) {
  const t = useUiCopy();
  const { language } = useInterfaceLanguage();
  return <article className="gml-library-row" data-selected={selected || undefined} data-text-only={hideThumbnail || undefined}>
    {!hideThumbnail && <PrivateGameVisual title={report.title} reportId={report.family === "joint_game_evidence" ? report.id : undefined}
      enabled={visualsActive} version={report.generatedAt} readRevision={imageReadRevision} compact />}
    <div className="gml-library-row-copy">
      <p className="gml-kicker">{report.family === "joint_game_evidence" ? <UiText text={"Joint game evidence"} /> : <UiText text={AUTOMATIC_REPORT_FAMILY_LABELS[report.family]} />}</p>
      <h3>{report.title}</h3>
      <div className="gml-library-row-meta"><time dateTime={report.savedAt} title={report.savedAt}><UiText text={"Saved "} />{libraryTimeLabel(report.savedAt, language)}</time><span><GitBranch size={14} aria-hidden="true" />{report.parentId ? <UiText text={"Child report · Generation {generation}"} values={{ generation: report.generation }} /> : <UiText text={"Original report"} />}</span>{selected && <span><UiText text={"Opened"} /></span>}</div>
      <details><summary><UiText text={"Dates & report lineage"} /></summary><dl>
        <dt><UiText text={"Saved"} /></dt><dd><time dateTime={report.savedAt} title={report.savedAt}>{libraryTimeLabel(report.savedAt, language, true)}</time></dd><dt><UiText text={"Generated"} /></dt><dd><time dateTime={report.generatedAt} title={report.generatedAt}>{libraryTimeLabel(report.generatedAt, language, true)}</time></dd>
        <dt><UiText text={"Report ID"} /></dt><dd>{report.id}</dd><dt><UiText text={"Root report"} /></dt><dd>{report.rootId}</dd>
        {report.parentId && <><dt><UiText text={"Parent report"} /></dt><dd>{report.parentId}</dd></>}<dt><UiText text={"Generation"} /></dt><dd>{report.generation}</dd>
      </dl></details>
    </div>
    <div className="gml-library-row-actions">
      <Button ref={registerOpener} aria-current={selected ? "true" : undefined}
        aria-label={t("Open saved report: {value1}", { value1: report.title })} disabled={disabled}
        onClick={event => onOpen(report, event.currentTarget)}><UiText text={"Open report "} /><ArrowUpRight aria-hidden="true" /></Button>
      {onDelete && <Button color="error" variant="outlined" disabled={disabled}
        aria-label={t("Delete saved report: {title}", { title: report.title })}
        onClick={event => onDelete(report, event.currentTarget)}><UiText text={"Delete saved report"} /></Button>}
    </div>
  </article>;
}

import type { JointReportExport, JointSection } from "../jointReport";
import type { StrategyPresentation } from "../strategyWire";
import type { ReportLanguage } from "../reportLanguage";
import { UiText } from "../i18n/InterfaceLanguage";
import { strategyText } from "../StrategyReader";
import { chapterScopeNotes, sectionNotes, sectionStatus } from "./sectionNotes";
import styles from "../JointReportResult.module.css";

export type ReaderSection = JointSection |
  { section_id: "commercial_context"; title: string } |
  { section_id: "audience_context"; title: string };

// Only leaf chapters without additional readers are eligible. New chapter kinds
// remain independent until their retained content has been considered explicitly.
const leaves = new Set(["product_positioning", "strengths",
  "weaknesses_and_player_pain_points", "player_feedback_themes", "opportunities_and_risks"]);
export function coverageGroups(value: JointReportExport, sections: ReaderSection[],
  analysis: StrategyPresentation | null | undefined, confirmed: boolean) {
  const groups = new Map<string, JointSection[]>();
  if (!confirmed) return groups;
  const retained = new Set([
    ...(analysis?.findings.map(row => row.finding.section) ?? []),
    ...(analysis?.figures.map(row => row.section) ?? []),
  ]);
  let run: JointSection[] = [];
  const flush = () => {
    if (run.length > 1) for (const section of run) groups.set(section.section_id, run);
    run = [];
  };
  for (const section of sections) {
    const eligible = "status" in section && leaves.has(section.section_id) &&
      section.status !== "available" && !!section.limitation && !section.summary &&
      !section.claim_ids.length && !section.fact_ids.length && !section.source_ids.length &&
      !retained.has(section.section_id) && !chapterScopeNotes(value, section).length &&
      !sectionNotes(value, section).length;
    if (!eligible) { flush(); continue; }
    if (run.length && (run[0].status !== section.status || run[0].limitation !== section.limitation)) flush();
    run.push(section);
  }
  flush();
  return groups;
}

export function CoverageGroup({ sections, start, prefix, language, title }: {
  sections: JointSection[]; start: number; prefix: string; language: ReportLanguage;
  title: (original: string) => string;
}) {
  const id = prefix + "-coverage-" + sections[0].section_id;
  return <section className={styles.section} aria-labelledby={id} data-coverage-group>
    <h3 id={id}>{strategyText(language, "Topics without report findings",
      "尚无报告结论的主题", "尚無報告結論的主題")}</h3>
    <p id={id + "-reason"} className="gml-report-note">
      <UiText text={sectionStatus(sections[0])} />{" · "}{sections[0].limitation}
    </p>
    <ol className={styles.coverageTopics}>
      {sections.map((section, index) => <li key={section.section_id}>
        <section id={prefix + "-" + section.section_id} tabIndex={-1}
          aria-label={title(section.title)} aria-describedby={id + "-reason"}>
          <span aria-hidden="true">{String(start + index + 1).padStart(2, "0")}</span>
          <h4>{title(section.title)}</h4>
        </section>
      </li>)}
    </ol>
  </section>;
}
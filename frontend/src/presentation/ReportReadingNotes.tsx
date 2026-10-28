/** Reader impact derived only from the validated saved projection; never a success counter. */
import type { JointReportExport } from "../jointReport";
import { missingReaderTranslations, type ReportLanguage } from "../reportLanguage";
import type { StrategyPresentation } from "../strategyWire";
import { formatUi } from "../i18n/InterfaceLanguage";
import { exclusionReadingNotes } from "./analysisExclusionNotes";

type Note = { summary: string; explanation: string; sections: string[] };
const text = (language: ReportLanguage, en: string, cn: string, tw: string) =>
  language === "en" ? en : language === "zh-CN" ? cn : tw;
export function analysisReadingNotes(value: StrategyPresentation | null | undefined, language: ReportLanguage): Note[] {
  if (value?.version === "strategy-reader-v4") return exclusionReadingNotes(value.exclusions, language);
  if (!value || !value.excluded_findings && !(value.version === "strategy-reader-v3" && value.partial)) return [];
  // Historical projections do not expose per-unit metadata.
  const n = value.excluded_findings;
  return [{ summary: n ? text(language,
    `${n} analysis ${n === 1 ? "finding was" : "findings were"} not included.`,
    `${n} 条分析未收录。`, `${n} 條分析未收錄。`) : text(language,
    "Some analysis notes were not included.", "部分分析说明未收录。", "部分分析說明未收錄。"),
  explanation: n ? text(language,
    "These findings were left out of the saved reading version. This record does not give their chapters or individual reasons. The remaining analysis and its evidence are available.",
    "这些分析未纳入已保存的阅读版本。该记录未提供对应章节和逐条原因；其余分析及证据仍可阅读。",
    "這些分析未納入已儲存的閱讀版本。該記錄未提供對應章節和逐條原因；其餘分析及證據仍可閱讀。") : text(language,
    "This saved version does not include every proposed analysis note. Its record does not identify which notes were omitted. Available findings and evidence are retained below.",
    "此版本未收录全部拟议分析说明，保存记录未指明具体条目。可用分析和证据仍保留在下文。",
    "此版本未收錄全部擬議分析說明，儲存記錄未指明具體條目。可用分析和證據仍保留在下文。"), sections: [] }];
}
export function translationReadingNotes(value: JointReportExport, language: ReportLanguage): Note[] {
  const missing = missingReaderTranslations(value), facts = value.report.structured_facts;
  const groups = new Map<string, typeof missing>();
  for (const unit of missing) {
    const fact = facts.find(row => row.fact_id === unit.unitId);
    const reason = !unit.modelEligible ? "permission" : value.presentation?.version === "joint-report-translation-v3" ? "unavailable" : "older";
    const kind = fact && ["player_text", "critic_entry"].includes(fact.kind) ? "review" : "passage";
    const key = reason + ":" + kind;
    groups.set(key, [...(groups.get(key) ?? []), unit]);
  }
  return [...groups].map(([key, units]) => {
    const [reason, kind] = key.split(":"), n = units.length, ids = new Set(units.map(row => row.unitId));
    const chapters = value.report.sections.filter(section => section.fact_ids.some(id => ids.has(id)) ||
      value.report.report_claims.some(claim => claim.section_id === section.section_id && ids.has(claim.claim_id)) ||
      section.section_id === "professional_critic_evaluation" && facts.some(f => ids.has(f.fact_id) && f.kind === "critic_entry"));
    return { summary: kind === "review" ? text(language,
      `${n} review ${n === 1 ? "excerpt remains" : "excerpts remain"} in the original language.`, `${n} 段评论保留原文。`, `${n} 段評論保留原文。`) : text(language,
      `${n} ${n === 1 ? "passage remains" : "passages remain"} in the original language.`, `${n} 段文字保留原文。`, `${n} 段文字保留原文。`),
    sections: chapters.map(section => formatUi(section.title, language)),
    explanation: reason === "permission" ? text(language,
      "These sources do not permit model translation. Their original wording is retained.",
      "这些来源不允许模型翻译，因此保留原文。", "這些來源不允許模型翻譯，因此保留原文。") : reason === "older" ? text(language,
      "This older saved language version does not include translations for these passages. Their original wording is retained.",
      "此旧版语言记录没有包含这些段落的译文，因此保留原文。", "此舊版語言記錄沒有包含這些段落的譯文，因此保留原文。") : text(language,
      "No checked translation was retained for these passages. To avoid changing their meaning, the original wording is shown. The saved record does not distinguish an omitted translation from one rejected during checking.",
      "这些段落没有可用的已核对译文。为避免改变原意，显示原文；保存记录未区分译文缺失与译文被拒绝的具体原因。",
      "這些段落沒有可用的已核對譯文。為避免改變原意，顯示原文；儲存記錄未區分譯文缺失與譯文被拒絕的具體原因。") };
  });
}
export function ReadingNotes({ notes, language, saved = false }: { notes: Note[]; language: ReportLanguage; saved?: boolean }) {
  if (!notes.length) return null;
  return <section className="gml-status-banner gml-report-note" aria-label={text(language, "Reading notes", "阅读说明", "閱讀說明")}>
    <p><strong>{saved ? text(language, "Report saved. You can start reading.", "报告已保存，可以开始阅读。", "報告已儲存，可以開始閱讀。") :
      text(language, "The report is ready to read with the notes below.", "可以阅读报告，请留意以下说明。", "可以閱讀報告，請留意以下說明。")}</strong></p>
    <p>{notes.map(note => note.summary).join(" ")}</p>
    <details><summary>{text(language, "View explanation", "查看说明", "查看說明")}</summary>
      <ul>{notes.map((note, index) => <li key={index}><p>{note.summary}</p>
        {!!note.sections.length && <p>{note.sections.join(" / ")}</p>}<p>{note.explanation}</p></li>)}</ul>
      <p>{text(language, "Reading or reopening this saved version does not start new research or translation.",
        "阅读或重开此已保存版本，不会重新研究或翻译。", "閱讀或重開此已儲存版本，不會重新研究或翻譯。")}</p>
    </details>
  </section>;
}

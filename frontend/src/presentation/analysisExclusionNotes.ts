/** Reader explanations from closed, saved exclusion categories only. */
import type { ReaderExclusion, ExclusionReason } from "../strategyExclusions";
import type { ReportLanguage } from "../reportLanguage";
import { formatUi } from "../i18n/InterfaceLanguage";

const reasons: Record<ExclusionReason, readonly [string, string, string]> = {
  "numeric_wording_invalid": [
    "The numeric wording could not be matched reliably to the saved evidence, so this analysis was not included.",
    "数值表述无法与已保存证据可靠对应，因此未收录该分析。",
    "數值表述無法與已儲存證據可靠對應，因此未收錄該分析。"
  ],
  "finding_content_invalid": [
    "The analysis did not meet the evidence-reference or content requirements. The saved record does not identify the exact rule.",
    "分析未满足证据引用或内容要求；保存记录未指出具体触发了哪项规则。",
    "分析未滿足證據引用或內容要求；儲存記錄未指出具體觸發了哪項規則。"
  ],
  "summary_reference_invalid": [
    "The proposed summary referred to an analysis finding that was not retained, so that summary item was not included.",
    "拟议摘要引用了未保留的分析，因此未收录该摘要项。",
    "擬議摘要引用了未保留的分析，因此未收錄該摘要項。"
  ],
  "review_wording_invalid": [
    "The independent review's numeric wording could not be matched reliably to the evidence. The associated analysis was not included.",
    "独立审查的数值表述无法与证据可靠对应，因此未收录对应分析。",
    "獨立審查的數值表述無法與證據可靠對應，因此未收錄對應分析。"
  ],
  "review_missing": [
    "No required independent review was retained for this analysis, so it was not included.",
    "该分析没有保留所需的独立审查，因此未收录。",
    "該分析沒有保留所需的獨立審查，因此未收錄。"
  ],
  "review_incomplete": [
    "The independent review did not cover all evidence cited by the analysis, so it was not included.",
    "独立审查未覆盖该分析引用的全部证据，因此未收录该分析。",
    "獨立審查未涵蓋該分析引用的全部證據，因此未收錄該分析。"
  ],
  "review_rejected": [
    "The independent AI review did not approve this analysis. Its specific explanation was not retained in this saved record.",
    "AI 独立审查未认可该分析；此保存记录未保留具体审查解释。",
    "AI 獨立審查未認可該分析；此儲存記錄未保留具體審查解釋。"
  ],
  "review_limitations_invalid": [
    "The overall review notes could not be matched reliably to the evidence and were not retained. Other accepted analysis remains available.",
    "整体审查说明无法与证据可靠对应，因此未保留；其他获认可的分析仍可阅读。",
    "整體審查說明無法與證據可靠對應，因此未保留；其他獲認可的分析仍可閱讀。"
  ],
  "evidence_not_permitted": [
    "Current source permissions do not allow the evidence needed to display this analysis.",
    "当前来源权限不允许展示该分析所需的证据。",
    "目前來源權限不允許展示該分析所需的證據。"
  ]
};
const text = (language: ReportLanguage, values: readonly [string, string, string]) =>
  values[language === "en" ? 0 : language === "zh-CN" ? 1 : 2];
export function exclusionReadingNotes(exclusions: readonly ReaderExclusion[], language: ReportLanguage) {
  const groups = new Map<string, ReaderExclusion[]>();
  for (const note of exclusions) {
    const key = note.kind + ":" + note.reason;
    groups.set(key, [...(groups.get(key) ?? []), note]);
  }
  return [...groups.values()].map(notes => {
    const { kind, reason } = notes[0], n = notes.length;
    const summary = kind === "finding" ? text(language, [
      `${n} analysis ${n === 1 ? "finding was" : "findings were"} not included.`, `${n} 条分析未收录。`, `${n} 條分析未收錄。`,
    ]) : kind === "summary" ? text(language, [
      `${n} summary ${n === 1 ? "item was" : "items were"} not included.`, `${n} 条摘要未收录。`, `${n} 條摘要未收錄。`,
    ]) : text(language, ["Overall review notes were not included.", "整体审查说明未收录。", "整體審查說明未收錄。"]);
    const sections = [...new Set(notes.map(note => note.section).filter(section => section !== null))]
      .map(section => formatUi(section.charAt(0).toUpperCase() + section.slice(1).replaceAll("_", " "), language));
    if (kind === "finding" && notes.some(note => note.section === null)) sections.push(text(language, [
      "Chapter not retained in the saved record", "保存记录未保留对应章节", "儲存記錄未保留對應章節",
    ]));
    return { summary, explanation: text(language, reasons[reason]), sections };
  });
}

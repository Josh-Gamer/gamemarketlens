import { createContext, useContext, type ReactNode } from "react";
import type { ReportLanguage } from "./reportLanguage";
import type { StrategyPresentation } from "./strategyWire";
import { decimalLabel } from "./presentation/format";
import type { StrategyRole, Wording } from "./strategyWire";
import styles from "./StrategyResearch.module.css";

export function strategyText(language: ReportLanguage, en: string, cn: string, tw: string) {
  return language === "zh-CN" ? cn : language === "zh-TW" ? tw : en;
}
export function strategyWord(value: Wording, language: ReportLanguage) {
  return language === "zh-CN" ? value.zh_cn : language === "zh-TW" ? value.zh_tw : value.en;
}
export function strategyRole(role: StrategyRole | null, language: ReportLanguage) {
  const labels = {
    target: ["Target", "目标", "目標"],
    direct_competitor: ["Direct competitor", "直接竞品", "直接競品"],
    experience_reference: ["Experience reference", "体验参照", "體驗參照"],
    commercial_reference: ["Commercial reference", "商业参照", "商業參照"],
    excluded: ["Not selected", "未选用", "未選用"]
  };
  const [en, cn, tw] = labels[role ?? "excluded"];
  return strategyText(language, en, cn, tw);
}
const CitationNumbers = createContext<Record<string, number>>({});
export function StrategyCitations({ value, children }: { value: StrategyPresentation; children: ReactNode }) {
  // Match the PDF's immutable evidence order, including saved history observations.
  const numbers = Object.fromEntries(value.evidence.map((e, index) => [e.evidence_id, index + 1]));
  return <CitationNumbers.Provider value={numbers}>{children}</CitationNumbers.Provider>;
}
export function References({ ids, onInspect }: { ids: string[]; onInspect: (id: string) => void }) {
  const numbers = useContext(CitationNumbers);
  return <span className={styles.references}>{ids.map(id =>
    <button key={id} type="button" title={id} onClick={() => onInspect(id)}>
      {numbers[id] ? "[" + numbers[id] + "]" : id}</button>)}</span>;
}
/** Round only typed critic aggregates in analysis prose; source originals remain exact. */
export function criticMetricText(text: string, metrics: readonly string[]) {
  return text.replace(/(?<![A-Za-z0-9_./-])[0-9]+\.[0-9]{3,}(?![A-Za-z0-9_.])/g, token => {
    const value = Number(token);
    return metrics.some(metric => Number.isFinite(Number(metric)) && Math.abs(Number(metric) - value) < 1e-10)
      ? decimalLabel(token, 2) : token;
  });
}

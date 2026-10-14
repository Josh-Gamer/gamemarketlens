import type { ReportLanguage } from "./reportLanguage";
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
export function References({ ids, onInspect }: { ids: string[]; onInspect: (id: string) => void }) {
  return <span className={styles.references}>{ids.map(id =>
    <button key={id} type="button" onClick={() => onInspect(id)}>{id}</button>)}</span>;
}

import type { ReportLanguage } from "./reportLanguage";
import type { CommercialField } from "./commercialWire";
import { strategyText } from "./strategyReaderText";
export const commercialTitle = (l: ReportLanguage) => strategyText(l,
  "Scale and play investment", "规模与游玩投入", "規模與遊玩投入");
export const commercialField = (f: CommercialField, l: ReportLanguage) => ({
  copiesSold: strategyText(l, "Estimated copies sold", "估计销量", "估計銷量"),
  players: strategyText(l, "Estimated players", "估计玩家数", "估計玩家數"),
  owners: strategyText(l, "Estimated owners", "估计拥有者数", "估計擁有者數"),
  avgPlaytime: strategyText(l, "Average played time", "平均游玩时长", "平均遊玩時長")
})[f];
export const commercialUnit = (f: CommercialField, l: ReportLanguage) => ({
  copiesSold: strategyText(l, "copies", "份", "份"), players: strategyText(l, "players", "人", "人"),
  owners: strategyText(l, "owners", "人", "人"), avgPlaytime: strategyText(l, "hours", "小时", "小時")
})[f];
export function commercialNumber(value: string, language: ReportLanguage): string {
  return new Intl.NumberFormat(language, { maximumFractionDigits: 2 }).format(Number(value));
}
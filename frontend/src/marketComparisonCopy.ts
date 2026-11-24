import type { ReportLanguage } from "./reportLanguage";
import { strategyText } from "./strategyReaderText";

const labels = {
  compared: ["Comparison ready", "比较已完成", "比較已完成"],
  same_snapshot: ["Both reports use the same price snapshot.", "两份报告使用同一次价格快照。", "兩份報告使用同一次價格快照。"],
  no_observations: ["Neither saved window contains a price observation.", "两个已保存的时段内都没有价格观察。", "兩個已儲存的時段內都沒有價格觀察。"],
  missing_history: ["At least one report has no saved price history.", "至少有一份报告未保存历史价格。", "至少有一份報告未儲存歷史價格。"],
  incomparable: ["The game or market differs between these observations.", "两次价格观察对应的游戏或市场不同。", "兩次價格觀察對應的遊戲或市場不同。"],
  incomparable_scope: ["The two reports cover different subjects or editions.", "两份报告的研究对象或版本不同。", "兩份報告的研究對象或版本不同。"],
  review_unavailable: ["The reports do not both have a readable event review.", "两份报告中至少一份缺少可读取的事件审查。", "兩份報告中至少一份缺少可讀取的事件審查。"],
  reviewed: ["Event review available", "已有事件审查", "已有事件審查"],
  no_saved_review: ["No saved event review", "未保存事件审查", "未儲存事件審查"],
  no_usable_news_evidence: ["No usable event evidence", "没有可用的事件证据", "沒有可用的事件證據"],
  no_verified_news_identity: ["Event source identity unconfirmed", "事件来源身份未确认", "事件來源身分未確認"],
  missing_analysis: ["At least one report has no saved strategic analysis to supply price history.", "至少有一份报告没有可提供历史价格的已保存战略分析。", "至少有一份報告沒有可提供歷史價格的已儲存戰略分析。"],
  update_not_later: ["The update has no later observation for this comparison.", "所选更新报告没有更晚的可比较观察。", "所選更新報告沒有更晚的可比較觀察。"],
  added: ["Additional price observation", "新增价格观察", "新增價格觀察"],
  unchanged: ["Same recorded price and discount", "记录的价格与折扣相同", "記錄的價格與折扣相同"],
  value_changed: ["Different values for the same observation time", "同一观察时间的记录值有变化", "同一觀察時間的記錄值有變化"],
  unknown: ["Insufficient price evidence", "价格证据不足", "價格證據不足"],
  outside_comparison_window: ["Outside the shared observation window", "超出共同观察时段", "超出共同觀察時段"],
  same_statement: ["Same reviewed statement", "审查后的陈述相同", "審查後的陳述相同"],
  newly_included: ["Included in the later report", "后一次报告新收录", "後一次報告新收錄"],
  unresolved_match: ["No unique match across the reports", "两份报告中的对应关系尚不确定", "兩份報告中的對應關係尚不確定"],
  not_reobserved: ["Not observed again in the later report", "后一次报告未再次观察到", "後一次報告未再次觀察到"],
  reported_revision: ["The source reports a revision", "来源报告了修订", "來源報告了修訂"],
  reported_plan_date_change: ["The source reports a change of planned date", "来源报告了计划日期变更", "來源報告了計畫日期變更"],
} as const;

export function comparisonLabel(language: ReportLanguage, name: keyof typeof labels): string {
  const [en, cn, tw] = labels[name];
  return strategyText(language, en, cn, tw);
}

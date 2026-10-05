import type { InterfaceLanguage } from "../i18n/InterfaceLanguage";

const copy = {
  heading: ["Review purchase options", "核验购买选项", "核驗購買選項"],
  intro: ["Read the verified game's Steam page to compare its purchase options. You can also enter an exact product link. This check does not generate a report or make a purchase.",
    "读取已核验游戏的 Steam 页面，比较其中的购买选项。也可输入具体商品链接。此检查不会生成报告或购买商品。",
    "讀取已核驗遊戲的 Steam 頁面，比較其中的購買選項。也可輸入具體商品連結。此檢查不會產生報告或購買商品。"],
  list: ["Load purchase options", "读取购买选项", "讀取購買選項"],
  link: ["Steam purchase product link", "Steam 购买商品链接", "Steam 購買商品連結"],
  inspect: ["Verify product link", "核验商品链接", "核驗商品連結"],
  invalid: ["Enter an HTTPS Steam app, package (/sub/) or bundle link.", "请输入 HTTPS Steam 应用、套餐（/sub/）或捆绑包链接。", "請輸入 HTTPS Steam 應用、套餐（/sub/）或組合包連結。"],
  choose: ["Choose this purchase option", "选择此购买选项", "選擇此購買選項"],
  selected: ["Purchase option selected for this research", "本次研究选定的购买商品", "本次研究選定的購買商品"],
  relation: ["This is your chosen purchase option. The game and edition identities remain separate; it is not proof that two editions are identical.",
    "这是你选定的购买商品。游戏与版本身份独立保留，此选择不代表两个版本完全相同。",
    "這是你選定的購買商品。遊戲與版本身分獨立保留，此選擇不代表兩個版本完全相同。"],
  acknowledge: ["I reviewed the product and included content, and want to study this purchase option.",
    "我已核对商品及所含内容，希望研究此购买选项。", "我已核對商品及所含內容，希望研究此購買選項。"],
  confirm: ["Confirm purchase option", "确认购买选项", "確認購買選項"],
  cancel: ["Close purchase review", "关闭购买核验", "關閉購買核驗"],
  pending: ["Checking purchase options…", "正在核验购买选项…", "正在核驗購買選項…"],
  missing: ["The linked product is absent or its complete contents cannot be verified for this game. Choose another listed option or continue without a selected purchase product.",
    "页面未列出该商品，或无法核验其完整内容与本游戏的关系。可选择其他已核验选项，或不选定购买商品继续研究。",
    "頁面未列出該商品，或無法核驗其完整內容與本遊戲的關係。可選擇其他已核驗選項，或不選定購買商品繼續研究。"],
  failure: ["Purchase options could not be verified. No report was generated.", "暂时无法核验购买选项，未生成报告。", "暫時無法核驗購買選項，未產生報告。"],
  messages: ["Purchase verification messages", "购买核验信息", "購買核驗資訊"]
} as const;

export function purchaseReviewText(key: keyof typeof copy, language: InterfaceLanguage): string {
  return copy[key][{ en: 0, "zh-CN": 1, "zh-TW": 2 }[language]];
}

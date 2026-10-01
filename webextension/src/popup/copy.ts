import type { GmiTarget, SendCode } from "../core/contracts";

export type PopupLocale = "en" | "zh-CN" | "zh-TW";
export type PopupStatus = SendCode | "initial" | "checking" | "sending" | "permissionDenied";

const english = {
  language: "Language",
  eyebrow: "STEAM PAGE SUPPLEMENT",
  title: "Steam Page Handoff",
  introduction: "Add the current Steam store page to your research.",
  prepareTitle: "1. Prepare in GameMarketLens",
  prepareBody: "Start a Steam page supplement for this game, and keep that tab open.",
  steamTitle: "2. Open the matching Steam page",
  steamBody: "Use the English store page. Complete any age check or sign-in yourself, only if Steam asks.",
  destination: "GameMarketLens destination",
  permission: "Only the selected destination receives the page. Receiving it does not generate or save a report.",
  advanced: "Advanced: local development",
  local: "Show local GameMarketLens targets",
  localHelp: "Choose a local address, then Check or Send. Enabling this list grants no permission and sends nothing.",
  check: "Check page readiness",
  send: "Send Steam page",
  privacy: "Only supported public product text is sent. No cookies, account details or verification form values are included."
};

type CopyKey = keyof typeof english;
type Copy = Record<CopyKey, string>;
export const popupCopy: Record<PopupLocale, Copy> = {
  en: english,
  "zh-CN": {
    language: "界面语言", eyebrow: "STEAM 商店页面补充", title: "补充 Steam 商品页",
    introduction: "将当前 Steam 商品页补充到你的研究中。",
    prepareTitle: "1. 在 GameMarketLens 中准备",
    prepareBody: "为这款游戏开启商店页面补充，并保持该标签页打开。",
    steamTitle: "2. 打开对应的 Steam 商品页",
    steamBody: "请使用英文商品页。仅在 Steam 提示时，自行完成年龄验证或登录。",
    destination: "发送到", permission: "页面只会发送至所选目标。收到页面不代表已经生成或保存报告。",
    advanced: "高级：本地开发", local: "显示本地 GameMarketLens 目标",
    localHelp: "选择本地地址后，再点击检查或发送。展开此列表不会授予权限，也不会发送内容。",
    check: "检查页面状态", send: "发送 Steam 商品页",
    privacy: "仅发送支持的公开商品文本，不含 Cookie、账户信息或验证表单中的值。"
  },
  "zh-TW": {
    language: "介面語言", eyebrow: "STEAM 商店頁面補充", title: "補充 Steam 商品頁",
    introduction: "將目前的 Steam 商品頁補充至你的研究中。",
    prepareTitle: "1. 在 GameMarketLens 中準備",
    prepareBody: "為這款遊戲開啟商店頁面補充，並保持該分頁開啟。",
    steamTitle: "2. 開啟對應的 Steam 商品頁",
    steamBody: "請使用英文商品頁。僅在 Steam 提示時，自行完成年齡驗證或登入。",
    destination: "傳送至", permission: "頁面只會傳送至所選目標。收到頁面不代表已經產生或儲存報告。",
    advanced: "進階：本機開發", local: "顯示本機 GameMarketLens 目標",
    localHelp: "選擇本機位址後，再點擊檢查或傳送。展開此清單不會授予權限，也不會傳送內容。",
    check: "檢查頁面狀態", send: "傳送 Steam 商品頁",
    privacy: "僅傳送支援的公開商品文字，不含 Cookie、帳戶資訊或驗證表單中的值。"
  }
};

export const statusCopy: Record<PopupLocale, Record<PopupStatus, string>> = {
  en: {
    initial: "Nothing has been captured. Check the page, then send it when ready.",
    checking: "Checking the current page and pairing…",
    sending: "Sending… Waiting for GameMarketLens receipt.",
    permissionDenied: "GameMarketLens permission denied. Nothing was captured or sent.",
    sent: "GameMarketLens received the Steam page. Return there to generate the report; receiving a page does not generate or save it.",
    ready: "The page and pairing are ready. No age confirmation is needed on this page. Send once when ready.",
    delivery_unconfirmed: "Receipt was not confirmed. Check GameMarketLens before preparing a new pairing. Nothing was automatically resent.",
    login_required: "Steam is showing a login page. Complete sign-in yourself, then check the product page again.",
    verification_required: "Steam requires additional verification. Complete it yourself, then check again. The extension cannot handle verification.",
    access_failed: "Steam is showing an access or error page. No store content was sent.",
    unsupported_page: "Open the matching Steam product page before checking or sending.",
    age_check_incomplete: "Complete Steam’s age check yourself, then return to the final product page and check again.",
    wrong_app_id: "This Steam page is for a different game. Open the game awaiting a supplement in GameMarketLens.",
    no_paired_gmi_tab: "No matching GameMarketLens pairing was found. Prepare a supplement there and keep that tab open. If needed, select its exact destination above.",
    multiple_paired_gmi_tabs: "More than one matching GameMarketLens tab is waiting. Cancel all but one pairing, then check again.",
    pairing_expired: "This pairing has expired. Return to GameMarketLens and prepare a new supplement.",
    capture_too_large: "The supported page content is too large to send. Nothing was sent.",
    capture_structure_unavailable: "Required product details could not be read. Make sure the final Steam product page has finished loading.",
    page_not_english: "Select English in Steam’s language menu, then check the product page again.",
    page_navigated: "The page changed during capture. Confirm the final product page before trying again.",
    worker_interrupted: "The extension action was interrupted. Check GameMarketLens for receipt before preparing a fresh pairing. Nothing was automatically resent."
  },
  "zh-CN": {
    initial: "尚未采集页面。请先检查页面，再按需发送。",
    checking: "正在检查当前页面及配对…", sending: "正在发送，等待 GameMarketLens 确认接收…",
    permissionDenied: "未获得 GameMarketLens 访问权限，未采集或发送任何内容。",
    sent: "GameMarketLens 已收到 Steam 商品页。请返回网站继续生成报告；收到页面不代表已经生成或保存报告。",
    ready: "页面及配对已就绪，此页面无需年龄验证。准备好后发送一次即可。",
    delivery_unconfirmed: "尚未确认接收。请先在 GameMarketLens 检查状态，再准备新配对。系统没有自动重发。",
    login_required: "Steam 正在显示登录页。请自行登录，再检查商品页。",
    verification_required: "Steam 要求进一步验证。请自行完成后再检查；插件不能代为验证。",
    access_failed: "Steam 正在显示访问受限或错误页面，未发送商店内容。",
    unsupported_page: "请先打开与研究游戏对应的 Steam 商品页，再检查或发送。",
    age_check_incomplete: "请自行完成 Steam 年龄验证，返回最终商品页后再检查。",
    wrong_app_id: "当前 Steam 页面不是正在研究的游戏。请打开 GameMarketLens 中等待补充的对应游戏。",
    no_paired_gmi_tab: "未找到对应的 GameMarketLens 配对。请在网站开启商店页面补充，并保持标签页打开；必要时在上方选择准确的目标。",
    multiple_paired_gmi_tabs: "多个 GameMarketLens 标签页正在等待同一游戏。请只保留一个配对，再检查。",
    pairing_expired: "配对已过期。请返回 GameMarketLens，重新开启商店页面补充。",
    capture_too_large: "可发送的页面内容超过大小上限，未发送任何内容。",
    capture_structure_unavailable: "无法读取所需的商品信息。请确认最终 Steam 商品页已加载完成。",
    page_not_english: "请在 Steam 的语言菜单中选择 English，再检查商品页。",
    page_navigated: "采集期间页面发生跳转。请确认最终商品页后再试。",
    worker_interrupted: "插件操作中断。请先在 GameMarketLens 检查是否收到页面，再准备新配对。系统没有自动重发。"
  },
  "zh-TW": {
    initial: "尚未擷取頁面。請先檢查頁面，再依需要傳送。",
    checking: "正在檢查目前頁面及配對…", sending: "正在傳送，等待 GameMarketLens 確認接收…",
    permissionDenied: "未取得 GameMarketLens 存取權限，未擷取或傳送任何內容。",
    sent: "GameMarketLens 已收到 Steam 商品頁。請返回網站繼續產生報告；收到頁面不代表已經產生或儲存報告。",
    ready: "頁面及配對已就緒，此頁面無需年齡驗證。準備好後傳送一次即可。",
    delivery_unconfirmed: "尚未確認接收。請先在 GameMarketLens 檢查狀態，再準備新配對。系統沒有自動重送。",
    login_required: "Steam 正在顯示登入頁。請自行登入，再檢查商品頁。",
    verification_required: "Steam 要求進一步驗證。請自行完成後再檢查；擴充功能不能代為驗證。",
    access_failed: "Steam 正在顯示存取受限或錯誤頁面，未傳送商店內容。",
    unsupported_page: "請先開啟與研究遊戲對應的 Steam 商品頁，再檢查或傳送。",
    age_check_incomplete: "請自行完成 Steam 年齡驗證，返回最終商品頁後再檢查。",
    wrong_app_id: "目前的 Steam 頁面不是正在研究的遊戲。請開啟 GameMarketLens 中等待補充的對應遊戲。",
    no_paired_gmi_tab: "未找到對應的 GameMarketLens 配對。請在網站開啟商店頁面補充，並保持分頁開啟；必要時在上方選擇正確的目標。",
    multiple_paired_gmi_tabs: "多個 GameMarketLens 分頁正在等待同一遊戲。請只保留一個配對，再檢查。",
    pairing_expired: "配對已過期。請返回 GameMarketLens，重新開啟商店頁面補充。",
    capture_too_large: "可傳送的頁面內容超過大小上限，未傳送任何內容。",
    capture_structure_unavailable: "無法讀取所需的商品資訊。請確認最終 Steam 商品頁已載入完成。",
    page_not_english: "請在 Steam 的語言選單中選擇 English，再檢查商品頁。",
    page_navigated: "擷取期間頁面發生跳轉。請確認最終商品頁後再試。",
    worker_interrupted: "擴充功能操作中斷。請先在 GameMarketLens 檢查是否收到頁面，再準備新配對。系統沒有自動重送。"
  }
};

export const targetCopy: Record<PopupLocale, Record<GmiTarget["id"] | "paired", string>> = {
  en: { hosted: "GameMarketLens official website", paired: "Reuse an existing GameMarketLens pairing",
    local: "Local GameMarketLens (development)", "protected-local": "Protected local GameMarketLens (development)" },
  "zh-CN": { hosted: "GameMarketLens 官方网站", paired: "使用现有 GameMarketLens 配对",
    local: "本地 GameMarketLens（开发）", "protected-local": "受保护的本地 GameMarketLens（开发）" },
  "zh-TW": { hosted: "GameMarketLens 官方網站", paired: "使用現有 GameMarketLens 配對",
    local: "本機 GameMarketLens（開發）", "protected-local": "受保護的本機 GameMarketLens（開發）" }
};

export function popupLocale(languages: readonly string[]): PopupLocale {
  for (const language of languages) {
    const parts = language.toLowerCase().split("-");
    if (parts[0] === "en") return "en";
    if (parts[0] !== "zh") continue;
    if (parts.includes("hans")) return "zh-CN";
    return parts.some(part => ["hant", "tw", "hk", "mo"].includes(part)) ? "zh-TW" : "zh-CN";
  }
  return "en";
}

export function isSendCode(code: unknown): code is SendCode {
  return typeof code === "string" && Object.hasOwn(statusCopy.en, code) &&
    !["initial", "checking", "sending", "permissionDenied"].includes(code);
}

export function isCopyKey(key: string): key is CopyKey {
  return Object.hasOwn(english, key);
}

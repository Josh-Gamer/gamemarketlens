import type { ReleaseAssessment } from "./gameIdentity";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";

const copy = {
  en: {
    target: "Windows base game · full release", supported: "Supported by evidence",
    insufficient: "Insufficient evidence", conflict: "Conflicting evidence",
    "different-edition": "Different edition", official: "Official evidence",
    overall: "Overall IGDB status", absent: "Not reported", other: "Other",
    missing: "No IGDB release records received.",
    complete: "All received records retained.", limited: "Some checked records were omitted.",
    checked: "Checked", retained: "retained", full: "Windows Full Release", conflicts: "conflicting Windows records",
    summary: "Summary only. Individual records are not shown.", dates: "Only dated Windows entries are listed above."
  },
  "zh-CN": {
    target: "Windows 本体正式发行", supported: "有证据支持",
    insufficient: "证据不足", conflict: "证据冲突",
    "different-edition": "版本不符", official: "官方证据",
    overall: "IGDB 整体状态", absent: "未提供", other: "其他",
    missing: "未收到 IGDB 发行记录。",
    complete: "已保留全部收到的记录。", limited: "部分已核查记录未保留。",
    checked: "已核查", retained: "已保留", full: "Windows 正式发行", conflicts: "Windows 冲突记录",
    summary: "此处仅展示摘要，未逐条列出记录。", dates: "上方只列出已保留且有日期的 Windows 记录。"
  },
  "zh-TW": {
    target: "Windows 本體正式發行", supported: "有證據支持",
    insufficient: "證據不足", conflict: "證據衝突",
    "different-edition": "版本不符", official: "官方證據",
    overall: "IGDB 整體狀態", absent: "未提供", other: "其他",
    missing: "未收到 IGDB 發行紀錄。",
    complete: "已保留全部收到的紀錄。", limited: "部分已核對紀錄未保留。",
    checked: "已核對", retained: "已保留", full: "Windows 正式發行", conflicts: "Windows 衝突紀錄",
    summary: "此處僅顯示摘要，未逐筆列出紀錄。", dates: "上方僅列出已保留且有日期的 Windows 紀錄。"
  }
};

const statuses = new Set(["Released", "Alpha", "Beta", "Early Access", "Offline", "Cancelled", "Rumored", "Delisted"]);

/** The normalized search status can differ from the provider's game-level field. */
export function ReleaseEvidence({ assessment: a, profile = false }: {
  assessment: ReleaseAssessment;
  profile?: boolean;
}) {
  const t = copy[useWebsiteLanguage()];
  const source = a.source === "official" ? t.official : a.source === "igdb" ? "IGDB" : null;
  const overall = a.overall === null ? t.absent : statuses.has(a.overall) ? a.overall : t.other;
  return <p>
    <strong>{t.target} · {t[a.verdict]}</strong>{source && ` (${source})`}<br />
    {t.overall} · {overall}<br />
    {t[a.coverage]}
    {a.checked > 0 && <>
      {" "}{t.checked} {a.checked} · {t.retained} {a.retained} · {t.full} {a.windows_full} · {t.conflicts} {a.conflicts}
      <br />{profile ? t.dates : t.summary}
    </>}
  </p>;
}

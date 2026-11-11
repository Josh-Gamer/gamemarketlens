export type PdfReportLanguage = "en" | "zh-CN" | "zh-TW" | "original";
const languageNames = { en: "English", "zh-CN": "简体中文", "zh-TW": "繁體中文", original: "Original" } as const;

function portableTitle(title: string): string {
  const cleaned = title.normalize("NFKC").replace(/[\p{C}<>:"/\\|?*]/gu, "").replace(/\s+/gu, " ").replace(/^[. -]+|[. -]+$/g, "");
  return Array.from(cleaned).slice(0, 64).join("").replace(/[. -]+$/g, "") || "Untitled";
}

/** Report language and UTC generation date stay stable across later downloads. */
export function pdfDownloadName(title: string, generatedAt: string, language: PdfReportLanguage = "en"): string {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(generatedAt) ||
      generatedAt.startsWith("0000") || !Object.hasOwn(languageNames, language)) throw new Error("Invalid report metadata.");
  const day = new Date(generatedAt.slice(0, 10) + "T00:00:00Z");
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0, 10) !== generatedAt.slice(0, 10)) throw new Error("Invalid report date.");
  const date = new Date(generatedAt).toISOString().slice(0, 10);
  return `GameMarketLens-${portableTitle(title)}-${languageNames[language]}-${date}.pdf`;
}

/** Read old deployments and the bounded RFC 8187 name; never trust a server path. */
export function validPdfDisposition(value: string | null, reportId: string): boolean {
  const fallback = `attachment; filename="GameMarketLens-${reportId}.pdf"`;
  if (value === fallback) return true;
  const prefix = fallback + "; filename*=UTF-8''";
  if (!value?.startsWith(prefix) || value.length > 1024) return false;
  try {
    const name = decodeURIComponent(value.slice(prefix.length));
    const dated = /^GameMarketLens-(.+)-(English|简体中文|繁體中文|Original)-(\d{4}-\d{2}-\d{2})\.pdf$/.exec(name);
    if (dated) {
      const language = dated[2] === "Original" ? "original" :
        dated[2] === "English" ? "en" : dated[2] === "简体中文" ? "zh-CN" : "zh-TW";
      return name === pdfDownloadName(dated[1], dated[3] + "T00:00:00Z", language);
    }
    const suffix = `-${reportId}.pdf`;
    if (!name.startsWith("GameMarketLens-") || !name.endsWith(suffix)) return false;
    const title = name.slice("GameMarketLens-".length, -suffix.length);
    return name === `GameMarketLens-${portableTitle(title)}${suffix}`;
  } catch { return false; }
}

/** Windows-safe names keep the game title and immutable report identifier. */
export function pdfDownloadName(title: string, reportId: string): string {
  if (!/^report-[0-9a-f]{12}$/.test(reportId)) throw new Error("Invalid report identifier.");
  const cleaned = title.normalize("NFKC").replace(/[\p{C}<>:"/\\|?*]/gu, "").replace(/\s+/gu, " ").replace(/^[. -]+|[. -]+$/g, "");
  const label = Array.from(cleaned).slice(0, 64).join("").replace(/[. -]+$/g, "") || "Untitled";
  return `GameMarketLens-${label}-${reportId}.pdf`;
}

/** Read old deployments and the bounded RFC 8187 name; never trust a server path. */
export function validPdfDisposition(value: string | null, reportId: string): boolean {
  const fallback = `attachment; filename="GameMarketLens-${reportId}.pdf"`;
  if (value === fallback) return true;
  const prefix = fallback + "; filename*=UTF-8''";
  if (!value?.startsWith(prefix) || value.length > 1024) return false;
  try {
    const name = decodeURIComponent(value.slice(prefix.length));
    const suffix = `-${reportId}.pdf`;
    if (!name.startsWith("GameMarketLens-") || !name.endsWith(suffix)) return false;
    const title = name.slice("GameMarketLens-".length, -suffix.length);
    return name === pdfDownloadName(title, reportId);
  } catch { return false; }
}

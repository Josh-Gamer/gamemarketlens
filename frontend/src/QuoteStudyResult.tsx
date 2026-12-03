import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { valleyQuoteOutcome, type QuotePassage } from "./valleyQuoteOutcome";

const copy = {
  en: { before: "Original wording accepted at first review", revised: "Revised and independently checked", omitted: "Translation excluded",
    originals: "Original Steam review", section: "Weaknesses and player pain points", details: "Review decisions",
    language: { en: "English", "zh-CN": "Simplified Chinese", "zh-TW": "Traditional Chinese" } },
  "zh-CN": { before: "首审认可的原有表述", revised: "修订后已通过独立复审与语言终审", omitted: "译文未收录",
    originals: "Steam 评论原文", section: "不足与玩家痛点", details: "查看审查决定",
    language: { en: "英文", "zh-CN": "简体中文", "zh-TW": "繁体中文" } },
  "zh-TW": { before: "初審認可的原有表述", revised: "修訂後已通過獨立複審與語言終審", omitted: "譯文未收錄",
    originals: "Steam 評論原文", section: "不足與玩家痛點", details: "查看審查決定",
    language: { en: "英文", "zh-CN": "簡體中文", "zh-TW": "繁體中文" } },
};

export default function QuoteStudyResult({ result }: { result: string }) {
  const t = copy[useWebsiteLanguage()];
  const decoded: unknown = JSON.parse(result);
  if (!valleyQuoteOutcome(decoded)) return null;
  const { decisions, passages, ...receipt } = decoded;
  function show(row: QuotePassage) {
    const fallback = row.source_fallback;
    const label = row.status === "retained_revision" ? t.revised : row.status === "retained_original" ? t.before : t.omitted;
    return <article key={row.claim_id} data-fact={row.fact_id} data-status={row.status}>
      <strong>{label}</strong>
      {row.reading && <p lang={row.language}>{row.reading}</p>}
      {row.source_credit && <p lang={row.language}>{row.source_credit}</p>}
      {row.status === "excluded" && <p>{row.reason}</p>}
      {fallback && <details><summary>{t.originals}</summary><blockquote lang={fallback.language}>{fallback.text}</blockquote>
        <a href={fallback.source_url} rel="noreferrer">{fallback.source_locator}</a></details>}
      <small>{row.fact_id}</small>
    </article>;
  }
  return <>
    {passages?.length ? (["en", "zh-CN", "zh-TW"] as const).filter(language => passages.some(row => row.language === language)).map(language => <section key={language}>
      <h3>{t.language[language]} · {t.section}</h3>
      {passages.filter(row => row.language === language).map(show)}
    </section>) : null}
    {decisions?.length ? <details><summary>{t.details}</summary><ul>{decisions.map(row =>
      <li key={row.claim_id + row.language}>{row.language} · {row.fact_id} · {row.status} — {row.reason}</li>
    )}</ul></details> : null}
    <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{JSON.stringify(receipt, null, 2)}</pre>
  </>;
}

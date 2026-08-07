import type { CaptureAttempt } from "../core/contracts";

export function captureCurrentSteamPage(): CaptureAttempt {
  const insideBeforeUrl = location.href;
  const validatedAppId = (rawUrl: string): number | null => {
    if (__GMI_OFFLINE_ACCEPTANCE__) {
      return rawUrl === "http://127.0.0.1:4179/offline-steam-product/1145360"
        ? 1_145_360
        : null;
    }
    if (!rawUrl || !rawUrl.startsWith("https://store.steampowered.com/") ||
        rawUrl.length > 2_048 || /[\u0000-\u001f\u007f]/.test(rawUrl)) return null;
    let parsed: URL;
    try {
      parsed = new URL(rawUrl);
    } catch {
      return null;
    }
    if (parsed.protocol !== "https:" || parsed.host !== "store.steampowered.com" ||
        parsed.hostname !== "store.steampowered.com" || parsed.username || parsed.password ||
        parsed.port || parsed.search || parsed.hash || parsed.pathname.includes("%") ||
        parsed.pathname.includes("\\") || parsed.pathname.includes("//")) return null;
    const match = /^\/app\/([1-9][0-9]{0,9})(?:\/[A-Za-z0-9_-]+)?\/$/.exec(parsed.pathname);
    if (!match) return null;
    const appId = Number(match[1]);
    return Number.isSafeInteger(appId) && appId > 0 && appId <= 4_294_967_295 ? appId : null;
  };
  const beforeAppId = validatedAppId(insideBeforeUrl);
  if (beforeAppId === null) return { ok: false, code: "page_navigated" };
  const escapeText = (value: string) => value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
  const escapeAttribute = (value: string) => escapeText(value)
    .replaceAll("\"", "&quot;")
    .replaceAll("'", "&#39;");
  const forbidden = new Set([
    "script", "style", "form", "input", "select", "option", "textarea", "button",
    "iframe", "object", "embed", "canvas", "svg", "img", "picture", "source",
    "audio", "video", "template"
  ]);
  const allowed = new Set([
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span", "br", "ul",
    "ol", "li", "dl", "dt", "dd", "blockquote", "pre", "strong", "em", "b", "i"
  ]);
  const serializeChildren = (parent: Node): string => {
    let output = "";
    for (const child of Array.from(parent.childNodes)) {
      if (child.nodeType === Node.TEXT_NODE) {
        output += escapeText(child.textContent ?? "");
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      const element = child as Element;
      const tag = element.tagName.toLowerCase();
      if (forbidden.has(tag)) continue;
      if (!allowed.has(tag)) {
        output += serializeChildren(element);
        continue;
      }
      if (tag === "br") {
        output += "<br>";
        continue;
      }
      output += `<${tag}>${serializeChildren(element)}</${tag}>`;
    }
    return output;
  };
  const scalarLength = (value: string) => Array.from(value).length;
  const byteLength = (value: string) => new TextEncoder().encode(value).length;

  try {
    const root = document.documentElement;
    if (!root || root.tagName.toLowerCase() !== "html") {
      return { ok: false, code: "capture_structure_unavailable" };
    }
    const lang = root.getAttribute("lang");
    const headParts: string[] = [];
    for (const link of Array.from(document.querySelectorAll("link"))) {
      if (link.getAttribute("rel") === "canonical") {
        const href = link.getAttribute("href");
        if (href !== null) headParts.push(`<link rel="canonical" href="${escapeAttribute(href)}">`);
      }
    }
    for (const meta of Array.from(document.querySelectorAll("meta"))) {
      const name = meta.getAttribute("name");
      const property = meta.getAttribute("property");
      if (name !== "og:url" && property !== "og:url") continue;
      const attributes: string[] = [];
      if (name === "og:url") attributes.push(`name="${escapeAttribute(name)}"`);
      if (property === "og:url") attributes.push(`property="${escapeAttribute(property)}"`);
      const content = meta.getAttribute("content");
      if (content !== null) attributes.push(`content="${escapeAttribute(content)}"`);
      headParts.push(`<meta ${attributes.join(" ")}>`);
    }
    const bodyParts: string[] = [];
    for (const title of Array.from(document.querySelectorAll(".apphub_AppName"))) {
      bodyParts.push(`<div class="apphub_AppName">${escapeText(title.textContent ?? "")}</div>`);
    }
    for (const short of Array.from(document.querySelectorAll(".game_description_snippet"))) {
      bodyParts.push(`<div class="game_description_snippet">${escapeText(short.textContent ?? "")}</div>`);
    }
    for (const about of Array.from(document.querySelectorAll("#game_area_description"))) {
      bodyParts.push(`<div id="game_area_description">${serializeChildren(about)}</div>`);
    }
    const langAttribute = lang === null ? "" : ` lang="${escapeAttribute(lang)}"`;
    const pageHtml = `<!DOCTYPE html><html${langAttribute}><head>${headParts.join("")}</head><body>${bodyParts.join("")}</body></html>`;
    const insideAfterUrl = location.href;
    if (insideAfterUrl !== insideBeforeUrl || validatedAppId(insideAfterUrl) !== beforeAppId) {
      return { ok: false, code: "page_navigated" };
    }
    if (scalarLength(pageHtml) > 32_768 || byteLength(pageHtml) > 131_072) {
      return { ok: false, code: "capture_too_large" };
    }
    return {
      ok: true,
      inside_before_url: insideBeforeUrl,
      inside_after_url: insideAfterUrl,
      page_html: pageHtml
    };
  } catch {
    return { ok: false, code: "capture_structure_unavailable" };
  }
}
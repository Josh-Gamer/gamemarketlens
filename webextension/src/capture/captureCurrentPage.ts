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
  const asciiCaseFold = (value: string): string => {
    let output = "";
    for (const character of value) {
      const code = character.charCodeAt(0);
      output += code >= 65 && code <= 90 ? String.fromCharCode(code + 32) : character;
    }
    return output;
  };
  // Python 3.12/3.13 str.strip() uses this exact BMP-only whitespace set.
  const isPythonStripWhitespace = (codeUnit: number): boolean =>
    (codeUnit >= 0x0009 && codeUnit <= 0x000d) ||
    (codeUnit >= 0x001c && codeUnit <= 0x0020) ||
    codeUnit === 0x0085 || codeUnit === 0x00a0 || codeUnit === 0x1680 ||
    (codeUnit >= 0x2000 && codeUnit <= 0x200a) ||
    codeUnit === 0x2028 || codeUnit === 0x2029 || codeUnit === 0x202f ||
    codeUnit === 0x205f || codeUnit === 0x3000;
  const stripPythonWhitespaceEdges = (value: string): string => {
    let start = 0;
    let end = value.length;
    while (start < end && isPythonStripWhitespace(value.charCodeAt(start))) start += 1;
    while (end > start && isPythonStripWhitespace(value.charCodeAt(end - 1))) end -= 1;
    return value.slice(start, end);
  };
  const hasNonWhitespace = (value: string | null): value is string =>
    value !== null && stripPythonWhitespaceEdges(value).length > 0;
  const relContainsCanonical = (value: string): boolean =>
    stripPythonWhitespaceEdges(value)
      .split(/[\t\n\f\r ]+/)
      .some((token) => asciiCaseFold(token) === "canonical");
  const parserIgnored = new Set([
    "audio", "button", "canvas", "form", "iframe", "input", "noscript", "option",
    "picture", "script", "select", "source", "style", "svg", "textarea", "video"
  ]);
  const privacyExcluded = new Set(["embed", "img", "object", "template"]);
  const allowed = new Set([
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span", "br", "ul",
    "ol", "li", "dl", "dt", "dd", "blockquote", "pre", "strong", "em", "b", "i"
  ]);
  const collectParserText = (parent: Node): string => {
    let output = "";
    for (const child of Array.from(parent.childNodes)) {
      if (child.nodeType === Node.TEXT_NODE) {
        output += child.textContent ?? "";
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      const element = child as Element;
      if (parserIgnored.has(element.tagName.toLowerCase())) continue;
      output += collectParserText(element);
    }
    return output;
  };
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
      if (parserIgnored.has(tag) || privacyExcluded.has(tag)) continue;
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
  const headingTags = new Set(["h1", "h2", "h3", "h4", "h5", "h6"]);
  const hasClass = (element: Element | null, className: string): element is Element =>
    element !== null && element.classList.contains(className);
  const hasSubstantiveAboutCopy = (about: Element): boolean => {
    for (const child of Array.from(about.childNodes)) {
      if (child.nodeType === Node.TEXT_NODE) {
        if (hasNonWhitespace(child.textContent)) return true;
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      const element = child as Element;
      const tag = element.tagName.toLowerCase();
      if (parserIgnored.has(tag) || privacyExcluded.has(tag)) continue;
      const value = stripPythonWhitespaceEdges(collectParserText(element));
      if (headingTags.has(tag) && value === "About This Game") continue;
      if (hasNonWhitespace(value)) return true;
    }
    return false;
  };
  const currentSplitAboutSections = (about: Element): Element[] => {
    if (document.querySelectorAll("#game_area_description").length !== 1 ||
        hasSubstantiveAboutCopy(about)) return [];
    const markerHost = about.parentElement;
    const markerContainer = markerHost?.parentElement ?? null;
    const markerFade = markerContainer?.lastElementChild ?? null;
    if (markerHost?.tagName !== "DIV" || markerHost.id !== "aboutThisGame" ||
        !hasClass(markerHost, "game_page_autocollapse") ||
        markerHost.children.length !== 1 || markerHost.firstElementChild !== about ||
        markerContainer?.tagName !== "DIV" || markerContainer.id ||
        !hasClass(markerContainer, "game_page_autocollapse_ctn") ||
        markerContainer.children.length !== 2 ||
        markerContainer.firstElementChild !== markerHost ||
        markerFade?.tagName !== "DIV" ||
        !hasClass(markerFade, "game_page_autocollapse_fade")) return [];

    const spacer = markerContainer.previousElementSibling;
    const splitContainer = spacer?.previousElementSibling ?? null;
    const reviews = splitContainer?.previousElementSibling ?? null;
    if (spacer?.tagName !== "DIV" || spacer.id !== "contentForThisGame_ctn" ||
        spacer.children.length !== 0 || hasNonWhitespace(collectParserText(spacer)) ||
        splitContainer?.tagName !== "DIV" || splitContainer.id ||
        !hasClass(splitContainer, "game_page_autocollapse_ctn") ||
        reviews?.tagName !== "DIV" || reviews.id !== "game_area_reviews" ||
        !hasClass(reviews, "game_area_description")) return [];

    const splitBody = splitContainer.firstElementChild;
    const splitFade = splitContainer.lastElementChild;
    if (splitContainer.children.length !== 2 || splitBody?.tagName !== "DIV" ||
        splitBody.id || !hasClass(splitBody, "game_page_autocollapse") ||
        splitFade?.tagName !== "DIV" ||
        !hasClass(splitFade, "game_page_autocollapse_fade")) return [];
    const sections = Array.from(splitBody.children);
    if (sections.length < 1 || sections.length > 4 ||
        sections.some((section) =>
          section.tagName !== "DIV" || section.id ||
          !hasClass(section, "game_area_description") ||
          section.querySelector("[id]") !== null ||
          !hasSubstantiveAboutCopy(section)
        )) return [];
    return sections;
  };
  const scalarLength = (value: string) => Array.from(value).length;
  const byteLength = (value: string) => new TextEncoder().encode(value).length;

  try {
    const root = document.documentElement;
    if (!root || root.tagName.toLowerCase() !== "html") {
      return { ok: false, code: "capture_structure_unavailable" };
    }
    const lang = root.getAttribute("lang");
    if (!hasNonWhitespace(lang)) {
      return { ok: false, code: "capture_structure_unavailable" };
    }
    if (asciiCaseFold(stripPythonWhitespaceEdges(lang)).split("-", 1)[0] !== "en") {
      return { ok: false, code: "page_not_english" };
    }
    const headParts: string[] = [];
    for (const link of Array.from(document.querySelectorAll("link"))) {
      const rel = link.getAttribute("rel");
      if (!hasNonWhitespace(rel) || !relContainsCanonical(rel)) continue;
      const href = link.getAttribute("href");
      if (!hasNonWhitespace(href)) continue;
      headParts.push(`<link rel="canonical" href="${escapeAttribute(href)}">`);
    }
    for (const meta of Array.from(document.querySelectorAll("meta"))) {
      const name = meta.getAttribute("name");
      const property = meta.getAttribute("property");
      const nameMatches = hasNonWhitespace(name) && asciiCaseFold(name) === "og:url";
      const propertyMatches = hasNonWhitespace(property) && asciiCaseFold(property) === "og:url";
      if (!nameMatches && !propertyMatches) continue;
      const content = meta.getAttribute("content");
      if (!hasNonWhitespace(content)) continue;
      headParts.push(`<meta property="og:url" content="${escapeAttribute(content)}">`);
    }
    const bodyParts: string[] = [];
    for (const title of Array.from(document.querySelectorAll(".apphub_AppName"))) {
      bodyParts.push(`<div class="apphub_AppName">${escapeText(collectParserText(title))}</div>`);
    }
    for (const short of Array.from(document.querySelectorAll(".game_description_snippet"))) {
      bodyParts.push(`<div class="game_description_snippet">${escapeText(collectParserText(short))}</div>`);
    }
    for (const about of Array.from(document.querySelectorAll("#game_area_description"))) {
      const splitSections = currentSplitAboutSections(about);
      const content = serializeChildren(about) +
        splitSections.map((section) => serializeChildren(section)).join("");
      bodyParts.push(`<div id="game_area_description">${content}</div>`);
    }
    const langAttribute = ` lang="${escapeAttribute(lang)}"`;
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

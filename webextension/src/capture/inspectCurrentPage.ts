import type { PageCheck } from "../core/contracts";

/** Serialized active-tab function. Reads public structure, never form values. */
export function inspectCurrentSteamPage(): PageCheck {
  const before = location.href;
  const visible = (selector: string): boolean => Array.from(document.querySelectorAll(selector)).some(element => {
    for (let node: Element | null = element; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (node.hasAttribute("hidden") || node.getAttribute("aria-hidden") === "true" ||
          style.display === "none" || style.visibility === "hidden") return false;
    }
    return true;
  });
  const fail = (code: Exclude<PageCheck, { ok: true }>["code"]): PageCheck => ({ ok: false, code });
  try {
    const url = new URL(before);
    const offline = __GMI_OFFLINE_ACCEPTANCE__ && before === "http://127.0.0.1:4179/offline-steam-product/1145360";
    if (!offline && (url.protocol !== "https:" || url.host !== "store.steampowered.com" ||
      url.username || url.password || url.search || url.hash)) return fail("unsupported_page");
    if (visible("#captcha, #captcha_entry, .g-recaptcha, #challenge-form, [data-sitekey]"))
      return fail("verification_required");
    if (url.pathname.startsWith("/login") || visible("#login_form, #loginForm, form[action*='/login']"))
      return fail("login_required");
    if (visible("#error_box, .error_ctn, #error_page")) return fail("access_failed");
    if (visible("#agecheck_form, #agecheck_form_wrapper, .agegate_birthday_selector"))
      return fail("age_check_incomplete");
    const match = /^\/app\/([1-9][0-9]{0,9})(?:\/[A-Za-z0-9_-]+)?\/$/.exec(url.pathname);
    const appId = offline ? 1_145_360 : match ? Number(match[1]) : null;
    // An agecheck URL without an actual age form is not enough to classify it.
    if (!appId || appId > 4_294_967_295) return fail("capture_structure_unavailable");
    const canonicals = Array.from(document.querySelectorAll("link")).filter(node =>
      (node.getAttribute("rel") ?? "").toLowerCase().split(/[\t\n\f\r ]+/).includes("canonical"));
    const og = Array.from(document.querySelectorAll("meta")).filter(node =>
      (node.getAttribute("property") ?? node.getAttribute("name") ?? "").toLowerCase() === "og:url");
    if (canonicals.length !== 1 || og.length !== 1) return fail("capture_structure_unavailable");
    const links = [...canonicals, ...og];
    for (const link of links) {
      const canonical = new URL(link.getAttribute("href") ?? link.getAttribute("content") ?? "");
      if (canonical.origin !== "https://store.steampowered.com" || canonical.username || canonical.password ||
          canonical.search || canonical.hash || Number(canonical.pathname.split("/")[2]) !== appId ||
          !/^\/app\/[1-9][0-9]{0,9}(?:\/[A-Za-z0-9_-]+)?\/$/.test(canonical.pathname))
        return fail("wrong_app_id");
    }
    if (!visible(".apphub_AppName") || !visible("#game_area_description") ||
        !visible(".game_description_snippet")) return fail("capture_structure_unavailable");
    // Only allowlisted public copy is inspected; forms and account widgets are ignored.
    const ignored = new Set(["SCRIPT", "STYLE", "FORM", "INPUT", "SELECT", "TEXTAREA",
      "BUTTON", "IFRAME", "NOSCRIPT", "TEMPLATE", "OBJECT", "EMBED", "SVG", "VIDEO", "AUDIO"]);
    const publicText = (node: Node): string => {
      if (node.nodeType === Node.TEXT_NODE) return node.textContent ?? "";
      if (node.nodeType !== Node.ELEMENT_NODE || ignored.has((node as Element).tagName)) return "";
      return Array.from(node.childNodes).map(publicText).join("");
    };
    const substantive = (element: Element): boolean => Array.from(element.childNodes).some(node => {
      if (node.nodeType === Node.ELEMENT_NODE && /^H[1-6]$/.test((node as Element).tagName) &&
          publicText(node).trim() === "About This Game") return false;
      return publicText(node).trim().length > 0;
    });
    const one = (selector: string): Element | null => {
      const nodes = document.querySelectorAll(selector);
      return nodes.length === 1 ? nodes[0] : null;
    };
    const titles = Array.from(document.querySelectorAll(".apphub_AppName")).map(title => publicText(title).trim());
    const short = one(".game_description_snippet"), about = one("#game_area_description");
    // Steam keeps desktop and responsive titles in the same document. The
    // existing capsule parser accepts at most two identical, nonempty titles.
    if (titles.length < 1 || titles.length > 2 || titles.some(title => !title || title !== titles[0]) ||
        !short || !about || !publicText(short).trim())
      return fail("capture_structure_unavailable");
    if (!substantive(about)) {
      // The existing capsule parser accepts this one bounded split-About layout.
      const host = about.parentElement, container = host?.parentElement;
      const spacer = container?.previousElementSibling, split = spacer?.previousElementSibling;
      const reviews = split?.previousElementSibling, body = split?.firstElementChild;
      const has = (element: Element | null | undefined, css: string) =>
        element?.tagName === "DIV" && element.classList.contains(css);
      if (host?.id !== "aboutThisGame" || !has(host, "game_page_autocollapse") ||
          host.children.length !== 1 || !has(container, "game_page_autocollapse_ctn") || container!.id ||
          container!.children.length !== 2 || !has(container!.lastElementChild, "game_page_autocollapse_fade") ||
          spacer?.id !== "contentForThisGame_ctn" || spacer.tagName !== "DIV" || spacer.children.length || publicText(spacer).trim() ||
          !has(split, "game_page_autocollapse_ctn") || split!.id || split!.children.length !== 2 ||
          !has(split!.lastElementChild, "game_page_autocollapse_fade") ||
          reviews?.id !== "game_area_reviews" || !has(reviews, "game_area_description") ||
          !has(body, "game_page_autocollapse") || body!.id) return fail("capture_structure_unavailable");
      const sections = Array.from(body!.children);
      if (sections.length < 1 || sections.length > 4 || sections.some(section =>
        !has(section, "game_area_description") || section.id || section.querySelector("[id]") || !substantive(section)))
        return fail("capture_structure_unavailable");
    }
    if (document.documentElement.lang.trim().toLowerCase().split("-")[0] !== "en")
      return fail("page_not_english");
    if (location.href !== before) return fail("page_navigated");
    return { ok: true, appId, pageUrl: before };
  } catch { return fail("capture_structure_unavailable"); }
}

import type { PageIdentity, PageIdentityAdapter } from "./contracts";

const UINT32_MAX = 4_294_967_295;
const PRODUCT_PATH = /^\/app\/([1-9][0-9]{0,9})(?:\/([A-Za-z0-9_-]+))?\/$/;

export function validateSteamProductPageUrl(rawUrl: string): PageIdentity | null {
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
  const match = PRODUCT_PATH.exec(parsed.pathname);
  if (!match) return null;
  const appId = Number(match[1]);
  if (!Number.isSafeInteger(appId) || appId <= 0 || appId > UINT32_MAX) return null;
  return { appId, pageUrl: rawUrl };
}

export const productionPageIdentityAdapter: PageIdentityAdapter = {
  resolve: validateSteamProductPageUrl
};
import type { PageIdentityAdapter } from "../core/contracts";

export const OFFLINE_FIXTURE_URL =
  "http://127.0.0.1:4179/offline-steam-product/1145360" as const;

export const offlineAcceptancePageIdentityAdapter: PageIdentityAdapter = {
  resolve(rawUrl) {
    return rawUrl === OFFLINE_FIXTURE_URL
      ? {
          appId: 1_145_360,
          pageUrl: "https://store.steampowered.com/app/1145360/synthetic-quest/"
        }
      : null;
  }
};
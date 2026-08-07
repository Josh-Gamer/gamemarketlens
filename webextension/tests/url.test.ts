import { describe, expect, it } from "vitest";

import { validateSteamProductPageUrl } from "../src/core/url";

const appId = 1_145_360;

describe("production Steam product-page URL", () => {
  it.each([
    "https://store.steampowered.com/app/1145360/",
    "https://store.steampowered.com/app/1145360/Synthetic_Quest-2/"
  ])("accepts %s", (value) => {
    expect(validateSteamProductPageUrl(value)).toEqual({ appId, pageUrl: value });
  });

  it.each([
    "http://store.steampowered.com/app/1145360/",
    "https://STORE.steampowered.com/app/1145360/",
    "https://store.steampowered.com:443/app/1145360/",
    "https://user@store.steampowered.com/app/1145360/",
    "https://store.steampowered.com/app/1145360/?x=1",
    "https://store.steampowered.com/app/1145360/#x",
    "https://store.steampowered.com/app/1145360",
    "https://store.steampowered.com/agecheck/app/1145360/",
    "https://store.steampowered.com/login/",
    "https://store.steampowered.com/account/",
    "https://store.steampowered.com/search/",
    "https://steamcommunity.com/app/1145360/",
    "https://store.steampowered.com/app/1%31/",
    "https://store.steampowered.com/app/1145360/bad.slug/",
    "https://store.steampowered.com/app/4294967296/",
    "https://store.steampowered.com/app/0/"
  ])("rejects %s", (value) => {
    expect(validateSteamProductPageUrl(value)).toBeNull();
  });
});
import { readGmiPairingMarker } from "../bridge/readMarker";
import { LOCAL_GMI_TAB_PATTERNS as GMI_TAB_PATTERNS } from "../core/contracts";
import { parsePairingMarker } from "../core/marker";

/** Self-contained injected read; no marker values or other page content leave the tab. */
export function readOfflineTargetState() {
  const origin = window.location.origin;
  if (origin !== "http://127.0.0.1:5173" && origin !== "https://g18f.localhost:8443") {
    return { exactOrigin: false, markerPresent: false, visible: false };
  }
  return {
    exactOrigin: true,
    markerPresent: document.getElementById("gmi-steam-page-handoff-marker") !== null,
    visible: document.visibilityState === "visible"
  };
}

export async function collectOfflineAcceptanceDiagnostics(): Promise<string> {
  const permissionGranted = await chrome.permissions.contains({ origins: [...GMI_TAB_PATTERNS] });
  const tabs = await chrome.tabs.query({ url: [...GMI_TAB_PATTERNS] });
  const tabIds = tabs.flatMap((tab) => typeof tab.id === "number" ? [tab.id] : []);
  let markerReadCount = 0;
  let originMatchCount = 0;
  let stateReadCount = 0;
  let markerElementCount = 0;
  let visibleTargetCount = 0;
  let validMarkerCount = 0;
  for (const tabId of tabIds) {
    try {
      const results = await chrome.scripting.executeScript({
        target: { tabId },
        func: readGmiPairingMarker
      });
      if (results.length === 1 && results[0].frameId === 0) {
        markerReadCount += 1;
        if (parsePairingMarker(results[0].result) !== null) validMarkerCount += 1;
      }
      const states = await chrome.scripting.executeScript({
        target: { tabId },
        func: readOfflineTargetState
      });
      if (states.length === 1 && states[0].frameId === 0) {
        stateReadCount += 1;
        const state = states[0].result;
        if (state?.exactOrigin === true) originMatchCount += 1;
        if (state?.markerPresent === true) markerElementCount += 1;
        if (state?.visible === true) visibleTargetCount += 1;
      }
    } catch {
      // Count-only offline diagnostics intentionally disclose no tab or marker data.
    }
  }
  return `Offline diagnostics v2 — exact GameMarketLens permission: ${permissionGranted ? "granted" : "missing"}; exact-query tab IDs: ${tabIds.length}; marker reads: ${markerReadCount}; valid markers: ${validMarkerCount}; state reads: ${stateReadCount}; exact origins: ${originMatchCount}; marker elements: ${markerElementCount}; visible targets: ${visibleTargetCount}.`;
}

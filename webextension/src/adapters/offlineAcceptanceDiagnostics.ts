import { readGmiPairingMarker } from "../bridge/readMarker";
import { GMI_TAB_PATTERN } from "../core/contracts";
import { parsePairingMarker } from "../core/marker";

export async function collectOfflineAcceptanceDiagnostics(): Promise<string> {
  const permissionGranted = await chrome.permissions.contains({ origins: [GMI_TAB_PATTERN] });
  const tabs = await chrome.tabs.query({ url: GMI_TAB_PATTERN });
  const tabIds = tabs.flatMap((tab) => typeof tab.id === "number" ? [tab.id] : []);
  let markerReadCount = 0;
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
    } catch {
      // Count-only offline diagnostics intentionally disclose no tab or marker data.
    }
  }
  return `Offline diagnostics — exact GMI permission: ${permissionGranted ? "granted" : "missing"}; exact-query tab IDs: ${tabIds.length}; marker reads: ${markerReadCount}; valid markers: ${validMarkerCount}.`;
}

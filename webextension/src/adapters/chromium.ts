import { postCaptureToGmi } from "../bridge/postCapture";
import { readGmiPairingMarker } from "../bridge/readMarker";
import { captureCurrentSteamPage } from "../capture/captureCurrentPage";
import {
  GMI_TAB_PATTERNS,
  type BridgeMessage,
  type CaptureAttempt,
  type HandoffPort,
  type TabReference
} from "../core/contracts";

function tabReference(tab: chrome.tabs.Tab): TabReference | null {
  return typeof tab.id === "number" && typeof tab.url === "string"
    ? { id: tab.id, url: tab.url }
    : null;
}

function gmiTabReference(
  tab: chrome.tabs.Tab
): Pick<TabReference, "id"> | null {
  return typeof tab.id === "number" ? { id: tab.id } : null;
}

export const chromiumHandoffPort: HandoffPort = {
  async activeTab() {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    return tabs.length === 1 ? tabReference(tabs[0]) : null;
  },
  async capture(tabId) {
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: captureCurrentSteamPage
    });
    if (results.length !== 1 || results[0].frameId !== 0 || !results[0].result) {
      return { ok: false, code: "capture_structure_unavailable" };
    }
    return results[0].result as CaptureAttempt;
  },
  async gmiTabs() {
    const tabs = await chrome.tabs.query({ url: [...GMI_TAB_PATTERNS] });
    return tabs.map(gmiTabReference).filter(
      (value): value is Pick<TabReference, "id"> => value !== null
    );
  },
  async marker(tabId) {
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: readGmiPairingMarker
    });
    return results.length === 1 && results[0].frameId === 0 ? results[0].result : null;
  },
  async post(tabId, message: BridgeMessage) {
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: postCaptureToGmi,
      args: [message]
    });
    if (results.length !== 1 || results[0].frameId !== 0) throw new Error("Bridge interrupted");
  }
};
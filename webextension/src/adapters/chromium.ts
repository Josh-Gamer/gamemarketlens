import { postCaptureToGmi } from "../bridge/postCapture";
import { readGmiPairingMarker } from "../bridge/readMarker";
import { inspectCurrentSteamPage } from "../capture/inspectCurrentPage";
import { captureCurrentSteamPage } from "../capture/captureCurrentPage";
import {
  gmiTarget,
  type GmiTarget,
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

export function createChromiumHandoffPort(targetId: GmiTarget["id"]): HandoffPort {
  const target = gmiTarget(targetId);
  if (!target || (__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted")) {
    throw new Error("Unsupported GameMarketLens target.");
  }
  const origin = target.origin;
  const origins = [`${origin}/*`];
  async function permission(): Promise<void> {
    if (!await chrome.permissions.contains({ origins })) {
      throw new Error("Selected GameMarketLens permission unavailable.");
    }
  }
  return {
  async activeTab() {
    await permission();
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    return tabs.length === 1 ? tabReference(tabs[0]) : null;
  },
  async inspect(tabId) {
    await permission();
    const results = await chrome.scripting.executeScript({
      target: { tabId }, func: inspectCurrentSteamPage
    });
    if (results.length !== 1 || results[0].frameId !== 0 || !results[0].result) {
      return { ok: false, code: "capture_structure_unavailable" };
    }
    return results[0].result;
  },
  async capture(tabId) {
    await permission();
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
    await permission();
    const tabs = await chrome.tabs.query({ url: origins });
    return tabs.map(gmiTabReference).filter(
      (value): value is Pick<TabReference, "id"> => value !== null
    );
  },
  async marker(tabId) {
    await permission();
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: readGmiPairingMarker,
      args: [origin]
    });
    return results.length === 1 && results[0].frameId === 0 ? results[0].result : null;
  },
  async post(tabId, message: BridgeMessage) {
    await permission();
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: postCaptureToGmi,
      args: [message, origin]
    });
    if (results.length !== 1 || results[0].frameId !== 0) throw new Error("Bridge interrupted");
    return results[0].result === true;
  }
  };
}
export const chromiumHandoffPort = createChromiumHandoffPort("local");
import { createChromiumHandoffPort } from "./chromium";
import { GMI_TARGETS, type HandoffPort } from "../core/contracts";

/** Explicit action only. Reuses grants; never requests new browser permissions. */
export async function existingPairedTargetPort(): Promise<HandoffPort | null> {
  const ports: HandoffPort[] = [];
  for (const target of GMI_TARGETS) {
    if (__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted") continue;
    if (await chrome.permissions.contains({ origins: [target.origin + "/*"] }))
      ports.push(createChromiumHandoffPort(target.id));
  }
  if (!ports.length) return null;
  const byTab = new Map<number, HandoffPort>();
  return {
    activeTab: () => ports[0].activeTab(),
    inspect: id => ports[0].inspect(id),
    capture: id => ports[0].capture(id),
    async gmiTabs() {
      byTab.clear();
      for (const port of ports) for (const tab of await port.gmiTabs()) {
        if (byTab.size >= 12) throw new Error("Too many GameMarketLens tabs; choose an exact target.");
        byTab.set(tab.id, port);
      }
      return [...byTab.keys()].map(id => ({ id }));
    },
    marker: id => byTab.get(id)?.marker(id) ?? Promise.resolve(null),
    post: (id, message) => byTab.get(id)?.post(id, message) ?? Promise.resolve(false)
  };
}

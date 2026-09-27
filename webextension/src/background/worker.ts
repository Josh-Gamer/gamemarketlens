import { createChromiumHandoffPort } from "../adapters/chromium";
import { existingPairedTargetPort } from "../adapters/pairedTarget";
import { gmiTarget, type GmiTarget } from "../core/contracts";
import { performExplicitSend } from "../core/orchestrator";
import { pageIdentityAdapter } from "#page-identity";

const ACTION = "gmi.send-current-steam-page.v1" as const;

const CHECK_ACTION = "gmi.check-current-steam-page.v1" as const;

function isSendAction(value: unknown): value is {
  action: typeof ACTION | typeof CHECK_ACTION; target: GmiTarget["id"] | "paired"
} {
  if (typeof value !== "object" || value === null || Array.isArray(value) ||
      Object.keys(value).length !== 2 || !Object.hasOwn(value, "target")) return false;
  const candidate = value as { action?: unknown; target?: unknown };
  const target = gmiTarget(candidate.target);
  return (candidate.action === ACTION || candidate.action === CHECK_ACTION) &&
    (candidate.target === "paired" || (target !== null &&
      !(__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted")));
}

let sending = false;
chrome.runtime.onMessage.addListener((message: unknown, _sender, sendResponse) => {
  if (!isSendAction(message) || sending) return false;
  sending = true;
  void (async () => {
    const port = message.target === "paired" ? await existingPairedTargetPort() :
      createChromiumHandoffPort(message.target);
    return port ? performExplicitSend(port, pageIdentityAdapter, Date.now, message.action === CHECK_ACTION) :
      { ok: false, code: "no_paired_gmi_tab", message: "No previously permitted GameMarketLens target is available. Select your exact GameMarketLens destination, then check explicitly." };
  })().then(sendResponse, () => sendResponse({
    ok: false, code: "worker_interrupted",
    message: "The action was interrupted. Check GameMarketLens before sending again; no automatic retry occurred."
  })).finally(() => { sending = false; });
  return true;
});
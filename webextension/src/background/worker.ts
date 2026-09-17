import { createChromiumHandoffPort } from "../adapters/chromium";
import { gmiTarget, type GmiTarget } from "../core/contracts";
import { performExplicitSend } from "../core/orchestrator";
import { pageIdentityAdapter } from "#page-identity";

const ACTION = "gmi.send-current-steam-page.v1" as const;

function isSendAction(value: unknown): value is { action: typeof ACTION; target: GmiTarget["id"] } {
  if (typeof value !== "object" || value === null || Array.isArray(value) ||
      Object.keys(value).length !== 2 || !Object.hasOwn(value, "target")) return false;
  const candidate = value as { action?: unknown; target?: unknown };
  const target = gmiTarget(candidate.target);
  return candidate.action === ACTION && target !== null &&
    !(__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted");
}

let sending = false;
chrome.runtime.onMessage.addListener((message: unknown, _sender, sendResponse) => {
  if (!isSendAction(message) || sending) return false;
  sending = true;
  void performExplicitSend(createChromiumHandoffPort(message.target), pageIdentityAdapter)
    .then(sendResponse).finally(() => { sending = false; });
  return true;
});
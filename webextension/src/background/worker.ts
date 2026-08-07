import { chromiumHandoffPort } from "../adapters/chromium";
import { performExplicitSend } from "../core/orchestrator";
import { pageIdentityAdapter } from "#page-identity";

const ACTION = "gmi.send-current-steam-page.v1" as const;

function isSendAction(value: unknown): value is { action: typeof ACTION } {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === 1 && Object.keys(value)[0] === "action" &&
    (value as { action?: unknown }).action === ACTION;
}

chrome.runtime.onMessage.addListener((message: unknown, _sender, sendResponse) => {
  if (!isSendAction(message)) return false;
  void performExplicitSend(chromiumHandoffPort, pageIdentityAdapter).then(sendResponse);
  return true;
});
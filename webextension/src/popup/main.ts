import "./popup.css";

import { GMI_TARGETS, gmiTarget, type SendResult } from "../core/contracts";

const SEND_ACTION = "gmi.send-current-steam-page.v1" as const;
const button = document.getElementById("send-page");
const status = document.getElementById("status");
const selection = document.getElementById("gmi-target");
if (selection instanceof HTMLSelectElement) {
  for (const target of GMI_TARGETS) {
    if (__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted") continue;
    const option = document.createElement("option");
    option.value = target.id; option.textContent = target.name;
    selection.append(option);
  }
  selection.value = __GMI_OFFLINE_ACCEPTANCE__ ? "local" : "hosted";
}

function setStatus(message: string): void {
  if (status) status.textContent = message;
}

if (button instanceof HTMLButtonElement) {
  button.addEventListener("click", () => {
    if (button.disabled || !(selection instanceof HTMLSelectElement)) return;
    const target = gmiTarget(selection.value);
    if (!target || (__GMI_OFFLINE_ACCEPTANCE__ && target.id === "hosted")) return;
    button.disabled = true;
    selection.disabled = true;
    setStatus(`Requesting access only to ${target.name} for this explicit Send action.`);
    void (async () => {
      try {
        const granted = await chrome.permissions.request({ origins: [`${target.origin}/*`] });
        if (!granted) {
          setStatus("GMI permission denied. Nothing was captured or sent.");
          return;
        }
        const response = await chrome.runtime.sendMessage({ action: SEND_ACTION, target: target.id }) as SendResult;
        if (!response || typeof response.message !== "string") {
          setStatus("The extension action was interrupted. Explicitly press Send again.");
          return;
        }
        if (__GMI_OFFLINE_ACCEPTANCE__ && response.code === "no_paired_gmi_tab") {
          const { collectOfflineAcceptanceDiagnostics } = await import(
            "../adapters/offlineAcceptanceDiagnostics"
          );
          const diagnostics = await collectOfflineAcceptanceDiagnostics();
          setStatus(`${response.message} ${diagnostics}`);
          return;
        }
        setStatus(response.message);
      } catch {
        setStatus("The extension action was interrupted. Explicitly press Send again.");
      } finally {
        button.disabled = false;
        selection.disabled = false;
      }
    })();
  });
}

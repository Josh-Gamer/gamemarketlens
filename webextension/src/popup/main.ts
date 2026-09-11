import "./popup.css";

import { GMI_TAB_PATTERNS, type SendResult } from "../core/contracts";

const SEND_ACTION = "gmi.send-current-steam-page.v1" as const;
const button = document.getElementById("send-page");
const status = document.getElementById("status");

function setStatus(message: string): void {
  if (status) status.textContent = message;
}

if (button instanceof HTMLButtonElement) {
  button.addEventListener("click", () => {
    button.disabled = true;
    setStatus("Requesting exact local GMI-tab access for this explicit Send action.");
    void (async () => {
      try {
        const granted = await chrome.permissions.request({ origins: [...GMI_TAB_PATTERNS] });
        if (!granted) {
          setStatus("GMI permission denied. Nothing was captured or sent.");
          return;
        }
        const response = await chrome.runtime.sendMessage({ action: SEND_ACTION }) as SendResult;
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
      }
    })();
  });
}

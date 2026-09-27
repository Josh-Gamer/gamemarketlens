import "./popup.css";

import { GMI_TARGETS, gmiTarget, type SendResult } from "../core/contracts";

const SEND_ACTION = "gmi.send-current-steam-page.v1" as const;
const button = document.getElementById("send-page");
const checkButton = document.getElementById("check-page");
const status = document.getElementById("status");
const selection = document.getElementById("gmi-target");
const localSetup = document.getElementById("local-setup");
const localToggle = document.getElementById("enable-local-targets");
if (localSetup instanceof HTMLElement) localSetup.hidden = __GMI_OFFLINE_ACCEPTANCE__;
function visibleTarget(target: { id: string }): boolean {
  if (__GMI_OFFLINE_ACCEPTANCE__) return target.id !== "hosted";
  return target.id === "hosted" || (localToggle instanceof HTMLInputElement && localToggle.checked);
}
function renderTargets(): void {
  if (!(selection instanceof HTMLSelectElement)) return;
  const previous = selection.value;
  selection.replaceChildren();
  for (const target of GMI_TARGETS) {
    if (!visibleTarget(target)) continue;
    const option = document.createElement("option");
    option.value = target.id; option.textContent = target.name;
    selection.append(option);
  }
  const paired = document.createElement("option");
  paired.value = "paired"; paired.textContent = "Reuse an existing GameMarketLens pairing";
  selection.prepend(paired);
  selection.value = Array.from(selection.options).some(option => option.value === previous)
    ? previous : __GMI_OFFLINE_ACCEPTANCE__ ? "paired" : "hosted";
}
renderTargets();
if (localToggle instanceof HTMLInputElement) localToggle.addEventListener("change", renderTargets);

function setStatus(message: string): void {
  if (status) status.textContent = message;
}

for (const actionButton of [button, checkButton]) {
  if (!(actionButton instanceof HTMLButtonElement) || !(button instanceof HTMLButtonElement)) continue;
  actionButton.addEventListener("click", () => {
    if (button.disabled || !(selection instanceof HTMLSelectElement)) return;
    const target = gmiTarget(selection.value);
    const paired = selection.value === "paired";
    if (!paired && (!target || !visibleTarget(target))) return;
    button.disabled = true;
    if (checkButton instanceof HTMLButtonElement) checkButton.disabled = true;
    selection.disabled = true;
    if (localToggle instanceof HTMLInputElement) localToggle.disabled = true;
    const checkOnly = actionButton === checkButton;
    setStatus(checkOnly ? "Checking current page and pairing…" : "Sending… Waiting for GameMarketLens receipt.");
    void (async () => {
      try {
        const origins = target ? [`${target.origin}/*`] : [];
        const granted = paired || (target !== null &&
          (await chrome.permissions.contains({ origins }) ||
            await chrome.permissions.request({ origins })));
        if (!granted) {
          setStatus("GameMarketLens permission denied. Nothing was captured or sent.");
          return;
        }
        const response = await chrome.runtime.sendMessage({
          action: checkOnly ? "gmi.check-current-steam-page.v1" : SEND_ACTION,
          target: paired ? "paired" : target!.id
        }) as SendResult;
        if (!response || typeof response.message !== "string") {
          setStatus("The extension action was interrupted. Check GameMarketLens for receipt before preparing a fresh pairing.");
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
        setStatus("The extension action was interrupted. Check GameMarketLens for receipt before preparing a fresh pairing.");
      } finally {
        button.disabled = false;
        if (checkButton instanceof HTMLButtonElement) checkButton.disabled = false;
        selection.disabled = false;
        if (localToggle instanceof HTMLInputElement) localToggle.disabled = false;
      }
    })();
  });
}

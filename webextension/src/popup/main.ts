import "./popup.css";

import { GMI_TARGETS, gmiTarget } from "../core/contracts";
import {
  isCopyKey, isSendCode, popupCopy, popupLocale, statusCopy, targetCopy,
  type PopupLocale, type PopupStatus
} from "./copy";

const SEND_ACTION = "gmi.send-current-steam-page.v1" as const;
const button = document.getElementById("send-page");
const checkButton = document.getElementById("check-page");
const status = document.getElementById("status");
const selection = document.getElementById("gmi-target");
const localSetup = document.getElementById("local-setup");
const localToggle = document.getElementById("enable-local-targets");
const language = document.getElementById("popup-language");
let locale: PopupLocale = popupLocale(navigator.languages);
let currentStatus: PopupStatus = "initial";
let diagnostic = "";
let pending = false;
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
    option.value = target.id; option.textContent = targetCopy[locale][target.id];
    selection.append(option);
  }
  const paired = document.createElement("option");
  paired.value = "paired"; paired.textContent = targetCopy[locale].paired;
  selection.prepend(paired);
  selection.value = Array.from(selection.options).some(option => option.value === previous)
    ? previous : __GMI_OFFLINE_ACCEPTANCE__ ? "paired" : "hosted";
}
function renderStatus(): void {
  if (!status) return;
  status.textContent = statusCopy[locale][currentStatus] + (diagnostic ? ` ${diagnostic}` : "");
  status.dataset.tone = ["sent", "ready"].includes(currentStatus) ? "success" :
    ["initial", "checking", "sending"].includes(currentStatus) ? "neutral" : "attention";
}

function setStatus(code: PopupStatus, detail = ""): void {
  currentStatus = code;
  diagnostic = detail;
  renderStatus();
}

function renderLocale(): void {
  document.documentElement.lang = locale;
  document.title = `GameMarketLens — ${popupCopy[locale].title}`;
  for (const element of document.querySelectorAll<HTMLElement>("[data-popup-copy]")) {
    const key = element.dataset.popupCopy;
    if (key && isCopyKey(key)) element.textContent = popupCopy[locale][key];
  }
  if (language instanceof HTMLSelectElement) language.value = locale;
  renderTargets();
  renderStatus();
}

renderLocale();
if (localToggle instanceof HTMLInputElement) localToggle.addEventListener("change", renderTargets);
if (language instanceof HTMLSelectElement) language.addEventListener("change", () => {
  if (pending) { language.value = locale; return; }
  if (language.value === "en" || language.value === "zh-CN" || language.value === "zh-TW") {
    locale = language.value;
    renderLocale();
  }
});

for (const actionButton of [button, checkButton]) {
  if (!(actionButton instanceof HTMLButtonElement) || !(button instanceof HTMLButtonElement)) continue;
  actionButton.addEventListener("click", () => {
    if (button.disabled || !(selection instanceof HTMLSelectElement)) return;
    const target = gmiTarget(selection.value);
    const paired = selection.value === "paired";
    if (!paired && (!target || !visibleTarget(target))) return;
    const restoreFocus = document.activeElement === actionButton;
    pending = true;
    button.disabled = true;
    if (language instanceof HTMLSelectElement) language.disabled = true;
    if (checkButton instanceof HTMLButtonElement) checkButton.disabled = true;
    selection.disabled = true;
    if (localToggle instanceof HTMLInputElement) localToggle.disabled = true;
    const checkOnly = actionButton === checkButton;
    setStatus(checkOnly ? "checking" : "sending");
    void (async () => {
      try {
        const origins = target ? [`${target.origin}/*`] : [];
        const granted = paired || (target !== null &&
          (await chrome.permissions.contains({ origins }) ||
            await chrome.permissions.request({ origins })));
        if (!granted) {
          setStatus("permissionDenied");
          return;
        }
        const response: unknown = await chrome.runtime.sendMessage({
          action: checkOnly ? "gmi.check-current-steam-page.v1" : SEND_ACTION,
          target: paired ? "paired" : target!.id
        });
        if (typeof response !== "object" || response === null || !("code" in response) ||
            !isSendCode(response.code) || !("ok" in response) ||
            response.ok !== (response.code === "sent" || response.code === "ready")) {
          setStatus("worker_interrupted");
          return;
        }
        if (__GMI_OFFLINE_ACCEPTANCE__ && response.code === "no_paired_gmi_tab") {
          const { collectOfflineAcceptanceDiagnostics } = await import(
            "../adapters/offlineAcceptanceDiagnostics"
          );
          const diagnostics = await collectOfflineAcceptanceDiagnostics();
          setStatus(response.code, diagnostics);
          return;
        }
        setStatus(response.code);
      } catch {
        setStatus("worker_interrupted");
      } finally {
        pending = false;
        button.disabled = false;
        if (language instanceof HTMLSelectElement) language.disabled = false;
        if (checkButton instanceof HTMLButtonElement) checkButton.disabled = false;
        selection.disabled = false;
        if (localToggle instanceof HTMLInputElement) localToggle.disabled = false;
        if (restoreFocus && document.activeElement === document.body) {
          actionButton.focus({ preventScroll: true });
        }
      }
    })();
  });
}

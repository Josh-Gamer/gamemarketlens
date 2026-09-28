// shadcn/ui Base UI composition (MIT), with immediate private-portal destruction.
import { Dialog as Primitive } from "@base-ui/react/dialog";
import { CSPProvider } from "@base-ui/react/csp-provider";
import { X } from "lucide-react";
import { useContext, useLayoutEffect, useRef, useSyncExternalStore, type HTMLAttributes, type ReactNode } from "react";
import type { AccountSession } from "../../accountSession";
import { PortalSessionContext } from "./privacy";
import { cn } from "./utils";
import { UiElement } from "../../i18n/InterfaceLanguage";

type Props = Omit<HTMLAttributes<HTMLDivElement>, "onChange"> & {
  open: boolean; onClose?: (event: unknown, reason: "escapeKeyDown" | "backdropClick") => void;
  fullWidth?: boolean; maxWidth?: "sm" | "md" | "lg" | false;
  drawer?: boolean; disableRestoreFocus?: boolean; initialFocusId?: string;
  slotProps?: { paper?: { className?: string; elevation?: number }; transition?: { onExited?: () => void } };
};
export function Dialog(props: Props) {
  const account = useContext(PortalSessionContext);
  return account ? <PrivateDialog {...props} account={account} /> : <DialogSurface {...props} />;
}
function PrivateDialog({ account, ...props }: Props & { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  const admission = useRef<{ epoch: number; observation: number } | null>(null);
  if (!props.open) admission.current = null;
  else if (!admission.current) admission.current = { epoch: state.epoch, observation: state.observation };
  const admitted = !props.open || (state.status === "authenticated" && state.epoch === admission.current?.epoch && state.observation === admission.current?.observation);
  useLayoutEffect(() => {
    if (admitted) return;
    props.onClose?.(undefined, "escapeKeyDown");
    document.getElementById("account-session-status")?.focus({ preventScroll: true });
  }, [admitted, props.onClose]);
  return admitted ? <DialogSurface {...props} account={account} /> : null;
}
function DialogSurface({ open, onClose, disableRestoreFocus, initialFocusId, drawer, fullWidth: _fullWidth, maxWidth: _maxWidth, slotProps, className, children, account, ...props }: Props & { account?: AccountSession }) {
  const popup = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);
  const openedCycle = useRef(false);
  if (open) openedCycle.current = true;
  const opener = useRef<HTMLElement | null>(null);
  const observation = useRef(account?.snapshot());
  if (open && !wasOpen.current) {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    observation.current = account?.snapshot();
  }
  useLayoutEffect(() => {
    wasOpen.current = open;
  }, [open]);
  function finalFocus() {
    if (disableRestoreFocus) return false;
    const state = account?.snapshot();
    if (state && (state.status !== "authenticated" || state.epoch !== observation.current?.epoch || state.observation !== observation.current?.observation)) return false;
    const node = opener.current;
    return node?.isConnected && !node.closest("[hidden], [inert], [aria-hidden='true']") ? node : false;
  }
  return <CSPProvider disableStyleElements><Primitive.Root open={open} modal onOpenChange={(next, details) => {
    if (!next) onClose?.(details.event, details.reason === "escape-key" ? "escapeKeyDown" : "backdropClick");
  }} onOpenChangeComplete={next => {
    if (!next && openedCycle.current) {
      openedCycle.current = false;
      // Base UI releases its modal background before the owner's guarded return.
      queueMicrotask(() => slotProps?.transition?.onExited?.());
    }
  }}><Primitive.Portal>
    <Primitive.Backdrop className="gml-dialog-backdrop" />
    <Primitive.Popup {...props} ref={popup} className={cn("gml-dialog", drawer && "gml-drawer", slotProps?.paper?.className, className)}
      initialFocus={() => {
        const requested = initialFocusId ? document.getElementById(initialFocusId) : null;
        if (requested && popup.current?.contains(requested)) return requested;
        const buttons = [...(popup.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") ?? [])];
        return buttons.find(node => /^(cancel|keep|go back|close|取消|保留|返回|关闭)/i.test(node.textContent?.trim() ?? "")) ?? popup.current;
      }} finalFocus={finalFocus}>
      {children}
      <UiElement as={Primitive.Close} textProps={["aria-label"]} className="gml-dialog-close" aria-label="Close dialog"><X size={18} aria-hidden="true" /></UiElement>
    </Primitive.Popup>
  </Primitive.Portal></Primitive.Root></CSPProvider>;
}
export function DialogTitle({ component: _component, className, ...props }: HTMLAttributes<HTMLHeadingElement> & { component?: string }) {
  return <Primitive.Title className={cn("gml-dialog-title", className)} {...props} />;
}
export function DialogContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("gml-dialog-content", className)} {...props} />;
}
export function DialogContentText({ component = "p", className, children, ...props }: HTMLAttributes<HTMLParagraphElement> & { component?: "p" | "div"; children?: ReactNode }) {
  return <Primitive.Description render={component === "div" ? <div /> : <p />} className={cn("gml-dialog-description", className)} {...props}>{children}</Primitive.Description>;
}
export function DialogActions({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("gml-dialog-actions", className)} {...props} />;
}
export default Dialog;

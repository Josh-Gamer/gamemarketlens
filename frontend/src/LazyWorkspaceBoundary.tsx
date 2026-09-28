import {
  Component,
  type ErrorInfo,
  type ReactNode,
  Suspense,
  useEffect,
  useRef
} from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";

import shellStyles from "./styles/app-shell.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import { UiText } from "./i18n/InterfaceLanguage";

export interface NavigationFocusRequest {
  fallbackId: string;
  preferredElement?: HTMLElement | null;
  revision: number;
  scroll?: boolean;
}

export function useNavigationFocusRequest(
  active: boolean,
  request: NavigationFocusRequest | null
): void {
  const handledRevision = useRef(0);

  useEffect(() => {
    if (!active || !request || request.revision <= handledRevision.current) return;
    const preferred = request.preferredElement;
    const target = preferred?.isConnected && !preferred.closest("[hidden]")
      ? preferred
      : document.getElementById(request.fallbackId);
    if (!target || target.closest("[hidden]")) return;
    if (request.scroll) target.scrollIntoView?.({ block: "start" });
    target.focus({ preventScroll: Boolean(request.scroll) });
    handledRevision.current = request.revision;
  }, [active, request]);
}

function ResolvedWorkspace({
  active,
  children,
  focusRequest
}: {
  active: boolean;
  children: ReactNode;
  focusRequest: NavigationFocusRequest | null;
}) {
  useNavigationFocusRequest(active, focusRequest);
  return children;
}

function WorkspaceLoading({ label }: { label: string }) {
  return <Card
    aria-busy="true"
    aria-live="polite"
    className={[cardStyles.panel, shellStyles.resultLoading].join(" ")}
    component="section"
    role="status"
  >
    <Typography component="p"><UiText text={"Loading "} /><UiText text={label} />…</Typography>
  </Card>;
}

function WorkspaceLoadError({
  active,
  boundaryId,
  onReturn,
  returnLabel
}: {
  active: boolean;
  boundaryId: string;
  onReturn: () => void;
  returnLabel: string;
}) {
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (active) heading.current?.focus();
  }, [active]);

  return <Card className={cardStyles.panel} component="section" role="alert">
    <Typography component="h2" id={`${boundaryId}-load-error`} ref={heading} tabIndex={-1} variant="h2"><UiText text={"This workspace could not be loaded"} /></Typography>
    <Typography component="p"><UiText text={"The primary research workspace is still available. No backend or provider request was sent by this loading failure."} /></Typography>
    <Button
      className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
      onClick={onReturn}
      type="button"
    >
      <UiText text={returnLabel} />
    </Button>
  </Card>;
}

interface WorkspaceErrorBoundaryProps {
  active: boolean;
  boundaryId: string;
  children: ReactNode;
  onReturn: () => void;
  returnLabel: string;
}

class WorkspaceErrorBoundary extends Component<WorkspaceErrorBoundaryProps, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true };
  }

  componentDidCatch(_error: unknown, _info: ErrorInfo): void {
    // The visible error intentionally excludes exception, URL, chunk, and stack details.
  }

  render(): ReactNode {
    if (this.state.failed) {
      return <WorkspaceLoadError
        active={this.props.active}
        boundaryId={this.props.boundaryId}
        onReturn={this.props.onReturn}
        returnLabel={this.props.returnLabel}
      />;
    }
    return this.props.children;
  }
}

export function LazyWorkspaceBoundary({
  active,
  boundaryId,
  children,
  focusRequest = null,
  label,
  onReturn,
  returnLabel
}: {
  active: boolean;
  boundaryId: string;
  children: ReactNode;
  focusRequest?: NavigationFocusRequest | null;
  label: string;
  onReturn: () => void;
  returnLabel: string;
}) {
  return <div data-lazy-workspace={boundaryId} hidden={!active}>
    <WorkspaceErrorBoundary
      active={active}
      boundaryId={boundaryId}
      onReturn={onReturn}
      returnLabel={returnLabel}
    >
      <Suspense fallback={<WorkspaceLoading label={label} />}>
        <ResolvedWorkspace active={active} focusRequest={focusRequest}>
          {children}
        </ResolvedWorkspace>
      </Suspense>
    </WorkspaceErrorBoundary>
  </div>;
}

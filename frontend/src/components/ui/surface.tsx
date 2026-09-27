import { createElement, type HTMLAttributes, type JSX, type Ref } from "react";
import { cn } from "./utils";

type SurfaceProps = HTMLAttributes<HTMLElement> & {
  component?: keyof JSX.IntrinsicElements; ref?: Ref<HTMLElement>; elevation?: number;
};
export function Card({ component = "div", className, elevation: _elevation, ...props }: SurfaceProps) {
  return createElement(component, { ...props, "data-slot": "surface", className: cn("gml-surface", className) });
}
export function CardContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("gml-surface-content", className)} {...props} />;
}
export function Typography({ component, variant = "body1", className, ...props }: SurfaceProps & { variant?: string }) {
  const element = component ?? (/^h[1-6]$/.test(variant) ? variant as keyof JSX.IntrinsicElements : "p");
  return createElement(element, { ...props, className: cn("gml-text", className) });
}

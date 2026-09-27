/** Original R6 cut-aperture G. The negative space stays open at micro sizes. */
export function BrandMark({ className, label }: { className?: string; label?: string }) {
  return <svg className={className} viewBox="0 0 48 48" role={label ? "img" : undefined}
    aria-label={label} aria-hidden={label ? undefined : true} focusable="false">
    <path fill="currentColor" d="M14 3H34L45 14V18H36L31 12H17L12 17V31L17 36H31L36 31V29H24V21H45V34L34 45H14L3 34V14Z" />
  </svg>;
}
export function BrandWordmark() {
  return <span className="gml-wordmark"><BrandMark /><span>GameMarket<span className="gml-wordmark-lens">Lens</span></span></span>;
}

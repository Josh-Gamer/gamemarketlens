import wordmark from "../assets/wordmark.svg";

/** Original R6 cut-aperture G; preserved for favicon and small icons. */
export function BrandMark({ className, label }: { className?: string; label?: string }) {
  return <svg className={className} viewBox="0 0 48 48" role={label ? "img" : undefined}
    aria-label={label} aria-hidden={label ? undefined : true} focusable="false">
    <path fill="currentColor" d="M14 3H34L45 14V18H36L31 12H17L12 17V31L17 36H31L36 31V29H24V21H45V34L34 45H14L3 34V14Z" />
  </svg>;
}
/** Original GML short mark; no font dependency and no additional leading G icon. */
export function BrandMonogram() {
  return <svg className="gml-monogram" viewBox="0 0 155 48" aria-hidden="true" focusable="false">
    <path fill="currentColor" d="M14 3H34L45 14V18H36L31 12H17L12 17V31L17 36H31L36 31V29H24V21H45V34L34 45H14L3 34V14Z M58 45V3H67L84 21L101 3H110V45H101V17L84 35L67 17V45Z M120 3H129V36H155V45H120Z" />
  </svg>;
}
export function BrandWordmark() {
  return <span className="gml-wordmark" role="img" aria-label="GameMarketLens"><BrandMark /><img src={wordmark} alt="" width="198" height="24" /></span>;
}

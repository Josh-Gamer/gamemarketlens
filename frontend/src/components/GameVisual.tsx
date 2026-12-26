import { useState } from "react";
import { ImageOff } from "lucide-react";
import { BrandMark } from "./BrandMark";
import "../styles/game-visual.css";
import { useUiCopy, UiText } from "../i18n/InterfaceLanguage";

/** Accepts only an admitted, same-origin presentation resource, never a provider URL. */
export function GameVisual({ title, src, kind = "artwork", credit, synthetic = false, compact = false, thumbnail = false, onDecoded, onDecodeFailure }: {
  title: string; src?: string; kind?: "artwork" | "cover" | "screenshot";
  credit?: string; synthetic?: boolean; compact?: boolean; thumbnail?: boolean;
  onDecoded?: () => void; onDecodeFailure?: () => void;
}) {
  const t = useUiCopy();
  const [failed, setFailed] = useState<string | null>(null);
  const [small, setSmall] = useState(false);
  const safe = src?.startsWith(`blob:${window.location.origin}/`) && !src.includes("?") && !src.includes("#");
  const shown = safe && failed !== src;
  return <figure className={["gml-game-visual", "gml-game-visual-" + kind, compact ? "gml-game-visual-compact" : "", thumbnail ? "gml-game-visual-thumbnail" : ""].join(" ")}>
    {shown ? <img src={src} alt={t("{value1} · {value2}", { value1: title, value2: t(kind) })} width={kind === "cover" ? 600 : 1200} height={kind === "cover" ? 800 : 675}
      loading={onDecoded ? "eager" : "lazy"} onLoad={event => {
        const image = event.currentTarget;
        setSmall(image.naturalWidth < 600);
        if (onDecoded && image.currentSrc === src && image.complete && image.naturalWidth > 0 &&
            image.naturalHeight > 0 && image.isConnected) onDecoded();
      }} onError={() => { setFailed(src ?? null); onDecodeFailure?.(); }} /> : thumbnail ?
      <div className="gml-game-visual-empty" role="img" aria-label={t("Image unavailable")}><ImageOff aria-hidden="true" /></div> :
      <div className="gml-game-visual-empty"><BrandMark /><span className="gml-game-monogram" aria-hidden="true">{Array.from(title.trim())[0] ?? "G"}</span>
        <span className="gml-game-visual-caption"><ImageOff size={15} aria-hidden="true" /> {failed ? <UiText text={"Image unavailable"} /> : <UiText text={"Research without artwork"} />}</span></div>}
    {shown && <figcaption>{synthetic ? <UiText text={"Synthetic demonstration artwork"} /> : credit ?? <UiText text={"Presentation image"} />}{small ? <UiText text={" · Low resolution source"} /> : ""}</figcaption>}
  </figure>;
}

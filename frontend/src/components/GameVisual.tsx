import { useState } from "react";
import { ImageOff } from "lucide-react";
import { BrandMark } from "./BrandMark";
import "../styles/game-visual.css";

/** Accepts only an admitted, same-origin presentation resource, never a provider URL. */
export function GameVisual({ title, src, kind = "artwork", credit, synthetic = false, compact = false }: {
  title: string; src?: string; kind?: "artwork" | "cover" | "screenshot";
  credit?: string; synthetic?: boolean; compact?: boolean;
}) {
  const [failed, setFailed] = useState<string | null>(null);
  const [small, setSmall] = useState(false);
  const safe = src?.startsWith(`blob:${window.location.origin}/`) && !src.includes("?") && !src.includes("#");
  const shown = safe && failed !== src;
  return <figure className={["gml-game-visual", "gml-game-visual-" + kind, compact ? "gml-game-visual-compact" : ""].join(" ")}>
    {shown ? <img src={src} alt={title + " · " + kind} width={kind === "cover" ? 600 : 1200} height={kind === "cover" ? 800 : 675}
      loading="lazy" onLoad={event => setSmall(event.currentTarget.naturalWidth < 600)} onError={() => setFailed(src ?? null)} /> :
      <div className="gml-game-visual-empty"><BrandMark /><span className="gml-game-monogram" aria-hidden="true">{Array.from(title.trim())[0] ?? "G"}</span>
        <span className="gml-game-visual-caption"><ImageOff size={15} aria-hidden="true" /> {failed ? "Image unavailable" : "Research without artwork"}</span></div>}
    {shown && <figcaption>{synthetic ? "Synthetic demonstration artwork" : credit ?? "Presentation image"}{small ? " · Low resolution source" : ""}</figcaption>}
  </figure>;
}

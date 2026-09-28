import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import "../styles/game-ribbon.css";
import { UiElement } from "../i18n/InterfaceLanguage";

export function GameRibbon() {
  const [paused, setPaused] = useState(false);
  const [visible, setVisible] = useState(true);
  const ribbon = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ribbon.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(ribbon.current);
    return () => observer.disconnect();
  }, []);
  return <div className="gml-game-ribbon" ref={ribbon} data-paused={paused || !visible}>
    <div className="gml-game-ribbon-track" aria-hidden="true" />
    <UiElement as={"button"} textProps={["aria-label", "title"]} type="button" className="gml-game-ribbon-control" aria-label="Pause game ribbon" aria-pressed={paused}
      onClick={() => setPaused(value => !value)} title={paused ? "Play game ribbon" : "Pause game ribbon"}>
      {paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
    </UiElement>
  </div>;
}

import { useId, useLayoutEffect, useRef } from "react";
import Button from "./components/ui/button";
import type { JointSteamAccessRequired } from "./jointSteamAccess";
import { UiText } from "./i18n/InterfaceLanguage";

export function SteamAccessChoice({ access, enabled, onContinue, onCancel, onSupplement }: {
  access: JointSteamAccessRequired; enabled: boolean;
  onContinue: () => void; onCancel: () => void; onSupplement?: () => void;
}) {
  const id = useId();
  const heading = useRef<HTMLHeadingElement | null>(null);
  const revealed = useRef<JointSteamAccessRequired | null>(null);
  useLayoutEffect(() => {
    if (!enabled || revealed.current === access || !heading.current?.isConnected) return;
    revealed.current = access;
    heading.current.scrollIntoView({ block: "center", behavior: "instant" });
    heading.current.focus({ preventScroll: true });
  }, [access, enabled]);
  return <section aria-labelledby={id} className="gml-steam-language-note">
    <h4 id={id} ref={heading} tabIndex={-1}><UiText text="Steam requires an age check" /></h4>
    <p><UiText text="Steam Store content could not be read. No model has run and no report has been saved for this attempt." /></p>
    <p><UiText text="You can complete Steam’s age check yourself and send the public product page with the extension, or continue using other available sources. The report will identify any missing Store content; Steam Reviews remain a separate source." /></p>
    {!onSupplement && <p><a href="/research"><UiText text="Return to research to select this game and prepare a page supplement" /></a></p>}
    <div className="gml-action-row">
      {onSupplement && <Button disabled={!enabled} onClick={onSupplement}><UiText text="View extension steps" /></Button>}
      <Button disabled={!enabled} variant="contained" onClick={onContinue}><UiText text="Continue with available sources" /></Button>
      <Button disabled={!enabled} onClick={onCancel}><UiText text="Cancel" /></Button>
    </div>
  </section>;
}

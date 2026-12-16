import { useRef, useState } from "react";
import { NavLink, useLocation } from "react-router";
import { libraryVisitState } from "../libraryNavigation";
import { Dialog } from "@base-ui/react/dialog";
import { CSPProvider } from "@base-ui/react/csp-provider";
import { BookOpen, Library, Menu, Search, UserRound, X } from "lucide-react";
import { AppearanceControl } from "../appearance/AppearanceControl";
import { UiText, useInterfaceLanguage, useUiCopy } from "../i18n/InterfaceLanguage";

const destinations = [
  { to: "/research", label: "Research", Icon: Search },
  { to: "/library", label: "Library", Icon: Library },
  { to: "/methodology", label: "Methodology", Icon: BookOpen },
  { to: "/account", label: "Account", Icon: UserRound }
] as const;

/** Public navigation only. This panel never receives reports, session identifiers or private children. */
export function NavigationPanel() {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const navigating = useRef(false);
  const location = useLocation();
  const { language, setLanguage } = useInterfaceLanguage();
  const t = useUiCopy();
  return <CSPProvider disableStyleElements><Dialog.Root open={open} onOpenChange={next => {
    if (next) navigating.current = false;
    setOpen(next);
  }}>
    <Dialog.Trigger ref={trigger} className="gml-menu-trigger"><Menu size={22} aria-hidden="true" /><UiText text="Menu" /></Dialog.Trigger>
    <Dialog.Portal>
      <Dialog.Backdrop className="gml-dialog-backdrop" />
      <Dialog.Popup className="gml-dialog gml-navigation-panel" initialFocus={() => closeButton.current}
        finalFocus={() => {
          if (!navigating.current) return trigger.current;
          return ["page-heading", "recent-reports-heading", "research-heading", "main-content"]
            .map(id => document.getElementById(id))
            .find(element => element && !element.closest("[hidden], [inert]")) ?? false;
        }}>
        <div className="gml-navigation-heading"><Dialog.Title><UiText text="Menu" /></Dialog.Title>
          <Dialog.Close ref={closeButton} className="gml-menu-close" aria-label={t("Close menu")}><X size={22} aria-hidden="true" /><UiText text="Close" /></Dialog.Close>
        </div>
        <nav aria-label={t("Product destinations")}>{destinations.map(({ to, label, Icon }) => <NavLink key={to} to={to}
          state={to === "/library" ? libraryVisitState(location.state) : null}
          className={({ isActive }) => isActive || to === "/library" && location.pathname.startsWith("/reports/") ? "active" : undefined}
          onClick={() => { navigating.current = true; setOpen(false); }}>
          <Icon size={22} aria-hidden="true" /><UiText text={label} />
        </NavLink>)}</nav>
        <fieldset className="gml-preference-group"><legend><UiText text="Interface language" /></legend>
          <div className="gml-preference-options">
            <label><input type="radio" name="interface-language" checked={language === "zh-CN"} onChange={() => setLanguage("zh-CN")} /><span lang="zh-CN">简体中文</span></label>
            <label><input type="radio" name="interface-language" checked={language === "zh-TW"} onChange={() => setLanguage("zh-TW")} /><span lang="zh-TW">繁體中文</span></label>
            <label><input type="radio" name="interface-language" checked={language === "en"} onChange={() => setLanguage("en")} /><span lang="en">English</span></label>
          </div>
        </fieldset>
        <AppearanceControl expanded />
      </Dialog.Popup>
    </Dialog.Portal>
  </Dialog.Root></CSPProvider>;
}

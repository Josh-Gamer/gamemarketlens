import { Menu } from "@base-ui/react/menu";
import { CSPProvider } from "@base-ui/react/csp-provider";
import { Check, ChevronDown, Monitor, Moon, Sun, SunMoon } from "lucide-react";
import { useAppearance } from "./Appearance";
import { UiText, useUiCopy } from "../i18n/InterfaceLanguage";

const options = [{ value: "light", label: "Light", Icon: Sun }, { value: "dark", label: "Dark", Icon: Moon },
  { value: "system", label: "Follow system", Icon: Monitor }] as const;

export function AppearanceControl({ expanded = false }: { expanded?: boolean }) {
  const { appearance, setAppearance } = useAppearance();
  const t = useUiCopy();
  if (expanded) return <fieldset className="gml-preference-group"><legend><UiText text="Theme" /></legend>
    <div className="gml-preference-options">{options.map(({ value, label, Icon }) => <label key={value}>
      <input type="radio" name="appearance" value={value} checked={appearance === value}
        onChange={() => setAppearance(value)} /><Icon size={20} aria-hidden="true" /><UiText text={label} />
    </label>)}</div>
  </fieldset>;
  return <CSPProvider disableStyleElements><Menu.Root modal={false}>
    <Menu.Trigger className="gml-appearance-control" title={`${t("Theme")}: ${t(options.find(item => item.value === appearance)!.label)}`}>
      <SunMoon size={18} aria-hidden="true" /><UiText text="Theme" /><ChevronDown size={14} aria-hidden="true" />
    </Menu.Trigger>
    <Menu.Portal><Menu.Positioner className="gml-theme-positioner" align="end" sideOffset={8}>
      <Menu.Popup className="gml-theme-menu" aria-label={t("Theme")}>
        <Menu.RadioGroup value={appearance} onValueChange={value => {
          if (value === "light" || value === "dark" || value === "system") setAppearance(value);
        }}>
          {options.map(({ value, label, Icon }) => <Menu.RadioItem className="gml-theme-option" key={value} value={value} closeOnClick>
            <Icon size={18} aria-hidden="true" /><UiText text={label} />
            <Menu.RadioItemIndicator className="gml-theme-check"><Check size={16} aria-hidden="true" /></Menu.RadioItemIndicator>
          </Menu.RadioItem>)}
        </Menu.RadioGroup>
      </Menu.Popup>
    </Menu.Positioner></Menu.Portal>
  </Menu.Root></CSPProvider>;
}

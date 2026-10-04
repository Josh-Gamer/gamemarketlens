import { Menu } from "@base-ui/react/menu";
import { CSPProvider } from "@base-ui/react/csp-provider";
import { Check, ChevronDown, Languages } from "lucide-react";
import { useInterfaceLanguage, useUiCopy } from "./InterfaceLanguage";

const languages = [{ value: "en", label: "English" }, { value: "zh-CN", label: "简体中文" },
  { value: "zh-TW", label: "繁體中文" }] as const;

export function LanguageSwitcher() {
  const { language, setLanguage } = useInterfaceLanguage();
  const t = useUiCopy();
  return <CSPProvider disableStyleElements><Menu.Root modal={false}>
    <Menu.Trigger className="gml-appearance-control gml-language-control" aria-label={t("Interface language")}>
      <Languages size={18} aria-hidden="true" />
      <span lang={language}>{languages.find(item => item.value === language)!.label}</span>
      <ChevronDown size={14} aria-hidden="true" />
    </Menu.Trigger>
    <Menu.Portal><Menu.Positioner className="gml-theme-positioner" align="end" sideOffset={8}>
      <Menu.Popup className="gml-theme-menu" aria-label={t("Interface language")}>
        <Menu.RadioGroup value={language} onValueChange={value => {
          if (value === "en" || value === "zh-CN" || value === "zh-TW") setLanguage(value);
        }}>
          {languages.map(({ value, label }) => <Menu.RadioItem className="gml-theme-option" key={value} value={value} closeOnClick>
            <Languages size={18} aria-hidden="true" /><span lang={value}>{label}</span>
            <Menu.RadioItemIndicator className="gml-theme-check"><Check size={16} aria-hidden="true" /></Menu.RadioItemIndicator>
          </Menu.RadioItem>)}
        </Menu.RadioGroup>
      </Menu.Popup>
    </Menu.Positioner></Menu.Portal>
  </Menu.Root></CSPProvider>;
}

import { Languages } from "lucide-react";
import { useInterfaceLanguage, type InterfaceLanguage } from "./InterfaceLanguage";

export function LanguageSwitcher() {
  const { language, setLanguage } = useInterfaceLanguage();
  return <label className="gml-language-control">
    <Languages size={18} aria-hidden="true" />
    <select aria-label="Interface language / 界面语言" value={language}
      onChange={event => setLanguage(event.currentTarget.value as InterfaceLanguage)}>
      <option value="en" lang="en">English</option>
      <option value="zh-CN" lang="zh-CN">简体中文</option>
    </select>
  </label>;
}

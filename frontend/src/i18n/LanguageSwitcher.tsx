import { Languages } from "lucide-react";
import { useInterfaceLanguage, useUiCopy, type InterfaceLanguage } from "./InterfaceLanguage";

export function LanguageSwitcher() {
  const { language, setLanguage } = useInterfaceLanguage();
  const t = useUiCopy();
  return <label className="gml-language-control">
    <Languages size={18} aria-hidden="true" />
    <select aria-label={t("Interface language")} value={language}
      onChange={event => setLanguage(event.currentTarget.value as InterfaceLanguage)}>
      <option value="en" lang="en">English</option>
      <option value="zh-CN" lang="zh-CN">简体中文</option>
      <option value="zh-TW" lang="zh-TW">繁體中文</option>
    </select>
  </label>;
}

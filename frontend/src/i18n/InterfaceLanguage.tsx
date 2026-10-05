import { createContext, createElement, useContext, useLayoutEffect, useMemo, useState, type ComponentPropsWithRef, type ElementType, type ReactNode } from "react";
import zhCN from "./zh-CN.json";
import zhTW from "./zh-TW.json";

export type InterfaceLanguage = "en" | "zh-CN" | "zh-TW";
export const LANGUAGE_STORAGE_KEY = "gml.interface-language.v1";
const WebsiteLanguageContext = createContext<InterfaceLanguage>("en");
const catalogs: Readonly<Record<Exclude<InterfaceLanguage, "en">, Readonly<Record<string, string>>>> = { "zh-CN": zhCN, "zh-TW": zhTW };
const LanguageContext = createContext<{ language: InterfaceLanguage; setLanguage: (language: InterfaceLanguage) => void }>({ language: "en", setLanguage: () => undefined });

/** Only a public UI preference is persisted; report and session state never enter this store. */
export function initialInterfaceLanguage(storage: Pick<Storage, "getItem"> | null, browserLanguages: readonly string[]): InterfaceLanguage {
  try {
    const saved = storage?.getItem(LANGUAGE_STORAGE_KEY);
    if (saved === "en" || saved === "zh-CN" || saved === "zh-TW") return saved;
  } catch { /* Storage may be disabled; the language control remains usable. */ }
  const first = (browserLanguages[0] ?? "").toLowerCase();
  if (!/^zh(?:-|$)/.test(first)) return "en";
  if (/^zh-hans(?:-|$)/.test(first)) return "zh-CN";
  return /^zh-(?:hant|tw|hk|mo)(?:-|$)/.test(first) ? "zh-TW" : "zh-CN";
}

function browserLanguage(): InterfaceLanguage {
  let storage: Storage | null = null;
  try { storage = window.localStorage; } catch { /* No storage permission is required. */ }
  return initialInterfaceLanguage(storage, navigator.languages.length ? navigator.languages : [navigator.language]);
}

export function InterfaceLanguageProvider({ children, initialLanguage }: { children: ReactNode; initialLanguage?: InterfaceLanguage }) {
  const [language, updateLanguage] = useState<InterfaceLanguage>(() => initialLanguage ?? browserLanguage());
  const value = useMemo(() => ({ language, setLanguage(next: InterfaceLanguage) {
    if (next !== "en" && next !== "zh-CN" && next !== "zh-TW") return;
    updateLanguage(next);
    try { window.localStorage.setItem(LANGUAGE_STORAGE_KEY, next); } catch { /* In-memory selection still works. */ }
  } }), [language]);
  useLayoutEffect(() => {
    const previous = document.documentElement.lang;
    document.documentElement.lang = language;
    return () => { document.documentElement.lang = previous; };
  }, [language]);
  return <WebsiteLanguageContext.Provider value={language}>
    <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
  </WebsiteLanguageContext.Provider>;
}

/** Authentication follows the website preference, never a report-local language scope. */
export function useWebsiteLanguage() { return useContext(WebsiteLanguageContext); }

export function useInterfaceLanguage() { return useContext(LanguageContext); }

/** Saved report copy uses its chosen language without changing UI preference or document language. */
export function UiLanguageScope({ language, children }: { language?: InterfaceLanguage | null; children: ReactNode }) {
  const parent = useInterfaceLanguage();
  const value = useMemo(() => language ? { ...parent, language } : parent, [language, parent]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

/** Translate explicitly marked application copy only. Never pass report prose or source originals here. */
export function translateUi(text: string, language: InterfaceLanguage): string {
  if (language === "en") return text;
  const key = text.replace(/\s+/g, " ").trim();
  const translations = catalogs[language];
  if (!Object.hasOwn(translations, key)) return text;
  const translated = translations[key];
  const leading = text.match(/^\s*/)?.[0] ?? "";
  const trailing = text.match(/\s*$/)?.[0] ?? "";
  return leading + translated + trailing;
}

type UiValues = Readonly<Record<string, number | string>>;
export type UiMessage = { text: string; values: UiValues };

/** Interpolate after translating the template: inserted names and original values remain untouched. */
export function formatUi(text: string, language: InterfaceLanguage, values: UiValues = {}): string {
  return translateUi(text, language).replace(/\{([a-zA-Z][a-zA-Z0-9]*)\}/g,
    (token, key: string) => Object.hasOwn(values, key) ? String(values[key]) : token);
}
export function useUiCopy() {
  const { language } = useInterfaceLanguage();
  return (text: string, values?: UiValues) => formatUi(text, language, values);
}
export function UiText({ text, values }: { text: string | number | null | undefined | false | UiMessage; values?: UiValues }) {
  const { language } = useInterfaceLanguage();
  if (text && typeof text === "object") return formatUi(text.text, language, text.values);
  return typeof text === "string" ? formatUi(text, language, values) : text || (text === 0 ? 0 : null);
}

type UiElementProps<T extends ElementType> = Omit<ComponentPropsWithRef<T>, "as" | "textProps"> & { as: T; textProps: readonly string[] };
/** Keeps the exact native/component owner, refs and children; only named display props change. */
export function UiElement<T extends ElementType>({ as, textProps, ...props }: UiElementProps<T>) {
  const { language } = useInterfaceLanguage();
  const translated: Record<string, unknown> = { ...props };
  for (const name of textProps) if (typeof translated[name] === "string") translated[name] = translateUi(translated[name] as string, language);
  return createElement(as, translated);
}

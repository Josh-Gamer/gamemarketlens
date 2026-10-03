import type { AccountOperation } from "./accountSession";
import type { InventorySummary } from "./bffWire";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";

export function browserName(family: InventorySummary["browser_family"]): string {
  if (family === null) return "Unknown browser";
  return { chrome: "Chrome", edge: "Edge", firefox: "Firefox", safari: "Safari", other: "Other browser" }[family];
}

export function operatingSystemName(family: InventorySummary["operating_system_family"]): string {
  if (family === null) return "Unknown operating system";
  return { windows: "Windows", macos: "macOS", linux: "Linux", ios: "iOS", android: "Android", other: "Other operating system" }[family];
}

/** Display an observed timestamp without inventing device-local activity. */
export function AccountTime({ value }: { value: string }) {
  const { language } = useInterfaceLanguage();
  const date = new Date(value);
  const text = Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(language, {
    year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    hourCycle: "h23", timeZone: "UTC", timeZoneName: "short"
  }).format(date);
  return <time dateTime={value}>{text}</time>;
}

export const accountActions: Record<AccountOperation, { title: string; description: string; action: string }> = {
  logout: {
    title: "Sign out of GameMarketLens?",
    description: "You'll leave GameMarketLens in this browser and clear unsaved work. Saved reports and downloaded files will remain.",
    action: "Sign out of GameMarketLens"
  },
  rotate: {
    title: "Replace this login's security credentials?",
    description: "The credentials for this browser's GameMarketLens login will be replaced. Unsaved work will be cleared. The login record may keep the same identifier.",
    action: "Replace login credentials"
  },
  revokeAll: {
    title: "Sign out of all GameMarketLens logins?",
    description: "Every GameMarketLens login for your account, including this one, will end. Unsaved work will be cleared and you'll need to sign in again.",
    action: "Sign out everywhere"
  },
  revokeOther: {
    title: "End this other GameMarketLens login?",
    description: "The selected other login will end. Current unsaved work will be cleared while this browser's login is checked again.",
    action: "End this login"
  }
};

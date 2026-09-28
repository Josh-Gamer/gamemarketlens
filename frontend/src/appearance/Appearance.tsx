import { createContext, useContext, useLayoutEffect, useMemo, useState, type ReactNode } from "react";

export type Appearance = "light" | "dark" | "system";
export const APPEARANCE_STORAGE_KEY = "gml.appearance.v1";
const mediaQuery = "(prefers-color-scheme: dark)";
const AppearanceContext = createContext<{ appearance: Appearance; setAppearance: (value: Appearance) => void }>({
  appearance: "system", setAppearance: () => undefined
});

export function initialAppearance(storage: Pick<Storage, "getItem"> | null): Appearance {
  try {
    const saved = storage?.getItem(APPEARANCE_STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch { /* Public preference storage can be unavailable. */ }
  return "system";
}
function savedAppearance(): Appearance {
  try { return initialAppearance(window.localStorage); } catch { return "system"; }
}
export function resolvedAppearance(choice: Appearance, systemDark: boolean): "light" | "dark" {
  return choice === "system" ? systemDark ? "dark" : "light" : choice;
}
function applyAppearance(choice: Appearance, systemDark: boolean) {
  document.documentElement.dataset.gmlTheme = resolvedAppearance(choice, systemDark);
}
/** Called before creating the React root. No inline script or relaxed CSP is needed. */
export function initializeAppearance() {
  applyAppearance(savedAppearance(), window.matchMedia(mediaQuery).matches);
}
export function AppearanceProvider({ children }: { children: ReactNode }) {
  const [appearance, setChoice] = useState<Appearance>(savedAppearance);
  useLayoutEffect(() => {
    const media = window.matchMedia(mediaQuery);
    const update = () => applyAppearance(appearance, media.matches);
    update();
    if (appearance !== "system") return;
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, [appearance]);
  const value = useMemo(() => ({ appearance, setAppearance(next: Appearance) {
    if (next !== "light" && next !== "dark" && next !== "system") return;
    // Apply in the same event as selection, before the next paint.
    applyAppearance(next, window.matchMedia(mediaQuery).matches);
    setChoice(next);
    try { window.localStorage.setItem(APPEARANCE_STORAGE_KEY, next); } catch { /* In-memory choice still works. */ }
  } }), [appearance]);
  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>;
}
export function useAppearance() { return useContext(AppearanceContext); }

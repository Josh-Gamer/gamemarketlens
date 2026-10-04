/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { useEffect, useState } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { InterfaceLanguageProvider, LANGUAGE_STORAGE_KEY, UiText, formatUi, initialInterfaceLanguage, translateUi } from "./i18n/InterfaceLanguage";
import { LanguageSwitcher } from "./i18n/LanguageSwitcher";
import { APPEARANCE_STORAGE_KEY, AppearanceProvider, initialAppearance, initializeAppearance } from "./appearance/Appearance";
import { AppearanceControl } from "./appearance/AppearanceControl";
import { NavigationPanel } from "./components/NavigationPanel";
import { BrandWordmark } from "./components/BrandMark";
import { JointReportResult } from "./JointReportResult";
import { jointFixture } from "./test/jointFixture";

let dark = false;
const listeners = new Set<() => void>();
beforeEach(() => {
  localStorage.clear(); dark = false; listeners.clear();
  vi.stubGlobal("matchMedia", vi.fn(() => ({
    get matches() { return dark; }, media: "(prefers-color-scheme: dark)", onchange: null,
    addEventListener: (_: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
    addListener: vi.fn(), removeListener: vi.fn(), dispatchEvent: vi.fn()
  })));
});
afterEach(() => { localStorage.clear(); delete document.documentElement.dataset.gmlTheme; });
const blocked = { getItem() { throw new Error("Storage unavailable"); } };
it.each([
  [["zh-CN", "en"], "zh-CN"], [["zh-TW"], "zh-TW"], [["zh-HK"], "zh-TW"],
  [["zh-MO"], "zh-TW"], [["zh-Hant"], "zh-TW"], [["zh-Hant-TW"], "zh-TW"],
  [["zh-Hans-HK"], "zh-CN"], [["zh-SG"], "zh-CN"], [["ZH-hANT"], "zh-TW"],
  [["en", "zh-CN"], "en"], [["ja"], "en"], [[], "en"]
] as const)("uses only the browser's first preference %j", (languages, expected) => {
  expect(initialInterfaceLanguage(null, languages)).toBe(expected);
});
it("uses a valid explicit preference and falls back safely for corrupt or blocked storage", () => {
  expect(initialInterfaceLanguage({ getItem: () => "en" }, ["zh-CN"])).toBe("en");
  expect(initialInterfaceLanguage({ getItem: () => "zh-CN" }, ["en"])).toBe("zh-CN");
  expect(initialInterfaceLanguage({ getItem: () => "zh-TW" }, ["en"])).toBe("zh-TW");
  expect(initialInterfaceLanguage(blocked, ["zh-HK"])).toBe("zh-TW");
  expect(initialInterfaceLanguage({ getItem: () => "fr" }, ["zh-CN"])).toBe("zh-CN");
  expect(initialInterfaceLanguage(blocked, ["zh-CN"])).toBe("zh-CN");
  expect(initialAppearance(blocked)).toBe("system");
  expect(initialAppearance({ getItem: () => "unexpected" })).toBe("system");
});
it("leaves inserted game names, unknown originals and JavaScript property names untouched", () => {
  const title = "Research";
  expect(formatUi("Open saved report: {value1}", "zh-CN", { value1: title })).toBe("打开已保存报告：Research");
  expect(translateUi("constructor", "zh-CN")).toBe("constructor");
  expect(translateUi("An unknown original quotation", "zh-CN")).toBe("An unknown original quotation");
  expect(translateUi("GameMarketLens", "zh-CN")).toBe("GameMarketLens");
});
it("changes copy without remounting inputs, repeating initialization or changing the brand", async () => {
  const initialize = vi.fn();
  function Draft() {
    const [value, setValue] = useState("");
    useEffect(initialize, []);
    return <><label>Game<input value={value} onChange={event => setValue(event.target.value)} /></label><UiText text="Research" /></>;
  }
  render(<InterfaceLanguageProvider initialLanguage="en"><LanguageSwitcher /><BrandWordmark /><Draft /></InterfaceLanguageProvider>);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "游戏 Game 2026" } });
  const input = screen.getByRole("textbox");
  const brand = document.querySelector(".gml-wordmark")!.innerHTML;
  fireEvent.click(screen.getByRole("button", { name: "Interface language" }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "简体中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(screen.getByText("研究")).toBeVisible();
  expect(screen.getByRole("textbox")).toBe(input);
  expect(input).toHaveValue("游戏 Game 2026");
  expect(initialize).toHaveBeenCalledTimes(1);
  expect(document.documentElement.lang).toBe("zh-CN");
  expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("zh-CN");
  expect(document.querySelector(".gml-wordmark")!.innerHTML).toBe(brand);
  fireEvent.click(screen.getByRole("button", { name: formatUi("Interface language", "zh-CN") }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "繁體中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(screen.getByRole("textbox")).toBe(input);
  expect(input).toHaveValue("游戏 Game 2026");
  expect(initialize).toHaveBeenCalledTimes(1);
  expect(document.documentElement.lang).toBe("zh-TW");
  expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("zh-TW");
});
it("keeps language usable when persistence is denied", async () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("Denied"); });
  render(<InterfaceLanguageProvider initialLanguage="en"><LanguageSwitcher /><UiText text="Research" /></InterfaceLanguageProvider>);
  fireEvent.click(screen.getByRole("button", { name: "Interface language" }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "简体中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(screen.getByText("研究")).toBeVisible();
});
it("initializes the saved theme before content and ignores OS changes until System is selected", () => {
  localStorage.setItem(APPEARANCE_STORAGE_KEY, "dark");
  localStorage.setItem(LANGUAGE_STORAGE_KEY, "zh-CN");
  initializeAppearance();
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  render(<AppearanceProvider><AppearanceControl expanded /></AppearanceProvider>);
  expect(screen.getByRole("radio", { name: "Dark" })).toBeChecked();
  act(() => { dark = false; listeners.forEach(listener => listener()); });
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  fireEvent.click(screen.getByRole("radio", { name: "Follow system" }));
  expect(document.documentElement.dataset.gmlTheme).toBe("light");
  act(() => { dark = true; listeners.forEach(listener => listener()); });
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  fireEvent.click(screen.getByRole("radio", { name: "Light" }));
  act(() => { dark = true; listeners.forEach(listener => listener()); });
  expect(document.documentElement.dataset.gmlTheme).toBe("light");
  expect(localStorage.getItem(APPEARANCE_STORAGE_KEY)).toBe("light");
  expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("zh-CN");
});
it("announces the selected theme, closes on selection and restores keyboard focus", async () => {
  render(<AppearanceProvider><AppearanceControl /></AppearanceProvider>);
  const trigger = screen.getByRole("button", { name: "Theme" });
  trigger.focus(); fireEvent.click(trigger);
  expect(await screen.findByRole("menuitemradio", { name: "Follow system" })).toHaveAttribute("aria-checked", "true");
  fireEvent.click(screen.getByRole("menuitemradio", { name: "Dark" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  fireEvent.keyDown(trigger, { key: "ArrowDown" });
  const darkItem = await screen.findByRole("menuitemradio", { name: "Dark" });
  expect(darkItem).toHaveAttribute("aria-checked", "true");
  fireEvent.keyDown(darkItem, { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("opens language choices with the keyboard, marks selection and returns focus without scroll locking", async () => {
  render(<InterfaceLanguageProvider initialLanguage="en"><LanguageSwitcher /></InterfaceLanguageProvider>);
  const trigger = screen.getByRole("button", { name: "Interface language" });
  trigger.focus();
  fireEvent.keyDown(trigger, { key: "ArrowDown" });
  const selected = await screen.findByRole("menuitemradio", { name: "English" });
  expect(selected).toHaveAttribute("aria-checked", "true");
  expect(screen.getAllByRole("menuitemradio")).toHaveLength(3);
  expect(document.body.style.overflow).not.toBe("hidden");
  fireEvent.keyDown(selected, { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("offers compact bilingual/theme choices and returns focus after Escape", async () => {
  render(<MemoryRouter initialEntries={["/research"]}><AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><NavigationPanel /></InterfaceLanguageProvider></AppearanceProvider></MemoryRouter>);
  const trigger = screen.getByRole("button", { name: "Menu" });
  trigger.focus(); fireEvent.click(trigger);
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByRole("link", { name: "Research" })).toHaveAttribute("aria-current", "page");
  fireEvent.click(within(dialog).getByRole("radio", { name: "简体中文" }));
  expect(within(dialog).getByRole("link", { name: "研究" })).toBeVisible();
  expect(within(dialog).getByRole("radio", { name: "English" })).toBeVisible();
  fireEvent.click(within(dialog).getByRole("radio", { name: "繁體中文" }));
  expect(within(dialog).getByRole("link", { name: "報告庫" })).toBeVisible();
  expect(document.documentElement.lang).toBe("zh-TW");
  fireEvent.click(within(dialog).getByRole("radio", { name: "深色" }));
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  fireEvent.keyDown(dialog, { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
});
it("closes navigation on destination selection and focuses the destination", async () => {
  function Destination() {
    const location = useLocation();
    return <h1 id="page-heading" tabIndex={-1}>{location.pathname}</h1>;
  }
  render(<MemoryRouter initialEntries={["/research"]}><NavigationPanel /><Destination /></MemoryRouter>);
  fireEvent.click(screen.getByRole("button", { name: "Menu" }));
  fireEvent.click(within(await screen.findByRole("dialog")).getByRole("link", { name: "Methodology" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(screen.getByRole("heading", { name: "/methodology" })).toHaveFocus();
});
it("preserves the selected report view and exact original bytes across interface changes", async () => {
  const value = jointFixture();
  const before = JSON.stringify(value);
  const fetcher = vi.fn(() => { throw new Error("No request is allowed for presentation preferences"); });
  vi.stubGlobal("fetch", fetcher);
  render(<AppearanceProvider><InterfaceLanguageProvider initialLanguage="en"><LanguageSwitcher /><AppearanceControl /><JointReportResult value={value} /></InterfaceLanguageProvider></AppearanceProvider>);
  fireEvent.click(screen.getByRole("tab", { name: "Json" }));
  const original = screen.getByRole("tabpanel").textContent;
  fireEvent.click(screen.getByRole("button", { name: "Interface language" }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "简体中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "主题" }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "深色" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(document.documentElement.dataset.gmlTheme).toBe("dark");
  expect(screen.getByRole("tab", { name: "JSON" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel").textContent).toBe(original);
  expect(JSON.stringify(value)).toBe(before);
  expect(fetcher).not.toHaveBeenCalled();
});

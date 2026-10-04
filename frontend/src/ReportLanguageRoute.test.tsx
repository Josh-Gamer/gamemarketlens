import { useSyncExternalStore } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { ReportLanguageRoute } from "./ReportLanguageRoute";
import { createReportLanguageStore } from "./reportLanguageStore";
import { languageFromSearch } from "./reportLanguageSelection";
import { languageOriginal, completedLanguage, languageRevision } from "./test/reportLanguageVersionsFixture";
import type { ReportLanguageData } from "./reportLanguageVersions";

const original = languageOriginal(), path = "/reports/" + original.report.report_id;
type Store = ReturnType<typeof createReportLanguageStore>;
const ok = (data: ReportLanguageData) => ({ ok: true as const, data, warnings: [] });
function Harness({ store, enabled = true }: { store: Store; enabled?: boolean }) {
  const location = useLocation(), navigate = useNavigate();
  useSyncExternalStore(store.subscribe, store.snapshot);
  return <>
    <ReportLanguageRoute original={original} store={store} enabled={enabled} />
    <output data-testid="route">{location.pathname + location.search}</output>
    <button onClick={() => { void navigate(path + "?language=zh-TW"); }}>Other language link</button>
  </>;
}
afterEach(cleanup);

it("restores a saved historical version from the URL after a fresh mount using reads only", async () => {
  const earlier = { ...completedLanguage("zh-TW", 2), selected_revision: languageRevision(1),
    report: completedLanguage("zh-TW", 1).report };
  const send = vi.fn().mockResolvedValue(ok(earlier));
  const store = createReportLanguageStore(send, () => true);
  const url = path + "?language=zh-TW&revision=" + languageRevision(1);
  render(<MemoryRouter initialEntries={[url]}><Harness store={store} /></MemoryRouter>);
  await waitFor(() => expect(store.get(original)?.data?.selected_revision).toBe(languageRevision(1)));
  expect(store.language(original)).toBe("zh-TW");
  expect(screen.getByTestId("route")).toHaveTextContent(url);
  expect(send).toHaveBeenCalledTimes(1);
  expect(send.mock.calls[0][0]).toBe("reportTranslation");
  expect(send.mock.calls[0][4]).toEqual({ language: "zh-TW", revision: languageRevision(1) });
});

it("pins selected versions in the report link and restores that link in a new store", async () => {
  const send = vi.fn().mockResolvedValue(ok(completedLanguage()));
  const store = createReportLanguageStore(send, () => true);
  await store.read(original);
  const view = render(<MemoryRouter initialEntries={[path]}><Harness store={store} /></MemoryRouter>);
  const url = path + "?language=zh-CN&revision=" + languageRevision(1);
  await waitFor(() => expect(screen.getByTestId("route").textContent).toBe(url));
  view.unmount();
  const reopened = createReportLanguageStore(send, () => true);
  render(<MemoryRouter initialEntries={[url]}><Harness store={reopened} /></MemoryRouter>);
  await waitFor(() => expect(reopened.get(original)?.data?.selected_revision).toBe(languageRevision(1)));
  expect(send.mock.calls.map(call => call[0])).toEqual(["reportTranslation", "reportTranslation"]);
});

it("updates the link when an explicit historical read completes", async () => {
  const current = completedLanguage("zh-CN", 2);
  const earlier = { ...current, selected_revision: languageRevision(1), report: completedLanguage().report };
  const send = vi.fn().mockResolvedValueOnce(ok(current)).mockResolvedValueOnce(ok(earlier));
  const store = createReportLanguageStore(send, () => true); await store.read(original);
  render(<MemoryRouter initialEntries={[path]}><Harness store={store} /></MemoryRouter>);
  await waitFor(() => expect(screen.getByTestId("route").textContent).toContain(languageRevision(2)));
  await act(async () => { await store.read(original, { language: "zh-CN", revision: languageRevision(1) }); });
  await waitFor(() => expect(screen.getByTestId("route").textContent).toContain(languageRevision(1)));
  expect(send).toHaveBeenCalledTimes(2);
});

it("a failed revision read preserves the requested link and never retries the request automatically", async () => {
  const send = vi.fn().mockResolvedValue({ ok: false, failure: { code: "report_not_found", status: 404 } });
  const store = createReportLanguageStore(send, () => true);
  const url = path + "?language=zh-TW&revision=" + languageRevision(1);
  render(<MemoryRouter initialEntries={[url]}><Harness store={store} /></MemoryRouter>);
  await waitFor(() => expect(store.get(original)?.failure).toMatchObject({ code: "report_not_found" }));
  expect(screen.getByTestId("route").textContent).toBe(url);
  expect(send).toHaveBeenCalledTimes(1);
});

it("following another language link overrides the cached choice without model requests", async () => {
  const send = vi.fn().mockResolvedValueOnce(ok(completedLanguage()))
    .mockResolvedValueOnce(ok(completedLanguage("zh-TW", 2)));
  const store = createReportLanguageStore(send, () => true); await store.read(original);
  render(<MemoryRouter initialEntries={[path]}><Harness store={store} /></MemoryRouter>);
  await waitFor(() => expect(screen.getByTestId("route").textContent).toContain("language=zh-CN"));
  fireEvent.click(screen.getByRole("button", { name: "Other language link" }));
  await waitFor(() => expect(screen.getByTestId("route").textContent).toBe(
    path + "?language=zh-TW&revision=" + languageRevision(2)));
  expect(send.mock.calls.map(call => call[0])).toEqual(["reportTranslation", "reportTranslation"]);
});

it("does not read another report route or an inactive private scope", () => {
  const send = vi.fn();
  const store = createReportLanguageStore(send, () => true);
  const view = render(<MemoryRouter initialEntries={["/research?language=zh-TW"]}><Harness store={store} /></MemoryRouter>);
  expect(send).not.toHaveBeenCalled();
  view.unmount();
  render(<MemoryRouter initialEntries={[path + "?language=zh-TW"]}><Harness store={store} enabled={false} /></MemoryRouter>);
  expect(send).not.toHaveBeenCalled();
});

it.each(["?language=fr", "?language=en&language=zh-CN", "?language=zh-CN&revision=bad",
  "?language=zh-TW&before=" + languageRevision(1), "?language=en&url=https://example.invalid"])(
  "rejects non-finite report-page selectors: %s", search => {
    expect(languageFromSearch(search)).toBeUndefined();
  }
);

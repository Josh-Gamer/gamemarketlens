import { useState } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

const loaded = vi.hoisted(() => ({ research: 0, capacity: 0, library: 0 }));
vi.mock("./lazy/ResearchEntry", () => {
  loaded.research += 1;
  return { default: function Research({ active }: { active: boolean }) {
    const [query, setQuery] = useState("");
    return <label hidden={!active}>Synthetic game name<input value={query}
      onChange={event => setQuery(event.target.value)} /></label>;
  } };
});
vi.mock("./lazy/CapacityEntry", () => {
  loaded.capacity += 1;
  return { default: () => <p>Synthetic capacity</p> };
});
vi.mock("./lazy/RecentReportsEntry", () => {
  loaded.library += 1;
  return { default: () => <h2 id="recent-reports-heading" tabIndex={-1}>Synthetic library</h2> };
});

afterEach(() => { window.history.replaceState(null, "", "/"); });
it("defers private leaves on public routes and retains the research input across navigation", async () => {
  window.history.replaceState(null, "", "/");
  const fetcher = vi.fn(() => Promise.resolve(new Response(JSON.stringify({
    data: { status: "ok", runtime: "local-only", capabilities: [] }, warnings: [], errors: []
  }), { headers: { "Content-Type": "application/json" } })));
  vi.stubGlobal("fetch", fetcher);
  render(<App />);
  await act(async () => { await vi.dynamicImportSettled(); });
  expect(loaded).toEqual({ research: 0, capacity: 0, library: 0 });

  fireEvent.click(screen.getByRole("link", { name: "Methodology" }));
  await act(async () => { await vi.dynamicImportSettled(); });
  expect(loaded).toEqual({ research: 0, capacity: 0, library: 0 });
  fireEvent.click(screen.getByRole("link", { name: "Library" }));
  expect(await screen.findByText("Synthetic library")).toBeVisible();
  expect(await screen.findByText("Synthetic capacity")).toBeVisible();
  expect(loaded).toEqual({ research: 0, capacity: 1, library: 1 });

  fireEvent.click(screen.getByRole("button", { name: "Back to research" }));
  const input = await screen.findByLabelText("Synthetic game name");
  fireEvent.change(input, { target: { value: "原神 Genshin 原神" } });
  expect(loaded.research).toBe(1);
  fireEvent.click(screen.getByRole("link", { name: "Methodology" }));
  expect(input).toBeInTheDocument();
  expect(input).not.toBeVisible();
  fireEvent.click(screen.getByRole("link", { name: "Research" }));
  expect(screen.getByLabelText("Synthetic game name")).toBe(input);
  expect(input).toBeVisible();
  expect(input).toHaveValue("原神 Genshin 原神");
  expect(loaded).toEqual({ research: 1, capacity: 1, library: 1 });
  expect(fetcher.mock.calls).toHaveLength(1);
});

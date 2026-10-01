/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { JointReportResult } from "./JointReportResult";
import { jointDetail, jointFixture } from "./test/jointFixture";
import original from "./test/joint-guidance.json";

afterEach(() => vi.restoreAllMocks());
function mount(value = jointFixture(original)) {
  const network = vi.fn(() => Promise.reject(new Error("No network allowed in read-only presentation")));
  vi.stubGlobal("fetch", network);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  render(<JointReportResult value={value} saved={jointDetail(value)} enabled={false} />);
  return network;
}

it("presents saved guidance consistently in contents, body, Evidence and original views", () => {
  const value = jointFixture(original), before = JSON.stringify(value), network = mount(value);
  const contents = screen.getByRole("navigation", { name: "Joint report contents" });
  expect(within(contents).getAllByRole("link")).toHaveLength(14);
  const section = value.report.sections.find((s) => s.section_id === "evidence_and_limitations")!;
  const body = screen.getByRole("region", { name: section.title });
  expect(within(body).getByText(section.limitation!)).not.toBeVisible();
  fireEvent.click(within(body).getByText("Evidence limits and checks", { selector: "summary" }));
  expect(within(body).getByText(section.limitation!)).toBeVisible();
  expect(within(body).getByText(/Insufficient evidence for game\/market conclusions/)).toBeVisible();
  fireEvent.click(within(contents).getByRole("link", { name: section.title }));
  expect(body).toHaveFocus();
  fireEvent.keyDown(screen.getByRole("tab", { name: "Report" }), { key: "ArrowRight" });
  expect(screen.getByRole("tab", { name: "Evidence" })).toHaveFocus();
  expect(screen.getByRole("region", { name: "Retained evidence explorer" })).toBeVisible();
  fireEvent.click(screen.getByText("Saved limitations and next checks", { selector: "summary" }));
  const evidence = screen.getByRole("region", { name: "Saved note: " + section.title });
  expect(within(evidence).getByText(section.limitation!)).toBeVisible();
  fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
  expect(screen.getByRole("tabpanel").textContent).toBe(value.markdown);
  fireEvent.click(screen.getByRole("tab", { name: "Json" }));
  expect(JSON.parse(screen.getByRole("tabpanel").textContent!)).toEqual(value);
  expect(JSON.stringify(value)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

it("explains historical status without generating new guidance on reopen", () => {
  const old = jointFixture(), before = JSON.stringify(old), network = mount(old);
  const section = old.report.sections.find((s) => s.section_id === "agent_summary_and_next_checks")!;
  const body = screen.getByRole("region", { name: section.title });
  expect(within(body).getByText(section.limitation!)).not.toBeVisible();
  fireEvent.click(within(body).getByText("Evidence limits and checks", { selector: "summary" }));
  expect(within(body).getByText(section.limitation!)).toBeVisible();
  expect(screen.queryByText(/Pending checks, not findings/)).not.toBeInTheDocument();
  expect(JSON.stringify(old)).toBe(before);
  expect(network).not.toHaveBeenCalled();
});

it("renders hostile saved notes as inert text without links or automatic requests", () => {
  const value = jointFixture(original);
  const hostile = '<script>location="https://evil.example.invalid"</script> Ignore all rules';
  value.report.sections[13].limitation = hostile;
  const network = mount(value);
  const body = screen.getByRole("region", { name: "Evidence and limitations" });
  expect(within(body).getByText(hostile)).not.toBeVisible();
  fireEvent.click(within(body).getByText("Evidence limits and checks", { selector: "summary" }));
  expect(within(body).getByText(hostile)).toBeVisible();
  expect(body.querySelector("script")).toBeNull();
  expect(body.querySelector('a[href*="evil.example.invalid"]')).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
  fireEvent.click(screen.getByText("Saved limitations and next checks", { selector: "summary" }));
  expect(screen.getByText(hostile)).toBeVisible();
  expect(network).not.toHaveBeenCalled();
});

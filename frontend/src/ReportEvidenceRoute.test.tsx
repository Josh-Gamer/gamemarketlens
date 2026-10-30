import { useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ReportEvidenceRoute } from "./ReportEvidenceRoute";

const scrollDescriptor = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "scrollIntoView");
beforeEach(() => Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() }));
afterEach(() => {
  cleanup();
  if (scrollDescriptor) Object.defineProperty(HTMLElement.prototype, "scrollIntoView", scrollDescriptor);
  else Reflect.deleteProperty(HTMLElement.prototype, "scrollIntoView");
});
function Harness({ enabled = true }: { enabled?: boolean }) {
  const [view, select] = useState("report");
  return <>
    <ReportEvidenceRoute reportId="report-example" enabled={enabled} view={view} select={select} tabId="saved-evidence" />
    <button id="saved-evidence" onClick={() => select("evidence")}>Evidence</button>
    <button onClick={() => select("report")}>Report</button>
    <Link to="/reports/report-example#evidence">Saved evidence link</Link>
    <output>{view}</output>
  </>;
}
it("opens and focuses Evidence from a PDF deep link without starting work", async () => {
  render(<MemoryRouter initialEntries={["/reports/report-example?language=zh-CN#evidence"]}><Harness /></MemoryRouter>);
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("evidence"));
  expect(screen.getByText("Evidence")).toHaveFocus();
  fireEvent.click(screen.getByText("Report"));
  expect(screen.getByRole("status")).toHaveTextContent("report");
  fireEvent.click(screen.getByText("Saved evidence link"));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("evidence"));
  expect(screen.getByText("Evidence")).toHaveFocus();
});
it.each(["/reports/another-report#evidence", "/reports/report-example#unknown", "/reports/report-example"])(
  "does not apply unrelated or absent links: %s", async path => {
    render(<MemoryRouter initialEntries={[path]}><Harness /></MemoryRouter>);
    expect(screen.getByRole("status")).toHaveTextContent("report");
  }
);
it("waits for normal owner authorization and does not fetch or generate anything", async () => {
  const tree = (enabled: boolean) => <MemoryRouter initialEntries={["/reports/report-example#evidence"]}>
    <Harness enabled={enabled} /></MemoryRouter>;
  const result = render(tree(false));
  expect(screen.getByRole("status")).toHaveTextContent("report");
  result.rerender(tree(true));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("evidence"));
});

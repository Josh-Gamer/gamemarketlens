import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { ProductEnvelopeMessages } from "./ProductEnvelopeMessages";
import { createProductRequests } from "./researchProductRequests";
import { syntheticProductStatus } from "./test/researchProductStatusFixture";
import type { BffReply } from "./bffTransport";
import type { ResearchProductStatus } from "./researchProductStatus";

let products: ReturnType<typeof createProductRequests>;
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => ({ products, current: () => true }) }));
afterEach(() => vi.restoreAllMocks());
function Wrapper({ children }: { children: React.ReactNode }) {
  return <MemoryRouter><InterfaceLanguageProvider initialLanguage="en">{children}</InterfaceLanguageProvider></MemoryRouter>;
}
const unavailable: BffReply<never> = { ok: false, failure: {
  code: "network_unavailable", status: null, outcomeUncertain: true
} };
const error = (message: string, id?: string) => ({ category: "network_unavailable",
  message, field: null, ...(id ? { recovery_request_id: id } : {}) });
function setup() {
  const read = vi.fn<(_: string) => Promise<BffReply<ResearchProductStatus>>>(async () => unavailable);
  const send = vi.fn(async () => unavailable);
  products = createProductRequests(read, () => true, () => true, null);
  return { read, send };
}

it.each(["running", "completed", "partial", "failed"])(
  "clears only the recovered request notice after a verified %s status", async state => {
    const { read, send } = setup();
    await products.execute("first", send);
    await products.execute("unrelated", send);
    const [first, other] = products.snapshot();
    const errors = [error("Original response interrupted", first.requestId),
      error("Other response interrupted", other.requestId),
      error("Evidence read still failed"),
      { category: "research_daily_reports", message: "Daily allowance exhausted", field: null }];
    const view = render(<ProductEnvelopeMessages errors={errors} warnings={[]} />, { wrapper: Wrapper });
    expect(screen.getByText("Original response interrupted")).toBeVisible();
    read.mockImplementation(async id => ({ ok: true, warnings: [],
      data: syntheticProductStatus(id, "report-0123456789ab", state, Date.now()) }));
    await act(async () => products.refresh(first.requestId));
    expect(screen.queryByText("Original response interrupted")).not.toBeInTheDocument();
    expect(screen.getByText("Other response interrupted")).toBeVisible();
    expect(screen.getByText("Evidence read still failed")).toBeVisible();
    expect(screen.getByText("Daily allowance exhausted")).toBeVisible();
    const outcome = {
      running: "The request is still running on the server. This page only checks its status.",
      completed: "Request completed. Saved results are available.",
      partial: "Processing ended before all requested work was ready. The saved report is available to read; no automatic retry is scheduled.",
      failed: "This request ended without saving a new report. Other saved reports are unchanged. No automatic retry was made."
    }[state]!;
    expect(screen.getByText(outcome)).toBeVisible();
    if (state === "partial" || state === "completed") {
      expect(screen.getByRole("link", { name: "Open saved report" })).toHaveAttribute("href", "/reports/report-0123456789ab");
    } else expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Dismiss request notice" })).not.toBeInTheDocument();
    if (state !== "running") {
      act(() => products.dismiss(first.requestId));
      // A late delivery of the original response must not revive a dismissed notice.
      view.rerender(<ProductEnvelopeMessages errors={[...errors]} warnings={[]} />);
      expect(screen.queryByText(outcome)).not.toBeInTheDocument();
      expect(screen.queryByText("Original response interrupted")).not.toBeInTheDocument();
    }
    expect(send).toHaveBeenCalledTimes(2);
    expect(read.mock.calls.map(([id]) => id)).toEqual([first.requestId, other.requestId, first.requestId]);
  }
);

it("keeps an unresolved notice after a failed status read and does not dispatch from presentation", async () => {
  const { read, send } = setup();
  await products.execute("first", send);
  const id = products.snapshot()[0].requestId;
  render(<ProductEnvelopeMessages errors={[error("Unresolved response", id)]} warnings={[]} />);
  await act(async () => products.refresh(id));
  expect(screen.getByText("Unresolved response")).toBeVisible();
  expect(send).toHaveBeenCalledTimes(1);
  expect(read).toHaveBeenCalledTimes(2);
});

it("removes the old account's transient notice when its request store is cleared", async () => {
  const { read, send } = setup();
  await products.execute("first", send);
  const id = products.snapshot()[0].requestId;
  render(<ProductEnvelopeMessages errors={[error("Old account response", id)]} warnings={[]} />, { wrapper: Wrapper });
  read.mockResolvedValue({ ok: true, warnings: [],
    data: syntheticProductStatus(id, "report-0123456789ab", "partial", Date.now()) });
  await act(async () => products.refresh(id));
  expect(screen.getByRole("link", { name: "Open saved report" })).toBeVisible();
  act(() => products.clear());
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.queryByText("Old account response")).not.toBeInTheDocument();
  expect(read).toHaveBeenCalledTimes(2);
  expect(send).toHaveBeenCalledTimes(1);
});

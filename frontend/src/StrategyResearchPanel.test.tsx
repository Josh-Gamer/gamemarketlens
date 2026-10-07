import { useState } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { StrategyResearch } from "./StrategyResearch";
import { InterfaceLanguageProvider, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import type { StrategyData } from "./strategyWire";
import receipt from "./test/strategy-http.json";

const workflow = { current: () => true, onInvalidation: () => () => undefined };
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => workflow }));

function initial(): StrategyData {
  return { ...structuredClone(receipt.data) as StrategyData, state: "uncertain", execution_available: true };
}
it.each([
  ["en", "Create a strategic analysis", "Analyze and save", "Saved strategic analysis ready."],
  ["zh-CN", "创建战略分析", "分析并保存", "已保存的战略分析已就绪。"],
  ["zh-TW", "建立策略分析", "分析並儲存", "已儲存的策略分析已就緒。"],
] as const)("returns keyboard focus to the saved result in %s without automatic execution", async (language, summary, submit, ready) => {
  const dispatched = vi.fn();
  function Host() {
    const [data, setData] = useState(initial);
    return <InterfaceLanguageProvider initialLanguage={language}>
      <StrategyResearch language={language} reportId={data.report_id} enabled state={{
        data, busy: false, unconfirmed: false, notice: null,
        run: async () => { dispatched(); setData({ ...data, state: "completed" }); }
      }} />
    </InterfaceLanguageProvider>;
  }
  render(<Host />);
  expect(dispatched).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText(summary));
  const button = screen.getByRole("button", { name: submit });
  button.focus(); fireEvent.click(button);
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(ready));
  expect(screen.getByRole("status")).toHaveFocus();
  expect(dispatched).toHaveBeenCalledTimes(1);
});

it("preserves focus outside the panel while an explicitly requested analysis completes", async () => {
  let finish!: () => void;
  const completion = new Promise<void>(resolve => { finish = resolve; });
  function Host() {
    const [data, setData] = useState(initial);
    return <><button>Outside the analysis</button><StrategyResearch language={"en" as InterfaceLanguage}
      reportId={data.report_id} enabled state={{ data, busy: false, unconfirmed: false, notice: null,
        run: async () => { await completion; setData({ ...data, state: "completed" }); }
      }} /></>;
  }
  render(<Host />);
  fireEvent.click(screen.getByText("Create a strategic analysis"));
  fireEvent.click(screen.getByRole("button", { name: "Analyze and save" }));
  const outside = screen.getByRole("button", { name: "Outside the analysis" });
  outside.focus();
  await act(async () => { finish(); await completion; });
  expect(screen.getByRole("status")).toHaveTextContent("Saved strategic analysis ready.");
  expect(outside).toHaveFocus();
});

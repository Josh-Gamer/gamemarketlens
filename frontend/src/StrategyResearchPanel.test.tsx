import { useState } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { SavedStrategyReadError } from "./StrategyResearch";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import type { StrategyData } from "./strategyWire";
import receipt from "./test/strategy-http.json";
const workflow = { current: () => true, onInvalidation: () => () => undefined };

it.each([false, true])("waits for the PDF target and preserves an intervening reading focus: %s", async moveFocus => {
  let finish!: () => void;
  function Host() {
    const [unconfirmed, setUnconfirmed] = useState(true);
    const [ready, setReady] = useState(false);
    finish = () => setReady(true);
    return <><button id="delayed-pdf" disabled={!ready}>PDF</button><button>Continue reading</button>
      <SavedStrategyReadError language="en" enabled area="export" recoveryFocusId="delayed-pdf" recoveryReady={ready}
        state={{ data: initial(), busy: false, unconfirmed, requestId: undefined, failureCode: "network_unavailable",
          refresh: async () => { setUnconfirmed(false); } }} />
    </>;
  }
  render(<Host />);
  const retry = screen.getByRole("button", { name: "Retry" });
  retry.focus(); fireEvent.click(retry);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  const pdf = screen.getByRole("button", { name: "PDF" });
  expect(pdf).toBeDisabled();
  const reading = screen.getByRole("button", { name: "Continue reading" });
  if (moveFocus) reading.focus();
  act(() => finish());
  expect(pdf).toBeEnabled();
  expect(moveFocus ? reading : pdf).toHaveFocus();
});
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => workflow }));

function initial(): StrategyData {
  return { ...structuredClone(receipt.data) as StrategyData, state: "uncertain", execution_available: true };
}
it.each([["en", "Retry"], ["zh-CN", "重试"], ["zh-TW", "重試"]] as const)(
  "removes the error after read-only recovery and returns focus to PDF in %s", async (language, retry) => {
    const read = vi.fn();
    function Host() {
      const [unconfirmed, setUnconfirmed] = useState(true);
      return <InterfaceLanguageProvider initialLanguage={language}>
        <button id="pdf">PDF</button>
        <SavedStrategyReadError language={language} enabled area="export" recoveryFocusId="pdf" state={{
          data: initial(), busy: false, unconfirmed, requestId: undefined, failureCode: "response_timeout",
          refresh: async () => { read(); setUnconfirmed(false); }
        }} />
      </InterfaceLanguageProvider>;
    }
    const { container } = render(<Host />);
    expect(read).not.toHaveBeenCalled();
    expect(container.querySelector("form, input, textarea, select, fieldset")).toBeNull();
    const button = screen.getByRole("button", { name: retry });
    button.focus(); fireEvent.click(button);
    await waitFor(() => expect(screen.queryByRole("status")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "PDF" })).toHaveFocus();
    expect(screen.queryByRole("button", { name: retry })).not.toBeInTheDocument();
    expect(read).toHaveBeenCalledTimes(1);
  });

it("preserves focus outside the error while a requested read completes", async () => {
  let finish!: () => void;
  const completion = new Promise<void>(resolve => { finish = resolve; });
  function Host() {
    const [unconfirmed, setUnconfirmed] = useState(true);
    return <><button id="pdf">PDF</button><button>Continue reading</button>
      <SavedStrategyReadError language="en" enabled area="export" recoveryFocusId="pdf"
        state={{ data: initial(), busy: false, unconfirmed, requestId: undefined, failureCode: "network_unavailable",
          refresh: async () => { await completion; setUnconfirmed(false); }
        }} /></>;
  }
  render(<Host />);
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  const outside = screen.getByRole("button", { name: "Continue reading" });
  outside.focus();
  await act(async () => { finish(); await completion; });
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(outside).toHaveFocus();
});

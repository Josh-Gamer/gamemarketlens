/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationTimeline } from "./AdministrationTimeline";
import { isTimeline, timelineEnvelope, type IncidentTimeline } from "./administrationTimelineWire";
import { useAdministrationRead } from "./useAdministrationRead";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { adminTimeline, ADMIN_INCIDENT, ADMIN_OWNER } from "./test/administrationFixtures";

vi.mock("./useAdministrationRead", () => ({ useAdministrationRead: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });

function fixture(reading_outcome?: string, changes: Record<string, unknown> = {}) {
  return {
    ...structuredClone(adminTimeline),
    incident: { ...adminTimeline.incident, scope: "product", latest_event: "product_updated" },
    events: [{
      ...adminTimeline.events[0], event: "product_updated",
      facts: {
        product_kind: "report", action: "abandon", closed: true, complete_saved: false,
        original_saved: true, held_units: 0, actual_units: 3, unknown_stages: 0, dispatched_stages: 3,
        ...(reading_outcome === undefined ? {} : { reading_outcome }), ...changes
      }
    }]
  };
}
function accepted(outcome?: string): IncidentTimeline {
  const value = fixture(outcome);
  if (!isTimeline(value)) throw new Error("Invalid synthetic timeline");
  return value;
}
it("keeps legacy timeline bytes and owner-bound reads without inventing an outcome", () => {
  const value = accepted(), before = JSON.stringify(value);
  expect("reading_outcome" in value.events[0].facts).toBe(false);
  expect(timelineEnvelope(ADMIN_INCIDENT, ADMIN_OWNER, 0, null)({
    data: value, warnings: [], errors: []
  })).toBe(true);
  expect(timelineEnvelope(ADMIN_INCIDENT, ADMIN_INCIDENT, 0, null)({
    data: value, warnings: [], errors: []
  })).toBe(false);
  expect(JSON.stringify(value)).toBe(before);
});
it.each([
  { closed: false }, { original_saved: false }, { complete_saved: true }, { held_units: 1 },
  { unknown_stages: 1 }, { reading_outcome: "complete" }, { reading_outcome: null },
  { response_text: "private provider output" }
])("refuses inconsistent saved-result metadata %j", changes => {
  expect(isTimeline(fixture("outputs_received", changes))).toBe(false);
});
it("keeps unknown fees without asserting interrupted execution or complete success", () => {
  expect(isTimeline(fixture("unknown", { held_units: 10, unknown_stages: 1 }))).toBe(true);
  expect(isTimeline(fixture("interrupted", { held_units: 10, unknown_stages: 1 }))).toBe(false);
});
it.each([
  ["en", "Saved report outcome", [
    "Model outputs received; complete success not established",
    "Processing interrupted; saved report retained",
    "Execution outcome unconfirmed; saved report retained"
  ]],
  ["zh-CN", "已保存报告的执行结果", [
    "模型输出已收到；未计为完整成功", "处理已中断；已保存报告保留",
    "执行结果尚无法确认；已保存报告保留"
  ]],
  ["zh-TW", "已儲存報告的執行結果", [
    "模型輸出已收到；未計為完整成功", "處理已中斷；已儲存報告保留",
    "執行結果尚無法確認；已儲存報告保留"
  ]]
] as const)("renders recorded outcomes distinctly in %s without new operations", (language, label, messages) => {
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  try {
    for (const [index, outcome] of ["outputs_received", "interrupted", "unknown"].entries()) {
      const data = accepted(outcome), before = JSON.stringify(data);
      vi.mocked(useAdministrationRead).mockReturnValue({ view: { status: "ready", data }, retry: vi.fn() });
      const view = render(<InterfaceLanguageProvider initialLanguage={language}>
        <AdministrationTimeline account={account} denied={vi.fn()} incidentId={ADMIN_INCIDENT} ownerId={ADMIN_OWNER} />
      </InterfaceLanguageProvider>);
      expect(screen.getByText(label)).toBeInTheDocument();
      expect(screen.getByText(messages[index])).toBeInTheDocument();
      expect(JSON.stringify(data)).toBe(before);
      expect(network).not.toHaveBeenCalled();
      view.unmount();
    }
  } finally { account.dispose(); vi.unstubAllGlobals(); }
});

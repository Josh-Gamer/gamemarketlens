import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { useStrategy } from "./StrategyResearch";
import { useSavedNews } from "./useSavedNews";
import { useSavedCommercial } from "./useSavedCommercial";
import { savedResultRevision } from "./useSavedResultRevision";
import type { ProductRecovery } from "./researchProductRequests";
import type { ResearchProductStatus } from "./researchProductStatus";

let rows: readonly ProductRecovery[] = [], current = true;
const listeners = new Set<() => void>();
const read = vi.fn();
const workflow = { kind: "protected", current: () => current, inFlight: () => current,
  onInvalidation: () => () => undefined, readStrategy: read, readNews: read, readCommercial: read,
  products: { subscribe: (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; },
    snapshot: () => rows } };
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => workflow }));
const reportId = "report-123456789abc";
function row(state: ResearchProductStatus["state"], id = reportId): ProductRecovery {
  return { requestId: "00000000-0000-4000-8000-000000000001", phase: "finished", failure: null, reads: 1,
    status: { operation: "research_product_status", request_id: "00000000-0000-4000-8000-000000000001",
      state, report_id: id, created_at: "2026-11-01T00:00:00Z",
      closed_at: state === "running" ? null : "2026-11-01T00:01:00Z", stages: [] } };
}
function publish(next: readonly ProductRecovery[]) { rows = next; listeners.forEach(fn => fn()); }
beforeEach(() => { rows = []; current = true; listeners.clear(); read.mockReset(); });

it.each([useStrategy, useSavedNews, useSavedCommercial])("refreshes %s after a terminal task even if the early read was pending", async hook => {
  let finish!: (value: unknown) => void;
  const saved = { report_id: reportId, original_sha256: "a".repeat(64) };
  read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValue({ data: saved });
  const result = renderHook(() => hook(reportId, true));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  act(() => publish([row("partial")]));
  expect(read).toHaveBeenCalledTimes(1);
  await act(async () => { finish({ data: saved }); });
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  expect(result.result.current.data?.report_id).toBe(reportId);
  act(() => publish([row("partial")]));
  expect(read).toHaveBeenCalledTimes(2);
  result.unmount();
});
it("ignores another report, running tasks and an unknown response", () => {
  expect(savedResultRevision([row("partial", "report-000000000001")], reportId)).toBe("");
  expect(savedResultRevision([row("running")], reportId)).toBe("");
  expect(savedResultRevision([{ ...row("partial"), status: null }], reportId)).toBe("");
  expect(savedResultRevision([row("partial")], reportId)).toContain("00:01:00Z");
});
it("does not refresh a saved projection after its account epoch is invalidated", async () => {
  read.mockResolvedValue({ data: { report_id: reportId } });
  const result = renderHook(() => useStrategy(reportId, true));
  await waitFor(() => expect(result.result.current.busy).toBe(false));
  current = false;
  act(() => publish([row("partial")]));
  expect(read).toHaveBeenCalledTimes(1);
  expect(result.result.current.data).toBeNull();
});

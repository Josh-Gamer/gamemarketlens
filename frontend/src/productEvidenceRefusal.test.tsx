import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { ProductEvidenceRefusalNotes } from "./ProductEvidenceRefusalNotes";
import { recoveryMessage } from "./ResearchProductRecovery";
import { EVIDENCE_REFUSAL_MESSAGE, evidenceRefusalGuard, type ProductEvidenceRefusal } from "./productEvidenceRefusal";
import { jobListGuard, jobStatusGuard, publicJobGuard } from "./researchProductJobs";
import type { ProductRecovery } from "./researchProductRequests";
import { JOB_ID, syntheticJob } from "./test/researchProductJobFixture";
import { JOINT_STREAMS } from "./jointReport";

const refusal: ProductEvidenceRefusal = { version: 1, reason: "insufficient_evidence",
  sources: JOINT_STREAMS.map(stream => ({ stream, reason: stream === "steam_store" ? "age_gate" : "no_data" })) };
const status = { ...syntheticJob("failed"), evidence_refusal: refusal };

describe("saved no-evidence outcome", () => {
  it("validates the same receipt through task status and library discovery", () => {
    const { operation: _operation, status_url: _url, ...job } = status;
    expect(jobStatusGuard(JOB_ID)(status)).toBe(true);
    expect(publicJobGuard(job)).toBe(true);
    expect(jobListGuard({ operation: "research_job_list", available: true, jobs: [job] })).toBe(true);
    expect(jobStatusGuard(JOB_ID)(syntheticJob("failed"))).toBe(true);
  });
  it.each([
    null, undefined, { ...refusal, version: 2 }, { ...refusal, run_id: JOB_ID },
    { ...refusal, sources: refusal.sources.slice(1) },
    { ...refusal, sources: [...refusal.sources].reverse() },
    { ...refusal, sources: refusal.sources.map(row => ({ ...row, reason: "substantive_evidence" })) },
    { ...refusal, sources: refusal.sources.map(row => ({ ...row, response_text: "private" })) }
  ])("rejects missing, acquired, malformed or private receipt %#", evidence_refusal => {
    expect(evidenceRefusalGuard(evidence_refusal)).toBe(false);
    expect(jobStatusGuard(JOB_ID)({ ...status, evidence_refusal })).toBe(false);
  });
  it.each([
    { state: "cancelled" }, { state: "expired" }, { state: "partial" },
    { kind: "translation" }, { report_id: "report-0123456789ab" },
    { closed_at: "2026-10-18T10:44:00Z" }, { cancellation_requested_at: "2026-10-18T10:05:00Z" }
  ])("does not relabel conflicting terminal facts %#", change => {
    expect(jobStatusGuard(JOB_ID)({ ...status, ...change })).toBe(false);
  });
  it("keeps temporary unreadability distinct from the last confirmed refusal", () => {
    const row: ProductRecovery = { requestId: JOB_ID, phase: "finished", status, failure: null, reads: 1 };
    expect(recoveryMessage(row)).toBe(EVIDENCE_REFUSAL_MESSAGE);
    expect(recoveryMessage({ ...row, phase: "unavailable" })).not.toBe(EVIDENCE_REFUSAL_MESSAGE);
    expect(recoveryMessage({ ...row, status: syntheticJob("failed") })).not.toBe(EVIDENCE_REFUSAL_MESSAGE);
  });
  it.each([
    ["en", "Source coverage", "Game identity alone is not enough", "age gate"],
    ["zh-CN", "来源覆盖", "仅确认游戏身份不足以支撑报告", "需要年龄验证"],
    ["zh-TW", "來源覆蓋", "僅確認遊戲身分不足以支撐報告", "需要年齡驗證"]
  ] as const)("explains the saved source outcomes without retry controls in %s", (language, summary, detail, reason) => {
    const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
      <ProductEvidenceRefusalNotes value={refusal} />
    </InterfaceLanguageProvider>);
    const disclosure = screen.getByText(summary);
    fireEvent.click(disclosure);
    expect(container.querySelector("details")).toHaveAttribute("open");
    expect(screen.getByText(text => text.startsWith(detail))).toBeVisible();
    const source = screen.getAllByRole("listitem").find(row => row.textContent?.endsWith(` · ${reason}`));
    expect(source).toBeDefined();
    expect(source).toBeVisible();
    expect(container.querySelectorAll("li")).toHaveLength(6);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
  });
});

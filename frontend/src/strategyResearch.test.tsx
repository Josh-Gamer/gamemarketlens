/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BffTransport } from "./bffTransport";
import { HISTORY_ERRORS, envelopeGuard } from "./bffWire";
import { StrategySection, StrategyEvidence } from "./StrategyReader";
import { isStrategyPresentation, strategyGuard, type StrategyData } from "./strategyWire";
import type { ReportLanguage } from "./reportLanguage";
import receipt from "./test/strategy-http.json";

// Actual protected HTTP/SC13 output from three original fictional saved games.
function fixture(): StrategyData {
  const copy: unknown = structuredClone(receipt.data);
  if (!strategyGuard(receipt.data.report_id)(copy)) throw new Error("Invalid strategic HTTP fixture");
  return copy;
}
const permit = () => ({ current: () => true, csrf: "c1.test." + "a".repeat(43) });
const transport = new BffTransport({ kind: "protected", origin: window.location.origin });

it.each([null, "a".repeat(64)])("binds the PDF to the requested strategic revision %s", async (hash) => {
  const id = fixture().report_id, bytes = new TextEncoder().encode("%PDF-1.7 synthetic");
  const headers = { "Content-Type": "application/pdf", "Content-Length": String(bytes.length),
    "Content-Disposition": 'attachment; filename="GameMarketLens-' + id + '.pdf"',
    "Cache-Control": "no-store", "CDN-Cache-Control": "no-store", "Cloudflare-CDN-Cache-Control": "no-store",
    "X-GML-Strategy-SHA256": hash ?? "none" };
  const fetcher = vi.fn().mockResolvedValueOnce(new Response(bytes, { headers }))
    .mockResolvedValueOnce(new Response(bytes, { headers: { ...headers, "X-GML-Strategy-SHA256": "b".repeat(64) } }));
  vi.stubGlobal("fetch", fetcher);
  expect((await transport.pdf(id, permit(), undefined, undefined, hash)).ok).toBe(true);
  expect(fetcher.mock.calls[0][1].headers["X-GML-Strategy-SHA256"]).toBe(hash ?? "none");
  expect((await transport.pdf(id, permit(), undefined, undefined, hash)).ok).toBe(false);
  expect(fetcher).toHaveBeenCalledTimes(2);
});


it("allows an explicitly offered isolated replacement only with a released execution slot", () => {
  const data = fixture(), guard = strategyGuard(data.report_id);
  data.state = "uncertain"; data.execution_available = true;
  data.cost!.synthesis_spent = null; data.cost!.synthesis_state = "dispatched";
  expect(guard(data)).toBe(true);
  expect(guard({ ...data, cost: { ...data.cost, slot_released: false } })).toBe(false);
  expect(guard({ ...data, cost: null })).toBe(false);
  expect(data.analysis).not.toBeNull();
});

describe("saved strategic evidence and figures", () => {
  it.each([
    ["1E-12", "2E-12", 500, "100.00"],
    ["1E-12", "1000000000", 0, "99999999999999999999900.00"],
  ])("retains backend Decimal prices %s / %s without losing the saved reader", (target, peer, extent, relative) => {
    const value = fixture().analysis!, bar = value.figures.find(f => f.kind === "price_bars")!;
    bar.axis_max = peer;
    bar.rows[0] = { ...bar.rows[0], value: target, extent };
    bar.rows[1] = { ...bar.rows[1], value: peer, relative_to_target_percent: relative };
    expect(isStrategyPresentation(value)).toBe(true);
    render(<StrategySection value={value} language="en" prefix="decimal" section="pricing_and_promotions" onInspect={vi.fn()} />);
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows[1]).toHaveTextContent(target);
    expect(rows[2]).toHaveTextContent(peer);
    expect(rows[2]).toHaveTextContent(relative + "%");
    expect(rows[3]).not.toHaveTextContent("0.00");
    for (const invalid of ["NaN", "Infinity", "1E+99", "1E-99", "0E+99", "1E+13", "1.234567891234567891234E-12"]) {
      bar.axis_max = invalid;
      expect(isStrategyPresentation(value)).toBe(false);
    }
  });
  it("decodes the actual HTTP receipt and preserves known costs and rejected findings", () => {
    const data = fixture(), value = data.analysis!;
    expect(value.figures).toHaveLength(2);
    expect(value.excluded_findings).toBe(1);
    expect(value.findings.map(r => r.finding.finding_id)).not.toContain("unsupported");
    expect(value.executive_finding_ids).not.toContain("unsupported");
    expect(data.cost).toMatchObject({ synthesis_spent: 440, review_spent: 440, slot_released: true });
  });
  it.each([
    ["unsafe source", (v: any) => { v.evidence[0].source_url = "javascript:alert(1)"; }],
    ["wrong original", (v: any) => { v.evidence[0].original_sha256 = "0".repeat(64); }],
    ["unknown subject", (v: any) => { v.findings[0].finding.subject_ids = ["absent"]; }],
    ["unreviewed support", (v: any) => { v.findings[0].review.checked_evidence_ids.pop(); }],
    ["rejected finding", (v: any) => { v.findings[0].review.status = "reject"; }],
    ["raised confidence", (v: any) => { v.findings[0].confidence = "strong"; }],
    ["missing stop", (v: any) => { v.findings[1].finding.stop_condition = null; }],
    ["forbidden model", (v: any) => { v.evidence[0].model_allowed = false; }],
    ["forbidden export", (v: any) => { v.evidence[0].pdf_allowed = false; }],
    ["fabricated bar", (v: any) => { v.figures[1].rows[0].extent = 999; }],
    ["missing as zero", (v: any) => { v.figures[1].rows[2].value = "0"; }],
    ["swapped subjects", (v: any) => { v.figures[1].rows.reverse(); }],
    ["future evidence", (v: any) => { v.evidence[0].retrieved_at = "2099-01-01T00:00:00Z"; }],
    ["translated number", (v: any) => { v.findings[0].finding.text.zh_cn += " 100"; }]
  ])("rejects %s", (_name, mutate) => {
    const value = structuredClone(receipt.data.analysis); mutate(value);
    expect(isStrategyPresentation(value)).toBe(false);
  });
  it.each(["en", "zh-CN", "zh-TW"] as const)("renders %s without changing data or making requests", (language: ReportLanguage) => {
    const value = fixture().analysis!, before = JSON.stringify(value), inspect = vi.fn();
    const network = vi.fn(); vi.stubGlobal("fetch", network);
    const { container } = render(<>
      <StrategySection value={value} language={language} prefix="strategic" section="executive_summary" onInspect={inspect} />
      <StrategySection value={value} language={language} prefix="strategic" section="pricing_and_promotions" onInspect={inspect} />
    </>);
    const table = screen.getByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(4);
    expect(rows[1]).toHaveTextContent("20.00");
    expect(rows[2]).toHaveTextContent("30.00");
    expect(rows[2]).toHaveTextContent("50.00%");
    expect(rows[3]).not.toHaveTextContent("0.00");
    expect(container.querySelectorAll("svg")).toHaveLength(2);
    expect(container.querySelectorAll('rect[width="667"]')).toHaveLength(1);
    const field = language === "en" ? "en" : language === "zh-CN" ? "zh_cn" : "zh_tw";
    expect(screen.getByRole("heading", { name: value.findings[1].finding.text[field] })).toBeVisible();
    expect(screen.queryByText(value.findings[1].finding.stop_condition![field])).not.toBeInTheDocument();
    expect(screen.getByText(value.findings[1].finding.condition![field])).toBeVisible();
    fireEvent.click(within(table).getAllByRole("button")[0]);
    expect(inspect).toHaveBeenCalledWith(value.figures[1].rows[0].evidence_ids[0]);
    expect(JSON.stringify(value)).toBe(before);
    expect(network).not.toHaveBeenCalled();
  });
  it("provides bidirectional Evidence navigation and renders hostile originals as text", () => {
    const value = fixture().analysis!, navigate = vi.fn();
    value.evidence[0].statement = "<script>fetch('https://evil.invalid')</script>";
    const { container } = render(<StrategyEvidence value={value} language="en" prefix="strategic" onNavigate={navigate} />);
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByText(value.evidence[0].statement)).toBeVisible();
    fireEvent.click(screen.getAllByRole("button", { name: /Return to figure/ })[0]);
    expect(navigate).toHaveBeenCalledWith("competitor_comparison");
    expect(container.querySelectorAll("article[tabindex='-1']")).toHaveLength(value.evidence.length);
  });
  it("uses current CSRF, explicit compare-and-set and the fixed protected endpoint", async () => {
    const data = fixture(), fetcher = vi.fn(() => Promise.resolve(new Response(JSON.stringify(receipt),
      { headers: { "Content-Type": "application/json" } })));
    vi.stubGlobal("fetch", fetcher);
    const guard = envelopeGuard(strategyGuard(data.report_id), HISTORY_ERRORS);
    expect((await transport.request("reportStrategy", guard, permit(), { id: data.report_id })).ok).toBe(true);
    const body = { request: { purpose: "Explicit research" }, prior_attempt: data.attempt_id };
    expect((await transport.request("executeStrategy", guard, permit(), { id: data.report_id, body })).ok).toBe(true);
    expect(fetcher.mock.calls[1]).toMatchObject([
      "/api/v1/reports/" + data.report_id + "/strategy",
      { method: "POST", body: JSON.stringify(body), credentials: "same-origin", cache: "no-store",
        headers: { "X-GMI-CSRF": permit().csrf } }
    ]);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});

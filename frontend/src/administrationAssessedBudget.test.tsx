import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { isAdmissionState } from "./administrationAdmissionWire";
import { AdministrationAdmissionView } from "./AdministrationAdmissionView";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { adminAdmission } from "./test/administrationFixtures";
import { assessedAdmission } from "./test/administrationAssessedFixture";
import { adminAllowance, adminAllowanceReceipt } from "./test/administrationAllowanceFixture";
import { allowanceReceiptEnvelope, allowanceSubmission } from "./administrationAllowanceWire";

afterEach(cleanup);
it.each([0, 8_000_000])("validates explicit assessed projection %s and preserves old absence", amount => {
  expect(isAdmissionState(assessedAdmission(amount))).toBe(true);
  expect(isAdmissionState(adminAdmission)).toBe(true);
});
it.each(["owner", "platform", "daily", "version", "mismatch", "over_limit", "boolean", "no_usage"])(
  "rejects missing or misleading assessed totals: %s", fault => {
    const value = assessedAdmission();
    if (fault === "owner") delete value.owner_budget!.assessed_units;
    else if (fault === "platform") delete value.platform_budget!.assessed_units;
    else if (fault === "daily") delete value.daily.assessed_units;
    else if (fault === "version") delete value.budget_accounting_version;
    else if (fault === "mismatch") value.daily.assessed_units = 0;
    else if (fault === "over_limit") value.platform_budget!.limit_units = 296_075_999;
    else if (fault === "boolean") Object.assign(value.daily, { assessed_units: true });
    else value.daily.usage = null;
    expect(isAdmissionState(value)).toBe(false);
  });
it.each([
  ["en", "Account conservative budget consumption", "Platform conservative budget consumption", "Daily conservative budget consumption"],
  ["zh-CN", "账户保守预算消耗", "平台保守预算消耗", "当日保守预算消耗"],
  ["zh-TW", "帳戶保守預算消耗", "平台保守預算消耗", "當日保守預算消耗"]
] as const)("shows assessed charges separately in %s", (language, owner, platform, daily) => {
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <AdministrationAdmissionView value={assessedAdmission()} />
  </InterfaceLanguageProvider>);
  for (const label of [owner, platform, daily]) expect(screen.getByText(label)).toBeInTheDocument();
  expect(screen.getAllByText("USD 0.008")).toHaveLength(3);
  expect(screen.getAllByText("USD 0.001")).toHaveLength(2);
});
it("does not describe missing old projection amounts as zero", () => {
  render(<AdministrationAdmissionView value={adminAdmission} />);
  expect(screen.getAllByText("Unknown — not zero")).toHaveLength(2);
  expect(screen.getByText("This older snapshot does not separately report conservative charges. Missing amounts are not verified zero.")).toBeInTheDocument();
});
it("binds an allowance receipt to actual, held and assessed spending", () => {
  const state = structuredClone(adminAllowance);
  state.usage.assessed_units = 8_000_000;
  const proposal = allowanceSubmission(state, { ...state.current, risk_units: state.current.risk_units + 1 }, "approved_supplement");
  const receipt = adminAllowanceReceipt(proposal);
  const guard = allowanceReceiptEnvelope(proposal);
  expect(guard({ data: receipt, warnings: [], errors: [] })).toBe(false);
  const fixed = { ...receipt, committed: { ...receipt.committed, risk_units: receipt.committed.risk_units + 8_000_000 },
    remaining: { ...receipt.remaining, risk_units: receipt.remaining.risk_units - 8_000_000 } };
  expect(guard({ data: fixed, warnings: [], errors: [] })).toBe(true);
});

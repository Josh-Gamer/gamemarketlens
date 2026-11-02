import type { AdmissionState } from "./administrationAdmissionWire";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationTime as Time } from "./AdministrationValues";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationAdmissionView({ value }: { value: AdmissionState }) {
  const usage = value.daily.usage, policy = value.daily.policy;
  const limits = value.daily.allowance?.values ?? policy;
  return <>
    <p><UiText text="Current admission records, observed at" /> <Time value={value.observed_at} /></p>
    <p><UiText text="This snapshot does not authorize a new task. Session, source and capacity checks still apply." /></p>
    <Facts rows={[
      ["Account active", <UiText text={value.account_active ? "Yes" : "No"} />],
      ["Personal daily limits", <UiText text={value.long_term_exempt ? "Exempt; shared protections remain" : "Applicable when configured"} />],
      ["Short isolation ends", value.cooldown.short_isolation_until === null ? <UiText text="Not active" /> : <Time value={value.cooldown.short_isolation_until} />],
      ["Personal cooldown ends", value.cooldown.personal_until === null ? <UiText text="Not active" /> : <Time value={value.cooldown.personal_until} />],
      ["Cooldown basis", <UiText text={value.cooldown.personal_basis === "public_product_failures" ? "Independent product failures" : "Operation isolations"} />]
    ]} />
    <h5><UiText text="Execution and platform protection" /></h5>
    <p><UiText text={value.budget_accounting_version
      ? "Budget consumption includes actual spend, conservative charges and outstanding reservations. Conservative charges are not confirmed actual fees."
      : "This older snapshot does not separately report conservative charges. Missing amounts are not verified zero."} /></p>
    <Facts rows={[
      ["Waiting in queue", value.queue.waiting], ["Ready in queue", value.queue.ready],
      ["Running in queue", value.queue.running], ["Recovering in queue", value.queue.recovering]
    ]} />
    {value.owner_budget === null ? <p><UiText text="Account budget records are unavailable." /></p> : <Facts rows={[
      ["Account eligible", <UiText text={value.owner_budget.eligible ? "Yes" : "No"} />],
      ["Account execution slots", value.owner_budget.active + " / " + value.owner_budget.max_active],
      ["Account cost limit", value.owner_budget.limit_units === null ? <UiText text="No account monetary ceiling" /> : <Money value={value.owner_budget.limit_units} />],
      ["Account actual spend", <Money value={value.owner_budget.spent_units} />],
      ["Account held fees", <Money value={value.owner_budget.held_units} />],
      ["Account conservative budget consumption", <Money value={value.owner_budget.assessed_units ?? null} />]
    ]} />}
    {value.platform_budget === null ? <p><UiText text="Platform budget records are unavailable." /></p> : <Facts rows={[
      ["Platform admission enabled", <UiText text={value.platform_budget.enabled ? "Yes" : "No"} />],
      ["Platform execution slots", value.platform_budget.active + " / " + value.platform_budget.max_active],
      ["Platform cost limit", value.platform_budget.limit_units === null ? <UiText text="No platform monetary ceiling" /> : <Money value={value.platform_budget.limit_units} />],
      ["Platform actual spend", <Money value={value.platform_budget.spent_units} />],
      ["Platform held fees", <Money value={value.platform_budget.held_units} />],
      ["Platform conservative budget consumption", <Money value={value.platform_budget.assessed_units ?? null} />]
    ]} />}
    {value.risk === null ? <p><UiText text="Risk protection records are unavailable." /></p> : <Facts rows={[
      ["Risk protection enabled", <UiText text={value.risk.enabled ? "Yes" : "No"} />],
      ["Recent unresolved operations", value.risk.recent_unresolved],
      ["Risk active-operation limit", value.risk.max_active],
      ["Unresolved-operation limit", value.risk.max_unresolved],
      ["Held-risk limit", <Money value={value.risk.max_held_units} />]
    ]} />}
    <h5><UiText text="Current UTC day" /></h5>
    <Facts rows={[
      ["UTC day", value.daily.window.day], ["Daily reset", <Time value={value.daily.window.resets_at} />],
      ["Policy", policy?.version ?? <UiText text="No daily policy configured" />],
      ["Allowance revision", value.daily.allowance?.revision ?? <UiText text="No daily adjustment" />]
    ]} />
    {limits && <div className={styles.stage}><Facts rows={[
      ["Successful report limit", limits.successful_reports], ["Dispatched request limit", limits.paid_attempts],
      ["Daily risk limit", <Money value={limits.risk_units} />]
    ]} /></div>}
    {usage === null ? <p><UiText text="No daily usage record is stored. This is not a zero-usage receipt." /></p> : <Facts rows={[
      ["Complete successful reports", usage.successful_reports], ["Reserved reports", usage.reserved_reports],
      ["Dispatched product requests", usage.paid_attempts], ["Reserved product requests", usage.reserved_attempts],
      ["Daily actual spend", <Money value={usage.spent_units} />], ["Daily held fees", <Money value={usage.held_units} />],
      ["Daily conservative budget consumption", <Money value={value.daily.assessed_units ?? null} />]
    ]} />}
  </>;
}

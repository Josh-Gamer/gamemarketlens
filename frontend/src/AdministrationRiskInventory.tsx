import { useCallback, useMemo, useState } from "react";
import type { AccountSession } from "./accountSession";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { useAdministrationEntry } from "./AdministrationContext";
import { AdministrationRiskReview } from "./AdministrationRiskReview";
import { AdministrationFacts as Facts, AdministrationMoney as Money, AdministrationTime as Time } from "./AdministrationValues";
import { riskInventoryEnvelope, riskReasons, type RiskKey } from "./administrationRiskWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationRiskInventory({ account, denied }: { account: AccountSession; denied: () => void }) {
  const [after, setAfter] = useState<RiskKey | null>(null);
  const guard = useMemo(() => riskInventoryEnvelope(after), [after]);
  const entry = useAdministrationEntry()?.entry;
  const [revision, setRevision] = useState(0);
  const refresh = useCallback(() => { setAfter(null); setRevision(value => value + 1); }, []);
  return <>
    {entry?.status === "ready" && entry.access.capabilities.includes("manual_recovery") &&
      <AdministrationRiskReview account={account} denied={denied} refreshInventory={refresh} />}
    <AdministrationReadPanel key={revision} account={account} denied={denied} operation="administrationRiskInventory"
    guard={guard} body={{ after }} heading="h2" title="Reservations and assessed risks">
    {page => <>
      <Facts rows={[
        ["Shared risk limit", <Money value={page.cap} />], ["Held fees", <Money value={page.held} />],
        ...(page.evaluation_assessed === undefined ? [] : [
          ["Assessed experiment risk", <Money value={page.evaluation_assessed} />] as const,
        ]),
        ["Available shared risk", <Money value={page.available} />], ["Risk items", page.count],
        ...(page.count ? [["Earliest recorded date", <Time value={page.oldest_observed} />] as const] : []),
      ]} />
      {!page.balanced && <p role="alert"><UiText text="The item totals and the ledger disagree. Financial review is required before releasing funds." /></p>}
      {(page.undated > 0 || page.proxy_dates > 0) && <p><UiText text="Some older operations have only a product binding date or no recorded date." /></p>}
      {page.count === 0 && page.balanced && <p><UiText text="There are no outstanding reservations." /></p>}
      <ul className={styles.list}>{page.items.map(row => <li key={[row.kind, row.operation_id, row.stage].join("/")}>
        <strong>{row.provider === "tavily" ? "Tavily" : "OpenAI"} · <Money value={row.units} /></strong>
        <p><UiText text={riskReasons[row.reason]} /></p>
        {row.kind === "evaluation" ? <Facts rows={[
          ["Account reference", <code>{row.owner_user_id}</code>],
          ["Original accounting day (UTC)", row.observed_from?.slice(0, 10)],
        ]} /> : <details><summary><UiText text="Reservation details" /></summary>
          <Facts rows={[
            ["Operation reference", <code>{row.operation_id}</code>], ["Stage", <UiText text={stageLabels[row.stage]} />],
            ["Account reference", <code>{row.owner_user_id}</code>], ["Recorded date", <Time value={row.observed_from} />],
            ...(row.review_at ? [["Next review", <Time value={row.review_at} />] as const] : []),
          ]} />
        </details>}
      </li>)}</ul>
      {after && <Button type="button" onClick={() => setAfter(null)}><UiText text="First page" /></Button>}
      {page.has_more && <Button type="button" onClick={() => {
        const { kind, operation_id, stage } = page.items[page.items.length - 1];
        setAfter({ kind, operation_id, stage });
      }}><UiText text="Next page" /></Button>}
    </>}
    </AdministrationReadPanel>
  </>;
}

const stageLabels: Record<string, string> = {
  search: "Web search", extract: "Web page extraction", extraction: "Evidence extraction", synthesis: "Synthesis",
  review: "Independent review", translation: "Translation",
};

import { useSyncExternalStore } from "react";
import { useAccountSession } from "./AccountSessionBoundary";
import { useAdministrationEntry } from "./AdministrationContext";
import { AdministrationIncidents } from "./AdministrationIncidents";
import { AdministrationAccounts } from "./AdministrationAccounts";
import { AdministrationProviderHealth } from "./AdministrationProviderHealth";
import { AdministrationReauthentication } from "./AdministrationReauthentication";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationRiskInventory } from "./AdministrationRiskInventory";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";
import Button from "./components/ui/button";
import type { AccountSession } from "./accountSession";

export default function AdministrationPage() {
  const account = useAccountSession();
  return account ? <AdministrationContent account={account} /> : null;
}
function AdministrationContent({ account }: { account: AccountSession }) {
  const session = useSyncExternalStore(account.subscribe, account.snapshot);
  const administration = useAdministrationEntry();
  const entry = administration?.entry;
  return <section className={styles.page} aria-labelledby="administration-title">
    <header className={styles.intro}>
      <p className="gml-kicker"><UiText text="Service administration" /></p>
      <h1 id="administration-title" tabIndex={-1}><UiText text="Management center" /></h1>
      <p><UiText text="Inspect execution, fees and account admission. Sensitive changes require recent sign-in confirmation." /></p>
    </header>
    {!entry || entry.status === "checking" ? <p role="status"><UiText text="Checking management access…" /></p>
      : entry.status === "denied" ? <div className={styles.notice} role="alert">
        <p><UiText text="Management access was refused. Your normal account access is unchanged." /></p>
        <Button type="button" onClick={administration!.retry}><UiText text="Check management access again" /></Button>
      </div>
        : entry.status === "disabled" ? <p role="status"><UiText text="The management center is not enabled." /></p>
          : entry.status === "unavailable" ? <AdministrationReadFailure failure={entry.failure} retry={administration!.retry} />
            : entry.status === "ready" && session.status === "authenticated" && !session.busy ? <>
              {entry.summaryFailure && <AdministrationReadFailure failure={entry.summaryFailure} retry={administration!.refreshSummary} />}
              {!entry.access.reauthenticated
                ? <AdministrationReauthentication key={"reauth:" + session.epoch + ":" + session.observation}
                  account={account} denied={administration!.deny} />
                : <>
                  {!administration!.sensitiveFresh && entry.access.capabilities.some(value => value !== "observe") &&
                    <AdministrationReauthentication account={account} denied={administration!.deny} sensitive />}
                  <AdministrationAccounts key={"accounts:" + session.epoch + ":" + session.observation} account={account} denied={administration!.deny} />
                  {entry.access.capabilities.includes("observe") &&
                    <AdministrationProviderHealth key={"provider:" + session.epoch + ":" + session.observation}
                      account={account} denied={administration!.deny} />}
                  {entry.access.risk_inventory_enabled && entry.access.capabilities.includes("observe") &&
                    <AdministrationRiskInventory key={"risk:" + session.epoch + ":" + session.observation}
                      account={account} denied={administration!.deny} />}
                  <AdministrationIncidents key={session.epoch + ":" + session.observation}
                    account={account} denied={administration!.deny} notifications={entry.access.notifications_enabled === true} />
                </>}
            </> : null}
  </section>;
}

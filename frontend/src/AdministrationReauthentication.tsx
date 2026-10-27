import { useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationAction } from "./useAdministrationAction";
import { envelopeGuard, isAuthorizationData, type AuthorizationData } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import Button from "./components/ui/button";
import { UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

const guard = envelopeGuard(isAuthorizationData, ADMINISTRATION_ERRORS);
export function AdministrationReauthentication({ account, denied, sensitive = false }: {
  account: AccountSession; denied: () => void; sensitive?: boolean;
}) {
  const language = useWebsiteLanguage();
  const action = useAdministrationAction<AuthorizationData>(account, denied);
  const [failed, setFailed] = useState(false);
  async function confirm() {
    setFailed(false);
    const reply = await action.run("administrationReauthenticate", guard, { ui_locale: language });
    if (!reply) return;
    if (reply.ok) window.location.assign(reply.data.authorization_url);
    else setFailed(true);
  }
  return <div className={styles.notice}>
    <p><UiText text={sensitive
      ? "You can still view management information. Confirm your sign-in again before adjusting an allowance or checking a saved model response; this permission lasts five minutes from authentication."
      : "Confirm your sign-in to view management information. This confirmation does not adjust allowances or settle fees."} /></p>
    <Button type="button" disabled={action.busy} onClick={() => void confirm()}>
      <UiText text={action.busy ? "Opening secure sign-in…" : "Confirm sign-in for management"} />
    </Button>
    {failed && <p role="alert"><UiText text="Management sign-in confirmation could not be opened. No sensitive change was submitted." /></p>}
  </div>;
}

import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationEntry } from "./AdministrationContext";
import { useAdministrationRead } from "./useAdministrationRead";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { AdministrationAllowance } from "./AdministrationAllowance";
import { AdministrationWebAccounting } from "./AdministrationWebAccounting";
import { accountPageEnvelope, validAccountSearch, type AccountQuery, type AdministrationAccount } from "./administrationAccountWire";
import Button from "./components/ui/button";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./AdministrationPage.module.css";

export function AdministrationAccounts({ account, denied }: { account: AccountSession; denied: () => void }) {
  const entry = useAdministrationEntry()?.entry;
  return entry?.status === "ready" && entry.access.capabilities.includes("adjust_allowance")
    ? <AccountSelector account={account} denied={denied} /> : null;
}
function AccountSelector({ account, denied }: { account: AccountSession; denied: () => void }) {
  const id = useId();
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState<AccountQuery>({ search: "", after_user_id: null });
  const [selected, setSelected] = useState<{ account: AdministrationAccount; policyActive: boolean } | null>(null);
  const [locked, setLocked] = useState(false);
  const [invalid, setInvalid] = useState(false);
  const selectedHeading = useRef<HTMLHeadingElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const hadSelection = useRef(false);
  useEffect(() => {
    if (selected) selectedHeading.current?.focus();
    else if (hadSelection.current) searchInput.current?.focus();
    hadSelection.current = selected !== null;
  }, [selected]);
  const guard = useMemo(() => accountPageEnvelope(query), [query]);
  const { view, retry } = useAdministrationRead(account, denied, "administrationAccounts", guard, query);
  function search() {
    const search = draft.trim();
    if (!validAccountSearch(search)) { setInvalid(true); return; }
    setInvalid(false);
    if (search === query.search && query.after_user_id === null) retry();
    else setQuery({ search, after_user_id: null });
  }
  return <section className={styles.accounts} aria-labelledby={id + "-title"}>
    <h2 id={id + "-title"}><UiText text="Account allowances" /></h2>
    {selected ? <div className={styles.selectedAccount}>
      <h3 ref={selectedHeading} tabIndex={-1}><UiText text="Selected account" /></h3>
      <p className={styles.accountLabel}>{selected.account.verified_email ?? <UiText text="No verified email" />}</p>
      <p><UiText text="Account reference" />: <code>{selected.account.user_id}</code></p>
      <Button type="button" disabled={locked} onClick={() => { setSelected(null); setLocked(false); }}>
        <UiText text="Choose another account" />
      </Button>
      {locked && <p role="status"><UiText text="Resolve the current adjustment response before switching accounts." /></p>}
      {selected.account.exempt ? <p><UiText text="This long-term account has no personal daily allowance to adjust." /></p>
        : !selected.policyActive ? <p role="status"><UiText text="Daily allowance policy is not active. No adjustment is available." /></p>
          : <AdministrationAllowance key={selected.account.user_id} account={account} denied={denied}
            ownerId={selected.account.user_id} autoRead onSelectionLockChange={setLocked} />}
      <AdministrationWebAccounting account={account} denied={denied} ownerId={selected.account.user_id} />
    </div> : <>
      <p><UiText text="Choose an active account before adjusting its daily allowance." /></p>
      <form className={styles.form} onSubmit={event => { event.preventDefault(); search(); }}>
        <label htmlFor={id + "-search"}><UiText text="Search by email or account reference" /></label>
        <input ref={searchInput} id={id + "-search"} type="search" autoComplete="off" maxLength={320}
          value={draft} onChange={event => setDraft(event.target.value)} aria-describedby={id + "-help"} />
        <p id={id + "-help"}><UiText text="Enter all or part of a verified email, or a complete account reference. Leave blank to browse." /></p>
        <Button type="submit" disabled={view.status === "loading"}><UiText text="Search accounts" /></Button>
        {invalid && <p role="alert"><UiText text="Search text is too long or contains unsupported characters." /></p>}
      </form>
      {view.status === "loading" ? <p role="status"><UiText text="Reading accounts…" /></p>
        : view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={retry} />
          : <>
            {view.data.items.length === 0 ? <p role="status"><UiText text="No matching active accounts." /></p>
              : <ul className={styles.list}>
                {view.data.items.map(item => <li key={item.user_id} className={styles.accountRow}>
                  <div><p className={styles.accountLabel}>{item.verified_email ?? <UiText text="No verified email" />}</p>
                    <p><code>{item.user_id}</code></p>
                    {item.exempt && <span className={styles.badge}><UiText text="Long-term account" /></span>}</div>
                  <Button type="button" onClick={() => setSelected({ account: item, policyActive: view.data.policy_active })}>
                    <UiText text="Select account" /><span className="sr-only">: {item.verified_email ?? item.user_id}</span>
                  </Button>
                </li>)}
              </ul>}
            <div className={styles.pagination}>
              {query.after_user_id !== null && <Button type="button" onClick={() => setQuery({ ...query, after_user_id: null })}><UiText text="Back to first page" /></Button>}
              {view.data.next_user_id !== null && <Button type="button" onClick={() => setQuery({ ...query, after_user_id: view.data.next_user_id })}><UiText text="Next accounts" /></Button>}
            </div>
          </>}
    </>}
  </section>;
}

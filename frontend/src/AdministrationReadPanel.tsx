import { useId, type ReactNode } from "react";
import type { AccountSession } from "./accountSession";
import type { AdministrationReadOperation } from "./administrationRequests";
import type { BffEnvelope, Guard } from "./bffWire";
import { useAdministrationRead } from "./useAdministrationRead";
import { AdministrationReadFailure } from "./AdministrationReadFailure";
import { UiText } from "./i18n/InterfaceLanguage";
import Button from "./components/ui/button";
import styles from "./AdministrationPage.module.css";

export function AdministrationReadPanel<T>({ account, denied, operation, guard, body, title, children, refreshable = true }: {
  account: AccountSession; denied: () => void; operation: AdministrationReadOperation;
  guard: Guard<BffEnvelope<T>>; body: unknown; title: string; children: (data: T) => ReactNode; refreshable?: boolean;
}) {
  const id = useId();
  const { view, retry } = useAdministrationRead(account, denied, operation, guard, body);
  return <section className={styles.detailSection} aria-labelledby={id}>
    <div className={styles.toolbar}>
      <h4 id={id}><UiText text={title} /></h4>
      {refreshable && view.status === "ready" && <Button type="button" onClick={retry}><UiText text="Refresh status" /></Button>}
    </div>
    {view.status === "loading" ? <p role="status"><UiText text="Reading management status…" /></p> :
      view.status === "failed" ? <AdministrationReadFailure failure={view.failure} retry={retry} /> : children(view.data)}
  </section>;
}

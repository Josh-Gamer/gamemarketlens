import { createContext, useContext, type ReactNode } from "react";
import type { AccountSession } from "./accountSession";
import { useAdministrationAccess } from "./useAdministrationAccess";

type Entry = ReturnType<typeof useAdministrationAccess>;
const Context = createContext<Entry | null>(null);

/** One menu/page access observation per verified application session. */
export function AdministrationProvider({ account, children }: { account: AccountSession; children: ReactNode }) {
  const value = useAdministrationAccess(account);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export const useAdministrationEntry = () => useContext(Context);

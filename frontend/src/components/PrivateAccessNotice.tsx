import { useSyncExternalStore } from "react";
import { Link } from "react-router";
import { LockKeyhole } from "lucide-react";
import { useAccountSession } from "../AccountSessionBoundary";
import type { AccountSession } from "../accountSession";
import { buttonVariants } from "./ui/button";

export function PrivateAccessNotice() {
  const account = useAccountSession();
  return account ? <AccountAccessNotice account={account} /> : null;
}
function AccountAccessNotice({ account }: { account: AccountSession }) {
  const state = useSyncExternalStore(account.subscribe, account.snapshot);
  if (state.session) return null;
  const checking = state.status === "checking";
  const unavailable = state.status === "unavailable";
  return <section className="gml-access-state" aria-busy={checking}>
    <LockKeyhole size={32} aria-hidden="true" />
    <p className="gml-kicker">Your private research workspace</p>
    <h1 id="page-heading" tabIndex={-1}>{checking ? "Checking your session." : unavailable ? "Access could not be confirmed." : "Bring your research into focus."}</h1>
    <p>{checking ? "Your private workspace will appear after the session check completes." : unavailable
      ? "Use Retry session check above when you are ready. An unavailable check does not mean that your session has expired."
      : "Sign in to an activated account to open your saved reports. Research access and source permissions are confirmed separately."}</p>
    {!checking && <Link to="/account" className={buttonVariants({ variant: "outline" })}>Account &amp; access help</Link>}
  </section>;
}

/** Synthetic selectable accounts, including an account without an incident. */
import type { AccountPage, AccountQuery } from "../administrationAccountWire";
import { ADMIN_NOW, ADMIN_OWNER } from "./administrationFixtures";
export const SECOND_ACCOUNT = "00000000-0000-0000-0000-000000000041";
export const LONG_TERM_ACCOUNT = "00000000-0000-0000-0000-000000000042";
export const selectableAccounts = [
  { user_id: ADMIN_OWNER, verified_email: "one@example.invalid", exempt: false },
  { user_id: SECOND_ACCOUNT, verified_email: "two@example.invalid", exempt: false },
  { user_id: LONG_TERM_ACCOUNT, verified_email: "long-term@example.invalid", exempt: true }
].sort((a, b) => a.user_id.localeCompare(b.user_id));
export function accountPage(query: AccountQuery, policyActive = true): AccountPage {
  const search = query.search.toLowerCase();
  const items = selectableAccounts.filter(item =>
    (query.after_user_id === null || item.user_id > query.after_user_id) &&
    (!search || item.user_id === search || item.verified_email.toLowerCase().includes(search)));
  return { ...query, observed_at: ADMIN_NOW, items, next_user_id: null, policy_active: policyActive };
}

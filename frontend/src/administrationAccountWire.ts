/** The chosen account is bound by ID, never by its display email. */
import { envelopeGuard, keys, utc, uuid, type Guard } from "./bffWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";

export interface AdministrationAccount { user_id: string; verified_email: string | null; exempt: boolean }
export interface AccountQuery { search: string; after_user_id: string | null }
export interface AccountPage extends AccountQuery {
  observed_at: string; items: AdministrationAccount[]; next_user_id: string | null; policy_active: boolean;
}
export const validAccountSearch = (value: string) => value === value.trim() &&
  new TextEncoder().encode(value).length <= 320 && !/[\u0000-\u001f\u007f]/.test(value);
const account: Guard<AdministrationAccount> = (value): value is AdministrationAccount =>
  keys(value, ["user_id", "verified_email", "exempt"]) && uuid(value.user_id) &&
  typeof value.exempt === "boolean" && (value.verified_email === null ||
    (typeof value.verified_email === "string" && validAccountSearch(value.verified_email) &&
      /^[^@]+@[^@]+$/.test(value.verified_email)));
export function accountPageEnvelope(query: AccountQuery) {
  const page: Guard<AccountPage> = (value): value is AccountPage =>
    keys(value, ["observed_at", "search", "after_user_id", "items", "next_user_id", "policy_active"]) &&
    utc(value.observed_at) && value.search === query.search && value.after_user_id === query.after_user_id &&
    typeof value.policy_active === "boolean" && Array.isArray(value.items) && value.items.length <= 20 &&
    value.items.every((item, index, all) => account(item) &&
      (query.after_user_id === null || item.user_id > query.after_user_id) &&
      (index === 0 || all[index - 1].user_id < item.user_id)) &&
    (value.next_user_id === null || (uuid(value.next_user_id) && value.items.length === 20 &&
      value.next_user_id === value.items[19].user_id));
  return envelopeGuard(page, ADMINISTRATION_ERRORS);
}

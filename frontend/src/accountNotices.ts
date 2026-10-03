/** Presentation-only copy: controller states and security decisions remain unchanged. */
const notices: Readonly<Record<string, string>> = {
  "Current application session signed out.": "You've signed out of GameMarketLens in this browser.",
  "All your application sessions were revoked, including this one.": "All GameMarketLens logins have ended, including this one.",
  "Your session is no longer available. Sign in again to continue.": "Your GameMarketLens login is no longer available. Sign in again to continue.",
  "Review the exact session action before confirming.": "Review the selected login action before confirming.",
  "Session action cancelled.": "Login action cancelled.",
  "The selected other application session was revoked.": "The selected other GameMarketLens login has ended.",
  "Sign in again to confirm this action. Your ordinary session remains available.": "Sign in again to verify this action. Your current GameMarketLens login remains available.",
  "The service is temporarily unavailable. The session action was not confirmed.": "The service is temporarily unavailable. The login action was not confirmed.",
  "The session action could not be confirmed. It will not be retried automatically.": "The login action could not be confirmed. It will not be retried automatically.",
  "The session action could not be confirmed.": "The login action could not be confirmed.",
  "Too many requests. Inspect your sessions before choosing another action.": "Too many requests. Check your login records before choosing another action.",
  "The revocation outcome is uncertain. It will not be replayed. Explicitly inspect your sessions before choosing another action.": "The sign-out outcome is uncertain. It will not be retried. Check your login records before choosing another action.",
  "The revocation outcome is uncertain. It will not be replayed.": "The sign-out outcome is uncertain. It will not be retried.",
  "Sign-in navigation could not be confirmed. Check your session again.": "The sign-in page could not be opened. Check your login status before trying again.",
  "Sign-in could not be started. Its outcome is not confirmed. Check your session or explicitly try signing in again.": "Sign-in could not be started. Its outcome is not confirmed. Check your login status before trying again.",
  "Too many requests. Try checking your session later.": "Too many requests. Check your login status later.",
  "Too many requests. Check your session later.": "Too many requests. Check your login status later.",
  "Session rotation could not be confirmed. It will not be replayed. Check your session again.": "Credential replacement could not be confirmed. It will not be retried. Check your login status.",
  "The session operation outcome is uncertain. It will not be replayed. Check your session again.": "The login action's outcome is uncertain. It will not be retried. Check your login status.",
  "The session operation outcome could not be confirmed. Check your session again.": "The login action's outcome could not be confirmed. Check your login status.",
  "This action is not available. Check your session before continuing.": "This action is not available. Check your login status before continuing."
};
export function accountNotice(note: string): string { return notices[note] ?? note; }

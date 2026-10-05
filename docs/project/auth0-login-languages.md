# Auth0 login languages and website preference

Role: item29 implementation and acceptance record; current observations dated
October5 2026. [Original scope and matrix](research-experience-backlog.md#item29--auth0-登录页三语言支持及网站语言同步)
retains the original28 numbers and adds item29. Entry parity and image-lock
adoption are complete; this slice does not reopen item3 or cancelled batches.

## Intended behavior and boundaries

The website interface choice controls Auth0 through the finite `ui_locales`
values `en`, `zh-CN`, `zh-TW`. A report-local language scope, game name or
source language cannot override it. All protected website navigation/account/
research/login and recent-authentication paths use the same AccountSession
request. Local ordinary research has no separate authentication endpoint; the
shared BFF owns hosted sign-in/sign-up/controlled activation.

The existing website preference survives a normal callback/remount. Its existing
first-browser-language fallback applies only when there is no valid saved website
choice. Missing, null or unsupported authorization language falls back to English;
non-string, duplicate, oversized or extra request fields remain rejected by the
bounded HTTP owner. The existing signed state, nonce, S256 challenge, callback
rules, destination and owner/session boundaries are unchanged. Selecting language
or signing in must not generate research, translate or mutate saved reports.

No new accounts, credential changes, reset email, paid plan, public registration,
permissions, connection or security weakening is included. The existing expected
Chrome saved credential is authorized for normal login, subject to MFA/security
boundaries. Configuration, code deployment and hosted observations are separate.

## External Auth0 configuration

Observed target: development tenant `dev-te4jlf78n2vyb8mg`, US.
The dashboard visually selected New Universal Login; the current hosted flow uses
identifier/password steps. The radio accessibility flags were inconclusive, so
the mode observation is visual and no mode change was made.

The language setting initially enabled English only. English, Simplified Chinese
and Traditional Chinese are now checked and saved; an independent page reload
confirmed all three and English as default. No other checked language was removed.
The existing domain, primary Deep teal, Paper background, connection and accounts
were preserved. This is an external configuration save, not proof of site rollout.

The text editor can momentarily show the prior language while its selection loads.
Fresh settled readback is required; those transient values are not evidence that
one locale inherited another. Correct existing English and Simplified identifier/
password text is retained. The generic Simplified login and the three Traditional
login/login-id/login-password screens have explicit localized brand headings and
descriptions. Settled readback confirmed the Traditional identifier and password
strings and preserved English. Default localized labels/buttons/errors are retained.
Actual hosted screens/error/layout acceptance remains pending.

## Login symbol follow-up

The author asked to improve the black square behind the G during this item.
The old square is embedded in `gmi-mark.svg`; it is appropriate for its favicon
role. A separate transparent `gmi-login-mark.svg` retains the exact Cut Aperture
G geometry and uses existing Deep teal `#086a71` on the white Auth0 card.
The new file is an exact finite external dependency in both build and server
admission, with normal byte/hash/MIME/cache validation; arbitrary orphan files
remain rejected. Auth0's logo URL will be changed only after the file is deployed
and its public delivery is verified. Current logo setting is still the old URL.

## Verification ownership and current feedback

Local: exact worktree editable interpreter and Setup/dependency presence; focused
auth transport/protocol, language/callback/expiry and brand delivery regressions;
affected strict typing and format/lint. Full backend, Linux/win32 typing, guarded
CLI, complete applicable frontend and production build are material-CI gates.
Auth0 actual three-language behavior, browser-preference disagreement, keyboard/
focus and320/390/640 CSS-pixel reflow are hosted acceptance, separate from CI.
This slice changes no global typography/scaling, breakpoint, fixed navigation or
complex dialog layout; real200% is recommended rather than a newly triggered
mandatory gate. Any performed zoom evidence must still use the actual browser
value; CSS widths are not proof of it.

- Auth regression:497 cases passed. Six-file Ruff check/format passed after
  fixing two new overlong lines; no assertion was weakened.
- Frontend account/signup/research/preferences:78 cases passed. New login-language
  suite initially had12 failures because its test classified capability reads as
  authorization. Corrected to count exact sign-in/sign-up calls;19 cases passed.
  Three expiry cases were then added; final22 language cases plus30 descriptor
  cases pass52/52 with default workers/isolation/zero retries.
- Initial frontend typecheck rejected the new test's unsupported Testing Library
  `exact` option. The exact string-name query was retained and that option removed;
  corrected typecheck and protected Vite production build passed. Independent
  backend descriptor loading accepted all63 built files, including the exact logo.
- Brand suite initially passed76/77; its expected file count needed to include the
  newly admitted logo. Updated exact count15 plus SVG MIME/color checks; all16
  owning brand cases passed. Existing graph-negative and HTTP delivery cases passed.
- Full material CI37292703617/job111706627579 at a92bf3902242c6add2cc967ee914b81bd287df80
  passed typing/lint but found six stale integration/resource expectations:
  four controlled-navigation tuples omitted ui_locales, the public route inventory
  omitted the login SVG, and the full-font pack count was48 instead of49.
  Other11346 backend cases passed with two existing skips; later gates did not run.
  Corrected exact expectations retain all security/byte checks; all96 owning
  cases and three-file Ruff pass. Three additional end-to-end preference fallback
  cases bring the login-language suite to25 passing cases. Corrected full CI
  remains required. G17U/G18B now explicitly point to the narrow prefix/body
  supersession instead of silently leaving their historical empty-body wording.
- Strict mypy passed all10 initially affected backend production/test files.
- An initial interpreter metadata probe used the wrong distribution name and
  failed before tests; the actual `game-market-intelligence-agent` editable root
  and exact interpreter were subsequently verified. No dependency repair/install.
- External task GUID temp root is outside every native Git worktree; UTF8 readback,
  deletion and child cleanup probes passed. Artifacts are retained locally.

## Documentation review

Updated the original task index, primary record, docs navigation, public interface
wording, identity architecture, brand asset guide and handoff/ledger. Reviewed
AGENTS, architecture/positioning/walkthrough compatibility entries and maintained
product/workflow guides, plus the relocated legacy sample without changes: source,
report/data/security schema, public access and evidence limitations are unchanged.
Production remains r6vc0042/SC12. No new supplier or acquisition permission.

## Delivery and hosted acceptance

NOT YET DELIVERED. The material commit/CI/deployment, public logo URL and Auth0 logo
save, final three-language hosted/callback/reflow acceptance remain open.
No hosted login, model/report generation or final completion is inferred from
the offline results or dashboard preview.

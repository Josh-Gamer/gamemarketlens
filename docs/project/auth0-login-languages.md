# Auth0 login languages and website preference

Role: item29 implementation and acceptance record; current observations dated
October5 2026. The [historical task index](research-experience-backlog.md#item29--auth0-登录页三语言支持及网站语言同步)
retains the original numbering and points to this topic for item29 behavior and evidence. Entry parity and image-lock
adoption are complete; this record does not reopen item3 or cancelled batches.
The separately dated [October10 brand/reset and native-theme receipt](auth0-brand-reset-return.md)
owns later display-name, email-code wording, default return-route and theme
adoptions. It does not refresh this record's October5 runtime/zoom evidence.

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
Final hosted identifier/password pages now show the selected three languages.
The Traditional screens initially exposed the tenant name as image alternative
text; all three Traditional login screens now save `GameMarketLens`, with hosted
identifier/password readback. Default translated security errors are retained;
blank-email validation was exercised without sending a bad password.

## Login symbol follow-up

The author asked to improve the black square behind the G during this item.
The old square is embedded in `gmi-mark.svg`; it is appropriate for its favicon
role. A separate transparent `gmi-login-mark.svg` retains the exact Cut Aperture
G geometry and uses existing Deep teal `#086a71` on the white Auth0 card.
The new file is an exact finite external dependency in both build and server
admission, with normal byte/hash/MIME/cache validation; arbitrary orphan files
remain rejected. After deployment, public delivery returned200/image/svg+xml
with exact source text, no background rectangle and the existing Deep teal fill.
Auth0 now saves `https://gamemarketlens.com/gmi-login-mark.svg`; an independent
dashboard reload and actual three-language hosted pages confirmed the new logo.
The favicon is unchanged.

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
  subsequently passed as recorded below. G17U/G18B explicitly point to the narrow prefix/body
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

DELIVERED AND ACCEPTED within this item's boundaries on October5.
Material a92bf3902242c6add2cc967ee914b81bd287df80 and correction
5544bbdf8185535916ad19f175f1c137fde01233 were delivered through the existing
feature/fast-forward-main/native-push path. Corrected complete
[CI37294124257](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37294124257)/job111711222468 passed11352 backend cases/two existing skips,
806-file Linux/win32 mypy, Ruff format/check, guarded two-path offline CLI,
1232 frontend cases across102 files,162 extension cases across15 files, both
typechecks/builds and independent protected-bundle loading. The earlier failed
CI is retained above; it is not overwritten by this pass.

Render dep-db1nid5ckfvc73dubhpg built the exact corrected commit and reported
Live at10:18:49Z. Auth0 external configuration save/readback, public asset delivery,
material CI and hosted acceptance are separate observed events. Runtime remains
r6vc0042/SC12; no database migration or provider/model configuration change.

| Acceptance | Actual evidence |
| --- | --- |
| Simplified Chinese | Website zh-CN account/login path opened actual Chinese identifier and password screens; heading, description, email/password labels, Continue, edit/reset links and blank-email validation were Chinese. Saved-credential login returned to the existing home destination with zh-CN and the expected account. |
| Traditional Chinese | Website changed to zh-TW, signed out and used navigation login from protected Research. Both actual hosted screens, localized blank-email error and corrected image alternative text passed. Normal saved-credential login returned with zh-TW. |
| English | Website changed to en and used home navigation login. Both actual hosted screens, blank-email validation and normal saved-credential callback passed; en remained selected. |
| Browser disagreement | Chrome first preferred language was en. Explicit zh-CN and zh-TW still governed the hosted pages; their actual links retained the corresponding ui_locales, and document language matched. No browser language preference was modified. |
| Entry and fallback matrix | The25-case actual-App offline suite covers home/account/research/login, three expired-session reauthentication paths, report-local isolation, preference remount and missing/invalid saved preference fallback. Auth transport/HTTP regressions additionally cover finite authorization fallback, framing and callback boundaries. No natural30-minute production expiry or deliberately malformed live authorization request was induced. Local ordinary research has no separate authentication service; it cannot be treated as another live Auth0 deployment. |
| Responsive and keyboard | All18 actual hosted identifier/password combinations (three languages by320/390/640 CSS px) had matching measured widths and no document overflow or control clipping. Identifier Tab reaches Continue; password Tab reaches the localized visibility switch without toggling it. Focus and validation are visible. No browser console error was observed. |
| Zoom | Real Chrome200% was not independently verified because browser chrome is unavailable to this automation. It is not a newly mandatory gate for this narrowly scoped change; the18 measured reflows are not relabeled as zoom. |

The browser-wide viewport helper initially left this tab at1536 CSS px; those
attempts were rejected as reflow evidence. Tab-scoped CDP metrics produced the
actual320/390/640 measurements and were cleared afterward. A navigation-time
Runtime.evaluate timeout and a transient selector wait occurred; fresh page
observations showed the successful transition. No retry of password, security
bypass or assertion weakening was used to manufacture acceptance. Cross-origin
CDP event buffers dropped earlier events; no complete network trace is claimed.

The retained native PNG of the actual Simplified page has PNG signature, first
IHDR1920x799, bounded IDAT/IEND inventory and SHA256
b7308d28747ac8bd3ae025d6c2f62ddbd838f683ecaf54daeeafc3738e4db9e9.
It was shown to the author locally and is not a public repository screenshot.
Task-local JSON retains all18 measured reflows without credentials or auth state.

Three normal saved-credential logins completed; no password was extracted,
changed or stored by the agent. No account creation, reset email, report,
translation, source acquisition or model call was performed for item29. The
website was returned to Simplified Chinese with the expected account signed in.
The remaining original28-item audit and final handoff keep the overall Goal active.
